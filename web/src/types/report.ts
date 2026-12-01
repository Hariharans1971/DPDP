import {
  CategoryScoreDetail,
  FindingSeverity,
  FindingStatus,
  ReadinessColorBand,
  TaskPriority,
  TaskStatus,
} from "@/types";

export interface ReportDataSourceOption {
  id: string;
  name: string;
  type: string;
  status: string;
}

export interface CompanyOverviewSection {
  company_id: string;
  company_name: string;
  industry?: string | null;
  website?: string | null;
  country: string;
  state?: string | null;
  brand_color: string;
  brand_color_configured: boolean;
  generated_at: string;
  date_range_start?: string | null;
  date_range_end?: string | null;
  selected_data_source_id?: string | null;
  selected_data_source_name?: string | null;
  available_data_sources: ReportDataSourceOption[];
}

export interface ScoreTrendPoint {
  date: string;
  label: string;
  score: number;
  open_findings: number;
  completed_tasks: number;
}

export interface OverallScoreSection {
  overall_score: number;
  max_score: number;
  color_band: ReadinessColorBand;
  readiness_label: string;
  has_data_inventory: boolean;
  score_delta: number;
  evaluated_at: string;
  score_trend: ScoreTrendPoint[];
}

export interface PersonalDataCategoryCount {
  category_key: string;
  label: string;
  field_count: number;
  critical_count: number;
  percentage: number;
}

export interface PersonalDataTypeCount {
  data_type: string;
  count: number;
  sensitivity: string;
}

export interface DataInventorySummarySection {
  total_data_sources: number;
  scanned_data_sources: number;
  total_fields_detected: number;
  personal_data_fields_count: number;
  critical_fields_count: number;
  high_fields_count: number;
  medium_fields_count: number;
  low_fields_count: number;
  encrypted_critical_fields_count: number;
  needs_review_count: number;
  categories: PersonalDataCategoryCount[];
  top_data_types: PersonalDataTypeCount[];
}

export interface SeverityCountItem {
  severity: FindingSeverity;
  open_count: number;
  resolved_count: number;
  total_count: number;
}

export interface ReportFindingItem {
  id: string;
  rule_code?: string | null;
  data_source_id?: string | null;
  title: string;
  dpdp_control_category: string;
  severity: FindingSeverity;
  status: FindingStatus;
  business_impact: string;
  recommendation: string;
  affected_fields_count: number;
  due_date?: string | null;
  created_at: string;
}

export interface CriticalRisksSummary {
  open_count: number;
  in_progress_count: number;
  resolved_count: number;
  total_count: number;
}

export interface TaskPriorityBreakdown {
  priority: TaskPriority;
  total: number;
  completed: number;
}

export interface ReportTaskItem {
  id: string;
  title: string;
  status: TaskStatus;
  priority: TaskPriority;
  due_date?: string | null;
  updated_at: string;
}

export interface ComplianceTasksSummarySection {
  total_tasks: number;
  completed_tasks: number;
  in_progress_tasks: number;
  todo_tasks: number;
  blocked_tasks: number;
  overdue_tasks: number;
  completion_rate: number;
  by_priority: TaskPriorityBreakdown[];
  tasks: ReportTaskItem[];
}

export interface LabelCountItem {
  key: string;
  label: string;
  count: number;
}

export interface ConsentStatusSummary {
  total_records: number;
  granted_count: number;
  withdrawn_count: number;
  expired_count: number;
  active_rate: number;
  by_type: LabelCountItem[];
  by_source: LabelCountItem[];
}

export interface DataSubjectRequestsSummary {
  total_requests: number;
  open_requests: number;
  completed_requests: number;
  rejected_requests: number;
  overdue_requests: number;
  due_soon_requests: number;
  sla_compliance_rate: number;
  by_type: LabelCountItem[];
}

export interface ConsentAndRequestsSection {
  consent: ConsentStatusSummary;
  requests: DataSubjectRequestsSummary;
}

export interface BreachReadinessSection {
  playbook_status: "APPROVED" | "REVIEW" | "DRAFT" | "MISSING";
  breach_score: number;
  breach_max_score: number;
  readiness_status: "READY" | "PARTIAL" | "GAP";
  total_incidents: number;
  open_incidents: number;
  investigating_incidents: number;
  contained_incidents: number;
  resolved_incidents: number;
  overdue_72h_count: number;
  high_or_critical_count: number;
  total_affected_subjects: number;
}

export interface ActionPlanItem {
  phase: "DAYS_1_7" | "DAYS_8_15" | "DAYS_16_30";
  phase_label: string;
  priority: TaskPriority;
  title: string;
  dpdp_reference: string;
  owner_role: string;
  rationale: string;
}

export interface ReadinessReportResponse {
  company_overview: CompanyOverviewSection;
  overall_score: OverallScoreSection;
  score_breakdown: CategoryScoreDetail[];
  data_inventory_summary: DataInventorySummarySection;
  critical_risks_summary: CriticalRisksSummary;
  critical_risks: ReportFindingItem[];
  findings_by_severity: SeverityCountItem[];
  high_priority_findings: ReportFindingItem[];
  compliance_tasks: ComplianceTasksSummarySection;
  consent_and_requests: ConsentAndRequestsSection;
  breach_readiness: BreachReadinessSection;
  recommended_action_plan: ActionPlanItem[];
  disclaimer: string;
  is_legal_advice: boolean;
}

export interface ReadinessReportFilters {
  start_date?: string;
  end_date?: string;
  data_source_id?: string;
}
