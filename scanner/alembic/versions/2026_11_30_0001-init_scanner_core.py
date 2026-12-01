"""Init Scanner Service Core Tables

Revision ID: 2026_11_30_0001
Revises: 
Create Date: 2026-11-30 18:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "2026_11_30_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create Enums
    data_source_type = postgresql.ENUM(
        "WEBSITE_FORM", "DATABASE_SCHEMA", "CSV_FILE", "APPLICATION", "API", "MANUAL_ENTRY",
        name="data_source_type", create_type=False
    )
    data_source_status = postgresql.ENUM(
        "PENDING", "SCANNING", "COMPLETED", "FAILED",
        name="data_source_status", create_type=False
    )
    data_sensitivity = postgresql.ENUM(
        "LOW", "MEDIUM", "HIGH", "CRITICAL",
        name="data_sensitivity", create_type=False
    )
    finding_category = postgresql.ENUM(
        "CONSENT", "RETENTION", "ACCESS_CONTROL", "PRIVACY_NOTICE", "BREACH_RESPONSE",
        "DATA_SUBJECT_REQUEST", "THIRD_PARTY_PROCESSING",
        name="finding_category", create_type=False
    )
    finding_severity = postgresql.ENUM(
        "LOW", "MEDIUM", "HIGH", "CRITICAL",
        name="finding_severity", create_type=False
    )
    finding_status = postgresql.ENUM(
        "OPEN", "IN_PROGRESS", "RESOLVED", "ACCEPTED_RISK",
        name="finding_status", create_type=False
    )
    scan_job_status = postgresql.ENUM(
        "QUEUED", "RUNNING", "COMPLETED", "FAILED",
        name="scan_job_status", create_type=False
    )

    sa.Enum("WEBSITE_FORM", "DATABASE_SCHEMA", "CSV_FILE", "APPLICATION", "API", "MANUAL_ENTRY", name="data_source_type").create(op.get_bind(), checkfirst=True)
    sa.Enum("PENDING", "SCANNING", "COMPLETED", "FAILED", name="data_source_status").create(op.get_bind(), checkfirst=True)
    sa.Enum("LOW", "MEDIUM", "HIGH", "CRITICAL", name="data_sensitivity").create(op.get_bind(), checkfirst=True)
    sa.Enum("CONSENT", "RETENTION", "ACCESS_CONTROL", "PRIVACY_NOTICE", "BREACH_RESPONSE", "DATA_SUBJECT_REQUEST", "THIRD_PARTY_PROCESSING", name="finding_category").create(op.get_bind(), checkfirst=True)
    sa.Enum("LOW", "MEDIUM", "HIGH", "CRITICAL", name="finding_severity").create(op.get_bind(), checkfirst=True)
    sa.Enum("OPEN", "IN_PROGRESS", "RESOLVED", "ACCEPTED_RISK", name="finding_status").create(op.get_bind(), checkfirst=True)
    sa.Enum("QUEUED", "RUNNING", "COMPLETED", "FAILED", name="scan_job_status").create(op.get_bind(), checkfirst=True)

    # 2. Create data_sources Table
    op.create_table(
        "data_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("type", data_source_type, nullable=False),
        sa.Column("status", data_source_status, nullable=False),
        sa.Column("file_url", sa.String(length=1024), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_data_sources_id", "data_sources", ["id"])
    op.create_index("ix_data_sources_company_id", "data_sources", ["company_id"])
    op.create_index("ix_data_sources_type", "data_sources", ["type"])
    op.create_index("ix_data_sources_status", "data_sources", ["status"])
    op.create_index("ix_data_sources_created_by", "data_sources", ["created_by"])
    op.create_index("ix_data_sources_company_status", "data_sources", ["company_id", "status"])

    # 3. Create data_fields Table
    op.create_table(
        "data_fields",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("data_source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("field_name", sa.String(length=255), nullable=False),
        sa.Column("detected_data_type", sa.String(length=100), nullable=False),
        sa.Column("sensitivity", data_sensitivity, nullable=False),
        sa.Column("sample_value_hash", sa.String(length=64), nullable=True),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column("purpose", sa.String(length=255), nullable=True),
        sa.Column("lawful_basis", sa.String(length=100), nullable=True),
        sa.Column("retention_period", sa.String(length=100), nullable=True),
        sa.Column("is_encrypted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_required", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_data_fields_id", "data_fields", ["id"])
    op.create_index("ix_data_fields_data_source_id", "data_fields", ["data_source_id"])
    op.create_index("ix_data_fields_field_name", "data_fields", ["field_name"])
    op.create_index("ix_data_fields_detected_data_type", "data_fields", ["detected_data_type"])
    op.create_index("ix_data_fields_sensitivity", "data_fields", ["sensitivity"])
    op.create_index("ix_data_fields_source_type", "data_fields", ["data_source_id", "detected_data_type"])

    # 4. Create findings Table
    op.create_table(
        "findings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("data_source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("category", finding_category, nullable=False),
        sa.Column("severity", finding_severity, nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("recommendation", sa.Text(), nullable=False),
        sa.Column("status", finding_status, nullable=False),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_findings_id", "findings", ["id"])
    op.create_index("ix_findings_company_id", "findings", ["company_id"])
    op.create_index("ix_findings_data_source_id", "findings", ["data_source_id"])
    op.create_index("ix_findings_category", "findings", ["category"])
    op.create_index("ix_findings_severity", "findings", ["severity"])
    op.create_index("ix_findings_status", "findings", ["status"])
    op.create_index("ix_findings_company_status", "findings", ["company_id", "status"])
    op.create_index("ix_findings_company_severity", "findings", ["company_id", "severity"])

    # 5. Create scan_jobs Table
    op.create_table(
        "scan_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("data_source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", scan_job_status, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("result_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scan_jobs_id", "scan_jobs", ["id"])
    op.create_index("ix_scan_jobs_company_id", "scan_jobs", ["company_id"])
    op.create_index("ix_scan_jobs_data_source_id", "scan_jobs", ["data_source_id"])
    op.create_index("ix_scan_jobs_status", "scan_jobs", ["status"])
    op.create_index("ix_scan_jobs_company_status", "scan_jobs", ["company_id", "status"])
    op.create_index("ix_scan_jobs_source_status", "scan_jobs", ["data_source_id", "status"])


def downgrade() -> None:
    op.drop_table("scan_jobs")
    op.drop_table("findings")
    op.drop_table("data_fields")
    op.drop_table("data_sources")

    op.execute("DROP TYPE IF EXISTS scan_job_status;")
    op.execute("DROP TYPE IF EXISTS finding_status;")
    op.execute("DROP TYPE IF EXISTS finding_severity;")
    op.execute("DROP TYPE IF EXISTS finding_category;")
    op.execute("DROP TYPE IF EXISTS data_sensitivity;")
    op.execute("DROP TYPE IF EXISTS data_source_status;")
    op.execute("DROP TYPE IF EXISTS data_source_type;")
