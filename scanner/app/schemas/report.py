import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import FindingSeverity, FindingStatus
from app.schemas.readiness import (
    CategoryScoreDetail,
    ReadinessColorBand,
    TaskPriorityLiteral,
    TaskStatusLiteral,
)

REPORT_DISCLAIMER = (
    "This report is a compliance-readiness assessment and does not constitute legal advice."
)


class ReportDataSourceOption(BaseModel):
    """Data source option returned for report filter dropdowns."""

    id: uuid.UUID
    name: str
    type: str
    status: str


class CompanyOverviewSection(BaseModel):
    """Section 1: Company overview and report metadata."""

    company_id: uuid.UUID
    company_name: str
    industry: str | None = None
    website: str | None = None
    country: str = "IN"
    state: str | None = None
    brand_color: str = "#059669"
    brand_color_configured: bool = False
    generated_at: datetime
    date_range_start: date | None = None
    date_range_end: date | None = None
    selected_data_source_id: uuid.UUID | None = None
    selected_data_source_name: str | None = None
    available_data_sources: list[ReportDataSourceOption] = Field(default_factory=list)


class ScoreTrendPoint(BaseModel):
    """Historical readiness score point for trend visualization."""

    date: str
    label: str
    score: float = Field(..., ge=0.0, le=100.0)
    open_findings: int = 0
    completed_tasks: int = 0


class OverallScoreSection(BaseModel):
    """Section 2: Overall DPDP readiness score and historical trend."""

    overall_score: float = Field(..., ge=0.0, le=100.0)
    max_score: int = 100
    color_band: ReadinessColorBand
    readiness_label: str
    has_data_inventory: bool
    score_delta: float = 0.0
    evaluated_at: datetime
    score_trend: list[ScoreTrendPoint] = Field(default_factory=list)


class PersonalDataCategoryCount(BaseModel):
    """Personal-data count grouped by taxonomy category."""

    category_key: str
    label: str
    field_count: int = 0
    critical_count: int = 0
    percentage: float = 0.0


class PersonalDataTypeCount(BaseModel):
    """Top detected personal-data types."""

    data_type: str
    count: int = 0
    sensitivity: str


class DataInventorySummarySection(BaseModel):
    """Section 4: Personal-data inventory summary."""

    total_data_sources: int = 0
    scanned_data_sources: int = 0
    total_fields_detected: int = 0
    personal_data_fields_count: int = 0
    critical_fields_count: int = 0
    high_fields_count: int = 0
    medium_fields_count: int = 0
    low_fields_count: int = 0
    encrypted_critical_fields_count: int = 0
    needs_review_count: int = 0
    categories: list[PersonalDataCategoryCount] = Field(default_factory=list)
    top_data_types: list[PersonalDataTypeCount] = Field(default_factory=list)


class SeverityCountItem(BaseModel):
    """Finding counts grouped by severity."""

    severity: FindingSeverity
    open_count: int = 0
    resolved_count: int = 0
    total_count: int = 0


class ReportFindingItem(BaseModel):
    """Finding entry for Critical Risks and High-Priority Findings sections."""

    id: uuid.UUID
    rule_code: str | None = None
    data_source_id: uuid.UUID | None = None
    title: str
    dpdp_control_category: str
    severity: FindingSeverity
    status: FindingStatus
    business_impact: str
    recommendation: str
    affected_fields_count: int = 0
    due_date: datetime | None = None
    created_at: datetime


class CriticalRisksSummary(BaseModel):
    """Aggregate counts for critical risks."""

    open_count: int = 0
    in_progress_count: int = 0
    resolved_count: int = 0
    total_count: int = 0


class TaskPriorityBreakdown(BaseModel):
    """Task counts grouped by priority."""

    priority: TaskPriorityLiteral
    total: int = 0
    completed: int = 0


class ReportTaskItem(BaseModel):
    """Compact compliance task item included in the executive report."""

    id: uuid.UUID
    title: str
    status: TaskStatusLiteral
    priority: TaskPriorityLiteral
    due_date: datetime | None = None
    updated_at: datetime


class ComplianceTasksSummarySection(BaseModel):
    """Section 7: Compliance tasks and completion rate."""

    total_tasks: int = 0
    completed_tasks: int = 0
    in_progress_tasks: int = 0
    todo_tasks: int = 0
    blocked_tasks: int = 0
    overdue_tasks: int = 0
    completion_rate: float = Field(0.0, ge=0.0, le=100.0)
    by_priority: list[TaskPriorityBreakdown] = Field(default_factory=list)
    tasks: list[ReportTaskItem] = Field(default_factory=list)


class LabelCountItem(BaseModel):
    """Generic label/count pair for breakdown charts and summaries."""

    key: str
    label: str
    count: int = 0


class ConsentStatusSummary(BaseModel):
    """Consent capture and withdrawal summary."""

    total_records: int = 0
    granted_count: int = 0
    withdrawn_count: int = 0
    expired_count: int = 0
    active_rate: float = Field(0.0, ge=0.0, le=100.0)
    by_type: list[LabelCountItem] = Field(default_factory=list)
    by_source: list[LabelCountItem] = Field(default_factory=list)


class DataSubjectRequestsSummary(BaseModel):
    """Data Principal requests & SLA compliance summary."""

    total_requests: int = 0
    open_requests: int = 0
    completed_requests: int = 0
    rejected_requests: int = 0
    overdue_requests: int = 0
    due_soon_requests: int = 0
    sla_compliance_rate: float = Field(100.0, ge=0.0, le=100.0)
    by_type: list[LabelCountItem] = Field(default_factory=list)


class ConsentAndRequestsSection(BaseModel):
    """Section 8: Consent and request status."""

    consent: ConsentStatusSummary
    requests: DataSubjectRequestsSummary


class BreachReadinessSection(BaseModel):
    """Section 9: Breach readiness and 72-hour reporting posture."""

    playbook_status: Literal["APPROVED", "REVIEW", "DRAFT", "MISSING"]
    breach_score: float = 0.0
    breach_max_score: int = 10
    readiness_status: Literal["READY", "PARTIAL", "GAP"]
    total_incidents: int = 0
    open_incidents: int = 0
    investigating_incidents: int = 0
    contained_incidents: int = 0
    resolved_incidents: int = 0
    overdue_72h_count: int = 0
    high_or_critical_count: int = 0
    total_affected_subjects: int = 0


class ActionPlanItem(BaseModel):
    """Deterministic 30-day remediation action item."""

    phase: Literal["DAYS_1_7", "DAYS_8_15", "DAYS_16_30"]
    phase_label: str
    priority: TaskPriorityLiteral
    title: str
    dpdp_reference: str
    owner_role: str
    rationale: str


class ReadinessReportResponse(BaseModel):
    """Complete 11-section executive DPDP Readiness Report."""

    company_overview: CompanyOverviewSection
    overall_score: OverallScoreSection
    score_breakdown: list[CategoryScoreDetail]
    data_inventory_summary: DataInventorySummarySection
    critical_risks_summary: CriticalRisksSummary
    critical_risks: list[ReportFindingItem]
    findings_by_severity: list[SeverityCountItem]
    high_priority_findings: list[ReportFindingItem]
    compliance_tasks: ComplianceTasksSummarySection
    consent_and_requests: ConsentAndRequestsSection
    breach_readiness: BreachReadinessSection
    recommended_action_plan: list[ActionPlanItem]
    disclaimer: str = REPORT_DISCLAIMER
    is_legal_advice: bool = False
