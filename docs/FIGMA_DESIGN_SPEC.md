# Deliverable 1: Figma Design Specification — CloudEagle AI Integration Builder

## 1. Product UX Philosophy: Two Personas, One Safe Workflow
CloudEagle serves two distinct personas during long-tail SaaS onboarding:
1. **IT / Procurement Admin (Primary User):** Wants to connect a niche SaaS tool (e.g., Calendly, Notion, Figma) in minutes, verify that **Users** and **License Utilization (Active vs. Idle / Reclaimable)** appear accurately, and enable safe automated sync—without writing Python or managing security infrastructure.
2. **Security / Platform Engineer (Reviewer):** Needs deterministic proof that AI-generated code cannot execute OS commands, exfiltrate OAuth tokens, mutate vendor data, or trigger infinite loops.

The UI resolves this tension via **Progressive Trust Disclosure**:
- **Steps 1–2** speak the IT Admin's language (URL/Preset, Auth Scopes, Endpoints, Field Mappings).
- **Step 3** bridges both personas (AST Security Scorecard + Self-Heal Trace on top; 1-click Mock Sandbox + **Business License Utilization Table** below).
- **Step 4 & Registry** expose immutable SHA-256 pinning, Tiered Promotion, Shadow Sync, and the Emergency Kill-Switch.

---

## 2. Information Architecture & Navigation

```text
+-----------------------------------------------------------------------------------+
| [Logo] CloudEagle Integration Builder | [Builder Wizard] [Registry] [Safeguards] | (Status Pill) |
+-----------------------------------------------------------------------------------+
|                                                                                   |
|  Tab 1: Builder Wizard (4-Step Horizontal Stepper)                                |
|    ├── Step 1: Connect Docs (Calendly Preset Banner + URL / Raw OpenAPI Toggle)   |
|    ├── Step 2: Review Blueprint (Human-in-the-Loop Cards + Self-Heal Demo Toggle) |
|    ├── Step 3: Code, Security Audit & Dual-Layer Sandbox                          |
|    │     ├── Top Split: Syntax Code Viewer/Editor + AST Scorecard (SEC-001..006)  |
|    │     └── Bottom: Layer 1 Mock / Layer 2 Live Dry-Run + Users/Events/Logs Tabs |
|    └── Step 4: Governance & Promote (Risk Tier + Shadow Sync + Circuit Breakers)  |
|                                                                                   |
|  Tab 2: Connector Registry & Production Ops                                       |
|    └── Version-Pinned Table (SHA-256, Status, Metrics, Emergency Kill-Switch)     |
|                                                                                   |
|  Tab 3: Safeguards & AI Architecture                                              |
|    └── Interactive Threat Matrix + Task-Based Model Routing Summary               |
+-----------------------------------------------------------------------------------+
```

---

## 3. Design Tokens (Tailwind / Figma Styles)

| Token Category | Token Name | Hex / Value | Semantic Usage |
| :--- | :--- | :--- | :--- |
| **Canvas** | `bg-canvas` | `#F8FAFC` (`slate-50`) | Page background |
| **Surface** | `bg-surface` | `#FFFFFF` (`white`) | Cards, tables, stepper bar |
| **Border** | `border-subtle` | `#E2E8F0` (`slate-200`) | Card outlines, table dividers |
| **Primary Brand** | `brand-900` / `brand-600` | `#1E3A8A` / `#4F46E5` | Primary CTAs, active stepper, brand header |
| **Success / Safe** | `emerald-600` / `emerald-50` | `#059669` / `#ECFDF5` | AST Pass, Active Licenses, Prod Status |
| **Warning / Idle** | `amber-600` / `amber-50` | `#D97706` / `#FFFBEB` | Idle / Reclaimable Licenses, Tier 2 Gate |
| **Danger / Blocked** | `rose-600` / `rose-50` | `#E11D48` / `#FFF1F2` | AST Violations, SSRF Blocks, Kill-Switch |
| **Code Terminal** | `slate-950` | `#020617` | Python code viewer & Redacted JSON logs |
| **Typography (UI)** | Inter / System Sans | `12px–20px`, `font-semibold` | Headers, labels, tables |
| **Typography (Code)** | JetBrains Mono / `font-mono` | `11px–13px` | Endpoints, SHA-256 hashes, Python, JSON |

---

## 4. Screen-by-Screen Wireframes & Component States

### Screen 1: Connect API Docs (`Step1DocInput.tsx`)
```text
+-----------------------------------------------------------------------+
| [Flagship Demo Preset]  Generate a Hardened Calendly API v2 Connector |
|                         [ Try Calendly API v2 Preset ]                |
+-----------------------------------------------------------------------+
| 1. Connect SaaS API Documentation       [ Docs URL | Paste OpenAPI ]  |
| URL: [ https://developer.calendly.com/api-docs/...                  ] |
|                                [ Ingest Docs & Generate Blueprint ]   |
+-----------------------------------------------------------------------+
```
- **States:**
  - *Idle:* Preset CTA highlighted; URL prefilled or customizable.
  - *Loading:* Spinner inside button; inputs disabled.
  - *Error (SSRF / Unreachable):* Rose alert banner explaining host block or SPA JS-rendering fallback guidance.
  - *Success:* Emerald ingestion card showing `source_mode` (`cached_openapi_snapshot` / `live_fetch` / `raw_text_input`) and `endpoints_discovered`.

### Screen 2: Review Discovery Blueprint (`Step2BlueprintReview.tsx`)
```text
+-----------------------------------+-----------------------------------+
| Auth & Egress Allowlist           | Endpoints & Pagination            |
| Base URL: https://api.calendly.com| Users: /organization_memberships  |
| Allowed:  api.calendly.com        | Usage: /scheduled_events          |
| Scopes:   [users:read] [events]   | Strategy: cursor (page_token)     |
+-----------------------------------+-----------------------------------+
| Canonical Field Mappings: external_id | email | full_name | role ... |
+-----------------------------------------------------------------------+
| [x] Demonstrate 3-Attempt Self-Healing   [ Approve & Generate Code ]  |
+-----------------------------------------------------------------------+
```
- **Human-in-the-Loop Rationale:** Prevents hallucinated base URLs or over-broad domain wildcards before any code is synthesized.

### Screen 3: Code, AST Security Scorecard & Dual-Layer Sandbox (`Step3CodeAndSandbox.tsx`)
```text
+-----------------------------------------+-----------------------------+
| CalendlyConnector.py  [Edit & Test AST] | AST Security Scorecard      |
| class CalendlyConnector(BaseConnector): | [PASS] SEC-001 Imports      |
|   def fetch_users(self): ...            | [PASS] SEC-002 Builtins     |
|   def fetch_usage(self): ...            | [PASS] SEC-003 Subclass     |
|                                         | [PASS] SEC-004 No Secrets   |
|                                         | [PASS] SEC-005 GET & Logs   |
|                                         | [PASS] SEC-006 Pagination   |
|                                         | Self-Heal: #1 Fail -> #2 OK |
+-----------------------------------------+-----------------------------+
| Dual-Layer Sandbox  [ Layer 1: Zero-Cred Mock | Layer 2: Live Dry-Run]|
| KPIs: 7 Users | 5 Active | 2 Idle / Reclaimable | 7 Events | 1 429    |
| Probes: [Pagination Cap ✓] [429 Retry-After ✓] [401 ✓] [Redaction ✓]  |
| Tabs: [ Normalized Users ] [ Usage Events ] [ Redacted Logs ]         |
+-----------------------------------------------------------------------+
```
- **Blocked State:** If a manual edit introduces `import os` or `DELETE`, AST Scorecard turns Rose (`Risk 40–100/100`), highlights exact `[SEC-xxx L#]` line, and **locks** the `Run Sandbox` button until fixed.

### Screen 4: Governance & Promote (`Step4GovernancePromote.tsx`) & Registry (`ConnectorRegistry.tsx`)
- Displays immutable `SHA-256` hash, Risk Tier badge (`Tier 1 Auto` vs `Tier 2 Manual Security Review`), Shadow Sync 7-day toggle, Auto-Pause thresholds (`error_rate > 5%`, `runtime > 60s`), and Registry Emergency Kill-Switch (`PRODUCTION`/`SHADOW_SYNC` ↔ `PAUSED`).
