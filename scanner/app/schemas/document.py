import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import DocumentLanguage, DocumentStatus, DocumentType

ExportFormat = Literal["markdown", "html", "pdf"]


class ThirdPartyProcessorInput(BaseModel):
    """Non-sensitive metadata describing a third-party data processor."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=120)
    purpose: str = Field(..., min_length=1, max_length=255)
    data_shared: str = Field(default="Account & operational metadata", max_length=255)
    location: str = Field(default="India", max_length=120)
    dpa_signed: bool = False


class CategoryRetentionSchedule(BaseModel):
    """Retention rule for a specific personal data category."""

    model_config = ConfigDict(extra="forbid")

    category: str = Field(..., min_length=1, max_length=100)
    period: str = Field(..., min_length=1, max_length=100)
    action: str = Field(default="Secure deletion or anonymization", max_length=200)


class RetentionSettingsInput(BaseModel):
    """Organization-level retention configuration for document generation."""

    model_config = ConfigDict(extra="forbid")

    default_period: str = Field(default="3 years after account closure", max_length=120)
    deletion_method: str = Field(
        default="Cryptographic erasure and irreversible anonymization",
        max_length=200,
    )
    review_cycle: str = Field(default="Quarterly", max_length=80)
    category_schedules: list[CategoryRetentionSchedule] = Field(default_factory=list)


class DocumentGenerateRequest(BaseModel):
    """Payload to deterministically generate a DPDP compliance document draft."""

    model_config = ConfigDict(extra="forbid")

    document_type: DocumentType
    language: DocumentLanguage = DocumentLanguage.EN
    title: str | None = Field(default=None, min_length=2, max_length=255)
    purposes: list[str] | None = None
    third_party_processors: list[ThirdPartyProcessorInput] | None = None
    retention_settings: RetentionSettingsInput | None = None
    grievance_officer_name: str | None = Field(default=None, max_length=120)
    grievance_officer_email: str | None = Field(default=None, max_length=160)
    created_by: uuid.UUID | None = None

    @field_validator("purposes")
    @classmethod
    def clean_purposes(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        cleaned = [item.strip() for item in v if item and item.strip()]
        return cleaned or None


class DocumentUpdateRequest(BaseModel):
    """Payload to edit content, switch language, or mark a document as reviewed."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=255)
    content: str | None = Field(default=None, min_length=1)
    language: DocumentLanguage | None = None
    status: DocumentStatus | None = None
    change_summary: str | None = Field(default=None, max_length=500)
    regenerate_on_language_change: bool = True
    updated_by: uuid.UUID | None = None

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "DocumentUpdateRequest":
        if (
            self.title is None
            and self.content is None
            and self.language is None
            and self.status is None
        ):
            raise ValueError(
                "Provide at least one of title, content, language, or status to update."
            )
        return self


class DocumentExportRequest(BaseModel):
    """Payload specifying the desired download export format."""

    model_config = ConfigDict(extra="forbid")

    format: ExportFormat = "markdown"

    @field_validator("format", mode="before")
    @classmethod
    def normalize_format(cls, v: Any) -> str:
        if isinstance(v, str):
            val = v.strip().lower()
            if val == "md":
                return "markdown"
            return val
        return v


class DocumentVersionResponse(BaseModel):
    """Immutable snapshot of a single document version."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    company_id: uuid.UUID
    version_number: int
    language: DocumentLanguage
    title: str
    content: str
    status: DocumentStatus
    change_summary: str | None = None
    created_by: uuid.UUID | None = None
    created_at: datetime


class DocumentSummaryResponse(BaseModel):
    """Summary metadata for a compliance document."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    type: DocumentType
    language: DocumentLanguage
    title: str
    content: str
    status: DocumentStatus
    current_version: int
    reviewed_by: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    disclaimer: str
    is_legal_advice: bool = False
    created_by: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class DocumentDetailResponse(DocumentSummaryResponse):
    """Full document detail including generation inputs and version history."""

    generation_inputs: dict[str, Any] | None = None
    versions: list[DocumentVersionResponse] = Field(default_factory=list)
