import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum as SQLEnum
from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.enums import DataSourceStatus, DataSourceType

if TYPE_CHECKING:
    from app.models.data_field import DataField
    from app.models.finding import Finding
    from app.models.scan_job import ScanJob


class DataSource(Base, UUIDMixin, TimestampMixin):
    """Data repository, file, or application endpoint configured for PII discovery."""

    __tablename__ = "data_sources"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[DataSourceType] = mapped_column(
        SQLEnum(DataSourceType, name="data_source_type"),
        nullable=False,
        index=True,
    )
    status: Mapped[DataSourceStatus] = mapped_column(
        SQLEnum(DataSourceStatus, name="data_source_status"),
        nullable=False,
        default=DataSourceStatus.PENDING,
        index=True,
    )
    file_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Relationships
    data_fields: Mapped[list["DataField"]] = relationship(
        "DataField",
        back_populates="data_source",
        cascade="all, delete-orphan",
    )
    findings: Mapped[list["Finding"]] = relationship(
        "Finding",
        back_populates="data_source",
        cascade="all, delete-orphan",
    )
    scan_jobs: Mapped[list["ScanJob"]] = relationship(
        "ScanJob",
        back_populates="data_source",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_data_sources_company_status", "company_id", "status"),
    )
