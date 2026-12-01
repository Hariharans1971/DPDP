import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.enums import FindingCategory, FindingSeverity, FindingStatus

if TYPE_CHECKING:
    from app.models.data_source import DataSource


class Finding(Base, UUIDMixin, TimestampMixin):
    """Compliance audit discrepancy or vulnerability identified in data assets."""

    __tablename__ = "findings"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    data_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    rule_code: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    category: Mapped[FindingCategory] = mapped_column(
        SQLEnum(FindingCategory, name="finding_category"),
        nullable=False,
        index=True,
    )
    severity: Mapped[FindingSeverity] = mapped_column(
        SQLEnum(FindingSeverity, name="finding_severity"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    business_impact: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    related_data_fields: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON().with_variant(JSONB(astext_type=Text()), "postgresql"),
        nullable=True,
    )
    suggested_task: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(astext_type=Text()), "postgresql"),
        nullable=True,
    )
    status: Mapped[FindingStatus] = mapped_column(
        SQLEnum(FindingStatus, name="finding_status"),
        nullable=False,
        default=FindingStatus.OPEN,
        index=True,
    )
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    data_source: Mapped["DataSource | None"] = relationship(
        "DataSource", back_populates="findings"
    )

    __table_args__ = (
        Index("ix_findings_company_status", "company_id", "status"),
        Index("ix_findings_company_severity", "company_id", "severity"),
        Index("ix_findings_category", "category"),
        Index("ix_findings_company_rule", "company_id", "rule_code"),
    )
