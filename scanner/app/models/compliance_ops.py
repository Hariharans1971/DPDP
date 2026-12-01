import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.enums import (
    BreachSeverity,
    BreachStatus,
    ConsentSource,
    ConsentStatus,
    ConsentType,
    DataSubjectRequestStatus,
    DataSubjectRequestType,
)


class ConsentRecord(Base, UUIDMixin, TimestampMixin):
    """Tenant-isolated Data Principal consent record with masked identifiers."""

    __tablename__ = "consent_records"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    data_subject_name: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    data_subject_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    data_subject_email_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    data_subject_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    data_subject_phone_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    consent_type: Mapped[ConsentType] = mapped_column(
        SQLEnum(ConsentType, name="consent_type"),
        nullable=False,
        index=True,
    )
    consent_status: Mapped[ConsentStatus] = mapped_column(
        SQLEnum(ConsentStatus, name="consent_status"),
        nullable=False,
        default=ConsentStatus.GRANTED,
        index=True,
    )
    consent_text_version: Mapped[str] = mapped_column(String(64), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    withdrawn_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source: Mapped[ConsentSource] = mapped_column(
        SQLEnum(ConsentSource, name="consent_source"),
        nullable=False,
        index=True,
    )
    evidence_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    __table_args__ = (
        Index("ix_consent_company_status", "company_id", "consent_status"),
        Index("ix_consent_company_type", "company_id", "consent_type"),
    )


class DataSubjectRequest(Base, UUIDMixin, TimestampMixin):
    """Tenant-isolated Data Principal rights request (Sections 11-14 DPDP Act)."""

    __tablename__ = "data_subject_requests"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    request_type: Mapped[DataSubjectRequestType] = mapped_column(
        SQLEnum(DataSubjectRequestType, name="data_subject_request_type"),
        nullable=False,
        index=True,
    )
    requester_name: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    requester_email: Mapped[str] = mapped_column(String(255), nullable=False)
    requester_email_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    status: Mapped[DataSubjectRequestStatus] = mapped_column(
        SQLEnum(DataSubjectRequestStatus, name="data_subject_request_status"),
        nullable=False,
        default=DataSubjectRequestStatus.RECEIVED,
        index=True,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    due_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(EncryptedText(), nullable=True)
    resolution_summary: Mapped[str | None] = mapped_column(EncryptedText(), nullable=True)

    __table_args__ = (
        Index("ix_dsr_company_status", "company_id", "status"),
        Index("ix_dsr_company_due_date", "company_id", "due_date"),
    )


class BreachIncident(Base, UUIDMixin, TimestampMixin):
    """Tenant-isolated personal data breach incident register (Section 8(6) DPDP Act)."""

    __tablename__ = "breach_incidents"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    reported_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    affected_data_categories: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(astext_type=Text()), "postgresql"),
        nullable=False,
        default=list,
    )
    affected_data_subject_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    severity: Mapped[BreachSeverity] = mapped_column(
        SQLEnum(BreachSeverity, name="breach_severity"),
        nullable=False,
        index=True,
    )
    status: Mapped[BreachStatus] = mapped_column(
        SQLEnum(BreachStatus, name="breach_status"),
        nullable=False,
        default=BreachStatus.OPEN,
        index=True,
    )
    actions_taken: Mapped[str | None] = mapped_column(EncryptedText(), nullable=True)
    notifications_sent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    __table_args__ = (
        Index("ix_breach_company_status", "company_id", "status"),
        Index("ix_breach_company_severity", "company_id", "severity"),
    )


class ComplianceAuditLog(Base, UUIDMixin):
    """Immutable audit log recording every creation and status transition."""

    __tablename__ = "compliance_audit_logs"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    actor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    details: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(astext_type=Text()), "postgresql"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_audit_company_entity", "company_id", "entity_type", "entity_id"),
    )


class NotificationRecord(Base, UUIDMixin):
    """Database-persisted notification & due-date reminder records (no external emails sent)."""

    __tablename__ = "notification_records"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )
    notification_type: Mapped[str] = mapped_column(String(64), nullable=False)
    recipient_role: Mapped[str] = mapped_column(String(128), nullable=False)
    recipient_masked: Mapped[str | None] = mapped_column(String(255), nullable=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="IN_APP")
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="QUEUED")
    due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_notif_company_entity", "company_id", "entity_type", "entity_id"),
        Index("ix_notif_company_status", "company_id", "status"),
    )
