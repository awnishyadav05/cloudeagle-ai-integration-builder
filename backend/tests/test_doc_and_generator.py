"""Tests for documentation ingestion, blueprint generation, and self-healing codegen."""

import pytest

from app.models.schemas import DocIngestRequest
from app.services.ai_generator import generate_blueprint, generate_connector_code
from app.services.doc_ingestor import CALENDLY_DOCS_URL, ingest_documentation


def test_calendly_preset_ingest_and_blueprint_to_clean_code() -> None:
    doc = ingest_documentation(DocIngestRequest(url=CALENDLY_DOCS_URL))
    assert doc.app_name == "Calendly"
    assert doc.endpoints_discovered >= 3
    assert doc.source_mode in ("cached_openapi_snapshot", "live_fetch")

    blueprint = generate_blueprint(
        app_name=doc.app_name,
        doc_text=doc.full_text,
        source_url=doc.source_url,
    )
    assert blueprint.base_url == "https://api.calendly.com"
    assert "api.calendly.com" in blueprint.allowed_domains
    assert blueprint.users_endpoint == "/organization_memberships"
    assert blueprint.usage_endpoint == "/scheduled_events"

    gen = generate_connector_code(blueprint, simulate_broken_first_attempt=False)
    assert gen.audit_report.passed is True
    assert gen.audit_report.risk_score == 0
    assert len(gen.attempts) == 1
    assert gen.attempts[0].status == "passed"
    assert len(gen.sha256_hash) == 64


def test_self_healing_loop_repairs_broken_first_attempt() -> None:
    doc = ingest_documentation(DocIngestRequest(preset="calendly"))
    blueprint = generate_blueprint(app_name=doc.app_name, doc_text=doc.full_text)

    gen = generate_connector_code(blueprint, simulate_broken_first_attempt=True)
    assert len(gen.attempts) == 2
    assert gen.attempts[0].attempt_number == 1
    assert gen.attempts[0].status == "failed"
    assert gen.attempts[0].audit_passed is False
    assert any("SEC-001" in v for v in gen.attempts[0].violations)
    assert any("SEC-005" in v for v in gen.attempts[0].violations)

    assert gen.attempts[1].attempt_number == 2
    assert gen.attempts[1].status == "repaired"
    assert gen.attempts[1].audit_passed is True
    assert gen.audit_report.passed is True


def test_doc_ingestor_blocks_ssrf_urls() -> None:
    for bad_url in (
        "http://169.254.169.254/latest/meta-data/",
        "http://127.0.0.1:8000/docs",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://[::ffff:127.0.0.1]/",
        "file:///etc/passwd",
    ):
        with pytest.raises(ValueError):
            ingest_documentation(DocIngestRequest(url=bad_url))


def test_raw_markdown_generic_saas_ingestion_and_codegen() -> None:
    raw_doc = """# AcmeHR API
Base URL: https://api.acmehr.io/v1
Auth: X-Api-Key header
GET /v1/users
GET /v1/audit_events
Pagination: offset & limit
"""
    doc = ingest_documentation(DocIngestRequest(raw_text=raw_doc))
    assert doc.source_mode == "raw_text_input"
    blueprint = generate_blueprint(app_name=doc.app_name, doc_text=doc.full_text)
    assert "api.acmehr.io" in blueprint.allowed_domains
    assert blueprint.users_endpoint == "/v1/users"
    assert blueprint.usage_endpoint == "/v1/audit_events"

    gen = generate_connector_code(blueprint)
    assert gen.audit_report.passed is True
