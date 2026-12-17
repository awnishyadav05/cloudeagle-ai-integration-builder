# CloudEagle AI-Generated Integration Builder — Build Checklist

## Phase 0: Bootstrap & Environment Check
- [x] Verify Python 3.11+ (`Python 3.13.15`) and pip (`26.2.1`)
- [x] Verify Node.js (`v26.15.0`) & npm (`11.21.3`)
- [x] Create repository structure (`cloudeagle-ai-integration-builder/`)
- [x] Create `.env.example`, `BUILD_CHECKLIST.md`, `REVIEW_LOG.md`
- [x] Create Python `.venv` inside `backend/` and install `requirements.txt`
- [x] Scaffold Vite + React 18 + TypeScript + Tailwind CSS frontend
- [x] **GATE 0:** Verify Python venv + `npm run build` compiles cleanly (`exit 0`)

## Phase 1: Core Hardened SDK & AST Security Scanner
- [x] Implement `backend/app/models/schemas.py`
- [x] Implement `backend/app/sdk/base_connector.py`
- [x] Implement `backend/app/security/ast_scanner.py`
- [x] Implement `backend/tests/test_ast_scanner.py` and `backend/tests/test_base_connector.py` (20 tests total)
- [x] **GATE 1:** Independent adversarial review, fix defects, `pytest` 100% pass (20/20 passed)

## Phase 2: Doc Ingestion, Two-Phase AI Codegen + Self-Healing Loop
- [x] Implement `backend/app/services/doc_ingestor.py` (live HTTP fetch + Calendly API v2 snapshot fallback + SSRF redirect check)
- [x] Implement `backend/app/services/ai_generator.py` (Blueprint -> Code + 3-attempt self-healing loop + Gemini & deterministic fallback)
- [x] **GATE 2:** Independent review of happy path & broken-attempt self-healing trace (`pytest` 24/24 passed)

## Phase 3: Dual-Layer Isolated Sandbox Runner & Registry / Promotion Engine
- [x] Implement `backend/app/services/sandbox_runner.py` & `_sandbox_worker.py` (Layer 1 Mock + Layer 2 Scoped Live Dry-Run in isolated subprocess)
- [x] Implement `backend/app/services/registry.py` (SHA-256 pinning, Tier 1/2 Risk Gate, Shadow Sync, Kill-Switch)
- [x] Implement `backend/app/routers/integrations.py`, `backend/app/config.py`, `backend/app/main.py`
- [x] Implement `backend/tests/test_sandbox_runner.py` and `backend/tests/test_api_e2e.py`
- [x] **GATE 3:** Full backend `pytest backend/tests -v` 100% green (32/32 passed) + review

## Phase 4: Enterprise-Grade Frontend UI
- [x] Implement `frontend/src/types/integration.ts` & `frontend/src/api/client.ts`
- [x] Implement `Step1DocInput.tsx`, `Step2BlueprintReview.tsx`, `Step3CodeAndSandbox.tsx`, `Step4GovernancePromote.tsx`
- [x] Implement `ConnectorRegistry.tsx`, `SafeguardsDocsView.tsx`, and `App.tsx`
- [x] **GATE 4:** `npx tsc --noEmit` & `npm run build` pass cleanly (`exit 0`) + 1:1 schema verification

## Phase 5: Executive Documentation Deliverables
- [x] Write `docs/FIGMA_DESIGN_SPEC.md`
- [x] Write `docs/SAFEGUARDS_AND_GOVERNANCE.md`
- [x] Write `docs/AI_MODEL_ARCHITECTURE.md`

## Phase 6: Full End-to-End Integration Verification & Final Review
- [x] Live `uvicorn` smoke test covering full Calendly lifecycle + malicious AST rejection + `[REDACTED]` logs + kill-switch (`LIVE_E2E_ALL_8_CHECKS_PASSED`)
- [x] Re-run full `pytest backend/tests -v` (32/32 passed), `npx tsc --noEmit` (exit 0), `npm run build` (exit 0)
- [x] Write `README.md`
- [x] Final Principal Engineer Audit (zero TODOs/placeholders, zero hardcoded secrets, zero broken links)
