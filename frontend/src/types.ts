export interface SourceCitation {
  document: string;
  location: string;
  excerpt: string;
}

export interface ConfidenceMeta {
  score: number;
  rationale: string;
  requires_human_review: boolean;
  handoff_reason?: string | null;
}

export interface SpecialistResult {
  specialist_name: string;
  status: string;
  summary: string;
  structured_data: Record<string, any>;
  sources: SourceCitation[];
  confidence: ConfidenceMeta;
  model_used: string;
  latency_ms: number;
  estimated_cost_usd: number;
}

export interface ConflictRecord {
  conflict_id: string;
  severity: 'HIGH' | 'MEDIUM' | 'LOW' | string;
  title: string;
  specialists_involved: string[];
  disagreement_summary: string;
  resolution: string;
  recommended_vendor_or_action: string;
  sources: SourceCitation[];
}

export interface ApprovalRequest {
  approval_id: string;
  job_id: string;
  step_id: string;
  action_type: 'SEND_EMAIL' | 'RELEASE_PO' | string;
  irreversible: boolean;
  idempotency_key: string;
  title: string;
  recipient_or_target: string;
  financial_impact_usd: number;
  approver_name: string;
  approver_role: string;
  payload: Record<string, any>;
  rationale: string;
  sources: SourceCitation[];
  confidence: ConfidenceMeta;
  status: 'pending' | 'approved' | 'rejected' | 'delegated';
  decision_note?: string | null;
  created_at: string;
  decided_at?: string | null;
}

export interface PlanStep {
  step_id: string;
  order: number;
  title: string;
  description: string;
  specialist: string;
  irreversible: boolean;
  idempotency_key: string;
  status: string;
  started_at?: string | null;
  completed_at?: string | null;
  output?: Record<string, any> | null;
  sources: SourceCitation[];
  confidence?: ConfidenceMeta | null;
  retry_count: number;
  error?: string | null;
}

export interface AuditLogEntry {
  log_id: string;
  job_id: string;
  timestamp: string;
  sim_day: number;
  actor: string;
  action: string;
  detail: string;
  idempotency_key?: string | null;
  deduplicated: boolean;
}

export interface SimulationEvent {
  event_id: string;
  job_id: string;
  sim_day: number;
  event_type: string;
  title: string;
  description: string;
  payload: Record<string, any>;
  applied_at: string;
}

export interface TelemetrySummary {
  primary_model: string;
  llm_mode: string;
  total_latency_ms: number;
  total_estimated_cost_usd: number;
  specialist_calls: number;
  idempotent_skips: number;
  recoveries_completed: number;
}

export interface JobRecord {
  job_id: string;
  prompt: string;
  job_type: string;
  project_name: string;
  status: string;
  sim_day: number;
  sim_date: string;
  created_at: string;
  updated_at: string;
  plan: PlanStep[];
  specialist_results: Record<string, SpecialistResult>;
  conflicts: ConflictRecord[];
  approvals: ApprovalRequest[];
  events: SimulationEvent[];
  final_report?: Record<string, any> | null;
  overall_confidence?: ConfidenceMeta | null;
  telemetry: TelemetrySummary;
  checkpoint_version: number;
}

export interface PresetScenario {
  id: string;
  track_ref: string;
  label: string;
  prompt: string;
  inject_transient_failure: boolean;
}

export interface JobEnvelope {
  job: JobRecord;
  audit_logs: AuditLogEntry[];
  sent_emails: any[];
  issued_pos: any[];
}

export interface DocumentPreview {
  path: string;
  lines: { line: number; text: string }[];
  raw: string;
}
