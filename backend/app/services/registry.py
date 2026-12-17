"""Version-pinned Connector Artifact Registry, Tiered Promotion Gate & Kill-Switch."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from threading import Lock
from typing import Literal, Optional

from app.models.schemas import (
    ConnectorArtifact,
    GenerateCodeResponse,
    IntegrationBlueprint,
    KillSwitchRequest,
    PromoteRequest,
    SandboxResult,
    SecurityAuditReport,
)
from app.security.ast_scanner import scan_connector_code

RiskTier = Literal["TIER_1_AUTO", "TIER_2_MANUAL_APPROVAL"]


def compute_risk_tier(
    blueprint: IntegrationBlueprint,
    audit_report: SecurityAuditReport,
    manual_edit_detected: bool,
) -> RiskTier:
    """Determine Tier 1 Auto-Promote vs Tier 2 Security Review requirement."""
    is_read_only = all(m == "GET" for m in audit_report.detected_methods) if audit_report.detected_methods else True
    has_single_verified_domain = (
        len(blueprint.allowed_domains) >= 1
        and all("." in d and "*" not in d for d in blueprint.allowed_domains)
    )
    if (
        audit_report.passed
        and not manual_edit_detected
        and is_read_only
        and has_single_verified_domain
    ):
        return "TIER_1_AUTO"
    return "TIER_2_MANUAL_APPROVAL"


class ConnectorRegistry:
    """In-memory version-pinned registry managing connector lifecycle & kill-switches."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._artifacts: dict[str, ConnectorArtifact] = {}
        self._seed_demo_connectors()

    def _seed_demo_connectors(self) -> None:
        now = datetime.now(timezone.utc).isoformat()
        seed_blueprint = IntegrationBlueprint(
            app_name="Linear",
            base_url="https://api.linear.app",
            allowed_domains=["api.linear.app"],
            auth_type="bearer_token",
            auth_header_name="Authorization",
            auth_scheme="Bearer",
            required_scopes=["read"],
            users_endpoint="/users",
            usage_endpoint="/audit_entries",
            pagination_strategy="cursor_page_token",
            pagination_param="after",
            page_size_param="first",
        )
        seed_code = '''from typing import Optional
from app.models.schemas import CanonicalUsageEvent, CanonicalUser
from app.sdk.base_connector import BaseConnector


class LinearConnector(BaseConnector):
    def fetch_users(self) -> list[CanonicalUser]:
        def _page(cursor: Optional[str]):
            data = self.http_request("GET", "/users")
            return data.get("nodes", []), None
        raw = self.paginate(_page)
        return [CanonicalUser(external_id=str(i.get("id", "")), email=str(i.get("email", "")), full_name=str(i.get("name", ""))) for i in raw]

    def fetch_usage(self) -> list[CanonicalUsageEvent]:
        return []
'''
        audit = scan_connector_code(seed_code)
        sha = hashlib.sha256(seed_code.encode("utf-8")).hexdigest()
        self._artifacts["conn_linear_seed01"] = ConnectorArtifact(
            id="conn_linear_seed01",
            app_name="Linear",
            version="v1.0.0",
            sha256_hash=sha,
            status="PRODUCTION",
            risk_tier="TIER_1_AUTO",
            shadow_sync_enabled=False,
            manual_edit_detected=False,
            blueprint=seed_blueprint,
            code=seed_code,
            audit_report=audit,
            sync_metrics={"users_synced": 142, "idle_licenses": 19, "error_rate": 0.002, "avg_runtime_s": 4.2},
            created_at=now,
            updated_at=now,
            promoted_at=now,
        )

    def register_generated(
        self,
        generated: GenerateCodeResponse,
        blueprint: IntegrationBlueprint,
    ) -> ConnectorArtifact:
        now = datetime.now(timezone.utc).isoformat()
        tier = compute_risk_tier(blueprint, generated.audit_report, manual_edit_detected=False)
        artifact = ConnectorArtifact(
            id=generated.connector_id,
            app_name=generated.app_name,
            version="v1.0.0",
            sha256_hash=generated.sha256_hash,
            status="SANDBOX",
            risk_tier=tier,
            shadow_sync_enabled=True,
            manual_edit_detected=False,
            blueprint=blueprint,
            code=generated.code,
            audit_report=generated.audit_report,
            sync_metrics={"users_synced": 0, "idle_licenses": 0, "error_rate": 0.0, "avg_runtime_s": 0.0},
            created_at=now,
            updated_at=now,
        )
        with self._lock:
            self._artifacts[artifact.id] = artifact
        return artifact

    def get(self, connector_id: str) -> Optional[ConnectorArtifact]:
        with self._lock:
            return self._artifacts.get(connector_id)

    def list_all(self) -> list[ConnectorArtifact]:
        with self._lock:
            return sorted(self._artifacts.values(), key=lambda a: a.updated_at, reverse=True)

    def update_code(self, connector_id: str, new_code: str, manual_edit: bool = True) -> ConnectorArtifact:
        with self._lock:
            art = self._artifacts.get(connector_id)
            if not art:
                raise KeyError(f"Connector '{connector_id}' not found.")
            audit = scan_connector_code(new_code)
            sha = hashlib.sha256(new_code.encode("utf-8")).hexdigest()
            is_manual = art.manual_edit_detected or manual_edit
            tier = compute_risk_tier(art.blueprint, audit, manual_edit_detected=is_manual)
            updated = art.model_copy(
                update={
                    "code": new_code,
                    "sha256_hash": sha,
                    "audit_report": audit,
                    "manual_edit_detected": is_manual,
                    "risk_tier": tier,
                    "last_sandbox_result": None,
                    "status": "SANDBOX",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
            self._artifacts[connector_id] = updated
            return updated

    def record_sandbox_result(self, connector_id: str, result: SandboxResult) -> ConnectorArtifact:
        with self._lock:
            art = self._artifacts.get(connector_id)
            if not art:
                raise KeyError(f"Connector '{connector_id}' not found.")
            metrics = dict(art.sync_metrics)
            if result.success:
                metrics.update(
                    {
                        "users_synced": result.summary.get("total_users", len(result.users)),
                        "idle_licenses": result.summary.get("idle_reclaimable_users", 0),
                        "error_rate": 0.0,
                        "avg_runtime_s": round(result.execution_time_ms / 1000.0, 2),
                    }
                )
            updated = art.model_copy(
                update={
                    "last_sandbox_result": result,
                    "sync_metrics": metrics,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
            self._artifacts[connector_id] = updated
            return updated

    def promote(self, req: PromoteRequest) -> ConnectorArtifact:
        with self._lock:
            art = self._artifacts.get(req.connector_id)
            if not art:
                raise KeyError(f"Connector '{req.connector_id}' not found.")
            if not art.audit_report.passed:
                raise ValueError("Cannot promote connector with failing AST security audit.")
            if not art.last_sandbox_result or not art.last_sandbox_result.success:
                raise ValueError("Connector must pass a Sandbox Run before promotion.")
            if art.risk_tier == "TIER_2_MANUAL_APPROVAL" and not req.security_reviewer_approved:
                raise ValueError(
                    "Tier 2 Manual Approval required: Security Engineer sign-off must be checked."
                )

            now = datetime.now(timezone.utc).isoformat()
            new_status = "SHADOW_SYNC" if req.shadow_sync_enabled else "PRODUCTION"
            updated = art.model_copy(
                update={
                    "status": new_status,
                    "shadow_sync_enabled": req.shadow_sync_enabled,
                    "auto_pause_error_rate_threshold": req.auto_pause_error_rate_threshold,
                    "auto_pause_max_runtime_seconds": req.auto_pause_max_runtime_seconds,
                    "promoted_at": now,
                    "updated_at": now,
                    "kill_switch_reason": None,
                }
            )
            self._artifacts[req.connector_id] = updated
            return updated

    def toggle_kill_switch(self, connector_id: str, req: KillSwitchRequest) -> ConnectorArtifact:
        with self._lock:
            art = self._artifacts.get(connector_id)
            if not art:
                raise KeyError(f"Connector '{connector_id}' not found.")
            now = datetime.now(timezone.utc).isoformat()
            if req.active:
                updated = art.model_copy(
                    update={
                        "status": "PAUSED",
                        "kill_switch_reason": req.reason,
                        "updated_at": now,
                    }
                )
            else:
                restored_status = "SHADOW_SYNC" if art.shadow_sync_enabled else "PRODUCTION"
                updated = art.model_copy(
                    update={
                        "status": restored_status,
                        "kill_switch_reason": None,
                        "updated_at": now,
                    }
                )
            self._artifacts[connector_id] = updated
            return updated


registry = ConnectorRegistry()
