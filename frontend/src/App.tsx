import { useCallback, useEffect, useState } from 'react';
import { Boxes, Check, Layers, Shield, Sparkles } from 'lucide-react';
import { apiClient } from './api/client';
import { ConnectorRegistry } from './components/ConnectorRegistry';
import { SafeguardsDocsView } from './components/SafeguardsDocsView';
import { Step1DocInput } from './components/Step1DocInput';
import { Step2BlueprintReview } from './components/Step2BlueprintReview';
import { Step3CodeAndSandbox } from './components/Step3CodeAndSandbox';
import { Step4GovernancePromote } from './components/Step4GovernancePromote';
import type {
  ConnectorArtifact,
  DocIngestResponse,
  GenerateCodeResponse,
  HealthResponse,
  IntegrationBlueprint,
  SandboxResult,
  SecurityAuditReport,
} from './types/integration';

type TopTab = 'builder' | 'registry' | 'architecture';

const WIZARD_STEPS = [
  { num: 1, title: 'Connect Docs' },
  { num: 2, title: 'Review Blueprint' },
  { num: 3, title: 'Code, Audit & Sandbox' },
  { num: 4, title: 'Governance & Promote' },
] as const;

export default function App() {
  const [activeTab, setActiveTab] = useState<TopTab>('builder');
  const [wizardStep, setWizardStep] = useState<1 | 2 | 3 | 4>(1);
  const [health, setHealth] = useState<HealthResponse | null>(null);

  // Builder state
  const [ingesting, setIngesting] = useState(false);
  const [ingestError, setIngestError] = useState<string | null>(null);
  const [ingestedDoc, setIngestedDoc] = useState<DocIngestResponse | null>(null);

  const [blueprint, setBlueprint] = useState<IntegrationBlueprint | null>(null);
  const [simulateSelfHeal, setSimulateSelfHeal] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [generateError, setGenerateError] = useState<string | null>(null);

  const [generated, setGenerated] = useState<GenerateCodeResponse | null>(null);
  const [code, setCode] = useState('');
  const [sha256, setSha256] = useState('');
  const [auditReport, setAuditReport] = useState<SecurityAuditReport | null>(null);
  const [riskTier, setRiskTier] = useState<'TIER_1_AUTO' | 'TIER_2_MANUAL_APPROVAL'>('TIER_1_AUTO');

  const [auditing, setAuditing] = useState(false);
  const [runningSandbox, setRunningSandbox] = useState(false);
  const [sandboxError, setSandboxError] = useState<string | null>(null);
  const [sandboxResult, setSandboxResult] = useState<SandboxResult | null>(null);

  const [promoting, setPromoting] = useState(false);
  const [promoteError, setPromoteError] = useState<string | null>(null);
  const [promotedArtifact, setPromotedArtifact] = useState<ConnectorArtifact | null>(null);

  // Registry state
  const [registry, setRegistry] = useState<ConnectorArtifact[]>([]);
  const [loadingRegistry, setLoadingRegistry] = useState(false);

  const refreshRegistry = useCallback(async () => {
    setLoadingRegistry(true);
    try {
      const list = await apiClient.listRegistry();
      setRegistry(list);
    } catch {
      // ignore initial offline error if backend starting
    } finally {
      setLoadingRegistry(false);
    }
  }, []);

  useEffect(() => {
    apiClient.health().then(setHealth).catch(() => setHealth(null));
    void refreshRegistry();
  }, [refreshRegistry]);

  const handleIngestAndPlan = async (params: { url?: string; rawText?: string; preset?: string }) => {
    setIngesting(true);
    setIngestError(null);
    try {
      const doc = await apiClient.ingestDocs({
        url: params.url ?? null,
        raw_text: params.rawText ?? null,
        preset: params.preset ?? null,
      });
      setIngestedDoc(doc);

      const bp = await apiClient.createBlueprint({
        app_name: doc.app_name,
        source_url: doc.source_url,
        doc_text: doc.full_text,
      });
      setBlueprint(bp);
      setGenerated(null);
      setSandboxResult(null);
      setPromotedArtifact(null);
      setWizardStep(2);
    } catch (err) {
      setIngestError(err instanceof Error ? err.message : 'Failed to ingest documentation');
    } finally {
      setIngesting(false);
    }
  };

  const handleApproveAndGenerate = async () => {
    if (!blueprint) return;
    setGenerating(true);
    setGenerateError(null);
    try {
      const res = await apiClient.generateCode({
        blueprint,
        simulate_broken_first_attempt: simulateSelfHeal,
      });
      setGenerated(res);
      setCode(res.code);
      setSha256(res.sha256_hash);
      setAuditReport(res.audit_report);
      setSandboxResult(null);
      setPromotedArtifact(null);
      setWizardStep(3);
      const list = await apiClient.listRegistry();
      setRegistry(list);
      const registered = list.find((c) => c.id === res.connector_id);
      setRiskTier(registered ? registered.risk_tier : 'TIER_1_AUTO');
    } catch (err) {
      setGenerateError(err instanceof Error ? err.message : 'Code generation failed');
    } finally {
      setGenerating(false);
    }
  };

  const handleReAudit = async () => {
    if (!generated) return;
    setAuditing(true);
    setSandboxError(null);
    try {
      const res = await apiClient.auditCode({
        connector_id: generated.connector_id,
        code,
        manual_edit: true,
      });
      setSha256(res.sha256_hash);
      setAuditReport(res.audit_report);
      setRiskTier(res.risk_tier);
      setSandboxResult(null);
      void refreshRegistry();
    } catch (err) {
      setSandboxError(err instanceof Error ? err.message : 'Audit failed');
    } finally {
      setAuditing(false);
    }
  };

  const handleRunSandbox = async (mode: 'mock' | 'live_dry_run', apiToken?: string) => {
    if (!generated || !blueprint) return;
    setRunningSandbox(true);
    setSandboxError(null);
    try {
      const res = await apiClient.runSandbox({
        connector_id: generated.connector_id,
        mode,
        api_token: apiToken || null,
        max_pages: 2,
        max_records: 25,
      });
      setSandboxResult(res);
      void refreshRegistry();
    } catch (err) {
      setSandboxError(err instanceof Error ? err.message : 'Sandbox run failed');
    } finally {
      setRunningSandbox(false);
    }
  };

  const handlePromote = async (params: {
    shadowSyncEnabled: boolean;
    securityReviewerApproved: boolean;
    errorRateThreshold: number;
    maxRuntimeSeconds: number;
  }) => {
    if (!generated) return;
    setPromoting(true);
    setPromoteError(null);
    try {
      const artifact = await apiClient.promoteConnector({
        connector_id: generated.connector_id,
        shadow_sync_enabled: params.shadowSyncEnabled,
        security_reviewer_approved: params.securityReviewerApproved,
        auto_pause_error_rate_threshold: params.errorRateThreshold,
        auto_pause_max_runtime_seconds: params.maxRuntimeSeconds,
      });
      setPromotedArtifact(artifact);
      await refreshRegistry();
    } catch (err) {
      setPromoteError(err instanceof Error ? err.message : 'Promotion blocked');
    } finally {
      setPromoting(false);
    }
  };

  const handleToggleKillSwitch = async (connectorId: string, active: boolean, reason: string) => {
    await apiClient.toggleKillSwitch(connectorId, { active, reason });
    await refreshRegistry();
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      {/* Top Enterprise Navbar */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-brand-900 text-white flex items-center justify-center shadow-sm">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-900">
                CloudEagle <span className="text-brand-600">Integration Builder</span>
              </div>
              <div className="text-[11px] text-slate-500">AI-Synthesized Hardened SaaS Connectors</div>
            </div>
          </div>

          <nav className="flex items-center gap-1 bg-slate-100 p-1 rounded-lg">
            <button
              type="button"
              onClick={() => setActiveTab('builder')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold whitespace-nowrap transition ${
                activeTab === 'builder' ? 'bg-white text-brand-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Layers className="w-3.5 h-3.5" />
              Builder Wizard
            </button>
            <button
              type="button"
              onClick={() => {
                setActiveTab('registry');
                void refreshRegistry();
              }}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold whitespace-nowrap transition ${
                activeTab === 'registry' ? 'bg-white text-brand-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Boxes className="w-3.5 h-3.5" />
              Registry ({registry.length})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('architecture')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold whitespace-nowrap transition ${
                activeTab === 'architecture' ? 'bg-white text-brand-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Shield className="w-3.5 h-3.5" />
              Safeguards & AI Architecture
            </button>
          </nav>

          <div className="hidden lg:flex items-center gap-2 text-xs shrink-0">
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full font-medium border ${
                health?.status === 'ok'
                  ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                  : 'bg-rose-50 text-rose-800 border-rose-200'
              }`}
            >
              <span className={`w-2 h-2 rounded-full ${health?.status === 'ok' ? 'bg-emerald-500' : 'bg-rose-500'}`} />
              {health?.status === 'ok'
                ? health.llm_configured
                  ? `LLM: ${health.llm_model}`
                  : 'Engine: Deterministic Fallback'
                : 'Backend Offline'}
            </span>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-7">
        {activeTab === 'builder' && (
          <div className="space-y-6">
            {/* Stepper */}
            <div className="bg-white border border-slate-200 rounded-xl px-4 py-3 shadow-sm">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {WIZARD_STEPS.map((s) => {
                  const completed = wizardStep > s.num;
                  const current = wizardStep === s.num;
                  const unlocked =
                    s.num === 1 ||
                    (s.num === 2 && Boolean(blueprint)) ||
                    (s.num === 3 && Boolean(generated)) ||
                    (s.num === 4 && Boolean(sandboxResult?.success));
                  return (
                    <button
                      key={s.num}
                      type="button"
                      disabled={!unlocked}
                      onClick={() => unlocked && setWizardStep(s.num)}
                      className={`flex items-center gap-2.5 px-3.5 py-2.5 rounded-lg text-left transition ${
                        current
                          ? 'bg-brand-50 border border-brand-200 text-brand-900 shadow-sm'
                          : completed
                            ? 'bg-emerald-50/60 border border-emerald-200 text-emerald-900 hover:bg-emerald-50'
                            : 'bg-slate-50 border border-slate-100 text-slate-400 cursor-not-allowed'
                      }`}
                    >
                      <span
                        className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
                          current
                            ? 'bg-brand-600 text-white'
                            : completed
                              ? 'bg-emerald-600 text-white'
                              : 'bg-slate-200 text-slate-600'
                        }`}
                      >
                        {completed ? <Check className="w-3.5 h-3.5" /> : s.num}
                      </span>
                      <span className="text-xs font-semibold truncate">{s.title}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            {wizardStep === 1 && (
              <Step1DocInput
                loading={ingesting}
                error={ingestError}
                ingestedDoc={ingestedDoc}
                onIngestAndPlan={handleIngestAndPlan}
              />
            )}

            {wizardStep === 2 && blueprint && (
              <Step2BlueprintReview
                blueprint={blueprint}
                loading={generating}
                error={generateError}
                simulateSelfHeal={simulateSelfHeal}
                onToggleSimulateSelfHeal={setSimulateSelfHeal}
                onChangeBlueprint={setBlueprint}
                onBack={() => setWizardStep(1)}
                onApproveAndGenerate={handleApproveAndGenerate}
              />
            )}

            {wizardStep === 3 && generated && blueprint && auditReport && (
              <Step3CodeAndSandbox
                generated={generated}
                blueprint={blueprint}
                code={code}
                sha256={sha256}
                auditReport={auditReport}
                sandboxResult={sandboxResult}
                auditing={auditing}
                runningSandbox={runningSandbox}
                sandboxError={sandboxError}
                onChangeCode={setCode}
                onReAudit={handleReAudit}
                onRunSandbox={handleRunSandbox}
                onProceedToPromote={() => setWizardStep(4)}
              />
            )}

            {wizardStep === 4 && generated && auditReport && (
              <Step4GovernancePromote
                connectorId={generated.connector_id}
                appName={generated.app_name}
                sha256={sha256}
                riskTier={riskTier}
                auditReport={auditReport}
                sandboxResult={sandboxResult}
                promotedArtifact={promotedArtifact}
                promoting={promoting}
                error={promoteError}
                onPromote={handlePromote}
                onGoToRegistry={() => setActiveTab('registry')}
              />
            )}
          </div>
        )}

        {activeTab === 'registry' && (
          <ConnectorRegistry
            connectors={registry}
            loading={loadingRegistry}
            onRefresh={refreshRegistry}
            onToggleKillSwitch={handleToggleKillSwitch}
          />
        )}

        {activeTab === 'architecture' && <SafeguardsDocsView />}
      </main>
    </div>
  );
}
