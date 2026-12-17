# Deliverable 2: Safeguards, Threat Model & Sandbox-to-Production Governance

## 1. The "Customer-as-Developer" Paradox
Traditional iPaaS or connector platforms assume vetted internal engineers write integrations behind PR reviews and CI pipelines. In CloudEagle's AI-Generated Integration Builder, **non-developer IT Admins** trigger LLM code generation from arbitrary external API documentation. That creates a high-risk supply chain: untrusted external documentation (potential indirect prompt injection) compiles into executable Python inside CloudEagle's multi-tenant platform.

**Core Design Principle:** *Do not trust the AI or the generated connector. Confine the AI to vendor-specific field mapping while CloudEagle's hardened SDK (`BaseConnector`) and static/runtime isolation gates own all security invariants.*

---

## 2. Threat Matrix & Enforced Controls

| Threat | Attack Vector | Enforced Defense in Codebase |
| :--- | :--- | :--- |
| **Remote Code Execution (RCE)** | Prompt-injected API docs instruct LLM to emit `os.system`, `subprocess.Popen`, `eval`, or `getattr(..., "__globals__")` | **AST Scanner (`SEC-001`, `SEC-002`)** blocks dangerous modules (`os`, `sys`, `subprocess`, `socket`, `http`, `urllib`, `requests`, `pathlib`) and builtins before execution; **Sandbox Subprocess** runs with stripped env vars. |
| **Server-Side Request Forgery (SSRF)** | Connector targets `169.254.169.254` (cloud metadata), `127.0.0.1`, `::1`, `::ffff:127.0.0.1`, or RFC1918 IPs (`10/8`, `172.16/12`, `192.168/16`), or uses HTTP 302 redirects | **`BaseConnector.validate_url()`** blocks private/loopback/link-local IPs (including IPv4-mapped IPv6), resolves DNS pre-flight against rebinding, disables blind auto-redirects, and enforces exact/subdomain match against `blueprint.allowed_domains`. **`doc_ingestor.py`** applies identical checks when fetching docs. |
| **Credential Exfiltration** | Generated code reads `os.environ["GEMINI_API_KEY"]`, logs `self._auth_token`, or sends tokens to `evil.exfil.com` | **AST `SEC-002`/`SEC-004`/`SEC-005`** blocks `self._auth_token`/`self._client` access, hardcoded secrets, `print()`, and secret log interpolation. **`RedactingLogger`** masks Bearer tokens, JWTs, API keys, and email PII (`[REDACTED]`). **`sandbox_runner.py`** strips host secrets from subprocess `env`. |
| **Destructive Vendor Writes** | AI emits `DELETE /users` or `PATCH /billing` | **`BaseConnector.validate_method()`** permanently blocks `DELETE`, `PUT`, `PATCH` (default allowlist `{"GET"}`). **AST `SEC-005`** rejects mutating calls statically. |
| **Infinite Loops & Rate-Limit Storms** | Missing cursor termination or ignoring `429 Retry-After` | **`BaseConnector.paginate()`** enforces `max_pages`, `max_records`, and cursor-cycle detection. **`http_request()`** honors `Retry-After` on `429` and uses exponential backoff on `5xx`. Subprocess enforces a 15s wall-clock kill timeout. |

---

## 3. Five-Layer Defense-in-Depth Architecture

1. **Layer 1 — Constrained SDK (`backend/app/sdk/base_connector.py`):** AI subclasses `BaseConnector`; it cannot import `httpx`/`requests` or construct raw sockets.
2. **Layer 2 — Static Python AST Policy Gate (`backend/app/security/ast_scanner.py`):** Mandatory `SEC-001`..`SEC-006` inspection. Any failure blocks sandbox execution and promotion.
3. **Layer 3 — Isolated Subprocess Execution (`backend/app/services/sandbox_runner.py`):** Runs in a clean child Python process with stripped env, stdin-only ephemeral token passing, and wall-clock timeout termination.
4. **Layer 4 — Immutable Artifact Pinning (`backend/app/services/registry.py`):** Every approved connector is pinned by `SHA-256` hash. Any `sandbox/run` request with a mismatched code hash is rejected (`HTTP 400`).
5. **Layer 5 — Runtime Governance & Kill-Switch:** Automated circuit breakers (`error_rate > 5%`, `runtime > 60s`) + 1-click Emergency Pause in the Registry.

---

## 4. Solving the "No Vendor Sandbox" Problem
Long-tail SaaS vendors (including Calendly Standard/Teams, niche HR/design apps) rarely provide free developer sandbox tenants. CloudEagle solves this with a **Dual-Layer Sandbox**:

- **Layer 1: Zero-Credential Mock Sandbox (`mode="mock"`):**
  - Injects a deterministic `httpx.BaseTransport` simulating paginated vendor payloads (`/organization_memberships`, `/scheduled_events`), a transient `HTTP 429` with `Retry-After`, plus **4 automated Resilience Probes** (`Pagination Cap`, `429 Retry-After`, `401 Auth Handling`, `PII & Secret Log Redaction`).
  - Allows IT Admins to verify **CanonicalUser** & **CanonicalUsageEvent** mapping (and see Active vs. Idle/Reclaimable seats) with **zero customer credentials**.
- **Layer 2: Scoped Read-Only Live Dry-Run (`mode="live_dry_run"`):**
  - Accepts a customer's scoped read-only Personal Access Token in memory only (passed to subprocess via `stdin`, never persisted to disk, DB, or logs), strictly capped at `max_pages=2` and `max_records=25`.

---

## 5. Tiered Promotion Gate & Shadow Sync

| Tier | Criteria | Approval Requirement | Rollout Path |
| :--- | :--- | :--- | :--- |
| **Tier 1 Auto** | `GET`-only, 0 AST violations, valid single/explicit domain allowlist, passed Sandbox + Resilience Probes, no manual code edits | Customer IT Admin self-service | **Shadow Sync (7 days)** → Production |
| **Tier 2 Manual Review** | Any manual code edit (`manual_edit_detected=True`), custom/multi-domain changes, or non-GET auth exchange | Mandatory CloudEagle Security Engineer sign-off (`security_reviewer_approved=True`) | Shadow Sync → Production |

**Shadow Sync:** Executes scheduled read-only syncs and measures latency/error-rate/schema drift before downstream license-reclamation workflows act on the data.
**Kill-Switch:** Any connector can be transitioned instantaneously to `PAUSED` via `POST /api/integrations/{id}/kill-switch`.
