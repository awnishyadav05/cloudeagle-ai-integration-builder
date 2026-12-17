import { useState } from 'react';
import { CheckCircle2, Lock, Loader2, Rocket, ShieldAlert, ShieldCheck } from 'lucide-react';
import type { ConnectorArtifact, SandboxResult, SecurityAuditReport } from '../types/integration';

interface Step4GovernancePromoteProps {
  connectorId: string;
  appName: string;
  sha256: string;
  riskTier: 'TIER_1_AUTO' | 'TIER_2_MANUAL_APPROVAL';
  auditReport: SecurityAuditReport;
  sandboxResult: SandboxResult | null;
  promotedArtifact: ConnectorArtifact | null;
  promoting: boolean;
  error: string | null;
  onPromote: (params: {
    shadowSyncEnabled: boolean;
    securityReviewerApproved: boolean;
    errorRateThreshold: number;
    maxRuntimeSeconds: number;
  }) => Promise<void>;
  onGoToRegistry: () => void;
}

export function Step4GovernancePromote({
  connectorId,
  appName,
  sha256,
  riskTier,
  auditReport,
  sandboxResult,
  promotedArtifact,
  promoting,
  error,
  onPromote,
  onGoToRegistry,
}: Step4GovernancePromoteProps) {
  const [shadowSync, setShadowSync] = useState(true);
  const [securityApproved, setSecurityApproved] = useState(false);
  const [errorThresholdPct, setErrorThresholdPct] = useState(5);
  const [maxRuntimeSeconds, setMaxRuntimeSeconds] = useState(60);

  const isTier2 = riskTier === 'TIER_2_MANUAL_APPROVAL';
  const canPromote =
    auditReport.passed &&
    Boolean(sandboxResult?.success) &&
    (!isTier2 || securityApproved);

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              4. Governance Gate & Production Promotion: <span className="text-brand-700">{appName}</span>
            </h2>
            <p className="text-sm text-slate-500">
              Pin immutable SHA-256 artifact version, configure Shadow Sync, and set automated runtime Kill-Switch thresholds.
            </p>
          </div>
          <span
            className={`inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1 rounded-full border ${
              isTier2
                ? 'bg-amber-50 text-amber-800 border-amber-200'
                : 'bg-emerald-50 text-emerald-800 border-emerald-200'
            }`}
          >
            {isTier2 ? <ShieldAlert className="w-3.5 h-3.5" /> : <ShieldCheck className="w-3.5 h-3.5" />}
            {isTier2 ? 'Tier 2: Manual Security Review' : 'Tier 1: Self-Service Auto-Promote'}
          </span>
        </div>

        {/* Checklist */}
        <div className="mt-5 grid grid-cols-1 md:grid-cols-3 gap-4 items-stretch">
          <div className="border border-slate-200 rounded-lg p-4 bg-slate-50/50 flex flex-col justify-between">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
              <CheckCircle2 className={`w-4 h-4 ${auditReport.passed ? 'text-emerald-600' : 'text-rose-600'}`} />
              AST Static Security Gate
            </div>
            <p className="text-xs text-slate-600 mt-1">
              {auditReport.passed
                ? 'All SEC-001..SEC-006 checks passed (Risk 0/100).'
                : 'Security audit violations present.'}
            </p>
          </div>

          <div className="border border-slate-200 rounded-lg p-4 bg-slate-50/50">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
              <CheckCircle2 className={`w-4 h-4 ${sandboxResult?.success ? 'text-emerald-600' : 'text-rose-600'}`} />
              Isolated Sandbox Verification
            </div>
            <p className="text-xs text-slate-600 mt-1">
              {sandboxResult?.success
                ? `Verified ${sandboxResult.users.length} users & ${sandboxResult.resilience_probes.length} resilience probes.`
                : 'Run sandbox successfully before promotion.'}
            </p>
          </div>

          <div className="border border-slate-200 rounded-lg p-4 bg-slate-50/50">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
              <Lock className="w-4 h-4 text-brand-600" />
              Immutable SHA-256 Pin
            </div>
            <p className="text-[11px] font-mono text-slate-600 mt-1 truncate" title={sha256}>
              {sha256}
            </p>
            <p className="text-[11px] font-mono text-slate-400 mt-0.5">{connectorId}</p>
          </div>
        </div>

        {/* Shadow Sync & Auto-Pause Rules */}
        <div className="mt-6 grid grid-cols-1 md:grid-cols-2 gap-5">
          <div className="border border-slate-200 rounded-xl p-4 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Rollout Mode</h3>
            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={shadowSync}
                onChange={(e) => setShadowSync(e.target.checked)}
                className="mt-0.5 rounded border-slate-300 text-brand-600"
              />
              <div>
                <div className="text-sm font-medium text-slate-800">
                  Enable Shadow Sync (7-Day Observation Window)
                </div>
                <p className="text-xs text-slate-500">
                  Runs scheduled read-only syncs and collects drift/latency telemetry before triggering automated license reclamation workflows.
                </p>
              </div>
            </label>

            {isTier2 && (
              <label className="flex items-start gap-3 cursor-pointer pt-2 border-t border-slate-100">
                <input
                  type="checkbox"
                  checked={securityApproved}
                  onChange={(e) => setSecurityApproved(e.target.checked)}
                  className="mt-0.5 rounded border-slate-300 text-amber-600"
                />
                <div>
                  <div className="text-sm font-semibold text-amber-900">
                    CloudEagle Security Engineer Sign-Off (Required for Tier 2)
                  </div>
                  <p className="text-xs text-amber-700">
                    Manual code edit or custom domain detected. Confirm Security Engineering has reviewed the diff.
                  </p>
                </div>
              </label>
            )}
          </div>

          <div className="border border-slate-200 rounded-xl p-4 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Automated Kill-Switch Circuit Breakers</h3>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Auto-Pause Error Rate (%)
                </label>
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={errorThresholdPct}
                  onChange={(e) => setErrorThresholdPct(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Max Runtime Cap (seconds)
                </label>
                <input
                  type="number"
                  min={10}
                  max={300}
                  value={maxRuntimeSeconds}
                  onChange={(e) => setMaxRuntimeSeconds(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono"
                />
              </div>
            </div>
            <p className="text-xs text-slate-500">
              If live sync error rate exceeds {errorThresholdPct}% or runtime exceeds {maxRuntimeSeconds}s, the connector is automatically paused.
            </p>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {error}
          </div>
        )}

        {promotedArtifact ? (
          <div className="mt-6 bg-emerald-50 border border-emerald-200 rounded-xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2 text-emerald-900 font-semibold text-sm">
                <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                Connector Promoted to {promotedArtifact.status}
              </div>
              <p className="text-xs text-emerald-800 mt-1">
                Artifact <span className="font-mono">{promotedArtifact.id}</span> pinned at{' '}
                <span className="font-mono">{promotedArtifact.sha256_hash.slice(0, 16)}...</span>
              </p>
            </div>
            <button
              type="button"
              onClick={onGoToRegistry}
              className="inline-flex items-center gap-2 bg-emerald-700 hover:bg-emerald-800 text-white text-sm font-semibold px-4 py-2 rounded-lg"
            >
              Open Connector Registry
            </button>
          </div>
        ) : (
          <div className="mt-6 flex justify-end">
            <button
              type="button"
              disabled={!canPromote || promoting}
              onClick={() =>
                onPromote({
                  shadowSyncEnabled: shadowSync,
                  securityReviewerApproved: securityApproved,
                  errorRateThreshold: errorThresholdPct / 100,
                  maxRuntimeSeconds,
                })
              }
              className="inline-flex items-center gap-2 bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold px-6 py-2.5 rounded-lg shadow-sm transition disabled:opacity-50"
            >
              {promoting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Rocket className="w-4 h-4" />}
              {shadowSync ? 'Promote to Shadow Sync' : 'Promote to Production'}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
