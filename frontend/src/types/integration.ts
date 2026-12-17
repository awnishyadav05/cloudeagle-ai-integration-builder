export interface CanonicalUser {
  external_id: string;
  email: string;
  full_name: string;
  role: string;
  status: 'active' | 'inactive' | 'invited' | 'suspended';
  last_active_at: string | null;
  events_30d: number;
  license_status: 'Active' | 'Idle / Reclaimable';
  raw_metadata: Record<string, unknown>;
}

export interface CanonicalUsageEvent {
  event_id: string;
  user_email: string;
  event_type: string;
  timestamp: string;
  resource_name: string;
  duration_minutes: number | null;
  status: string;
}

export interface DocIngestRequest {
  url?: string | null;
  raw_text?: string | null;
  preset?: string | null;
}

export interface DocIngestResponse {
  app_name: string;
  source_url: string | null;
  source_mode: 'live_fetch' | 'cached_openapi_snapshot' | 'raw_text_input';
  detected_format: string;
  endpoints_discovered: number;
  content_excerpt: string;
  full_text: string;
}

export interface IntegrationBlueprint {
  app_name: string;
  base_url: string;
  allowed_domains: string[];
  auth_type: 'oauth2_or_pat' | 'bearer_token' | 'api_key_header';
  auth_header_name: string;
  auth_scheme: string;
  required_scopes: string[];
  users_endpoint: string;
  usage_endpoint: string;
  current_user_endpoint: string | null;
  pagination_strategy: 'cursor_page_token' | 'next_link' | 'offset_limit' | 'none';
  pagination_param: string;
  page_size_param: string;
  rate_limit_strategy: string;
  field_mappings: Record<string, string>;
  notes: string[];
}

export interface AstFinding {
  rule_id: string;
  severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
  line: number;
  message: string;
  snippet: string | null;
}

export interface SecurityAuditReport {
  passed: boolean;
  risk_score: number;
  findings: AstFinding[];
  checks_summary: Record<string, boolean>;
  detected_methods: string[];
  subclass_verified: boolean;
}

export interface GenerationAttempt {
  attempt_number: number;
  status: 'passed' | 'repaired' | 'failed';
  audit_passed: boolean;
  violations: string[];
  timestamp: string;
}

export interface GenerateCodeResponse {
  connector_id: string;
  app_name: string;
  class_name: string;
  code: string;
  sha256_hash: string;
  generation_engine: 'gemini_llm' | 'deterministic_fallback';
  model_used: string;
  attempts: GenerationAttempt[];
  audit_report: SecurityAuditReport;
}

export interface AuditCodeResponse {
  sha256_hash: string;
  audit_report: SecurityAuditReport;
  risk_tier: 'TIER_1_AUTO' | 'TIER_2_MANUAL_APPROVAL';
}

export interface ResilienceProbeResult {
  probe_name: string;
  passed: boolean;
  detail: string;
}

export interface SandboxResult {
  success: boolean;
  mode: 'mock' | 'live_dry_run';
  execution_time_ms: number;
  pages_fetched: number;
  retries_triggered: number;
  users: CanonicalUser[];
  usage_events: CanonicalUsageEvent[];
  resilience_probes: ResilienceProbeResult[];
  redacted_logs: Array<Record<string, unknown>>;
  error_message: string | null;
  summary: Record<string, number>;
}

export interface ConnectorArtifact {
  id: string;
  app_name: string;
  version: string;
  sha256_hash: string;
  status: 'SANDBOX' | 'SHADOW_SYNC' | 'PRODUCTION' | 'PAUSED';
  risk_tier: 'TIER_1_AUTO' | 'TIER_2_MANUAL_APPROVAL';
  shadow_sync_enabled: boolean;
  manual_edit_detected: boolean;
  blueprint: IntegrationBlueprint;
  code: string;
  audit_report: SecurityAuditReport;
  last_sandbox_result: SandboxResult | null;
  auto_pause_error_rate_threshold: number;
  auto_pause_max_runtime_seconds: number;
  sync_metrics: Record<string, number>;
  created_at: string;
  updated_at: string;
  promoted_at: string | null;
  kill_switch_reason: string | null;
}

export interface HealthResponse {
  status: string;
  service: string;
  llm_configured: boolean;
  llm_model: string;
}
