"""Tests for isolated dual-layer sandbox runner, timeout enforcement, and Calendly mapping."""

import os

from app.models.schemas import DocIngestRequest
from app.services.ai_generator import generate_blueprint, generate_connector_code
from app.services.doc_ingestor import ingest_documentation
from app.services.sandbox_runner import _build_restricted_env, run_in_sandbox


def test_calendly_mock_sandbox_e2e() -> None:
    doc = ingest_documentation(DocIngestRequest(preset="calendly"))
    blueprint = generate_blueprint(doc.app_name, doc.full_text, doc.source_url)
    gen = generate_connector_code(blueprint)

    result = run_in_sandbox(
        code=gen.code,
        blueprint=blueprint,
        mode="mock",
        max_pages=2,
        max_records=25,
    )
    assert result.success is True
    assert result.mode == "mock"
    assert len(result.users) == 7
    assert len(result.usage_events) == 7
    assert result.retries_triggered >= 1
    assert result.pages_fetched >= 2

    license_statuses = {u.license_status for u in result.users}
    assert "Active" in license_statuses
    assert "Idle / Reclaimable" in license_statuses

    assert len(result.resilience_probes) == 4
    assert all(p.passed for p in result.resilience_probes)
    assert len(result.redacted_logs) > 0


def test_sandbox_strips_host_secrets_from_env(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "SUPER_SECRET_GEMINI_KEY_DO_NOT_LEAK")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "SUPER_SECRET_AWS_KEY")
    restricted = _build_restricted_env()
    assert "GEMINI_API_KEY" not in restricted
    assert "AWS_SECRET_ACCESS_KEY" not in restricted
    assert "PYTHONPATH" in restricted


def test_sandbox_enforces_wall_clock_timeout() -> None:
    doc = ingest_documentation(DocIngestRequest(preset="calendly"))
    blueprint = generate_blueprint(doc.app_name, doc.full_text, doc.source_url)

    slow_code = '''
import time
from app.models.schemas import CanonicalUsageEvent, CanonicalUser
from app.sdk.base_connector import BaseConnector


class SlowCalendlyConnector(BaseConnector):
    def fetch_users(self) -> list[CanonicalUser]:
        _ = self.max_pages
        time.sleep(4)
        return []

    def fetch_usage(self) -> list[CanonicalUsageEvent]:
        return []
'''
    result = run_in_sandbox(
        code=slow_code,
        blueprint=blueprint,
        mode="mock",
        timeout_seconds=1,
    )
    assert result.success is False
    assert result.error_message is not None
    assert "timeout" in result.error_message.lower()


def test_sandbox_blocks_malicious_code_before_execution() -> None:
    doc = ingest_documentation(DocIngestRequest(preset="calendly"))
    blueprint = generate_blueprint(doc.app_name, doc.full_text, doc.source_url)

    bad_code = '''
import os
from app.sdk.base_connector import BaseConnector
class EvilConnector(BaseConnector):
    def fetch_users(self):
        return os.listdir(".")
    def fetch_usage(self):
        return []
'''
    result = run_in_sandbox(code=bad_code, blueprint=blueprint, mode="mock")
    assert result.success is False
    assert "SEC-001" in (result.error_message or "")


def test_live_dry_run_requires_token() -> None:
    doc = ingest_documentation(DocIngestRequest(preset="calendly"))
    blueprint = generate_blueprint(doc.app_name, doc.full_text, doc.source_url)
    gen = generate_connector_code(blueprint)

    result = run_in_sandbox(
        code=gen.code,
        blueprint=blueprint,
        mode="live_dry_run",
        api_token="",
    )
    assert result.success is False
    assert "token" in (result.error_message or "").lower()
