import { useState } from 'react';
import { Activity, PauseCircle, PlayCircle, RefreshCw, ShieldCheck } from 'lucide-react';
import type { ConnectorArtifact } from '../types/integration';

interface ConnectorRegistryProps {
  connectors: ConnectorArtifact[];
  loading: boolean;
  onRefresh: () => Promise<void>;
  onToggleKillSwitch: (connectorId: string, active: boolean, reason: string) => Promise<void>;
}

const STATUS_BADGES: Record<ConnectorArtifact['status'], string> = {
  SANDBOX: 'bg-slate-100 text-slate-700 border-slate-200',
  SHADOW_SYNC: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  PRODUCTION: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  PAUSED: 'bg-rose-50 text-rose-800 border-rose-200',
};

export function ConnectorRegistry({
  connectors,
  loading,
  onRefresh,
  onToggleKillSwitch,
}: ConnectorRegistryProps) {
  const [busyId, setBusyId] = useState<string | null>(null);

  const handleToggle = async (art: ConnectorArtifact) => {
    setBusyId(art.id);
    try {
      const willPause = art.status !== 'PAUSED';
      await onToggleKillSwitch(
        art.id,
        willPause,
        willPause ? 'Operator Emergency Kill-Switch activated from Registry' : 'Resumed after operator verification'
      );
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
      <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Connector Registry & Production Ops</h2>
          <p className="text-sm text-slate-500">
            Version-pinned artifacts with real-time sync health and instant emergency Kill-Switch controls.
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 px-3.5 py-2 rounded-lg transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-xs text-slate-600 uppercase">
            <tr>
              <th className="px-6 py-3 text-left font-semibold">Connector / SHA-256</th>
              <th className="px-6 py-3 text-left font-semibold">Status</th>
              <th className="px-6 py-3 text-left font-semibold">Risk Tier</th>
              <th className="px-6 py-3 text-left font-semibold">Sync Telemetry</th>
              <th className="px-6 py-3 text-right font-semibold">Kill-Switch</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {connectors.map((art) => {
              const isPaused = art.status === 'PAUSED';
              const canKillSwitch = art.status !== 'SANDBOX';
              return (
                <tr key={art.id} className="hover:bg-slate-50/70">
                  <td className="px-6 py-4">
                    <div className="font-semibold text-slate-900">{art.app_name}</div>
                    <div className="text-xs font-mono text-slate-500">
                      {art.version} • {art.sha256_hash.slice(0, 14)}...
                    </div>
                    {art.kill_switch_reason && (
                      <div className="text-xs text-rose-700 mt-1">{art.kill_switch_reason}</div>
                    )}
                  </td>
                  <td className="px-6 py-4">
                    <span
                      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${STATUS_BADGES[art.status]}`}
                    >
                      {art.status}
                    </span>
                  </td>
                  <td className="px-6 py-4">
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-700">
                      <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                      {art.risk_tier === 'TIER_1_AUTO' ? 'Tier 1 Auto' : 'Tier 2 Review'}
                    </span>
                  </td>
                  <td className="px-6 py-4 text-xs text-slate-600">
                    <div className="flex items-center gap-3">
                      <span className="inline-flex items-center gap-1">
                        <Activity className="w-3.5 h-3.5 text-brand-600" />
                        {art.sync_metrics.users_synced ?? 0} users
                      </span>
                      <span className="text-amber-700 font-medium">
                        {art.sync_metrics.idle_licenses ?? 0} idle
                      </span>
                      <span className="font-mono text-slate-500">
                        {((art.sync_metrics.error_rate ?? 0) * 100).toFixed(1)}% err
                      </span>
                    </div>
                  </td>
                  <td className="px-6 py-4 text-right">
                    {canKillSwitch ? (
                      <button
                        type="button"
                        disabled={busyId === art.id}
                        onClick={() => handleToggle(art)}
                        className={`inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-lg transition ${
                          isPaused
                            ? 'bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200'
                            : 'bg-rose-600 hover:bg-rose-700 text-white shadow-sm'
                        }`}
                      >
                        {isPaused ? (
                          <>
                            <PlayCircle className="w-3.5 h-3.5" /> Resume
                          </>
                        ) : (
                          <>
                            <PauseCircle className="w-3.5 h-3.5" /> Emergency Pause
                          </>
                        )}
                      </button>
                    ) : (
                      <span className="text-xs text-slate-400">Promote first</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
