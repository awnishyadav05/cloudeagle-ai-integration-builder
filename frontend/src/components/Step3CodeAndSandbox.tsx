import { useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Check,
  CheckCircle2,
  Copy,
  Key,
  Loader2,
  Play,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  Users,
  XCircle,
} from 'lucide-react';
import type {
  GenerateCodeResponse,
  IntegrationBlueprint,
  SandboxResult,
  SecurityAuditReport,
} from '../types/integration';

interface Step3CodeAndSandboxProps {
  generated: GenerateCodeResponse;
  blueprint: IntegrationBlueprint;
  code: string;
  sha256: string;
  auditReport: SecurityAuditReport;
  sandboxResult: SandboxResult | null;
  auditing: boolean;
  runningSandbox: boolean;
  sandboxError: string | null;
  onChangeCode: (nextCode: string) => void;
  onReAudit: () => Promise<void>;
  onRunSandbox: (mode: 'mock' | 'live_dry_run', apiToken?: string) => Promise<void>;
  onProceedToPromote: () => void;
}

const RULE_LABELS: Record<string, string> = {
  'SEC-001': 'Blocked Dangerous Imports',
  'SEC-002': 'No Eval / Exec / Private SDK Access',
  'SEC-003': 'BaseConnector Subclass & Interface',
  'SEC-004': 'No Hardcoded Secrets or Keys',
  'SEC-005': 'Read-Only GET & Safe Logging',
  'SEC-006': 'Bounded Pagination Safety Cap',
};

export function Step3CodeAndSandbox({
  generated,
  blueprint,
  code,
  sha256,
  auditReport,
  sandboxResult,
  auditing,
  runningSandbox,
  sandboxError,
  onChangeCode,
  onReAudit,
  onRunSandbox,
  onProceedToPromote,
}: Step3CodeAndSandboxProps) {
  const [copied, setCopied] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [sandboxMode, setSandboxMode] = useState<'mock' | 'live_dry_run'>('mock');
  const [liveToken, setLiveToken] = useState('');
  const [previewTab, setPreviewTab] = useState<'users' | 'events' | 'logs'>('users');

  const handleCopy = async () => {
    await navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="space-y-6">
      {/* Code + AST Security Scorecard Split */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Generated Connector Code */}
        <div className="lg:col-span-7 bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden flex flex-col h-full">
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 bg-slate-900 text-slate-100">
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono font-semibold text-indigo-300">{generated.class_name}.py</span>
              <span className="text-[11px] bg-slate-800 text-slate-300 px-2 py-0.5 rounded font-mono">
                {generated.generation_engine}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setEditMode((v) => !v)}
                className="text-xs px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 transition"
              >
                {editMode ? 'View Mode' : 'Edit & Test AST'}
              </button>
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 transition"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>
          </div>

          {editMode ? (
            <div className="flex-1 flex flex-col bg-slate-950 p-3 gap-2">
              <textarea
                value={code}
                onChange={(e) => onChangeCode(e.target.value)}
                rows={18}
                className="w-full flex-1 bg-slate-950 text-emerald-200 font-mono text-xs p-2 focus:outline-none resize-y"
              />
              <div className="flex items-center justify-between pt-2 border-t border-slate-800">
                <span className="text-[11px] text-amber-300">
                  Manual code edits require re-audit and escalate Risk Tier to Tier 2 Security Review.
                </span>
                <button
                  type="button"
                  disabled={auditing}
                  onClick={onReAudit}
                  className="inline-flex items-center gap-1.5 bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold px-3.5 py-1.5 rounded-lg"
                >
                  {auditing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ShieldCheck className="w-3.5 h-3.5" />}
                  Re-Run AST Audit
                </button>
              </div>
            </div>
          ) : (
            <pre className="p-4 bg-slate-950 text-slate-100 text-xs font-mono overflow-x-auto flex-1 min-h-[430px] max-h-[520px] leading-relaxed">
              {code}
            </pre>
          )}
        </div>

        {/* Right: AST Security Scorecard & Self-Heal Trace */}
        <div className="lg:col-span-5 space-y-4">
          <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-5">
            <div className="flex items-center justify-between gap-2 pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                {auditReport.passed ? (
                  <ShieldCheck className="w-5 h-5 text-emerald-600" />
                ) : (
                  <ShieldAlert className="w-5 h-5 text-rose-600" />
                )}
                <h3 className="text-sm font-semibold text-slate-900">AST Security Scorecard</h3>
              </div>
              <span
                className={`text-xs font-semibold px-2.5 py-0.5 rounded-full ${
                  auditReport.passed
                    ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                    : 'bg-rose-50 text-rose-800 border border-rose-200'
                }`}
              >
                {auditReport.passed ? 'PASSED (Risk 0/100)' : `BLOCKED (Risk ${auditReport.risk_score}/100)`}
              </span>
            </div>

            <div className="mt-3 space-y-2">
              {Object.entries(auditReport.checks_summary).map(([ruleId, passed]) => (
                <div
                  key={ruleId}
                  className="flex items-center justify-between text-xs py-1.5 px-2.5 rounded-lg bg-slate-50 border border-slate-100"
                >
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-semibold text-slate-700">{ruleId}</span>
                    <span className="text-slate-600">{RULE_LABELS[ruleId] ?? ruleId}</span>
                  </div>
                  {passed ? (
                    <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Pass
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-rose-700 font-medium">
                      <XCircle className="w-3.5 h-3.5" /> Fail
                    </span>
                  )}
                </div>
              ))}
            </div>

            {auditReport.findings.length > 0 && (
              <div className="mt-3 space-y-1.5">
                {auditReport.findings.map((f, i) => (
                  <div key={i} className="text-xs bg-rose-50 border border-rose-200 text-rose-800 rounded-lg p-2.5">
                    <span className="font-mono font-semibold">[{f.rule_id} L{f.line}]</span> {f.message}
                  </div>
                ))}
              </div>
            )}

            <div className="mt-3 pt-3 border-t border-slate-100 text-[11px] font-mono text-slate-500 break-all">
              SHA-256: {sha256}
            </div>
          </div>

          {/* Self-Healing Trace */}
          <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-5">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">Self-Healing Codegen Trace</h3>
            <div className="space-y-2">
              {generated.attempts.map((att) => (
                <div
                  key={att.attempt_number}
                  className={`rounded-lg border p-2.5 text-xs ${
                    att.audit_passed
                      ? 'bg-emerald-50/70 border-emerald-200 text-emerald-900'
                      : 'bg-amber-50 border-amber-200 text-amber-900'
                  }`}
                >
                  <div className="flex items-center justify-between font-semibold">
                    <span>Attempt #{att.attempt_number}</span>
                    <span className="uppercase text-[11px]">{att.status}</span>
                  </div>
                  {att.violations.length > 0 && (
                    <ul className="mt-1.5 list-disc list-inside space-y-0.5 text-[11px] font-mono">
                      {att.violations.map((v, idx) => (
                        <li key={idx}>{v}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Dual-Layer Sandbox Runner Panel */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-100">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Dual-Layer Isolated Sandbox Execution
            </h3>
            <p className="text-sm text-slate-500">
              Runs inside a separate subprocess with stripped environment variables, 15s timeout, and a hard 2-page / 25-record cap.
            </p>
          </div>
          <div className="inline-flex rounded-lg bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => setSandboxMode('mock')}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition ${
                sandboxMode === 'mock' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
              }`}
            >
              Layer 1: Zero-Credential Mock
            </button>
            <button
              type="button"
              onClick={() => setSandboxMode('live_dry_run')}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition ${
                sandboxMode === 'live_dry_run' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
              }`}
            >
              Layer 2: Scoped Live Dry-Run
            </button>
          </div>
        </div>

        <div className="mt-4 flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          {sandboxMode === 'mock' ? (
            <div className="text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-lg px-4 py-3 flex-1">
              <span className="font-semibold text-slate-800">Zero-Credential Mock Sandbox:</span> Simulates{' '}
              <span className="font-mono">{blueprint.app_name}</span> API responses across 2 paginated pages, injects a transient{' '}
              <span className="font-mono">429 Retry-After</span>, and executes 4 automated resilience probes.
            </div>
          ) : (
            <div className="flex-1 space-y-1.5">
              <label className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                <Key className="w-3.5 h-3.5 text-brand-600" />
                Scoped Read-Only Personal Access Token (In-memory only, capped at 2 pages / 25 records)
              </label>
              <input
                type="password"
                value={liveToken}
                onChange={(e) => setLiveToken(e.target.value)}
                placeholder="Paste read-only PAT (never persisted to disk, DB, or logs)"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-xs font-mono"
              />
            </div>
          )}

          <button
            type="button"
            disabled={runningSandbox || !auditReport.passed}
            onClick={() => onRunSandbox(sandboxMode, liveToken)}
            className="shrink-0 inline-flex items-center justify-center gap-2 bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold px-5 py-2.5 rounded-lg shadow-sm transition disabled:opacity-50"
          >
            {runningSandbox ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            Run {sandboxMode === 'mock' ? 'Mock Sandbox' : 'Live Dry-Run'}
          </button>
        </div>

        {!auditReport.passed && (
          <div className="mt-3 flex items-center gap-2 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg px-3.5 py-2.5">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            Sandbox execution is locked until all AST security violations are resolved.
          </div>
        )}

        {sandboxError && (
          <div className="mt-3 text-sm text-rose-800 bg-rose-50 border border-rose-200 rounded-lg px-4 py-3">
            {sandboxError}
          </div>
        )}

        {sandboxResult && !sandboxResult.success && (
          <div className="mt-4 text-sm text-rose-800 bg-rose-50 border border-rose-200 rounded-lg px-4 py-3">
            Sandbox execution failed: {sandboxResult.error_message}
          </div>
        )}

        {sandboxResult && sandboxResult.success && (
          <div className="mt-6 space-y-5">
            {/* Summary Metrics */}
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
                <div className="text-xs text-slate-500">Users Discovered</div>
                <div className="text-xl font-bold text-slate-900 mt-0.5">{sandboxResult.users.length}</div>
              </div>
              <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-3">
                <div className="text-xs text-emerald-700">Active Licenses</div>
                <div className="text-xl font-bold text-emerald-900 mt-0.5">
                  {sandboxResult.summary.active_users ?? 0}
                </div>
              </div>
              <div className="bg-amber-50 border border-amber-200 rounded-lg p-3">
                <div className="text-xs text-amber-800">Idle / Reclaimable</div>
                <div className="text-xl font-bold text-amber-900 mt-0.5">
                  {sandboxResult.summary.idle_reclaimable_users ?? 0}
                </div>
              </div>
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
                <div className="text-xs text-slate-500">Usage Events</div>
                <div className="text-xl font-bold text-slate-900 mt-0.5">{sandboxResult.usage_events.length}</div>
              </div>
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
                <div className="text-xs text-slate-500">429 Retries Recovered</div>
                <div className="text-xl font-bold text-indigo-700 mt-0.5">{sandboxResult.retries_triggered}</div>
              </div>
            </div>

            {/* Resilience Probe Badges */}
            <div className="flex flex-wrap gap-2">
              {sandboxResult.resilience_probes.map((probe) => (
                <div
                  key={probe.probe_name}
                  title={probe.detail}
                  className={`inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-full border ${
                    probe.passed
                      ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                      : 'bg-rose-50 text-rose-800 border-rose-200'
                  }`}
                >
                  {probe.passed ? <CheckCircle2 className="w-3.5 h-3.5" /> : <XCircle className="w-3.5 h-3.5" />}
                  {probe.probe_name}
                </div>
              ))}
            </div>

            {/* Data Preview Tabs */}
            <div className="border border-slate-200 rounded-xl overflow-hidden">
              <div className="flex items-center justify-between bg-slate-50 px-4 py-2.5 border-b border-slate-200">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setPreviewTab('users')}
                    className={`inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-md ${
                      previewTab === 'users' ? 'bg-white text-brand-700 shadow-sm border border-slate-200' : 'text-slate-600'
                    }`}
                  >
                    <Users className="w-3.5 h-3.5" />
                    Normalized Users ({sandboxResult.users.length})
                  </button>
                  <button
                    type="button"
                    onClick={() => setPreviewTab('events')}
                    className={`inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-md ${
                      previewTab === 'events' ? 'bg-white text-brand-700 shadow-sm border border-slate-200' : 'text-slate-600'
                    }`}
                  >
                    <Activity className="w-3.5 h-3.5" />
                    Usage Events ({sandboxResult.usage_events.length})
                  </button>
                  <button
                    type="button"
                    onClick={() => setPreviewTab('logs')}
                    className={`inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-md ${
                      previewTab === 'logs' ? 'bg-white text-brand-700 shadow-sm border border-slate-200' : 'text-slate-600'
                    }`}
                  >
                    <Terminal className="w-3.5 h-3.5" />
                    Redacted Logs ({sandboxResult.redacted_logs.length})
                  </button>
                </div>
                <span className="text-[11px] font-mono text-slate-500">
                  {sandboxResult.execution_time_ms}ms • {sandboxResult.pages_fetched} pages
                </span>
              </div>

              {previewTab === 'users' && (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-xs">
                    <thead className="bg-slate-50 text-slate-600">
                      <tr>
                        <th className="px-4 py-2.5 text-left font-semibold">User</th>
                        <th className="px-4 py-2.5 text-left font-semibold">Email</th>
                        <th className="px-4 py-2.5 text-left font-semibold">Role</th>
                        <th className="px-4 py-2.5 text-left font-semibold">Last Active</th>
                        <th className="px-4 py-2.5 text-right font-semibold">30d Events</th>
                        <th className="px-4 py-2.5 text-left font-semibold">License Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {sandboxResult.users.map((u) => (
                        <tr key={u.external_id} className="hover:bg-slate-50">
                          <td className="px-4 py-2.5 font-medium text-slate-900">{u.full_name}</td>
                          <td className="px-4 py-2.5 font-mono text-slate-600">{u.email}</td>
                          <td className="px-4 py-2.5 capitalize text-slate-700">{u.role}</td>
                          <td className="px-4 py-2.5 font-mono text-slate-500">
                            {u.last_active_at ? u.last_active_at.slice(0, 10) : 'N/A'}
                          </td>
                          <td className="px-4 py-2.5 text-right font-semibold text-slate-800">{u.events_30d}</td>
                          <td className="px-4 py-2.5">
                            <span
                              className={`inline-flex px-2 py-0.5 rounded-full font-semibold ${
                                u.license_status === 'Active'
                                  ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                  : 'bg-amber-50 text-amber-800 border border-amber-200'
                              }`}
                            >
                              {u.license_status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {previewTab === 'events' && (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-xs">
                    <thead className="bg-slate-50 text-slate-600">
                      <tr>
                        <th className="px-4 py-2.5 text-left font-semibold">Resource / Event</th>
                        <th className="px-4 py-2.5 text-left font-semibold">Host Email</th>
                        <th className="px-4 py-2.5 text-left font-semibold">Type</th>
                        <th className="px-4 py-2.5 text-left font-semibold">Timestamp</th>
                        <th className="px-4 py-2.5 text-left font-semibold">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {sandboxResult.usage_events.map((ev) => (
                        <tr key={ev.event_id} className="hover:bg-slate-50">
                          <td className="px-4 py-2.5 font-medium text-slate-900">{ev.resource_name}</td>
                          <td className="px-4 py-2.5 font-mono text-slate-600">{ev.user_email}</td>
                          <td className="px-4 py-2.5 font-mono text-slate-500">{ev.event_type}</td>
                          <td className="px-4 py-2.5 font-mono text-slate-500">{ev.timestamp}</td>
                          <td className="px-4 py-2.5 capitalize text-emerald-700 font-medium">{ev.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {previewTab === 'logs' && (
                <pre className="p-4 bg-slate-950 text-slate-200 text-[11px] font-mono overflow-x-auto max-h-64">
                  {JSON.stringify(sandboxResult.redacted_logs, null, 2)}
                </pre>
              )}
            </div>

            <div className="flex justify-end">
              <button
                type="button"
                onClick={onProceedToPromote}
                className="inline-flex items-center gap-2 bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold px-5 py-2.5 rounded-lg shadow-sm transition"
              >
                Continue to Governance & Promotion
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
