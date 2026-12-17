"""Full FastAPI end-to-end lifecycle tests."""

from fastapi.testclient import TestClient

from app.main import app
from app.services.doc_ingestor import CALENDLY_DOCS_URL

client = TestClient(app)


def test_full_calendly_lifecycle_e2e() -> None:
    # 1. Health
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # 2. Ingest Calendly docs
    ingest_res = client.post(
        "/api/integrations/ingest",
        json={"url": CALENDLY_DOCS_URL},
    )
    assert ingest_res.status_code == 200
    doc = ingest_res.json()
    assert doc["app_name"] == "Calendly"

    # 3. Blueprint
    bp_res = client.post(
        "/api/integrations/blueprint",
        json={
            "app_name": doc["app_name"],
            "source_url": doc["source_url"],
            "doc_text": doc["full_text"],
        },
    )
    assert bp_res.status_code == 200
    blueprint = bp_res.json()
    assert blueprint["base_url"] == "https://api.calendly.com"

    # 4. Generate code (with self-heal demonstration enabled)
    gen_res = client.post(
        "/api/integrations/generate",
        json={"blueprint": blueprint, "simulate_broken_first_attempt": True},
    )
    assert gen_res.status_code == 200
    gen = gen_res.json()
    connector_id = gen["connector_id"]
    assert gen["audit_report"]["passed"] is True
    assert len(gen["attempts"]) == 2
    assert gen["attempts"][1]["status"] == "repaired"

    # 5. Audit malicious snippet directly
    bad_audit = client.post(
        "/api/integrations/audit",
        json={"code": "import subprocess\nsubprocess.Popen(['ls'])", "manual_edit": True},
    )
    assert bad_audit.status_code == 200
    assert bad_audit.json()["audit_report"]["passed"] is False

    # 6. Promote BEFORE sandbox run -> MUST BE REJECTED
    early_promote = client.post(
        "/api/integrations/promote",
        json={"connector_id": connector_id, "shadow_sync_enabled": True},
    )
    assert early_promote.status_code == 400

    # 7. Run Mock Sandbox
    sbx_res = client.post(
        "/api/integrations/sandbox/run",
        json={"connector_id": connector_id, "mode": "mock", "max_pages": 2, "max_records": 25},
    )
    assert sbx_res.status_code == 200
    sbx = sbx_res.json()
    assert sbx["success"] is True
    assert len(sbx["users"]) >= 5
    assert len(sbx["usage_events"]) >= 5
    assert sbx["retries_triggered"] >= 1

    # 8. Promote Tier 1 Auto with Shadow Sync
    promo_res = client.post(
        "/api/integrations/promote",
        json={"connector_id": connector_id, "shadow_sync_enabled": True},
    )
    assert promo_res.status_code == 200
    promoted = promo_res.json()
    assert promoted["status"] == "SHADOW_SYNC"
    assert promoted["sha256_hash"] == gen["sha256_hash"]

    # 9. Trigger Kill-Switch -> PAUSED
    ks_res = client.post(
        f"/api/integrations/{connector_id}/kill-switch",
        json={"active": True, "reason": "Error spike > 5%"},
    )
    assert ks_res.status_code == 200
    assert ks_res.json()["status"] == "PAUSED"
    assert ks_res.json()["kill_switch_reason"] == "Error spike > 5%"

    # 10. Registry listing includes connector
    reg_res = client.get("/api/integrations/registry")
    assert reg_res.status_code == 200
    ids = [c["id"] for c in reg_res.json()]
    assert connector_id in ids


def test_manual_edit_triggers_tier2_gate() -> None:
    doc = client.post("/api/integrations/ingest", json={"preset": "calendly"}).json()
    bp = client.post(
        "/api/integrations/blueprint",
        json={"app_name": doc["app_name"], "doc_text": doc["full_text"]},
    ).json()
    gen = client.post("/api/integrations/generate", json={"blueprint": bp}).json()
    cid = gen["connector_id"]

    # Simulate user editing code slightly (still valid & clean)
    edited_code = gen["code"] + "\n# Reviewed by admin\n"
    audit_res = client.post(
        "/api/integrations/audit",
        json={"connector_id": cid, "code": edited_code, "manual_edit": True},
    )
    assert audit_res.status_code == 200
    assert audit_res.json()["risk_tier"] == "TIER_2_MANUAL_APPROVAL"

    # Re-run sandbox
    sbx = client.post("/api/integrations/sandbox/run", json={"connector_id": cid, "mode": "mock"})
    assert sbx.status_code == 200 and sbx.json()["success"] is True

    # Promote without security_reviewer_approved -> MUST BE BLOCKED
    blocked = client.post(
        "/api/integrations/promote",
        json={"connector_id": cid, "shadow_sync_enabled": False, "security_reviewer_approved": False},
    )
    assert blocked.status_code == 400

    # Promote WITH security_reviewer_approved -> SUCCEEDS
    ok = client.post(
        "/api/integrations/promote",
        json={"connector_id": cid, "shadow_sync_enabled": False, "security_reviewer_approved": True},
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "PRODUCTION"


def test_sandbox_rejects_sha256_mismatch_for_connector_id() -> None:
    doc = client.post("/api/integrations/ingest", json={"preset": "calendly"}).json()
    bp = client.post(
        "/api/integrations/blueprint",
        json={"app_name": doc["app_name"], "doc_text": doc["full_text"]},
    ).json()
    gen = client.post("/api/integrations/generate", json={"blueprint": bp}).json()
    cid = gen["connector_id"]

    tampered = client.post(
        "/api/integrations/sandbox/run",
        json={"connector_id": cid, "code": gen["code"] + "\n# tampered\n", "mode": "mock"},
    )
    assert tampered.status_code == 400
    assert "SHA-256" in tampered.json()["detail"]
