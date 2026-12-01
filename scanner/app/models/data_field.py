import uuid
from typing import TYPE_CHECKING

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Index, String, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.enums import DataSensitivity

if TYPE_CHECKING:
    from app.models.data_source import DataSource


class DataField(Base, UUIDMixin, TimestampMixin):
    """Personal data field detected during scan runs (Aadhaar, PAN, phone, etc.)."""

    __tablename__ = "data_fields"

    data_source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    detected_data_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    sensitivity: Mapped[DataSensitivity] = mapped_column(
        SQLEnum(DataSensitivity, name="data_sensitivity"),
        nullable=False,
        default=DataSensitivity.MEDIUM,
        index=True,
    )
    # Strictly hashed sample representation for DPDP compliance (No raw PII stored!)
    sample_value_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    purpose: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lawful_basis: Mapped[str | None] = mapped_column(String(100), nullable=True)
    retention_period: Mapped[str | None] = mapped_column(String(100), nullable=True)
    recommended_controls: Mapped[list[str] | None] = mapped_column(
        JSON().with_variant(JSONB(astext_type=Text()), "postgresql"),
        nullable=True,
    )
    is_encrypted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    data_source: Mapped["DataSource"] = relationship("DataSource", back_populates="data_fields")

    __table_args__ = (
        Index("ix_data_fields_source_type", "data_source_id", "detected_data_type"),
        Index("ix_data_fields_sensitivity", "sensitivity"),
    )
