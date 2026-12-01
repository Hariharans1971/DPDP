import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    BreachSeverity,
    BreachStatus,
    ConsentSource,
    ConsentStatus,
    ConsentType,
    DataSubjectRequestStatus,
    DataSubjectRequestType,
)

ReminderLevel = Literal["NONE", "UPCOMING", "OVERDUE"]


# ---------------------------------------------------------------------------
# Consent Records
# ---------------------------------------------------------------------------


class ConsentCreateRequest(BaseModel):
    """Validated payload to record a Data Principal consent event."""

    model_config = ConfigDict(extra="forbid")

    data_subject_name: str = Field(..., min_length=1, max_length=255)
    data_subject_email: str | None = Field(default=None, max_length=255)
    data_subject_phone: str | None = Field(default=None, max_length=64)
    consent_type: ConsentType
    consent_status: ConsentStatus = ConsentStatus.GRANTED
    consent_text_version: str = Field(..., min_length=1, max_length=64)
    captured_at: datetime | None = None
    withdrawn_at: datetime | None = None
    expires_at: datetime | None = None
    source: ConsentSource
    evidence_url: str | None = Field(default=None, max_length=1024)
    actor_id: uuid.UUID | None = None
    actor_email: str | None = Field(default=None, max_length=255)

    @field_validator("data_subject_email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        return cleaned

    @field_validator("evidence_url")
    @classmethod
    def validate_evidence_url(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if not (cleaned.startswith("http://") or cleaned.startswith("https://") or cleaned.startswith("/")):
            raise ValueError("Evidence URL must start with http://, https://, or /.")
        return cleaned

    @model_validator(mode="after")
    def require_contact(self) -> "ConsentCreateRequest":
        if not self.data_subject_email and not self.data_subject_phone:
            raise ValueError(
                "Provide at least an email address or phone number for the data subject."
            )
        return self


class ConsentUpdateRequest(BaseModel):
    """Payload to update consent status (e.g. withdraw or expire) with audit trail."""

    model_config = ConfigDict(extra="forbid")

    consent_status: ConsentStatus | None = None
    consent_text_version: str | None = Field(default=None, min_length=1, max_length=64)
    evidence_url: str | None = Field(default=None, max_length=1024)
    reason: str | None = Field(default=None, max_length=500)
    actor_id: uuid.UUID | None = None
    actor_email: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def require_one_update(self) -> "ConsentUpdateRequest":
        if (
            self.consent_status is None
            and self.consent_text_version is None
            and self.evidence_url is None
        ):
            raise ValueError("Provide consent_status, consent_text_version, or evidence_url.")
        return self


class ConsentRecordResponse(BaseModel):
    """Masked consent record returned by API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    data_subject_name: str
    data_subject_email: str | None = None
    data_subject_phone: str | None = None
    consent_type: ConsentType
    consent_status: ConsentStatus
    consent_text_version: str
    captured_at: datetime
    withdrawn_at: datetime | None = None
    expires_at: datetime | None = None
    source: ConsentSource
    evidence_url: str | None = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Data Subject Requests
# ---------------------------------------------------------------------------


class DsrCreateRequest(BaseModel):
    """Validated payload to log a Data Subject (Data Principal) request."""

    model_config = ConfigDict(extra="forbid")

    request_type: DataSubjectRequestType
    requester_name: str = Field(..., min_length=1, max_length=255)
    requester_email: str = Field(..., min_length=3, max_length=255)
    status: DataSubjectRequestStatus = DataSubjectRequestStatus.RECEIVED
    received_at: datetime | None = None
    due_date: datetime | None = None
    assigned_to: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=4000)
    actor_id: uuid.UUID | None = None
    actor_email: str | None = Field(default=None, max_length=255)

    @field_validator("requester_email")
    @classmethod
    def validate_requester_email(cls, v: str) -> str:
        cleaned = v.strip()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Enter a valid requester email address.")
        return cleaned


class DsrUpdateRequest(BaseModel):
    """Payload to update DSR status, assignee, due date, notes, or resolution."""

    model_config = ConfigDict(extra="forbid")

    status: DataSubjectRequestStatus | None = None
    due_date: datetime | None = None
    assigned_to: uuid.UUID | None = None
    notes: str | None = Field(default=None, max_length=4000)
    resolution_summary: str | None = Field(default=None, max_length=4000)
    reason: str | None = Field(default=None, max_length=500)
    actor_id: uuid.UUID | None = None
    actor_email: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def require_one_field(self) -> "DsrUpdateRequest":
        if (
            self.status is None
            and self.due_date is None
            and self.assigned_to is None
            and self.notes is None
            and self.resolution_summary is None
        ):
            raise ValueError("Provide at least one field to update the request.")
        return self


class DsrResponse(BaseModel):
    """Masked Data Subject Request response with due-date reminder status."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    request_type: DataSubjectRequestType
    requester_name: str
    requester_email: str
    status: DataSubjectRequestStatus
    received_at: datetime
    due_date: datetime
    completed_at: datetime | None = None
    assigned_to: uuid.UUID | None = None
    notes: str | None = None
    resolution_summary: str | None = None
    is_overdue: bool = False
    days_until_due: int = 0
    reminder_level: ReminderLevel = "NONE"
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Breach Incidents
# ---------------------------------------------------------------------------


class BreachCreateRequest(BaseModel):
    """Validated payload to log a personal data breach incident."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=5, max_length=5000)
    detected_at: datetime | None = None
    reported_at: datetime | None = None
    affected_data_categories: list[str] = Field(default_factory=list)
    affected_data_subject_count: int = Field(default=0, ge=0)
    severity: BreachSeverity
    status: BreachStatus = BreachStatus.OPEN
    actions_taken: str | None = Field(default=None, max_length=5000)
    created_by: uuid.UUID | None = None
    actor_email: str | None = Field(default=None, max_length=255)

    @field_validator("affected_data_categories")
    @classmethod
    def clean_categories(cls, v: list[str]) -> list[str]:
        return [item.strip() for item in v if item and item.strip()]


class BreachUpdateRequest(BaseModel):
    """Payload to update breach status, containment actions, or record notifications."""

    model_config = ConfigDict(extra="forbid")

    status: BreachStatus | None = None
    severity: BreachSeverity | None = None
    reported_at: datetime | None = None
    affected_data_categories: list[str] | None = None
    affected_data_subject_count: int | None = Field(default=None, ge=0)
    actions_taken: str | None = Field(default=None, max_length=5000)
    record_notification: bool = False
    notification_recipient_role: str | None = Field(default=None, max_length=128)
    reason: str | None = Field(default=None, max_length=500)
    actor_id: uuid.UUID | None = None
    actor_email: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def require_one_field(self) -> "BreachUpdateRequest":
        if (
            self.status is None
            and self.severity is None
            and self.reported_at is None
            and self.affected_data_categories is None
            and self.affected_data_subject_count is None
            and self.actions_taken is None
            and not self.record_notification
        ):
            raise ValueError("Provide at least one breach update or notification action.")
        return self


class BreachIncidentResponse(BaseModel):
    """Breach incident response with 72-hour notification reminder metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    title: str
    description: str
    detected_at: datetime
    reported_at: datetime | None = None
    affected_data_categories: list[str]
    affected_data_subject_count: int
    severity: BreachSeverity
    status: BreachStatus
    actions_taken: str | None = None
    notifications_sent: int
    created_by: uuid.UUID | None = None
    reporting_deadline_at: datetime
    reminder_level: ReminderLevel = "NONE"
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Audit Log & Database Notification Records
# ---------------------------------------------------------------------------


class AuditLogResponse(BaseModel):
    """Immutable audit log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    action: str
    from_status: str | None = None
    to_status: str | None = None
    actor_id: uuid.UUID | None = None
    actor_email: str | None = None
    details: dict[str, Any] | None = None
    created_at: datetime


class NotificationRecordResponse(BaseModel):
    """Persisted DB notification record (no external emails dispatched)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    notification_type: str
    recipient_role: str
    recipient_masked: str | None = None
    channel: str
    subject: str
    message: str
    status: str
    due_at: datetime | None = None
    created_at: datetime


class NotificationAcknowledgeRequest(BaseModel):
    """Acknowledge a persisted notification or reminder record."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ACKNOWLEDGED"] = "ACKNOWLEDGED"
