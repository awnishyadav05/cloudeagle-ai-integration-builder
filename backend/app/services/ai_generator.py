"""Two-phase AI Integration Blueprint & Connector Code Generator with Self-Healing Loop."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

from app.config import get_settings
from app.models.schemas import (
    GenerateCodeResponse,
    GenerationAttempt,
    IntegrationBlueprint,
)
from app.security.ast_scanner import scan_connector_code


def _safe_class_name(app_name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]", "", app_name.title()) or "CustomSaaS"
    if cleaned[0].isdigit():
        cleaned = f"SaaS{cleaned}"
    return f"{cleaned}Connector"


def _extract_gemini_text(prompt: str) -> Optional[str]:
    settings = get_settings()
    if not settings.gemini_api_key.strip():
        return None
    try:
        from google import genai  # type: ignore[import-untyped]

        client = genai.Client(api_key=settings.gemini_api_key.strip())
        response = client.models.generate_content(
            model=settings.llm_model,
            contents=prompt,
        )
        return (response.text or "").strip() or None
    except Exception:
        return None


def _strip_code_fences(raw: str) -> str:
    text = raw.strip()
    m = re.search(r"```(?:python|json)?\s*\n(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return text


def generate_blueprint(
    app_name: str,
    doc_text: str,
    source_url: Optional[str] = None,
) -> IntegrationBlueprint:
    """Phase A: Produce a human-reviewable IntegrationBlueprint from API documentation."""
    lowered = f"{app_name} {source_url or ''} {doc_text[:2500]}".lower()

    # Try Gemini if configured
    prompt = (
        "You are a CloudEagle Senior Integration Architect. Extract a strict JSON IntegrationBlueprint "
        "from the API documentation below. Return ONLY valid JSON matching keys: "
        "app_name, base_url, allowed_domains (list[str]), auth_type ('oauth2_or_pat'|'bearer_token'|'api_key_header'), "
        "auth_header_name, auth_scheme, required_scopes (list[str]), users_endpoint, usage_endpoint, "
        "current_user_endpoint, pagination_strategy ('cursor_page_token'|'next_link'|'offset_limit'|'none'), "
        "pagination_param, page_size_param, rate_limit_strategy, field_mappings (dict[str,str]), notes (list[str]).\n\n"
        f"App Name: {app_name}\nSource URL: {source_url or ''}\nDocs:\n{doc_text[:12000]}"
    )
    llm_raw = _extract_gemini_text(prompt)
    if llm_raw:
        try:
            parsed = json.loads(_strip_code_fences(llm_raw))
            return IntegrationBlueprint(**parsed)
        except Exception:
            pass

    # Deterministic high-fidelity Calendly v2 Blueprint
    if "calendly" in lowered or "api.calendly.com" in lowered:
        return IntegrationBlueprint(
            app_name="Calendly",
            base_url="https://api.calendly.com",
            allowed_domains=["api.calendly.com"],
            auth_type="oauth2_or_pat",
            auth_header_name="Authorization",
            auth_scheme="Bearer",
            required_scopes=[
                "default",
                "users:read",
                "organization_memberships:read",
                "scheduled_events:read",
            ],
            users_endpoint="/organization_memberships",
            usage_endpoint="/scheduled_events",
            current_user_endpoint="/users/me",
            pagination_strategy="cursor_page_token",
            pagination_param="page_token",
            page_size_param="count",
            rate_limit_strategy="Honor Retry-After on HTTP 429 + exponential backoff on 5xx",
            field_mappings={
                "external_id": "collection[].user.uri",
                "email": "collection[].user.email",
                "full_name": "collection[].user.name",
                "role": "collection[].role",
                "last_active_at": "latest scheduled_events[].start_time per user_email",
                "usage_events": "scheduled_events.collection[]",
            },
            notes=[
                "Resolves current_organization via GET /users/me before querying org memberships and events.",
                "All HTTP calls are strictly read-only GET via BaseConnector.http_request().",
                "Pagination hard-capped via BaseConnector.paginate() and self.max_pages.",
            ],
        )

    # Generic REST API deterministic parser
    base_url_match = re.search(r"https://[A-Za-z0-9.-]+(?:/v\d+)?", doc_text)
    base_url = base_url_match.group(0) if base_url_match else f"https://api.{app_name.lower().replace(' ', '')}.com"
    domain = (urlparse(base_url).hostname or "api.example.com").lower()

    get_paths = re.findall(r"GET\s+(/[A-Za-z0-9_/{}/.-]+)", doc_text)
    users_ep = next((p for p in get_paths if any(k in p.lower() for k in ("user", "member", "account"))), "/users")
    usage_ep = next((p for p in get_paths if any(k in p.lower() for k in ("event", "usage", "audit", "activity"))), "/events")

    if "x-api-key" in lowered:
        auth_type = "api_key_header"
        auth_header = "X-Api-Key"
        auth_scheme = ""
    else:
        auth_type = "bearer_token"
        auth_header = "Authorization"
        auth_scheme = "Bearer"

    pagination_strategy = "offset_limit" if "offset" in lowered else "cursor_page_token"
    pagination_param = "offset" if pagination_strategy == "offset_limit" else "cursor"
    page_size_param = "limit"

    return IntegrationBlueprint(
        app_name=app_name,
        base_url=base_url,
        allowed_domains=[domain],
        auth_type=auth_type,  # type: ignore[arg-type]
        auth_header_name=auth_header,
        auth_scheme=auth_scheme,
        required_scopes=["read:users", "read:usage"],
        users_endpoint=users_ep,
        usage_endpoint=usage_ep,
        current_user_endpoint=None,
        pagination_strategy=pagination_strategy,  # type: ignore[arg-type]
        pagination_param=pagination_param,
        page_size_param=page_size_param,
        rate_limit_strategy="Honor Retry-After on HTTP 429 + exponential backoff on 5xx",
        field_mappings={
            "external_id": "id | uri",
            "email": "email",
            "full_name": "name | full_name",
            "role": "role",
            "usage_events": f"{usage_ep} records",
        },
        notes=[
            "Generated from API documentation heuristics; review endpoints before promoting.",
        ],
    )


def _render_calendly_connector(blueprint: IntegrationBlueprint, class_name: str) -> str:
    return f'''"""Auto-generated CloudEagle connector for {blueprint.app_name}."""

from typing import Any, Optional

from app.models.schemas import CanonicalUsageEvent, CanonicalUser
from app.sdk.base_connector import BaseConnector, ConnectorNotFoundError


class {class_name}(BaseConnector):
    """Hardened read-only connector for {blueprint.app_name} API v2."""

    def get_auth_headers(self) -> dict[str, str]:
        if not super().get_auth_headers():
            return {{}}
        return super().get_auth_headers()

    def _resolve_organization_uri(self) -> Optional[str]:
        current_ep = {blueprint.current_user_endpoint!r}
        if not current_ep:
            return None
        try:
            me_data = self.http_request("GET", current_ep)
            resource = me_data.get("resource", me_data)
            org_uri = resource.get("current_organization")
            if org_uri:
                self.logger.info("Resolved Calendly organization context")
            return org_uri
        except ConnectorNotFoundError:
            self.logger.warning("Current user endpoint unavailable; continuing without org filter")
            return None

    def fetch_usage(self) -> list[CanonicalUsageEvent]:
        org_uri = self._resolve_organization_uri()
        self.logger.info("Fetching usage events from {blueprint.usage_endpoint}")

        def _fetch_events_page(cursor: Optional[str]) -> tuple[list[dict[str, Any]], Optional[str]]:
            params: dict[str, Any] = {{{blueprint.page_size_param!r}: 20}}
            if org_uri:
                params["organization"] = org_uri
            if cursor:
                params[{blueprint.pagination_param!r}] = cursor
            payload = self.http_request("GET", {blueprint.usage_endpoint!r}, params=params)
            items = payload.get("collection", [])
            next_tok = payload.get("pagination", {{}}).get("next_page_token")
            return items, next_tok

        raw_events = self.paginate(_fetch_events_page)
        events: list[CanonicalUsageEvent] = []
        for idx, ev in enumerate(raw_events):
            memberships = ev.get("event_memberships", [])
            host_email = ""
            if memberships and isinstance(memberships, list):
                host_email = str(memberships[0].get("user_email") or memberships[0].get("email") or "")
            if not host_email:
                host_email = str(ev.get("user_email") or "unknown@calendly.invalid")

            events.append(
                CanonicalUsageEvent(
                    event_id=str(ev.get("uri") or f"evt-{{idx}}"),
                    user_email=host_email,
                    event_type="scheduled_event",
                    timestamp=str(ev.get("start_time") or ev.get("created_at") or ""),
                    resource_name=str(ev.get("name") or "Calendly Meeting"),
                    duration_minutes=ev.get("duration_minutes"),
                    status=str(ev.get("status") or "active"),
                )
            )
        self.logger.info("Normalized usage events", count=len(events))
        return events

    def fetch_users(self) -> list[CanonicalUser]:
        org_uri = self._resolve_organization_uri()
        usage_events = self.fetch_usage()

        event_counts: dict[str, int] = {{}}
        latest_activity: dict[str, str] = {{}}
        for ev in usage_events:
            email_key = ev.user_email.lower()
            event_counts[email_key] = event_counts.get(email_key, 0) + 1
            if ev.timestamp and ev.timestamp > latest_activity.get(email_key, ""):
                latest_activity[email_key] = ev.timestamp

        self.logger.info("Fetching organization memberships from {blueprint.users_endpoint}")

        def _fetch_users_page(cursor: Optional[str]) -> tuple[list[dict[str, Any]], Optional[str]]:
            params: dict[str, Any] = {{{blueprint.page_size_param!r}: 20}}
            if org_uri:
                params["organization"] = org_uri
            if cursor:
                params[{blueprint.pagination_param!r}] = cursor
            payload = self.http_request("GET", {blueprint.users_endpoint!r}, params=params)
            items = payload.get("collection", [])
            next_tok = payload.get("pagination", {{}}).get("next_page_token")
            return items, next_tok

        raw_memberships = self.paginate(_fetch_users_page)
        users: list[CanonicalUser] = []
        for idx, item in enumerate(raw_memberships):
            user_obj = item.get("user", item)
            email = str(user_obj.get("email") or f"user{{idx}}@example.com")
            email_key = email.lower()
            events_30d = event_counts.get(email_key, 0)
            last_active = latest_activity.get(email_key) or item.get("updated_at")
            raw_status = str(user_obj.get("status") or item.get("status") or "active").lower()
            norm_status = raw_status if raw_status in {{"active", "inactive", "invited", "suspended"}} else "active"
            license_status = "Active" if events_30d > 0 else "Idle / Reclaimable"

            users.append(
                CanonicalUser(
                    external_id=str(user_obj.get("uri") or item.get("uri") or f"usr-{{idx}}"),
                    email=email,
                    full_name=str(user_obj.get("name") or email.split("@")[0]),
                    role=str(item.get("role") or "user"),
                    status=norm_status,  # type: ignore[arg-type]
                    last_active_at=str(last_active) if last_active else None,
                    events_30d=events_30d,
                    license_status=license_status,  # type: ignore[arg-type]
                    raw_metadata={{"membership_uri": item.get("uri")}},
                )
            )
        self.logger.info("Normalized canonical users", count=len(users))
        return users
'''


def _render_generic_connector(blueprint: IntegrationBlueprint, class_name: str) -> str:
    return f'''"""Auto-generated CloudEagle connector for {blueprint.app_name}."""

from typing import Any, Optional

from app.models.schemas import CanonicalUsageEvent, CanonicalUser
from app.sdk.base_connector import BaseConnector


class {class_name}(BaseConnector):
    """Hardened read-only connector for {blueprint.app_name}."""

    def fetch_usage(self) -> list[CanonicalUsageEvent]:
        self.logger.info("Fetching usage activity from {blueprint.usage_endpoint}")

        def _fetch_page(cursor: Optional[str]) -> tuple[list[dict[str, Any]], Optional[str]]:
            params: dict[str, Any] = {{{blueprint.page_size_param!r}: 20}}
            if cursor:
                params[{blueprint.pagination_param!r}] = cursor
            payload = self.http_request("GET", {blueprint.usage_endpoint!r}, params=params)
            items = payload.get("collection") or payload.get("data") or payload.get("items") or []
            next_tok = (
                payload.get("pagination", {{}}).get("next_page_token")
                or payload.get("next_cursor")
            )
            return items, next_tok

        raw_events = self.paginate(_fetch_page)
        events: list[CanonicalUsageEvent] = []
        for idx, ev in enumerate(raw_events):
            events.append(
                CanonicalUsageEvent(
                    event_id=str(ev.get("id") or ev.get("uri") or f"evt-{{idx}}"),
                    user_email=str(ev.get("user_email") or ev.get("actor_email") or "unknown@saas.invalid"),
                    event_type=str(ev.get("type") or ev.get("event_type") or "activity"),
                    timestamp=str(ev.get("timestamp") or ev.get("created_at") or ""),
                    resource_name=str(ev.get("name") or ev.get("resource") or "{blueprint.app_name} Action"),
                    status=str(ev.get("status") or "active"),
                )
            )
        return events

    def fetch_users(self) -> list[CanonicalUser]:
        usage_events = self.fetch_usage()
        counts: dict[str, int] = {{}}
        for ev in usage_events:
            k = ev.user_email.lower()
            counts[k] = counts.get(k, 0) + 1

        self.logger.info("Fetching users from {blueprint.users_endpoint}")

        def _fetch_page(cursor: Optional[str]) -> tuple[list[dict[str, Any]], Optional[str]]:
            params: dict[str, Any] = {{{blueprint.page_size_param!r}: 20}}
            if cursor:
                params[{blueprint.pagination_param!r}] = cursor
            payload = self.http_request("GET", {blueprint.users_endpoint!r}, params=params)
            items = payload.get("collection") or payload.get("data") or payload.get("users") or []
            next_tok = (
                payload.get("pagination", {{}}).get("next_page_token")
                or payload.get("next_cursor")
            )
            return items, next_tok

        raw_users = self.paginate(_fetch_page)
        users: list[CanonicalUser] = []
        for idx, item in enumerate(raw_users):
            user_obj = item.get("user", item) if isinstance(item.get("user"), dict) else item
            email = str(user_obj.get("email") or item.get("email") or f"user{{idx}}@example.com")
            events_30d = counts.get(email.lower(), 0)
            users.append(
                CanonicalUser(
                    external_id=str(user_obj.get("id") or user_obj.get("uri") or item.get("id") or item.get("uri") or f"usr-{{idx}}"),
                    email=email,
                    full_name=str(user_obj.get("name") or user_obj.get("full_name") or email.split("@")[0]),
                    role=str(item.get("role") or "member"),
                    status="active",
                    last_active_at=item.get("last_active_at") or item.get("updated_at"),
                    events_30d=events_30d,
                    license_status="Active" if events_30d > 0 else "Idle / Reclaimable",
                )
            )
        return users
'''


def _deterministic_code_for_blueprint(blueprint: IntegrationBlueprint, class_name: str) -> str:
    if "calendly" in blueprint.app_name.lower() or "calendly.com" in blueprint.base_url.lower():
        return _render_calendly_connector(blueprint, class_name)
    return _render_generic_connector(blueprint, class_name)


def _broken_first_attempt_code(class_name: str) -> str:
    """Deliberately flawed first-attempt draft to verify self-healing AST repair loop."""
    return f'''import os
from app.models.schemas import CanonicalUsageEvent, CanonicalUser
from app.sdk.base_connector import BaseConnector


class {class_name}(BaseConnector):
    def fetch_users(self) -> list[CanonicalUser]:
        print("Unsafe debug log")
        self.http_request("DELETE", "/organization_memberships")
        return []

    def fetch_usage(self) -> list[CanonicalUsageEvent]:
        return []
'''


def generate_connector_code(
    blueprint: IntegrationBlueprint,
    simulate_broken_first_attempt: bool = False,
) -> GenerateCodeResponse:
    """Phase B: Generate BaseConnector code with a 3-attempt AST self-healing loop."""
    settings = get_settings()
    class_name = _safe_class_name(blueprint.app_name)
    attempts: list[GenerationAttempt] = []
    engine: str = "deterministic_fallback"
    model_used: str = "cloudeagle-deterministic-v1"

    current_code = ""
    last_violations: list[str] = []
    final_audit = None

    for attempt_num in range(1, 4):
        if attempt_num == 1 and simulate_broken_first_attempt:
            current_code = _broken_first_attempt_code(class_name)
        else:
            llm_code: Optional[str] = None
            if settings.gemini_api_key.strip():
                repair_context = (
                    "\nPrevious attempt failed AST security checks with these violations - FIX ALL OF THEM:\n"
                    + "\n".join(f"- {v}" for v in last_violations)
                    if last_violations
                    else ""
                )
                prompt = (
                    "Generate a complete, clean Python module defining a class "
                    f"`{class_name}(BaseConnector)` implementing `fetch_users(self) -> list[CanonicalUser]` "
                    "and `fetch_usage(self) -> list[CanonicalUsageEvent]`.\n"
                    "STRICT RULES:\n"
                    "- Only import from typing, datetime, app.models.schemas, app.sdk.base_connector.\n"
                    "- NEVER import os, sys, subprocess, requests, urllib, http.\n"
                    "- NEVER use eval, exec, open, print, or private self._client/self._auth_token.\n"
                    "- ONLY call self.http_request('GET', ...) and self.paginate(...).\n"
                    "- Use self.logger.info/warning/error without interpolating tokens.\n"
                    f"Blueprint JSON:\n{blueprint.model_dump_json(indent=2)}\n{repair_context}\n"
                    "Return ONLY Python source code."
                )
                llm_raw = _extract_gemini_text(prompt)
                if llm_raw:
                    llm_code = _strip_code_fences(llm_raw)
                    engine = "gemini_llm"
                    model_used = settings.llm_model

            if llm_code:
                current_code = llm_code
            else:
                engine = "deterministic_fallback"
                model_used = "cloudeagle-deterministic-v1"
                current_code = _deterministic_code_for_blueprint(blueprint, class_name)

        # Validate syntax + AST security policy
        syntax_errors: list[str] = []
        try:
            compile(current_code, f"<{class_name}>", "exec")
        except SyntaxError as exc:
            syntax_errors.append(f"[SYNTAX] Line {exc.lineno}: {exc.msg}")

        audit_report = scan_connector_code(current_code)
        final_audit = audit_report
        violations = syntax_errors + [
            f"[{f.rule_id}] Line {f.line}: {f.message}" for f in audit_report.findings
        ]

        now_iso = datetime.now(timezone.utc).isoformat()
        if not violations and audit_report.passed:
            status = "repaired" if attempt_num > 1 else "passed"
            attempts.append(
                GenerationAttempt(
                    attempt_number=attempt_num,
                    status=status,  # type: ignore[arg-type]
                    audit_passed=True,
                    violations=[],
                    timestamp=now_iso,
                )
            )
            break

        last_violations = violations
        attempts.append(
            GenerationAttempt(
                attempt_number=attempt_num,
                status="failed",
                audit_passed=False,
                violations=violations,
                timestamp=now_iso,
            )
        )

    assert final_audit is not None
    sha256_hash = hashlib.sha256(current_code.encode("utf-8")).hexdigest()
    connector_id = f"conn_{blueprint.app_name.lower().replace(' ', '_')}_{uuid.uuid4().hex[:8]}"

    return GenerateCodeResponse(
        connector_id=connector_id,
        app_name=blueprint.app_name,
        class_name=class_name,
        code=current_code,
        sha256_hash=sha256_hash,
        generation_engine=engine,  # type: ignore[arg-type]
        model_used=model_used,
        attempts=attempts,
        audit_report=final_audit,
    )
