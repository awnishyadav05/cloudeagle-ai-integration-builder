import { ArrowLeft, Code2, KeyRound, Loader2, Network, RefreshCw, ShieldCheck, Wrench } from 'lucide-react';
import type { IntegrationBlueprint } from '../types/integration';

interface Step2BlueprintReviewProps {
  blueprint: IntegrationBlueprint;
  loading: boolean;
  error: string | null;
  simulateSelfHeal: boolean;
  onToggleSimulateSelfHeal: (val: boolean) => void;
  onChangeBlueprint: (updated: IntegrationBlueprint) => void;
  onBack: () => void;
  onApproveAndGenerate: () => Promise<void>;
}

export function Step2BlueprintReview({
  blueprint,
  loading,
  error,
  simulateSelfHeal,
  onToggleSimulateSelfHeal,
  onChangeBlueprint,
  onBack,
  onApproveAndGenerate,
}: Step2BlueprintReviewProps) {
  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-100">
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 bg-brand-50 px-2.5 py-0.5 rounded-full mb-1">
              Human-in-the-Loop Gate
            </div>
            <h2 className="text-lg font-semibold text-slate-900">
              2. Review Integration Discovery Blueprint: <span className="text-brand-700">{blueprint.app_name}</span>
            </h2>
            <p className="text-sm text-slate-500">
              Verify extracted egress domains, read-only endpoints, pagination strategy, and canonical field mappings before generating Python connector code.
            </p>
          </div>
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 px-3 py-1.5 rounded-lg border border-slate-200"
          >
            <ArrowLeft className="w-4 h-4" />
            Change Docs
          </button>
        </div>

        {/* Visual Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5 mt-5 items-stretch">
          {/* Egress & Auth Card */}
          <div className="border border-slate-200 rounded-xl p-5 bg-slate-50/50 flex flex-col justify-between space-y-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
              <KeyRound className="w-4 h-4 text-brand-600" />
              Authentication & Egress Allowlist
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Base URL</label>
              <input
                type="text"
                value={blueprint.base_url}
                onChange={(e) => onChangeBlueprint({ ...blueprint, base_url: e.target.value })}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Allowed Egress Domains (comma-separated)
              </label>
              <input
                type="text"
                value={blueprint.allowed_domains.join(', ')}
                onChange={(e) =>
                  onChangeBlueprint({
                    ...blueprint,
                    allowed_domains: e.target.value.split(',').map((s) => s.trim()).filter(Boolean),
                  })
                }
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-mono"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Auth Scheme</label>
                <input
                  type="text"
                  value={`${blueprint.auth_header_name}: ${blueprint.auth_scheme || 'Key'}`}
                  readOnly
                  className="w-full rounded-lg border border-slate-200 bg-slate-100 px-2.5 py-2 text-[11px] font-mono text-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Auth Type</label>
                <select
                  value={blueprint.auth_type}
                  onChange={(e) =>
                    onChangeBlueprint({
                      ...blueprint,
                      auth_type: e.target.value as IntegrationBlueprint['auth_type'],
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs"
                >
                  <option value="oauth2_or_pat">OAuth2 / PAT</option>
                  <option value="bearer_token">Bearer Token</option>
                  <option value="api_key_header">API Key Header</option>
                </select>
              </div>
            </div>
            <div>
              <span className="block text-xs font-medium text-slate-600 mb-1.5">Required Read-Only Scopes</span>
              <div className="flex flex-wrap gap-1.5">
                {blueprint.required_scopes.map((scope) => (
                  <span
                    key={scope}
                    className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-mono bg-indigo-50 text-indigo-800 border border-indigo-200"
                  >
                    {scope}
                  </span>
                ))}
              </div>
            </div>
          </div>

          {/* Endpoints & Pagination Card */}
          <div className="border border-slate-200 rounded-xl p-5 bg-slate-50/50 flex flex-col justify-between space-y-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
              <Network className="w-4 h-4 text-brand-600" />
              Endpoints & Pagination Guardrails
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Users Inventory Endpoint (GET)
              </label>
              <input
                type="text"
                value={blueprint.users_endpoint}
                onChange={(e) => onChangeBlueprint({ ...blueprint, users_endpoint: e.target.value })}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Usage / Activity Endpoint (GET)
              </label>
              <input
                type="text"
                value={blueprint.usage_endpoint}
                onChange={(e) => onChangeBlueprint({ ...blueprint, usage_endpoint: e.target.value })}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-mono"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Pagination Strategy</label>
                <select
                  value={blueprint.pagination_strategy}
                  onChange={(e) =>
                    onChangeBlueprint({
                      ...blueprint,
                      pagination_strategy: e.target.value as IntegrationBlueprint['pagination_strategy'],
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs"
                >
                  <option value="cursor_page_token">Cursor (page_token)</option>
                  <option value="next_link">Next Link URL</option>
                  <option value="offset_limit">Offset / Limit</option>
                  <option value="none">Single Page</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Cursor / Page Param</label>
                <input
                  type="text"
                  value={blueprint.pagination_param}
                  onChange={(e) => onChangeBlueprint({ ...blueprint, pagination_param: e.target.value })}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-mono"
                />
              </div>
            </div>
            <div>
              <span className="block text-xs font-medium text-slate-600 mb-1">Rate Limit Handling</span>
              <div className="text-xs text-slate-700 bg-white border border-slate-200 rounded-lg px-3 py-2">
                {blueprint.rate_limit_strategy}
              </div>
            </div>
          </div>
        </div>

        {/* Canonical Field Mappings */}
        <div className="mt-5 border border-slate-200 rounded-xl p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-800 mb-3">
            <Wrench className="w-4 h-4 text-brand-600" />
            Canonical Data Model Mappings
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {Object.entries(blueprint.field_mappings).map(([canonicalField, sourcePath]) => (
              <div
                key={canonicalField}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-1.5 bg-slate-50 border border-slate-200 rounded-lg px-3.5 py-2.5 text-xs"
              >
                <span className="font-semibold text-slate-800 font-mono shrink-0">{canonicalField}</span>
                <span className="text-slate-600 font-mono break-all sm:text-right">
                  {sourcePath}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Self-Healing Simulation Toggle + Action */}
        <div className="mt-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-4 border-t border-slate-100">
          <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={simulateSelfHeal}
              onChange={(e) => onToggleSimulateSelfHeal(e.target.checked)}
              className="rounded border-slate-300 text-brand-600 focus:ring-brand-600"
            />
            <span className="inline-flex items-center gap-1.5">
              <RefreshCw className="w-3.5 h-3.5 text-amber-600 shrink-0" />
              Demonstrate 3-Attempt AST Self-Healing (Broken Attempt #1)
            </span>
          </label>

          <button
            type="button"
            disabled={loading}
            onClick={onApproveAndGenerate}
            className="shrink-0 whitespace-nowrap inline-flex items-center justify-center gap-2 bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold px-5 py-2.5 rounded-lg shadow-sm transition disabled:opacity-60"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Code2 className="w-4 h-4" />}
            Approve & Generate Connector
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {error}
          </div>
        )}

        <div className="mt-4 flex items-center gap-2 text-xs text-slate-500">
          <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
          Generated code is strictly constrained to subclass CloudEagle's hardened BaseConnector SDK and automatically audited via Python AST before execution.
        </div>
      </div>
    </div>
  );
}
