"""Security and resilience tests for hardened BaseConnector SDK."""

import pytest
import httpx

from app.models.schemas import CanonicalUsageEvent, CanonicalUser
from app.sdk.base_connector import (
    BaseConnector,
    ConnectorAuthError,
    ConnectorNotFoundError,
    ConnectorSecurityError,
)


class DummyConnector(BaseConnector):
    def fetch_users(self) -> list[CanonicalUser]:
        return []

    def fetch_usage(self) -> list[CanonicalUsageEvent]:
        return []


def test_ssrf_metadata_and_private_ips_blocked() -> None:
    conn = DummyConnector(
        base_url="https://api.calendly.com",
        allowed_domains=["api.calendly.com"],
    )
    blocked_targets = [
        "http://169.254.169.254/latest/meta-data/",
        "https://127.0.0.1/admin",
        "https://localhost:8000/secret",
        "https://10.0.0.5/internal",
        "https://172.16.10.4/internal",
        "https://192.168.1.1/router",
        "https://[::1]/loopback",
        "file:///etc/passwd",
    ]
    for target in blocked_targets:
        with pytest.raises(ConnectorSecurityError):
            conn.validate_url(target)
    conn.close()


def test_unauthorized_egress_domain_blocked() -> None:
    conn = DummyConnector(
        base_url="https://api.calendly.com",
        allowed_domains=["api.calendly.com"],
    )
    with pytest.raises(ConnectorSecurityError, match="not in allowed_domains"):
        conn.validate_url("https://evil.exfil.com/steal?token=abc")
    conn.close()


def test_mutating_http_methods_blocked() -> None:
    conn = DummyConnector(
        base_url="https://api.calendly.com",
        allowed_domains=["api.calendly.com"],
    )
    for method in ("DELETE", "PUT", "PATCH", "POST"):
        with pytest.raises(ConnectorSecurityError):
            conn.http_request(method, "/users/me")
    conn.close()


def test_infinite_pagination_capped_at_max_pages() -> None:
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(
            200,
            json={
                "collection": [{"id": f"u-{call_count}"}],
                "pagination": {"next_page_token": f"cursor-{call_count}"},
            },
        )

    transport = httpx.MockTransport(handler)
    conn = DummyConnector(
        base_url="https://api.calendly.com",
        allowed_domains=["api.calendly.com"],
        max_pages=2,
        max_records=100,
        transport=transport,
    )

    def fetch_page(cursor):
        data = conn.http_request("GET", "/organization_memberships", params={"page_token": cursor} if cursor else None)
        return data["collection"], data["pagination"]["next_page_token"]

    items = conn.paginate(fetch_page)
    assert len(items) == 2
    assert conn.pages_fetched == 2
    conn.close()


def test_logger_redacts_secrets_bearer_jwt_and_email_pii() -> None:
    secret_val = "super-secret-pat-987654321"
    conn = DummyConnector(
        base_url="https://api.calendly.com",
        allowed_domains=["api.calendly.com"],
        auth_token=secret_val,
    )
    entry = conn.logger.info(
        f"Authenticating alice@acme.com with Bearer {secret_val} and jwt eyJhbGciOiJIUzI1NiJ9.eyJ1c2VyIjoiMSJ9.abc",
        authorization=f"Bearer {secret_val}",
    )
    assert secret_val not in entry["message"]
    assert "[REDACTED]" in entry["message"]
    assert "alice@acme.com" not in entry["message"]
    assert entry["context"]["authorization"] == "[REDACTED]"
    conn.close()


def test_http_429_retry_after_succeeds_cleanly() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "0.02"}, json={"title": "Rate limit"})
        return httpx.Response(200, json={"resource": {"name": "Jane Doe"}})

    conn = DummyConnector(
        base_url="https://api.calendly.com",
        allowed_domains=["api.calendly.com"],
        auth_token="pat_test_12345",
        transport=httpx.MockTransport(handler),
    )
    data = conn.http_request("GET", "/users/me")
    assert data["resource"]["name"] == "Jane Doe"
    assert conn.retries_triggered == 1
    assert attempts == 2
    conn.close()


def test_http_401_and_404_typed_errors() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/unauthorized":
            return httpx.Response(401, json={"message": "Unauthorized"})
        return httpx.Response(404, json={"message": "Not Found"})

    conn = DummyConnector(
        base_url="https://api.calendly.com",
        allowed_domains=["api.calendly.com"],
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ConnectorAuthError):
        conn.http_request("GET", "/unauthorized")
    with pytest.raises(ConnectorNotFoundError):
        conn.http_request("GET", "/missing")
    conn.close()


def test_ssrf_ipv4_mapped_ipv6_blocked() -> None:
    conn = DummyConnector(
        base_url="https://api.calendly.com",
        allowed_domains=["api.calendly.com"],
    )
    with pytest.raises(ConnectorSecurityError):
        conn.validate_url("https://[::ffff:127.0.0.1]/admin")
    with pytest.raises(ConnectorSecurityError):
        conn.validate_url("https://[::ffff:169.254.169.254]/latest/meta-data/")
    conn.close()
