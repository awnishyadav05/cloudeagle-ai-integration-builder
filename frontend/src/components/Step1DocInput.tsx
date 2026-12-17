import { useState } from 'react';
import { BookOpen, FileCode2, Globe, Loader2, Sparkles, AlertCircle, CheckCircle2 } from 'lucide-react';
import type { DocIngestResponse } from '../types/integration';

interface Step1DocInputProps {
  loading: boolean;
  error: string | null;
  ingestedDoc: DocIngestResponse | null;
  onIngestAndPlan: (params: { url?: string; rawText?: string; preset?: string }) => Promise<void>;
}

const CALENDLY_URL = 'https://developer.calendly.com/api-docs/4b402d5ab3edd-calendly-developer';

const SAMPLE_OPENAPI_SNIPPET = `# AcmeCRM REST API v1
Base URL: https://api.acmecrm.io/v1
Authentication: Bearer Token (Authorization: Bearer <token>)
GET /v1/users - List organization users (cursor & limit)
GET /v1/usage_events - List user activity events (cursor & limit)`;

export function Step1DocInput({
  loading,
  error,
  ingestedDoc,
  onIngestAndPlan,
}: Step1DocInputProps) {
  const [inputMode, setInputMode] = useState<'url' | 'raw'>('url');
  const [url, setUrl] = useState<string>(CALENDLY_URL);
  const [rawText, setRawText] = useState<string>(SAMPLE_OPENAPI_SNIPPET);

  const handleCalendlyPreset = async () => {
    setInputMode('url');
    setUrl(CALENDLY_URL);
    await onIngestAndPlan({ url: CALENDLY_URL, preset: 'calendly' });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (inputMode === 'url') {
      await onIngestAndPlan({ url: url.trim() });
    } else {
      await onIngestAndPlan({ rawText: rawText.trim() });
    }
  };

  return (
    <div className="space-y-6">
      {/* Flagship Preset Banner */}
      <div className="bg-gradient-to-r from-indigo-900 via-brand-900 to-slate-900 rounded-xl p-6 text-white shadow-sm border border-indigo-800">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-indigo-200 bg-indigo-800/60 px-2.5 py-1 rounded-full">
              <Sparkles className="w-3.5 h-3.5" />
              Flagship Demo Preset
            </div>
            <h2 className="text-xl font-semibold">Generate a Hardened Calendly API v2 Connector in Seconds</h2>
            <p className="text-sm text-indigo-100 max-w-2xl">
              Automatically discovers OAuth2/PAT auth, <code className="bg-indigo-950/60 px-1.5 py-0.5 rounded text-xs">/organization_memberships</code>,{' '}
              <code className="bg-indigo-950/60 px-1.5 py-0.5 rounded text-xs">/scheduled_events</code>, cursor pagination, and license utilization mapping.
            </p>
          </div>
          <button
            type="button"
            disabled={loading}
            onClick={handleCalendlyPreset}
            className="shrink-0 inline-flex items-center justify-center gap-2 bg-white text-brand-900 hover:bg-indigo-50 font-semibold px-5 py-3 rounded-lg shadow-sm transition disabled:opacity-60"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4 text-brand-600" />}
            Try Calendly API v2 Preset
          </button>
        </div>
      </div>

      {/* Custom Input Card */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
          <div>
            <h3 className="text-base font-semibold text-slate-900">1. Connect SaaS API Documentation</h3>
            <p className="text-sm text-slate-500">
              Provide a public developer docs URL or paste an OpenAPI / Markdown specification.
            </p>
          </div>
          <div className="inline-flex rounded-lg bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => setInputMode('url')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md transition ${
                inputMode === 'url' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Globe className="w-3.5 h-3.5" />
              Docs URL
            </button>
            <button
              type="button"
              onClick={() => setInputMode('raw')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md transition ${
                inputMode === 'raw' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <FileCode2 className="w-3.5 h-3.5" />
              Paste OpenAPI / Markdown
            </button>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {inputMode === 'url' ? (
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">
                SaaS API Documentation URL
              </label>
              <input
                type="url"
                required
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://developer.calendly.com/api-docs/..."
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm font-mono text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-600 focus:border-brand-600"
              />
              <p className="text-xs text-slate-500 mt-1.5">
                SSRF-protected fetcher automatically blocks internal IPs and falls back to verified OpenAPI snapshots when SPAs require JS rendering.
              </p>
            </div>
          ) : (
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">
                OpenAPI JSON / YAML or Markdown API Reference
              </label>
              <textarea
                rows={7}
                required
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-xs font-mono text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-600 focus:border-brand-600"
              />
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-rose-600" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold px-5 py-2.5 rounded-lg shadow-sm transition disabled:opacity-60"
            >
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <BookOpen className="w-4 h-4" />}
              Ingest Docs & Generate Discovery Blueprint
            </button>
          </div>
        </form>
      </div>

      {ingestedDoc && (
        <div className="bg-emerald-50/60 border border-emerald-200 rounded-xl p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-emerald-900 font-semibold text-sm">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              Documentation Ingested: {ingestedDoc.app_name}
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="bg-white border border-emerald-200 text-emerald-800 px-2.5 py-0.5 rounded-full font-medium">
                Mode: {ingestedDoc.source_mode}
              </span>
              <span className="bg-white border border-emerald-200 text-emerald-800 px-2.5 py-0.5 rounded-full font-medium">
                {ingestedDoc.endpoints_discovered} Endpoints Discovered
              </span>
            </div>
          </div>
          <pre className="mt-3 text-xs font-mono text-slate-700 bg-white border border-emerald-100 rounded-lg p-3 overflow-x-auto max-h-36">
            {ingestedDoc.content_excerpt}
          </pre>
        </div>
      )}
    </div>
  );
}
