import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import FindingCategory, FindingSeverity, FindingStatus

ReadinessColorBand = Literal["GREEN", "YELLOW", "ORANGE", "RED"]
CategoryStatus = Literal["PASS", "WARNING", "GAP"]
TaskStatusLiteral = Literal["TODO", "IN_PROGRESS", "DONE", "BLOCKED"]
TaskPriorityLiteral = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class CategoryScoreDetail(BaseModel):
    """Score and plain-English explanation for one DPDP readiness category."""

    category_key: str
    label: str
    description: str
    score: float = Field(..., ge=0.0)
    max_score: int = Field(..., ge=1)
    percentage: float = Field(..., ge=0.0, le=100.0)
    status: CategoryStatus
    reason: str


class ReadinessScoreResponse(BaseModel):
    """Complete DPDP readiness scorecard for an organization."""

    company_id: uuid.UUID
    overall_score: float = Field(..., ge=0.0, le=100.0)
    max_score: int = 100
    color_band: ReadinessColorBand
    readiness_label: str
    has_data_inventory: bool
    data_sources_scanned: int
    total_data_sources: int
    personal_data_fields_detected: int
    critical_fields_count: int
    open_findings_count: int
    critical_findings_count: int
    open_tasks_count: int
    categories: list[CategoryScoreDetail]
    evaluated_at: datetime


class RelatedDataFieldSummary(BaseModel):
    """Non-sensitive metadata describing a personal-data field linked to a finding."""

    field_name: str
    detected_data_type: str
    sensitivity: str
    location: str | None = None


class SuggestedTaskSummary(BaseModel):
    """Actionable remediation task suggested by a compliance finding."""

    title: str
    description: str
    priority: TaskPriorityLiteral
    dpdp_control_category: str


class FindingResponse(BaseModel):
    """Compliance finding with business impact, affected fields, and suggested task."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    data_source_id: uuid.UUID | None = None
    rule_code: str | None = None
    category: FindingCategory
    dpdp_control_category: str
    severity: FindingSeverity
    title: str
    description: str
    business_impact: str
    recommendation: str
    related_data_fields: list[RelatedDataFieldSummary] = Field(default_factory=list)
    suggested_task: SuggestedTaskSummary | None = None
    status: FindingStatus
    due_date: datetime | None = None
    created_at: datetime
    updated_at: datetime


class FindingUpdateRequest(BaseModel):
    """Payload for PATCH /api/v1/findings/{finding_id}."""

    status: FindingStatus
    due_date: datetime | None = None


class TaskResponse(BaseModel):
    """Compliance remediation task linked to a company and optional finding."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    finding_id: uuid.UUID | None = None
    title: str
    description: str | None = None
    owner_id: uuid.UUID | None = None
    status: TaskStatusLiteral
    priority: TaskPriorityLiteral
    due_date: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TaskUpdateRequest(BaseModel):
    """Payload for PATCH /api/v1/tasks/{task_id}."""

    status: TaskStatusLiteral | None = None
    priority: TaskPriorityLiteral | None = None
    owner_id: uuid.UUID | None = None
    due_date: datetime | None = None
