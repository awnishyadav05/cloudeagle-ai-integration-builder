"""Streamlit deployment entrypoint for CloudEagle AI-Generated Integration Builder.

Directly wires the hardened CloudEagle backend modules (doc_ingestor, ai_generator,
ast_scanner, isolated subprocess sandbox_runner, and SHA-256 ConnectorRegistry)
into a clean interactive UI deployable on Streamlit Community Cloud.
"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path
from typing import Any

import streamlit as st

_ROOT_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _ROOT_DIR / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

# Optional Streamlit Cloud Secrets passthrough for live Gemini LLM
try:
    if "GEMINI_API_KEY" in st.secrets and st.secrets["GEMINI_API_KEY"]:
        os.environ.setdefault("GEMINI_API_KEY", str(st.secrets["GEMINI_API_KEY"]))
    if "LLM_MODEL" in st.secrets and st.secrets["LLM_MODEL"]:
        os.environ.setdefault("LLM_MODEL", str(st.secrets["LLM_MODEL"]))
except Exception:
    pass

from app.config import get_settings
from app.models.schemas import (
    DocIngestRequest,
    DocIngestResponse,
    GenerateCodeResponse,
    IntegrationBlueprint,
    KillSwitchRequest,
    PromoteRequest,
    SandboxResult,
    SecurityAuditReport,
)
from app.security.ast_scanner import scan_connector_code
from app.services.ai_generator import generate_blueprint, generate_connector_code
from app.services.doc_ingestor import CALENDLY_DOCS_URL, ingest_documentation
from app.services.registry import ConnectorRegistry
from app.services.sandbox_runner import run_in_sandbox

st.set_page_config(
    page_title="CloudEagle | AI Integration Builder",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .block-container { padding-top: 1.5rem; padding-bottom: 2.5rem; max-width: 1220px; }
      .ce-hero {
        background: linear-gradient(120deg, #1e3a8a 0%, #3730a3 55%, #0f172a 100%);
        color: #ffffff;
        padding: 1.35rem 1.6rem;
        border-radius: 12px;
        margin-bottom: 1rem;
      }
      .ce-hero h2 { margin: 0 0 0.35rem 0; font-size: 1.35rem; color: #ffffff; }
      .ce-hero p { margin: 0; font-size: 0.9rem; color: #e0e7ff; }
      .ce-pill-pass {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        font-size: 0.78rem; font-weight: 600;
        background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0;
      }
      .ce-pill-warn {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        font-size: 0.78rem; font-weight: 600;
        background: #fffbeb; color: #b45309; border: 1px solid #fde68a;
      }
      .ce-pill-fail {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        font-size: 0.78rem; font-weight: 600;
        background: #fff1f2; color: #be123c; border: 1px solid #fecdd3;
      }
      .ce-card {
        background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px;
        padding: 1rem 1.1rem; margin-bottom: 0.85rem;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

RULE_LABELS = {
    "SEC-001": "Blocked Dangerous Imports",
    "SEC-002": "No Eval / Exec / Private SDK Access",
    "SEC-003": "BaseConnector Subclass & Interface",
    "SEC-004": "No Hardcoded Secrets or Keys",
    "SEC-005": "Read-Only GET & Safe Logging",
    "SEC-006": "Bounded Pagination Safety Cap",
}

SAMPLE_OPENAPI = """# AcmeCRM REST API v1
Base URL: https://api.acmecrm.io/v1
Authentication: Bearer Token (Authorization: Bearer <token>)
GET /v1/users - List organization users (cursor & limit)
GET /v1/usage_events - List user activity events (cursor & limit)"""


def _init_state() -> None:
    if "registry" not in st.session_state:
        st.session_state.registry = ConnectorRegistry()
    if "wizard_step" not in st.session_state:
        st.session_state.wizard_step = 1
    if "ingested_doc" not in st.session_state:
        st.session_state.ingested_doc = None
    if "blueprint" not in st.session_state:
        st.session_state.blueprint = None
    if "generated" not in st.session_state:
        st.session_state.generated = None
    if "code_text" not in st.session_state:
        st.session_state.code_text = ""
    if "sha256" not in st.session_state:
        st.session_state.sha256 = ""
    if "audit_report" not in st.session_state:
        st.session_state.audit_report = None
    if "risk_tier" not in st.session_state:
        st.session_state.risk_tier = "TIER_1_AUTO"
    if "sandbox_result" not in st.session_state:
        st.session_state.sandbox_result = None
    if "promoted_artifact" not in st.session_state:
        st.session_state.promoted_artifact = None


_init_state()
settings = get_settings()
registry: ConnectorRegistry = st.session_state.registry

# Header bar
hdr_left, hdr_right = st.columns([3, 1.2])
with hdr_left:
    st.markdown("### CloudEagle AI Integration Builder")
    st.caption("AI-Synthesized Hardened SaaS Connectors | AST Security Scanner | Dual-Layer Isolated Sandbox")
with hdr_right:
    engine_label = (
        f"LLM: {settings.llm_model}"
        if settings.gemini_api_key.strip()
        else "Engine: Deterministic Fallback"
    )
    st.markdown(
        f'<div style="text-align:right; padding-top: 0.7rem;"><span class="ce-pill-pass">{engine_label}</span></div>',
        unsafe_allow_html=True,
    )

tab_builder, tab_registry, tab_arch = st.tabs(
    [
        "Builder Wizard",
        f"Connector Registry ({len(registry.list_all())})",
        "Safeguards & AI Architecture",
    ]
)


def _run_ingest(url: str | None = None, raw_text: str | None = None, preset: str | None = None) -> None:
    doc = ingest_documentation(DocIngestRequest(url=url, raw_text=raw_text, preset=preset))
    bp = generate_blueprint(app_name=doc.app_name, doc_text=doc.full_text, source_url=doc.source_url)
    st.session_state.ingested_doc = doc
    st.session_state.blueprint = bp
    st.session_state.generated = None
    st.session_state.sandbox_result = None
    st.session_state.promoted_artifact = None
    st.session_state.wizard_step = 2


with tab_builder:
    step = st.session_state.wizard_step
    s1_col, s2_col, s3_col, s4_col = st.columns(4)
    with s1_col:
        if st.button("1. Connect Docs", use_container_width=True, type="primary" if step == 1 else "secondary"):
            st.session_state.wizard_step = 1
            st.rerun()
    with s2_col:
        if st.button(
            "2. Review Blueprint",
            use_container_width=True,
            disabled=st.session_state.blueprint is None,
            type="primary" if step == 2 else "secondary",
        ):
            st.session_state.wizard_step = 2
            st.rerun()
    with s3_col:
        if st.button(
            "3. Code, Audit & Sandbox",
            use_container_width=True,
            disabled=st.session_state.generated is None,
            type="primary" if step == 3 else "secondary",
        ):
            st.session_state.wizard_step = 3
            st.rerun()
    with s4_col:
        sbx_ok = bool(st.session_state.sandbox_result and st.session_state.sandbox_result.success)
        if st.button(
            "4. Governance & Promote",
            use_container_width=True,
            disabled=not sbx_ok,
            type="primary" if step == 4 else "secondary",
        ):
            st.session_state.wizard_step = 4
            st.rerun()

    st.divider()

    # STEP 1: CONNECT DOCS
    if st.session_state.wizard_step == 1:
        st.markdown(
            """
            <div class="ce-hero">
              <h2>Flagship Preset: Generate a Hardened Calendly API v2 Connector in Seconds</h2>
              <p>Discovers OAuth2/PAT auth, /organization_memberships, /scheduled_events, cursor pagination, and license utilization mapping.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Try Calendly API v2 Preset", type="primary"):
            try:
                _run_ingest(url=CALENDLY_DOCS_URL, preset="calendly")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

        st.subheader("1. Connect SaaS API Documentation")
        mode_choice = st.radio("Input Mode", ["Docs URL", "Paste OpenAPI / Markdown"], horizontal=True)
        if mode_choice == "Docs URL":
            doc_url = st.text_input("SaaS API Documentation URL", value=CALENDLY_DOCS_URL)
            st.caption("SSRF-protected fetcher automatically blocks internal IPs and falls back to verified OpenAPI snapshots when SPAs require JS rendering.")
            if st.button("Ingest Docs & Generate Discovery Blueprint"):
                try:
                    _run_ingest(url=doc_url.strip())
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
        else:
            raw_doc = st.text_area("OpenAPI JSON / YAML or Markdown API Reference", value=SAMPLE_OPENAPI, height=180)
            if st.button("Ingest Pasted Docs & Generate Discovery Blueprint"):
                try:
                    _run_ingest(raw_text=raw_doc.strip())
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

        doc_obj: DocIngestResponse | None = st.session_state.ingested_doc
        if doc_obj:
            st.success(f"Ingested {doc_obj.app_name} ({doc_obj.source_mode}, {doc_obj.endpoints_discovered} endpoints discovered)")
            st.code(doc_obj.content_excerpt, language="markdown")

    # STEP 2: REVIEW BLUEPRINT
    elif st.session_state.wizard_step == 2 and st.session_state.blueprint is not None:
        bp: IntegrationBlueprint = st.session_state.blueprint
        st.subheader(f"2. Review Integration Discovery Blueprint: {bp.app_name}")
        st.caption("Human-in-the-Loop Gate: Verify egress allowlist, read-only endpoints, pagination strategy, and canonical field mappings before generating Python code.")

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Authentication & Egress Allowlist**")
            base_url = st.text_input("Base URL", value=bp.base_url)
            domains_raw = st.text_input("Allowed Egress Domains (comma-separated)", value=", ".join(bp.allowed_domains))
            auth_type = st.selectbox(
                "Auth Type",
                ["oauth2_or_pat", "bearer_token", "api_key_header"],
                index=["oauth2_or_pat", "bearer_token", "api_key_header"].index(bp.auth_type),
            )
            st.text_input("Auth Scheme", value=f"{bp.auth_header_name}: {bp.auth_scheme or 'Key'}", disabled=True)
            st.write("Required Read-Only Scopes:", ", ".join(f"`{s}`" for s in bp.required_scopes))

        with c2:
            st.markdown("**Endpoints & Pagination Guardrails**")
            users_ep = st.text_input("Users Inventory Endpoint (GET)", value=bp.users_endpoint)
            usage_ep = st.text_input("Usage / Activity Endpoint (GET)", value=bp.usage_endpoint)
            pag_options = ["cursor_page_token", "next_link", "offset_limit", "none"]
            pag_strat = st.selectbox(
                "Pagination Strategy",
                pag_options,
                index=pag_options.index(bp.pagination_strategy),
            )
            pag_param = st.text_input("Cursor / Page Param", value=bp.pagination_param)
            st.info(f"Rate Limit Handling: {bp.rate_limit_strategy}")

        st.markdown("**Canonical Data Model Mappings**")
        map_cols = st.columns(3)
        for idx, (k, v) in enumerate(bp.field_mappings.items()):
            with map_cols[idx % 3]:
                st.markdown(f"`{k}` -> `{v}`")

        st.divider()
        sim_heal = st.checkbox(
            "Demonstrate 3-Attempt AST Self-Healing (Broken Attempt #1)",
            value=True,
        )
        col_back, col_gen = st.columns([1, 3])
        with col_back:
            if st.button("Back to Docs"):
                st.session_state.wizard_step = 1
                st.rerun()
        with col_gen:
            if st.button("Approve & Generate Connector", type="primary"):
                updated_bp = bp.model_copy(
                    update={
                        "base_url": base_url.strip(),
                        "allowed_domains": [d.strip() for d in domains_raw.split(",") if d.strip()],
                        "auth_type": auth_type,
                        "users_endpoint": users_ep.strip(),
                        "usage_endpoint": usage_ep.strip(),
                        "pagination_strategy": pag_strat,
                        "pagination_param": pag_param.strip(),
                    }
                )
                st.session_state.blueprint = updated_bp
                gen: GenerateCodeResponse = generate_connector_code(
                    blueprint=updated_bp,
                    simulate_broken_first_attempt=sim_heal,
                )
                art = registry.register_generated(gen, updated_bp)
                st.session_state.generated = gen
                st.session_state.code_text = gen.code
                st.session_state.sha256 = gen.sha256_hash
                st.session_state.audit_report = gen.audit_report
                st.session_state.risk_tier = art.risk_tier
                st.session_state.sandbox_result = None
                st.session_state.promoted_artifact = None
                st.session_state.wizard_step = 3
                st.rerun()

    # STEP 3: CODE, AST AUDIT & SANDBOX
    elif st.session_state.wizard_step == 3 and st.session_state.generated is not None:
        gen: GenerateCodeResponse = st.session_state.generated
        bp: IntegrationBlueprint = st.session_state.blueprint
        audit: SecurityAuditReport = st.session_state.audit_report

        left_col, right_col = st.columns([1.25, 1])
        with left_col:
            st.markdown(f"**{gen.class_name}.py** (`{gen.generation_engine}`)")
            edit_toggle = st.toggle("Edit & Test AST Scanner (Triggers Tier 2 Escalation)", value=False)
            if edit_toggle:
                edited = st.text_area("Connector Source Code", value=st.session_state.code_text, height=360)
                if st.button("Re-Run AST Audit"):
                    st.session_state.code_text = edited
                    art = registry.update_code(gen.connector_id, edited, manual_edit=True)
                    st.session_state.sha256 = art.sha256_hash
                    st.session_state.audit_report = art.audit_report
                    st.session_state.risk_tier = art.risk_tier
                    st.session_state.sandbox_result = None
                    st.rerun()
            else:
                st.code(st.session_state.code_text, language="python")

        with right_col:
            badge_cls = "ce-pill-pass" if audit.passed else "ce-pill-fail"
            badge_txt = "PASSED (Risk 0/100)" if audit.passed else f"BLOCKED (Risk {audit.risk_score}/100)"
            st.markdown(
                f'**AST Security Scorecard** &nbsp; <span class="{badge_cls}">{badge_txt}</span>',
                unsafe_allow_html=True,
            )
            for rule_id, passed in audit.checks_summary.items():
                label = RULE_LABELS.get(rule_id, rule_id)
                icon = "✅ Pass" if passed else "❌ Fail"
                st.write(f"`{rule_id}` {label}: **{icon}**")

            if audit.findings:
                for f in audit.findings:
                    st.error(f"[{f.rule_id} Line {f.line}] {f.message}")

            st.caption(f"SHA-256: `{st.session_state.sha256}`")

            st.markdown("**Self-Healing Codegen Trace**")
            for att in gen.attempts:
                if att.audit_passed:
                    st.success(f"Attempt #{att.attempt_number}: {att.status.upper()}")
                else:
                    st.warning(f"Attempt #{att.attempt_number}: {att.status.upper()}\n" + "\n".join(f"- {v}" for v in att.violations))

        st.divider()
        st.subheader("Dual-Layer Isolated Sandbox Execution")
        st.caption("Executes inside an isolated Python subprocess with stripped host environment variables, 15s timeout, and a hard 2-page / 25-record cap.")

        sbx_mode_label = st.radio(
            "Sandbox Layer",
            ["Layer 1: Zero-Credential Mock", "Layer 2: Scoped Read-Only Live Dry-Run"],
            horizontal=True,
        )
        sbx_mode = "mock" if sbx_mode_label.startswith("Layer 1") else "live_dry_run"
        live_tok = ""
        if sbx_mode == "live_dry_run":
            live_tok = st.text_input(
                "Scoped Read-Only Personal Access Token (In-memory only, capped at 2 pages / 25 records)",
                type="password",
                placeholder="Paste read-only PAT (never written to disk, DB, or logs)",
            )

        if st.button(f"Run {'Mock Sandbox' if sbx_mode == 'mock' else 'Live Dry-Run'}", type="primary", disabled=not audit.passed):
            res = run_in_sandbox(
                code=st.session_state.code_text,
                blueprint=bp,
                mode=sbx_mode,
                api_token=live_tok or None,
                max_pages=2,
                max_records=25,
            )
            registry.record_sandbox_result(gen.connector_id, res)
            st.session_state.sandbox_result = res
            st.rerun()

        if not audit.passed:
            st.error("Sandbox execution is locked until all AST security violations are resolved.")

        sbx: SandboxResult | None = st.session_state.sandbox_result
        if sbx is not None:
            if not sbx.success:
                st.error(f"Sandbox execution failed: {sbx.error_message}")
            else:
                k1, k2, k3, k4, k5 = st.columns(5)
                k1.metric("Users Discovered", len(sbx.users))
                k2.metric("Active Licenses", sbx.summary.get("active_users", 0))
                k3.metric("Idle / Reclaimable", sbx.summary.get("idle_reclaimable_users", 0))
                k4.metric("Usage Events", len(sbx.usage_events))
                k5.metric("429 Retries Recovered", sbx.retries_triggered)

                probe_cols = st.columns(len(sbx.resilience_probes))
                for idx, probe in enumerate(sbx.resilience_probes):
                    with probe_cols[idx]:
                        if probe.passed:
                            st.success(f"✓ {probe.probe_name}")
                        else:
                            st.error(f"✕ {probe.probe_name}")

                sub_users, sub_events, sub_logs = st.tabs(
                    [
                        f"Normalized Users ({len(sbx.users)})",
                        f"Usage Events ({len(sbx.usage_events)})",
                        f"Redacted Logs ({len(sbx.redacted_logs)})",
                    ]
                )
                with sub_users:
                    user_rows: list[dict[str, Any]] = [
                        {
                            "User": u.full_name,
                            "Email": u.email,
                            "Role": u.role.title(),
                            "Last Active": u.last_active_at[:10] if u.last_active_at else "N/A",
                            "30d Events": u.events_30d,
                            "License Status": u.license_status,
                        }
                        for u in sbx.users
                    ]
                    st.dataframe(user_rows, use_container_width=True, hide_index=True)

                with sub_events:
                    event_rows = [
                        {
                            "Resource / Event": e.resource_name,
                            "Host Email": e.user_email,
                            "Type": e.event_type,
                            "Timestamp": e.timestamp,
                            "Status": e.status,
                        }
                        for e in sbx.usage_events
                    ]
                    st.dataframe(event_rows, use_container_width=True, hide_index=True)

                with sub_logs:
                    st.json(sbx.redacted_logs)

                if st.button("Continue to Governance & Promotion", type="primary"):
                    st.session_state.wizard_step = 4
                    st.rerun()

    # STEP 4: GOVERNANCE & PROMOTE
    elif st.session_state.wizard_step == 4 and st.session_state.generated is not None:
        gen: GenerateCodeResponse = st.session_state.generated
        audit: SecurityAuditReport = st.session_state.audit_report
        sbx: SandboxResult = st.session_state.sandbox_result
        is_tier2 = st.session_state.risk_tier == "TIER_2_MANUAL_APPROVAL"

        st.subheader(f"4. Governance Gate & Production Promotion: {gen.app_name}")
        tier_cls = "ce-pill-warn" if is_tier2 else "ce-pill-pass"
        tier_txt = "Tier 2: Manual Security Review" if is_tier2 else "Tier 1: Self-Service Auto-Promote"
        st.markdown(f'<span class="{tier_cls}">{tier_txt}</span>', unsafe_allow_html=True)

        g1, g2, g3 = st.columns(3)
        g1.success("AST Static Security Gate\n\nAll SEC-001..SEC-006 checks passed (Risk 0/100).")
        g2.success(f"Isolated Sandbox Verification\n\nVerified {len(sbx.users)} users & {len(sbx.resilience_probes)} resilience probes.")
        g3.info(f"Immutable SHA-256 Pin\n\n`{st.session_state.sha256[:20]}...`")

        r1, r2 = st.columns(2)
        with r1:
            shadow_sync = st.checkbox("Enable Shadow Sync (7-Day Observation Window)", value=True)
            sec_approved = False
            if is_tier2:
                sec_approved = st.checkbox("CloudEagle Security Engineer Sign-Off (Required for Tier 2)")
        with r2:
            err_pct = st.number_input("Auto-Pause Error Rate (%)", min_value=1, max_value=50, value=5)
            max_rt = st.number_input("Max Runtime Cap (seconds)", min_value=10, max_value=300, value=60)

        promo_btn_label = "Promote to Shadow Sync" if shadow_sync else "Promote to Production"
        can_promote = audit.passed and sbx.success and (not is_tier2 or sec_approved)

        if st.button(promo_btn_label, type="primary", disabled=not can_promote):
            art = registry.promote(
                PromoteRequest(
                    connector_id=gen.connector_id,
                    shadow_sync_enabled=shadow_sync,
                    security_reviewer_approved=sec_approved,
                    auto_pause_error_rate_threshold=err_pct / 100.0,
                    auto_pause_max_runtime_seconds=int(max_rt),
                )
            )
            st.session_state.promoted_artifact = art
            st.rerun()

        if st.session_state.promoted_artifact is not None:
            promoted = st.session_state.promoted_artifact
            st.success(
                f"Connector Promoted to {promoted.status} | Artifact `{promoted.id}` pinned at `{promoted.sha256_hash[:16]}...` (Open the Connector Registry tab above to test the Kill-Switch.)"
            )


with tab_registry:
    st.subheader("Connector Registry & Production Ops")
    st.caption("Version-pinned artifacts with sync telemetry and instant Emergency Kill-Switch controls.")
    for art in registry.list_all():
        with st.container(border=True):
            c_info, c_status, c_metrics, c_btn = st.columns([2.2, 1.2, 1.6, 1.2])
            with c_info:
                st.markdown(f"**{art.app_name}** (`{art.version}`)")
                st.caption(f"SHA-256: `{art.sha256_hash[:16]}...` | `{art.risk_tier}`")
                if art.kill_switch_reason:
                    st.error(art.kill_switch_reason)
            with c_status:
                if art.status == "PAUSED":
                    st.markdown('<span class="ce-pill-fail">PAUSED</span>', unsafe_allow_html=True)
                elif art.status == "SHADOW_SYNC":
                    st.markdown('<span class="ce-pill-warn">SHADOW_SYNC</span>', unsafe_allow_html=True)
                else:
                    st.markdown(f'<span class="ce-pill-pass">{art.status}</span>', unsafe_allow_html=True)
            with c_metrics:
                st.write(
                    f"**{art.sync_metrics.get('users_synced', 0)}** users | "
                    f"**{art.sync_metrics.get('idle_licenses', 0)}** idle | "
                    f"{art.sync_metrics.get('error_rate', 0.0) * 100:.1f}% err"
                )
            with c_btn:
                if art.status == "SANDBOX":
                    st.caption("Promote first")
                else:
                    is_paused = art.status == "PAUSED"
                    btn_txt = "Resume" if is_paused else "Emergency Pause"
                    if st.button(btn_txt, key=f"ks_{art.id}", type="secondary" if is_paused else "primary"):
                        registry.toggle_kill_switch(
                            art.id,
                            KillSwitchRequest(
                                active=not is_paused,
                                reason="Operator Emergency Kill-Switch activated from Registry" if not is_paused else "Resumed",
                            ),
                        )
                        st.rerun()


with tab_arch:
    st.subheader("Safeguards, Threat Model & AI Model Architecture")
    p1, p2, p3 = st.columns(3)
    p1.info("**Customer-as-Developer Paradox**\n\nIT Admins are not security engineers, yet AI prompts compile executable Python. Constrained `BaseConnector` inheritance + AST scanning eliminates arbitrary code execution.")
    p2.success("**No-Vendor-Sandbox Solution**\n\nLayer 1 Mock Transport validates mapping & 429/401/pagination resilience with zero credentials; Layer 2 runs a 2-page read-only live dry-run.")
    p3.warning("**Tiered Promotion & Kill-Switch**\n\nClean GET-only connectors qualify for Tier 1 Shadow Sync; manual code edits require Tier 2 Security Review. Circuit breakers pause connectors above 5% errors.")

    st.markdown("#### Threat Model & Mitigations (Deliverable 2)")
    st.dataframe(
        [
            {"Threat": "Remote Code Execution (RCE)", "Attack Vector": "Prompt-injected docs emit os.system / eval / subprocess", "Enforced Control": "AST SEC-001 & SEC-002 + Stripped Subprocess Env"},
            {"Threat": "SSRF", "Attack Vector": "Connector targets 169.254.169.254 or RFC1918 private IPs", "Enforced Control": "BaseConnector.validate_url() IP/DNS block + Domain Allowlist"},
            {"Threat": "Credential Exfiltration", "Attack Vector": "Token logged or posted to evil.exfil.com", "Enforced Control": "AST blocks _auth_token + RedactingLogger + Single-Domain Egress"},
            {"Threat": "Destructive Mutations", "Attack Vector": "AI calls DELETE /users or PUT /org_settings", "Enforced Control": "BaseConnector blocks DELETE/PUT/PATCH + AST SEC-005"},
            {"Threat": "Infinite Loops / 429 Storms", "Attack Vector": "Unbounded pagination or ignoring Retry-After", "Enforced Control": "BaseConnector.paginate() max_pages + 15s timeout + 429 backoff"},
        ],
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("#### Task-Based AI Model Routing (Deliverable 3)")
    st.dataframe(
        [
            {"Pipeline Stage": "Phase 1: Doc Ingestion & Blueprint", "Recommended Model": "Gemini 2.5 Flash (1M ctx)", "Rationale": "Ingests large OpenAPI/Markdown docs cheaply (<$0.01/run) into strict JSON."},
            {"Pipeline Stage": "Phase 2: Codegen & Self-Repair", "Recommended Model": "Gemini 2.5 Pro / Claude Sonnet-tier", "Rationale": "Maximizes first-pass AST compliance and multi-turn error repair."},
            {"Pipeline Stage": "Phase 3: Offline Fallback", "Recommended Model": "CloudEagle Deterministic Synthesizer", "Rationale": "Zero-latency, zero-cost guaranteed output when no API key is configured."},
        ],
        use_container_width=True,
        hide_index=True,
    )
