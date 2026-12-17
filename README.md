# CloudEagle AI-Generated Integration Builder

A production-grade prototype of CloudEagle's **AI-Generated Integration Builder**, enabling IT Admins and Platform Engineers to ingest any SaaS API documentation (flagship example: **Calendly API v2**), synthesize a hardened Python connector subclassing CloudEagle's `BaseConnector` SDK, verify it with a static Python AST security scanner and dual-layer isolated sandbox, and govern rollout via Tiered Promotion, Shadow Sync, and an instant Kill-Switch.

> **Zero-Config & Live LLM Note:** Runs zero-config out of the box via deterministic synthesis (`Engine: Deterministic Fallback` in the UI) so reviewers can test offline immediately, and switches automatically to live Gemini LLM generation when `GEMINI_API_KEY` is added to `backend/.env`.

### Submission Links & Deliverables
- **Live Deployed App (Streamlit Cloud):** [CloudEagle AI Integration Builder (Live)](https://awnishyadav05-cloudeagle-ai-integration-bu-streamlit-app-imapgt.streamlit.app/)
- **Executive PDF Report:** [CloudEagle_AI_Integration_Builder_Report.pdf](./CloudEagle_AI_Integration_Builder_Report.pdf)
- **Deliverable 1 (Figma UI Blueprint):** [CloudEagle AI Integration Builder - UI Blueprint](https://www.figma.com/design/xY3fqEUgeKoh44xrvE3PLb) & [docs/FIGMA_DESIGN_SPEC.md](./docs/FIGMA_DESIGN_SPEC.md)
- **Architecture Flow (FigJam):** [CloudEagle AI Integration Builder - Safeguards & Architecture Flow](https://www.figma.com/board/Gce5OPW3eXOSRoZa0zyqzC)
- **Deliverable 2 (Safeguards & Governance):** [docs/SAFEGUARDS_AND_GOVERNANCE.md](./docs/SAFEGUARDS_AND_GOVERNANCE.md)
- **Deliverable 3 (AI Model Architecture):** [docs/AI_MODEL_ARCHITECTURE.md](./docs/AI_MODEL_ARCHITECTURE.md)

---

## Repository Structure

```text
cloudeagle-ai-integration-builder/
├── BUILD_CHECKLIST.md
├── REVIEW_LOG.md
├── README.md
├── .env.example
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                      # FastAPI app, CORS, /api/health
│   │   ├── config.py                    # Env config (GEMINI_API_KEY, LLM_MODEL, caps)
│   │   ├── models/schemas.py            # CanonicalUser, CanonicalUsageEvent, Blueprint, Audit, SandboxResult
│   │   ├── sdk/base_connector.py        # Hardened BaseConnector (SSRF guard, GET-only, 429 Retry-After, redaction)
│   │   ├── security/ast_scanner.py      # Python AST security & policy analyzer (SEC-001..SEC-006)
│   │   ├── services/
│   │   │   ├── doc_ingestor.py          # SSRF-safe URL/OpenAPI/Markdown ingestor + Calendly v2 snapshot
│   │   │   ├── ai_generator.py          # Blueprint + BaseConnector codegen + 3-attempt self-healing loop
│   │   │   ├── _sandbox_worker.py       # Isolated subprocess worker (Layer 1 Mock + Layer 2 Live Dry-Run)
│   │   │   ├── sandbox_runner.py        # Subprocess orchestrator (stripped env, timeout, stdin-only secrets)
│   │   │   └── registry.py              # SHA-256 artifact registry, Tiered Promotion Gate, Kill-Switch
│   │   └── routers/integrations.py      # REST API endpoints
│   └── tests/                           # pytest suite (AST, BaseConnector, Generator, Sandbox, E2E)
├── frontend/                            # Vite + React 18 + TypeScript + Tailwind CSS
└── docs/
    ├── FIGMA_DESIGN_SPEC.md             # Deliverable 1: UI/UX & Figma Handoff Spec
    ├── SAFEGUARDS_AND_GOVERNANCE.md     # Deliverable 2: Threat Model & Sandbox-to-Prod Governance
    └── AI_MODEL_ARCHITECTURE.md         # Deliverable 3: Task-Based Model Routing & Evals
```

---

## Quickstart Commands (Fresh Clone)

### 1. Backend Setup & Run (FastAPI + Uvicorn)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest tests -v
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

> Optional: Copy `.env.example` to `backend/.env` and set `GEMINI_API_KEY` + `LLM_MODEL=gemini-2.5-flash` to enable live Gemini LLM generation. Without an API key, the backend cleanly uses the deterministic fallback engine.

### 2. Frontend Setup & Run (Vite + React + TypeScript)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (Vite proxies `/api/*` to `http://127.0.0.1:8000`).

### 3. Run Automated Tests & Builds

```bash
# Backend unit, security & E2E tests (inside backend/ with .venv active)
pytest tests -v

# Frontend strict TypeScript check & production bundle (inside frontend/)
npx tsc --noEmit
npm run build
```

### 4. Streamlit App & 1-Click Cloud Deploy

Run the Streamlit UI locally (connects directly to `backend/app` modules and the isolated `_sandbox_worker.py` subprocess):

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Deploy directly to **Streamlit Community Cloud** from this repository (`mainModule`: `streamlit_app.py`):
- [Deploy on Streamlit Community Cloud](https://share.streamlit.io/deploy?repository=awnishyadav05/cloudeagle-ai-integration-builder&branch=main&mainModule=streamlit_app.py)
