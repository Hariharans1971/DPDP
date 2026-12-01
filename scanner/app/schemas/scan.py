import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DataSensitivity, DataSourceType, ScanJobStatus


class ManualFieldEntryInput(BaseModel):
    """Pydantic v2 schema for a manual field entry input."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(..., min_length=1, max_length=255)
    type: str = Field(default="string", min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    is_required: bool = False
    is_encrypted: bool = False
    sample_value: str | None = Field(default=None, max_length=500)


class ScanRunRequest(BaseModel):
    """Optional request payload for POST /api/v1/scans/{scan_job_id}/run."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    content: str | None = Field(
        default=None,
        max_length=5_000_000,
        description="Optional inline CSV, SQL DDL, or JSON form content to scan instead of reading from storage.",
    )
    file_path: str | None = Field(
        default=None,
        max_length=1024,
        description="Optional storage key override scoped to the scan job's company.",
    )
    manual_fields: list[ManualFieldEntryInput] | None = Field(
        default=None,
        max_length=500,
        description="Optional inline list of manual field definitions for MANUAL_ENTRY sources.",
    )
    force: bool = Field(
        default=False,
        description="If true, re-run even if the scan job was already COMPLETED (idempotently replaces fields).",
    )


class DetectedFieldResponse(BaseModel):
    """Compliance-safe representation of a detected field (zero raw PII)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | None = None
    field_name: str
    detected_data_type: str
    category: str
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    needs_review: bool
    sensitivity: DataSensitivity
    location: str | None = None
    sample_value_hash: str | None = None
    recommended_purpose: str
    recommended_lawful_basis: str
    recommended_retention_period: str
    recommended_controls: list[str] = Field(default_factory=list)
    is_encrypted: bool = False
    is_required: bool = False


class ScanSummaryResponse(BaseModel):
    """Aggregate summary stored in ScanJob.result_summary and returned by the API."""

    scan_job_id: uuid.UUID
    data_source_id: uuid.UUID
    data_source_type: DataSourceType
    total_fields_scanned: int
    pii_fields_detected: int
    non_personal_fields_count: int
    needs_review_count: int
    sensitivity_breakdown: dict[str, int]
    category_breakdown: dict[str, int]
    warnings: list[str] = Field(default_factory=list)
    idempotent_replay: bool = False


class ScanRunResponse(BaseModel):
    """Full response payload returned when executing a scan job."""

    scan_job_id: uuid.UUID
    company_id: uuid.UUID
    data_source_id: uuid.UUID
    status: ScanJobStatus
    started_at: datetime | None = None
    completed_at: datetime | None = None
    idempotent_replay: bool = False
    summary: ScanSummaryResponse
    detected_fields: list[DetectedFieldResponse] = Field(default_factory=list)
