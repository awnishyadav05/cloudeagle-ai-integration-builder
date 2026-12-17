"""Pydantic v2 schemas for CloudEagle AI-Generated Integration Builder."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class CanonicalUser(BaseModel):
    """Normalized user record mapped to CloudEagle's canonical license model."""

    external_id: str
    email: str
    full_name: str
    role: str = "member"
    status: Literal["active", "inactive", "invited", "suspended"] = "active"
    last_active_at: Optional[str] = None
    events_30d: int = 0
    license_status: Literal["Active", "Idle / Reclaimable"] = "Active"
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class CanonicalUsageEvent(BaseModel):
    """Normalized SaaS usage activity event for license utilization tracking."""

    event_id: str
    user_email: str
    event_type: str
    timestamp: str
    resource_name: str
    duration_minutes: Optional[int] = None
    status: str = "active"


class DocIngestRequest(BaseModel):
    """Request to ingest SaaS API documentation from URL, preset, or raw text."""

    url: Optional[str] = None
    raw_text: Optional[str] = None
    preset: Optional[str] = None


class DocIngestResponse(BaseModel):
    """Result of API documentation ingestion and endpoint discovery."""

    app_name: str
    source_url: Optional[str] = None
    source_mode: Literal["live_fetch", "cached_openapi_snapshot", "raw_text_input"]
    detected_format: str
    endpoints_discovered: int
    content_excerpt: str
    full_text: str


class BlueprintRequest(BaseModel):
    """Request to generate an IntegrationBlueprint from ingested docs."""

    app_name: str
    source_url: Optional[str] = None
    doc_text: str


class IntegrationBlueprint(BaseModel):
    """Human-reviewable discovery plan prior to code generation."""

    app_name: str
    base_url: str
    allowed_domains: list[str]
    auth_type: Literal["oauth2_or_pat", "bearer_token", "api_key_header"] = "oauth2_or_pat"
    auth_header_name: str = "Authorization"
    auth_scheme: str = "Bearer"
    required_scopes: list[str] = Field(default_factory=list)
    users_endpoint: str
    usage_endpoint: str
    current_user_endpoint: Optional[str] = None
    pagination_strategy: Literal[
        "cursor_page_token", "next_link", "offset_limit", "none"
    ] = "cursor_page_token"
    pagination_param: str = "page_token"
    page_size_param: str = "count"
    rate_limit_strategy: str = "Honor Retry-After header on 429 + exponential backoff"
    field_mappings: dict[str, str] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class AstFinding(BaseModel):
    """Single static security or policy finding from Python AST analysis."""

    rule_id: str
    severity: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    line: int
    message: str
    snippet: Optional[str] = None


class SecurityAuditReport(BaseModel):
    """Complete AST security scorecard for a generated or edited connector."""

    passed: bool
    risk_score: int = Field(ge=0, le=100)
    findings: list[AstFinding] = Field(default_factory=list)
    checks_summary: dict[str, bool] = Field(default_factory=dict)
    detected_methods: list[str] = Field(default_factory=list)
    subclass_verified: bool = False


class GenerationAttempt(BaseModel):
    """Trace of one attempt in the 3-step self-healing codegen loop."""

    attempt_number: int
    status: Literal["passed", "repaired", "failed"]
    audit_passed: bool
    violations: list[str] = Field(default_factory=list)
    timestamp: str


class GenerateCodeRequest(BaseModel):
    """Request to generate a hardened BaseConnector implementation."""

    blueprint: IntegrationBlueprint
    simulate_broken_first_attempt: bool = False


class GenerateCodeResponse(BaseModel):
    """Generated connector artifact with AST audit report and self-heal trace."""

    connector_id: str
    app_name: str
    class_name: str
    code: str
    sha256_hash: str
    generation_engine: Literal["gemini_llm", "deterministic_fallback"]
    model_used: str
    attempts: list[GenerationAttempt]
    audit_report: SecurityAuditReport


class AuditCodeRequest(BaseModel):
    """Request to run AST security scanning on custom or edited connector code."""

    code: str
    connector_id: Optional[str] = None
    manual_edit: bool = True


class AuditCodeResponse(BaseModel):
    """Audit result for edited or submitted code, including updated SHA-256."""

    sha256_hash: str
    audit_report: SecurityAuditReport
    risk_tier: Literal["TIER_1_AUTO", "TIER_2_MANUAL_APPROVAL"]


class ResilienceProbeResult(BaseModel):
    """Automated resilience check executed inside the sandbox runner."""

    probe_name: str
    passed: bool
    detail: str


class SandboxRunRequest(BaseModel):
    """Request to run a connector in Layer 1 Mock or Layer 2 Scoped Live Dry-Run."""

    connector_id: Optional[str] = None
    code: Optional[str] = None
    blueprint: Optional[IntegrationBlueprint] = None
    mode: Literal["mock", "live_dry_run"] = "mock"
    api_token: Optional[str] = None
    max_pages: int = Field(default=2, ge=1, le=5)
    max_records: int = Field(default=25, ge=1, le=100)


class SandboxResult(BaseModel):
    """Normalized preview output, resilience probes, and redacted logs from sandbox."""

    success: bool
    mode: Literal["mock", "live_dry_run"]
    execution_time_ms: int
    pages_fetched: int
    retries_triggered: int
    users: list[CanonicalUser] = Field(default_factory=list)
    usage_events: list[CanonicalUsageEvent] = Field(default_factory=list)
    resilience_probes: list[ResilienceProbeResult] = Field(default_factory=list)
    redacted_logs: list[dict[str, Any]] = Field(default_factory=list)
    error_message: Optional[str] = None
    summary: dict[str, Any] = Field(default_factory=dict)


class ConnectorArtifact(BaseModel):
    """Version-pinned connector artifact managed in the CloudEagle registry."""

    id: str
    app_name: str
    version: str
    sha256_hash: str
    status: Literal["SANDBOX", "SHADOW_SYNC", "PRODUCTION", "PAUSED"]
    risk_tier: Literal["TIER_1_AUTO", "TIER_2_MANUAL_APPROVAL"]
    shadow_sync_enabled: bool = True
    manual_edit_detected: bool = False
    blueprint: IntegrationBlueprint
    code: str
    audit_report: SecurityAuditReport
    last_sandbox_result: Optional[SandboxResult] = None
    auto_pause_error_rate_threshold: float = 0.05
    auto_pause_max_runtime_seconds: int = 60
    sync_metrics: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str
    promoted_at: Optional[str] = None
    kill_switch_reason: Optional[str] = None


class PromoteRequest(BaseModel):
    """Request to promote a validated connector through the Tiered Gate."""

    connector_id: str
    shadow_sync_enabled: bool = True
    security_reviewer_approved: bool = False
    auto_pause_error_rate_threshold: float = Field(default=0.05, ge=0.01, le=0.5)
    auto_pause_max_runtime_seconds: int = Field(default=60, ge=10, le=300)


class KillSwitchRequest(BaseModel):
    """Request to toggle the Production Kill-Switch for a connector."""

    active: bool = True
    reason: str = "Manual operator kill-switch triggered"
