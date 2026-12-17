import { Cpu, Layers, Lock, Shield, ShieldCheck } from 'lucide-react';

export function SafeguardsDocsView() {
  const threatRows = [
    {
      threat: 'Remote Code Execution (RCE)',
      vector: 'Prompt-injected API docs causing LLM to emit os.system / eval / subprocess',
      control: 'AST Scanner SEC-001 & SEC-002 + Stripped Subprocess Env',
    },
    {
      threat: 'Server-Side Request Forgery (SSRF)',
      vector: 'Connector targeting http://169.254.169.254 or RFC1918 internal services',
      control: 'BaseConnector.validate_url() IP/DNS-rebinding block + Domain Allowlist',
    },
    {
      threat: 'Credential Exfiltration',
      vector: 'Auth token interpolated into logs or sent to evil.exfil.com',
      control: 'Private _auth_token blocked in AST + RedactingLogger + Single-Domain Egress',
    },
    {
      threat: 'Destructive Mutations',
      vector: 'AI calls DELETE /users or PUT /org_settings instead of read-only sync',
      control: 'BaseConnector.validate_method() hard-blocks DELETE/PUT/PATCH + AST SEC-005',
    },
    {
      threat: 'Infinite Loops / Rate-Limit Storms',
      vector: 'Missing pagination termination or ignoring HTTP 429 Retry-After',
      control: 'BaseConnector.paginate() max_pages cap + 15s subprocess timeout + 429 backoff',
    },
  ];

  const modelRows = [
    {
      task: 'Phase 1: Doc Ingestion & Blueprint Extraction',
      model: 'Gemini 2.5 Flash (1M ctx)',
      why: 'Ingests massive OpenAPI/Markdown docs cheaply (<$0.01/run) with strict JSON schema output.',
    },
    {
      task: 'Phase 2: BaseConnector Python Codegen & Self-Repair',
      model: 'Gemini 2.5 Pro / Claude Sonnet-tier (configurable LLM_MODEL)',
      why: 'High AST first-pass syntax/policy compliance and deterministic multi-turn error repair.',
    },
    {
      task: 'Phase 3: Offline / Air-Gapped Deterministic Fallback',
      model: 'CloudEagle Template Synthesizer',
      why: 'Zero-latency, zero-cost guaranteed output when no external LLM key is provisioned.',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Defense-in-Depth Summary */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <Shield className="w-5 h-5 text-brand-600 mb-2" />
          <h3 className="text-sm font-semibold text-slate-900">Customer-as-Developer Paradox</h3>
          <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
            IT Admins are not security engineers, yet AI prompts effectively compile executable Python inside CloudEagle. Constrained SDK inheritance + AST scanning eliminates arbitrary code risk.
          </p>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <Layers className="w-5 h-5 text-emerald-600 mb-2" />
          <h3 className="text-sm font-semibold text-slate-900">No-Vendor-Sandbox Solution</h3>
          <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
            Long-tail SaaS vendors rarely offer free sandboxes. Layer 1 Mock Transport validates mapping & 429/401/pagination resilience with zero credentials; Layer 2 runs a 2-page read-only live dry-run.
          </p>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <Lock className="w-5 h-5 text-amber-600 mb-2" />
          <h3 className="text-sm font-semibold text-slate-900">Tiered Promotion & Kill-Switch</h3>
          <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
            Clean GET-only connectors qualify for Tier 1 Self-Service Shadow Sync; manual code edits trigger Tier 2 Security Review. Runtime circuit breakers pause connectors if errors exceed 5%.
          </p>
        </div>
      </div>

      {/* Threat Matrix */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center gap-2">
          <ShieldCheck className="w-5 h-5 text-emerald-600" />
          <h3 className="text-base font-semibold text-slate-900">Threat Model & Mitigations (Deliverable 2)</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th className="px-6 py-3 text-left font-semibold">Threat</th>
                <th className="px-6 py-3 text-left font-semibold">Attack Vector</th>
                <th className="px-6 py-3 text-left font-semibold">Enforced Control</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {threatRows.map((r) => (
                <tr key={r.threat}>
                  <td className="px-6 py-3 font-semibold text-slate-900">{r.threat}</td>
                  <td className="px-6 py-3 text-slate-600">{r.vector}</td>
                  <td className="px-6 py-3 font-mono text-emerald-800">{r.control}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* AI Model Routing */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center gap-2">
          <Cpu className="w-5 h-5 text-brand-600" />
          <h3 className="text-base font-semibold text-slate-900">Task-Based AI Model Routing (Deliverable 3)</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th className="px-6 py-3 text-left font-semibold">Pipeline Stage</th>
                <th className="px-6 py-3 text-left font-semibold">Recommended Model</th>
                <th className="px-6 py-3 text-left font-semibold">Architectural Rationale</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {modelRows.map((m) => (
                <tr key={m.task}>
                  <td className="px-6 py-3 font-semibold text-slate-900">{m.task}</td>
                  <td className="px-6 py-3 font-mono text-brand-700">{m.model}</td>
                  <td className="px-6 py-3 text-slate-600">{m.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
