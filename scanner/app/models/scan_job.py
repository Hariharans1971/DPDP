import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, Index, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.enums import ScanJobStatus

if TYPE_CHECKING:
    from app.models.data_source import DataSource


class ScanJob(Base, UUIDMixin, TimestampMixin):
    """Asynchronous scanning job lifecycle record."""

    __tablename__ = "scan_jobs"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    data_source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[ScanJobStatus] = mapped_column(
        SQLEnum(ScanJobStatus, name="scan_job_status"),
        nullable=False,
        default=ScanJobStatus.QUEUED,
        index=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Relationships
    data_source: Mapped["DataSource"] = relationship("DataSource", back_populates="scan_jobs")

    __table_args__ = (
        Index("ix_scan_jobs_company_status", "company_id", "status"),
        Index("ix_scan_jobs_source_status", "data_source_id", "status"),
    )
