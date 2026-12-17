import type {
  AuditCodeResponse,
  ConnectorArtifact,
  DocIngestRequest,
  DocIngestResponse,
  GenerateCodeResponse,
  HealthResponse,
  IntegrationBlueprint,
  SandboxResult,
} from '../types/integration';

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? '';

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const apiClient = {
  health(): Promise<HealthResponse> {
    return requestJson<HealthResponse>('/api/health');
  },

  ingestDocs(payload: DocIngestRequest): Promise<DocIngestResponse> {
    return requestJson<DocIngestResponse>('/api/integrations/ingest', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  createBlueprint(payload: {
    app_name: string;
    source_url: string | null;
    doc_text: string;
  }): Promise<IntegrationBlueprint> {
    return requestJson<IntegrationBlueprint>('/api/integrations/blueprint', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  generateCode(payload: {
    blueprint: IntegrationBlueprint;
    simulate_broken_first_attempt?: boolean;
  }): Promise<GenerateCodeResponse> {
    return requestJson<GenerateCodeResponse>('/api/integrations/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  auditCode(payload: {
    code: string;
    connector_id?: string | null;
    manual_edit?: boolean;
  }): Promise<AuditCodeResponse> {
    return requestJson<AuditCodeResponse>('/api/integrations/audit', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  runSandbox(payload: {
    connector_id?: string | null;
    code?: string | null;
    blueprint?: IntegrationBlueprint | null;
    mode: 'mock' | 'live_dry_run';
    api_token?: string | null;
    max_pages?: number;
    max_records?: number;
  }): Promise<SandboxResult> {
    return requestJson<SandboxResult>('/api/integrations/sandbox/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  promoteConnector(payload: {
    connector_id: string;
    shadow_sync_enabled: boolean;
    security_reviewer_approved: boolean;
    auto_pause_error_rate_threshold: number;
    auto_pause_max_runtime_seconds: number;
  }): Promise<ConnectorArtifact> {
    return requestJson<ConnectorArtifact>('/api/integrations/promote', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  toggleKillSwitch(
    connectorId: string,
    payload: { active: boolean; reason: string }
  ): Promise<ConnectorArtifact> {
    return requestJson<ConnectorArtifact>(
      `/api/integrations/${encodeURIComponent(connectorId)}/kill-switch`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  },

  listRegistry(): Promise<ConnectorArtifact[]> {
    return requestJson<ConnectorArtifact[]>('/api/integrations/registry');
  },
};
