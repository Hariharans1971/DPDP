export interface ComponentHealth {
  status: "healthy" | "unhealthy" | "disabled";
  latency_ms: number;
  details: string;
}

export interface HealthCheckResponse {
  status: "ok" | "degraded" | "error";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  components: Record<string, ComponentHealth>;
}

export interface ApiResponse<T = unknown> {
  success: boolean;
  message?: string;
  data?: T;
  error?: {
    message: string;
    type: string;
    details?: Record<string, unknown>;
  };
}

export interface NavItem {
  title: string;
  href: string;
  disabled?: boolean;
  external?: boolean;
  icon?: string;
}

export type ReadinessColorBand = "GREEN" | "YELLOW" | "ORANGE" | "RED";
export type CategoryStatus = "PASS" | "WARNING" | "GAP";
export type FindingSeverity = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
export type FindingStatus = "OPEN" | "IN_PROGRESS" | "RESOLVED" | "ACCEPTED_RISK";
export type FindingCategory =
  | "CONSENT"
  | "RETENTION"
  | "ACCESS_CONTROL"
  | "PRIVACY_NOTICE"
  | "BREACH_RESPONSE"
  | "DATA_SUBJECT_REQUEST"
  | "THIRD_PARTY_PROCESSING";

export type TaskStatus = "TODO" | "IN_PROGRESS" | "DONE" | "BLOCKED";
export type TaskPriority = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export type DocumentType =
  | "PRIVACY_NOTICE"
  | "CONSENT_TEXT"
  | "RETENTION_POLICY"
  | "BREACH_RESPONSE_CHECKLIST"
  | "DATA_PROCESSING_REGISTER"
  | "DATA_SUBJECT_REQUEST_WORKFLOW";

export type DocumentLanguage = "EN" | "TA";
export type DocumentStatus = "DRAFT" | "REVIEW" | "APPROVED";
export type DocumentExportFormat = "markdown" | "html" | "pdf";

export interface ThirdPartyProcessorInput {
  name: string;
  purpose: string;
  data_shared?: string;
  location?: string;
  dpa_signed?: boolean;
}

export interface CategoryRetentionSchedule {
  category: string;
  period: string;
  action?: string;
}

export interface RetentionSettingsInput {
  default_period?: string;
  deletion_method?: string;
  review_cycle?: string;
  category_schedules?: CategoryRetentionSchedule[];
}

export interface GenerateDocumentPayload {
  document_type: DocumentType;
  language: DocumentLanguage;
  title?: string;
  purposes?: string[];
  third_party_processors?: ThirdPartyProcessorInput[];
  retention_settings?: RetentionSettingsInput;
  grievance_officer_name?: string;
  grievance_officer_email?: string;
  created_by?: string;
}

export interface UpdateDocumentPayload {
  title?: string;
  content?: string;
  language?: DocumentLanguage;
  status?: DocumentStatus;
  change_summary?: string;
  regenerate_on_language_change?: boolean;
  updated_by?: string;
}

export interface DocumentVersionRecord {
  id: string;
  document_id: string;
  company_id: string;
  version_number: number;
  language: DocumentLanguage;
  title: string;
  content: string;
  status: DocumentStatus;
  change_summary?: string | null;
  created_by?: string | null;
  created_at: string;
}

export interface DocumentRecord {
  id: string;
  company_id: string;
  type: DocumentType;
  language: DocumentLanguage;
  title: string;
  content: string;
  status: DocumentStatus;
  current_version: number;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  disclaimer: string;
  is_legal_advice: boolean;
  created_by?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentDetailRecord extends DocumentRecord {
  generation_inputs?: Record<string, unknown> | null;
  versions: DocumentVersionRecord[];
}

export type ConsentType = "MARKETING" | "ANALYTICS" | "COOKIES" | "DATA_PROCESSING";
export type ConsentStatus = "GRANTED" | "WITHDRAWN" | "EXPIRED";
export type ConsentSource = "WEB_FORM" | "APP" | "WHATSAPP" | "OFFLINE";

export type DataSubjectRequestType =
  | "ACCESS"
  | "CORRECTION"
  | "ERASURE"
  | "GRIEVANCE"
  | "PORTABILITY";
export type DataSubjectRequestStatus =
  | "RECEIVED"
  | "IN_REVIEW"
  | "AWAITING_INFO"
  | "COMPLETED"
  | "REJECTED";

export type BreachSeverity = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
export type BreachStatus = "OPEN" | "INVESTIGATING" | "CONTAINED" | "RESOLVED";
export type ReminderLevel = "NONE" | "UPCOMING" | "OVERDUE";

export interface ConsentRecord {
  id: string;
  company_id: string;
  data_subject_name: string;
  data_subject_email?: string | null;
  data_subject_phone?: string | null;
  consent_type: ConsentType;
  consent_status: ConsentStatus;
  consent_text_version: string;
  captured_at: string;
  withdrawn_at?: string | null;
  expires_at?: string | null;
  source: ConsentSource;
  evidence_url?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DataSubjectRequestRecord {
  id: string;
  company_id: string;
  request_type: DataSubjectRequestType;
  requester_name: string;
  requester_email: string;
  status: DataSubjectRequestStatus;
  received_at: string;
  due_date: string;
  completed_at?: string | null;
  assigned_to?: string | null;
  notes?: string | null;
  resolution_summary?: string | null;
  is_overdue: boolean;
  days_until_due: number;
  reminder_level: ReminderLevel;
  created_at: string;
  updated_at: string;
}

export interface BreachIncidentRecord {
  id: string;
  company_id: string;
  title: string;
  description: string;
  detected_at: string;
  reported_at?: string | null;
  affected_data_categories: string[];
  affected_data_subject_count: number;
  severity: BreachSeverity;
  status: BreachStatus;
  actions_taken?: string | null;
  notifications_sent: number;
  created_by?: string | null;
  reporting_deadline_at: string;
  reminder_level: ReminderLevel;
  created_at: string;
  updated_at: string;
}

export interface ComplianceAuditLogRecord {
  id: string;
  company_id: string;
  entity_type: string;
  entity_id: string;
  action: string;
  from_status?: string | null;
  to_status?: string | null;
  actor_id?: string | null;
  actor_email?: string | null;
  details?: Record<string, unknown> | null;
  created_at: string;
}

export interface NotificationRecordItem {
  id: string;
  company_id: string;
  entity_type: string;
  entity_id: string;
  notification_type: string;
  recipient_role: string;
  recipient_masked?: string | null;
  channel: string;
  subject: string;
  message: string;
  status: string;
  due_at?: string | null;
  created_at: string;
}

export interface CategoryScoreDetail {
  category_key: string;
  label: string;
  description: string;
  score: number;
  max_score: number;
  percentage: number;
  status: CategoryStatus;
  reason: string;
}

export interface ReadinessScoreResponse {
  company_id: string;
  overall_score: number;
  max_score: number;
  color_band: ReadinessColorBand;
  readiness_label: string;
  has_data_inventory: boolean;
  data_sources_scanned: number;
  total_data_sources: number;
  personal_data_fields_detected: number;
  critical_fields_count: number;
  open_findings_count: number;
  critical_findings_count: number;
  open_tasks_count: number;
  categories: CategoryScoreDetail[];
  evaluated_at: string;
}

export interface RelatedDataFieldSummary {
  field_name: string;
  detected_data_type: string;
  sensitivity: string;
  location?: string | null;
}

export interface SuggestedTaskSummary {
  title: string;
  description: string;
  priority: TaskPriority;
  dpdp_control_category: string;
}

export interface FindingRecord {
  id: string;
  company_id: string;
  data_source_id?: string | null;
  rule_code?: string | null;
  category: FindingCategory;
  dpdp_control_category: string;
  severity: FindingSeverity;
  title: string;
  description: string;
  business_impact: string;
  recommendation: string;
  related_data_fields: RelatedDataFieldSummary[];
  suggested_task?: SuggestedTaskSummary | null;
  status: FindingStatus;
  due_date?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ComplianceTaskRecord {
  id: string;
  company_id: string;
  finding_id?: string | null;
  title: string;
  description?: string | null;
  owner_id?: string | null;
  status: TaskStatus;
  priority: TaskPriority;
  due_date?: string | null;
  created_at: string;
  updated_at: string;
}

export * from "./report";
export * from "./ai";
