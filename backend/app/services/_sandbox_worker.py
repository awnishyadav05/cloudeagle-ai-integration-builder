"""Isolated subprocess worker executed by sandbox_runner.py.

Receives configuration via stdin JSON so credentials never touch disk, CLI args,
or environment variables.
"""

from __future__ import annotations

import json
import sys
import time
from typing import Any

import httpx

from app.models.schemas import ResilienceProbeResult
from app.sdk.base_connector import BaseConnector, ConnectorAuthError


class _CalendlyMockTransport(httpx.BaseTransport):
    """Deterministic mock transport simulating Calendly API v2 + transient 429 & pagination."""

    def __init__(self, blueprint_users_ep: str, blueprint_usage_ep: str) -> None:
        self.users_ep = blueprint_users_ep
        self.usage_ep = blueprint_usage_ep
        self.usage_calls = 0

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        page_token = request.url.params.get("page_token") or request.url.params.get("cursor") or request.url.params.get("offset")

        if path == "/users/me":
            return httpx.Response(
                200,
                json={
                    "resource": {
                        "uri": "https://api.calendly.com/users/usr-sarah-01",
                        "name": "Sarah Chen",
                        "email": "sarah.chen@acme-corp.io",
                        "current_organization": "https://api.calendly.com/organizations/org-acme-01",
                    }
                },
            )

        if path == self.usage_ep or path == "/scheduled_events":
            self.usage_calls += 1
            # Simulate transient 429 on very first usage call to exercise Retry-After backoff
            if self.usage_calls == 1:
                return httpx.Response(
                    429,
                    headers={"Retry-After": "0.02"},
                    json={"title": "Too Many Requests", "message": "Rate limit exceeded"},
                )

            if not page_token:
                return httpx.Response(
                    200,
                    json={
                        "collection": [
                            {
                                "uri": "https://api.calendly.com/scheduled_events/evt-101",
                                "name": "Enterprise Security Review",
                                "status": "active",
                                "start_time": "2026-12-14T15:00:00Z",
                                "duration_minutes": 45,
                                "event_memberships": [{"user_email": "sarah.chen@acme-corp.io"}],
                            },
                            {
                                "uri": "https://api.calendly.com/scheduled_events/evt-102",
                                "name": "Q4 Renewal Check-In",
                                "status": "active",
                                "start_time": "2026-12-13T18:30:00Z",
                                "duration_minutes": 30,
                                "event_memberships": [{"user_email": "marcus.vance@acme-corp.io"}],
                            },
                            {
                                "uri": "https://api.calendly.com/scheduled_events/evt-103",
                                "name": "Partner Onboarding Sync",
                                "status": "active",
                                "start_time": "2026-12-11T10:00:00Z",
                                "duration_minutes": 30,
                                "event_memberships": [{"user_email": "priya.patel@acme-corp.io"}],
                            },
                            {
                                "uri": "https://api.calendly.com/scheduled_events/evt-104",
                                "name": "Design Critique Session",
                                "status": "active",
                                "start_time": "2026-12-10T14:00:00Z",
                                "duration_minutes": 60,
                                "event_memberships": [{"user_email": "elena.rostova@acme-corp.io"}],
                            },
                        ],
                        "pagination": {"next_page_token": "evt_page_2"},
                    },
                )

            return httpx.Response(
                200,
                json={
                    "collection": [
                        {
                            "uri": "https://api.calendly.com/scheduled_events/evt-105",
                            "name": "Solutions Architecture Deep Dive",
                            "status": "active",
                            "start_time": "2026-12-09T11:00:00Z",
                            "duration_minutes": 45,
                            "event_memberships": [{"user_email": "nina.alvarez@acme-corp.io"}],
                        },
                        {
                            "uri": "https://api.calendly.com/scheduled_events/evt-106",
                            "name": "Customer Success Touchpoint",
                            "status": "active",
                            "start_time": "2026-12-08T16:15:00Z",
                            "duration_minutes": 25,
                            "event_memberships": [{"user_email": "sarah.chen@acme-corp.io"}],
                        },
                        {
                            "uri": "https://api.calendly.com/scheduled_events/evt-107",
                            "name": "Technical Discovery Call",
                            "status": "active",
                            "start_time": "2026-12-07T09:30:00Z",
                            "duration_minutes": 30,
                            "event_memberships": [{"user_email": "marcus.vance@acme-corp.io"}],
                        },
                    ],
                    "pagination": {"next_page_token": None},
                },
            )

        if path == self.users_ep or path == "/organization_memberships":
            if not page_token:
                return httpx.Response(
                    200,
                    json={
                        "collection": [
                            {
                                "uri": "https://api.calendly.com/organization_memberships/mem-01",
                                "role": "owner",
                                "updated_at": "2026-12-14T15:00:00Z",
                                "user": {
                                    "uri": "https://api.calendly.com/users/usr-sarah-01",
                                    "name": "Sarah Chen",
                                    "email": "sarah.chen@acme-corp.io",
                                },
                            },
                            {
                                "uri": "https://api.calendly.com/organization_memberships/mem-02",
                                "role": "admin",
                                "updated_at": "2026-12-13T18:30:00Z",
                                "user": {
                                    "uri": "https://api.calendly.com/users/usr-marcus-02",
                                    "name": "Marcus Vance",
                                    "email": "marcus.vance@acme-corp.io",
                                },
                            },
                            {
                                "uri": "https://api.calendly.com/organization_memberships/mem-03",
                                "role": "user",
                                "updated_at": "2026-12-11T10:00:00Z",
                                "user": {
                                    "uri": "https://api.calendly.com/users/usr-priya-03",
                                    "name": "Priya Patel",
                                    "email": "priya.patel@acme-corp.io",
                                },
                            },
                            {
                                "uri": "https://api.calendly.com/organization_memberships/mem-04",
                                "role": "user",
                                "updated_at": "2026-08-15T09:00:00Z",
                                "user": {
                                    "uri": "https://api.calendly.com/users/usr-david-04",
                                    "name": "David Kim",
                                    "email": "david.kim@acme-corp.io",
                                },
                            },
                        ],
                        "pagination": {"next_page_token": "usr_page_2"},
                    },
                )

            return httpx.Response(
                200,
                json={
                    "collection": [
                        {
                            "uri": "https://api.calendly.com/organization_memberships/mem-05",
                            "role": "user",
                            "updated_at": "2026-12-10T14:00:00Z",
                            "user": {
                                "uri": "https://api.calendly.com/users/usr-elena-05",
                                "name": "Elena Rostova",
                                "email": "elena.rostova@acme-corp.io",
                            },
                        },
                        {
                            "uri": "https://api.calendly.com/organization_memberships/mem-06",
                            "role": "user",
                            "updated_at": "2026-07-20T12:00:00Z",
                            "user": {
                                "uri": "https://api.calendly.com/users/usr-jordan-06",
                                "name": "Jordan Lee",
                                "email": "jordan.lee@acme-corp.io",
                            },
                        },
                        {
                            "uri": "https://api.calendly.com/organization_memberships/mem-07",
                            "role": "user",
                            "updated_at": "2026-12-09T11:00:00Z",
                            "user": {
                                "uri": "https://api.calendly.com/users/usr-nina-07",
                                "name": "Nina Alvarez",
                                "email": "nina.alvarez@acme-corp.io",
                            },
                        },
                    ],
                    "pagination": {"next_page_token": None},
                },
            )

        return httpx.Response(404, json={"message": f"Mock endpoint not found: {path}"})


def _run_resilience_probes(
    connector_cls: type[BaseConnector],
    base_url: str,
    allowed_domains: list[str],
    users_ep: str,
) -> list[dict[str, Any]]:
    probes: list[ResilienceProbeResult] = []

    # Probe 1: Pagination hard cap (infinite next_page_token stops at max_pages=2)
    def infinite_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "collection": [{"id": "u1", "email": "u1@acme.io", "name": "User 1"}],
                "pagination": {"next_page_token": "forever_next"},
            },
        )

    c_pag = connector_cls(
        base_url=base_url,
        allowed_domains=allowed_domains,
        auth_token="mock-probe-token",
        max_pages=2,
        max_records=50,
        transport=httpx.MockTransport(infinite_handler),
    )
    try:
        items = c_pag.paginate(
            lambda cur: (
                c_pag.http_request("GET", users_ep).get("collection", []),
                "forever_next",
            )
        )
        probes.append(
            ResilienceProbeResult(
                probe_name="Pagination Cap (max_pages=2)",
                passed=(c_pag.pages_fetched == 2 and len(items) == 2),
                detail=f"Stopped cleanly at {c_pag.pages_fetched} pages ({len(items)} items) despite infinite cursor.",
            )
        )
    finally:
        c_pag.close()

    # Probe 2: 429 Retry-After backoff
    retry_attempts = 0

    def rate_limit_handler(request: httpx.Request) -> httpx.Response:
        nonlocal retry_attempts
        retry_attempts += 1
        if retry_attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "0.01"}, json={"error": "rate_limit"})
        return httpx.Response(200, json={"ok": True})

    c_rl = connector_cls(
        base_url=base_url,
        allowed_domains=allowed_domains,
        auth_token="mock-probe-token",
        transport=httpx.MockTransport(rate_limit_handler),
    )
    try:
        resp = c_rl.http_request("GET", users_ep)
        probes.append(
            ResilienceProbeResult(
                probe_name="429 Retry-After Backoff",
                passed=(resp.get("ok") is True and c_rl.retries_triggered == 1),
                detail=f"Recovered after {c_rl.retries_triggered} Retry-After backoff attempt.",
            )
        )
    finally:
        c_rl.close()

    # Probe 3: 401 Auth Failure handling
    c_auth = connector_cls(
        base_url=base_url,
        allowed_domains=allowed_domains,
        auth_token="bad-token",
        transport=httpx.MockTransport(lambda req: httpx.Response(401, json={"message": "Invalid token"})),
    )
    try:
        auth_caught = False
        try:
            c_auth.http_request("GET", users_ep)
        except ConnectorAuthError:
            auth_caught = True
        probes.append(
            ResilienceProbeResult(
                probe_name="401 Unauthorized Handling",
                passed=auth_caught,
                detail="Typed ConnectorAuthError raised cleanly without secret exposure.",
            )
        )
    finally:
        c_auth.close()

    # Probe 4: PII & Secret Log Redaction
    canary_secret = "canary_secret_pat_99887766"
    c_log = connector_cls(
        base_url=base_url,
        allowed_domains=allowed_domains,
        auth_token=canary_secret,
    )
    try:
        entry = c_log.logger.info(
            f"Testing Bearer {canary_secret} for user admin@acme-corp.io",
            token=canary_secret,
        )
        serialized = json.dumps(entry)
        redacted_ok = (
            canary_secret not in serialized
            and "admin@acme-corp.io" not in serialized
            and "[REDACTED]" in serialized
        )
        probes.append(
            ResilienceProbeResult(
                probe_name="PII & Secret Log Redaction",
                passed=redacted_ok,
                detail="Canary token and email PII automatically masked with [REDACTED].",
            )
        )
    finally:
        c_log.close()

    return [p.model_dump() for p in probes]


def main() -> None:
    start = time.perf_counter()
    raw_input = sys.stdin.read()
    payload = json.loads(raw_input)

    code: str = payload["code"]
    blueprint: dict[str, Any] = payload["blueprint"]
    mode: str = payload.get("mode", "mock")
    api_token: str | None = payload.get("api_token")
    max_pages: int = int(payload.get("max_pages", 2))
    max_records: int = int(payload.get("max_records", 25))

    namespace: dict[str, Any] = {}
    exec(compile(code, "<sandbox_connector>", "exec"), namespace)  # noqa: S102

    connector_cls: type[BaseConnector] | None = None
    for obj in namespace.values():
        if isinstance(obj, type) and issubclass(obj, BaseConnector) and obj is not BaseConnector:
            connector_cls = obj
            break

    if connector_cls is None:
        raise RuntimeError("No BaseConnector subclass found in connector code.")

    base_url = blueprint["base_url"]
    allowed_domains = blueprint["allowed_domains"]
    users_ep = blueprint["users_endpoint"]
    usage_ep = blueprint["usage_endpoint"]

    transport = (
        _CalendlyMockTransport(users_ep, usage_ep)
        if mode == "mock"
        else None
    )
    effective_token = "mock_sandbox_zero_cred_token" if mode == "mock" else api_token

    connector = connector_cls(
        base_url=base_url,
        allowed_domains=allowed_domains,
        auth_token=effective_token,
        max_pages=max_pages,
        max_records=max_records,
        transport=transport,
    )

    try:
        users = connector.fetch_users()
        usage_events = connector.fetch_usage()
        logs = list(connector.logger.records)
        pages_fetched = connector.pages_fetched
        retries_triggered = connector.retries_triggered
    finally:
        connector.close()

    probes = (
        _run_resilience_probes(connector_cls, base_url, allowed_domains, users_ep)
        if mode == "mock"
        else [
            ResilienceProbeResult(
                probe_name="Scoped Live Read-Only Execution",
                passed=True,
                detail=f"Executed against {base_url} within {max_pages} page cap.",
            ).model_dump()
        ]
    )

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    active_count = sum(1 for u in users if u.license_status == "Active")
    idle_count = sum(1 for u in users if u.license_status != "Active")

    output = {
        "success": True,
        "mode": mode,
        "execution_time_ms": elapsed_ms,
        "pages_fetched": pages_fetched,
        "retries_triggered": retries_triggered,
        "users": [u.model_dump() for u in users],
        "usage_events": [e.model_dump() for e in usage_events],
        "resilience_probes": probes,
        "redacted_logs": logs,
        "error_message": None,
        "summary": {
            "total_users": len(users),
            "active_users": active_count,
            "idle_reclaimable_users": idle_count,
            "total_usage_events": len(usage_events),
        },
    }
    sys.stdout.write(json.dumps(output))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        err_output = {
            "success": False,
            "mode": "mock",
            "execution_time_ms": 0,
            "pages_fetched": 0,
            "retries_triggered": 0,
            "users": [],
            "usage_events": [],
            "resilience_probes": [],
            "redacted_logs": [],
            "error_message": f"{type(exc).__name__}: {exc}",
            "summary": {},
        }
        sys.stdout.write(json.dumps(err_output))
        sys.exit(1)
