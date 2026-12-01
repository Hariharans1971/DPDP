"""Add consent_records, data_subject_requests, breach_incidents, audit_logs, and notification_records

Revision ID: 2026_12_01_0005
Revises: 2026_12_01_0004
Create Date: 2026-12-01 17:35:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2026_12_01_0005"
down_revision: str | None = "2026_12_01_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    sa.Enum(
        "MARKETING",
        "ANALYTICS",
        "COOKIES",
        "DATA_PROCESSING",
        name="consent_type",
    ).create(op.get_bind(), checkfirst=True)
    sa.Enum("GRANTED", "WITHDRAWN", "EXPIRED", name="consent_status").create(
        op.get_bind(), checkfirst=True
    )
    sa.Enum("WEB_FORM", "APP", "WHATSAPP", "OFFLINE", name="consent_source").create(
        op.get_bind(), checkfirst=True
    )
    sa.Enum(
        "ACCESS",
        "CORRECTION",
        "ERASURE",
        "GRIEVANCE",
        "PORTABILITY",
        name="data_subject_request_type",
    ).create(op.get_bind(), checkfirst=True)
    sa.Enum(
        "RECEIVED",
        "IN_REVIEW",
        "AWAITING_INFO",
        "COMPLETED",
        "REJECTED",
        name="data_subject_request_status",
    ).create(op.get_bind(), checkfirst=True)
    sa.Enum("LOW", "MEDIUM", "HIGH", "CRITICAL", name="breach_severity").create(
        op.get_bind(), checkfirst=True
    )
    sa.Enum(
        "OPEN", "INVESTIGATING", "CONTAINED", "RESOLVED", name="breach_status"
    ).create(op.get_bind(), checkfirst=True)

    consent_type = postgresql.ENUM(
        "MARKETING", "ANALYTICS", "COOKIES", "DATA_PROCESSING",
        name="consent_type", create_type=False,
    )
    consent_status = postgresql.ENUM(
        "GRANTED", "WITHDRAWN", "EXPIRED",
        name="consent_status", create_type=False,
    )
    consent_source = postgresql.ENUM(
        "WEB_FORM", "APP", "WHATSAPP", "OFFLINE",
        name="consent_source", create_type=False,
    )
    dsr_type = postgresql.ENUM(
        "ACCESS", "CORRECTION", "ERASURE", "GRIEVANCE", "PORTABILITY",
        name="data_subject_request_type", create_type=False,
    )
    dsr_status = postgresql.ENUM(
        "RECEIVED", "IN_REVIEW", "AWAITING_INFO", "COMPLETED", "REJECTED",
        name="data_subject_request_status", create_type=False,
    )
    breach_severity = postgresql.ENUM(
        "LOW", "MEDIUM", "HIGH", "CRITICAL",
        name="breach_severity", create_type=False,
    )
    breach_status = postgresql.ENUM(
        "OPEN", "INVESTIGATING", "CONTAINED", "RESOLVED",
        name="breach_status", create_type=False,
    )

    op.create_table(
        "consent_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("data_subject_name", sa.String(length=255), nullable=False),
        sa.Column("data_subject_email", sa.String(length=255), nullable=True),
        sa.Column("data_subject_email_hash", sa.String(length=64), nullable=True),
        sa.Column("data_subject_phone", sa.String(length=64), nullable=True),
        sa.Column("data_subject_phone_hash", sa.String(length=64), nullable=True),
        sa.Column("consent_type", consent_type, nullable=False),
        sa.Column("consent_status", consent_status, nullable=False),
        sa.Column("consent_text_version", sa.String(length=64), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", consent_source, nullable=False),
        sa.Column("evidence_url", sa.String(length=1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consent_records_company_id", "consent_records", ["company_id"])
    op.create_index("ix_consent_company_status", "consent_records", ["company_id", "consent_status"])
    op.create_index("ix_consent_company_type", "consent_records", ["company_id", "consent_type"])

    op.create_table(
        "data_subject_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_type", dsr_type, nullable=False),
        sa.Column("requester_name", sa.String(length=255), nullable=False),
        sa.Column("requester_email", sa.String(length=255), nullable=False),
        sa.Column("requester_email_hash", sa.String(length=64), nullable=True),
        sa.Column("status", dsr_status, nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assigned_to", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("resolution_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["assigned_to"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_data_subject_requests_company_id", "data_subject_requests", ["company_id"])
    op.create_index("ix_dsr_company_status", "data_subject_requests", ["company_id", "status"])
    op.create_index("ix_dsr_company_due_date", "data_subject_requests", ["company_id", "due_date"])

    op.create_table(
        "breach_incidents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "affected_data_categories",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("affected_data_subject_count", sa.Integer(), nullable=False),
        sa.Column("severity", breach_severity, nullable=False),
        sa.Column("status", breach_status, nullable=False),
        sa.Column("actions_taken", sa.Text(), nullable=True),
        sa.Column("notifications_sent", sa.Integer(), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_breach_incidents_company_id", "breach_incidents", ["company_id"])
    op.create_index("ix_breach_company_status", "breach_incidents", ["company_id", "status"])
    op.create_index("ix_breach_company_severity", "breach_incidents", ["company_id", "severity"])

    op.create_table(
        "compliance_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("from_status", sa.String(length=64), nullable=True),
        sa.Column("to_status", sa.String(length=64), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_email", sa.String(length=255), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_compliance_audit_logs_company_id", "compliance_audit_logs", ["company_id"])
    op.create_index(
        "ix_audit_company_entity",
        "compliance_audit_logs",
        ["company_id", "entity_type", "entity_id"],
    )

    op.create_table(
        "notification_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notification_type", sa.String(length=64), nullable=False),
        sa.Column("recipient_role", sa.String(length=128), nullable=False),
        sa.Column("recipient_masked", sa.String(length=255), nullable=True),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notification_records_company_id", "notification_records", ["company_id"])
    op.create_index(
        "ix_notif_company_entity",
        "notification_records",
        ["company_id", "entity_type", "entity_id"],
    )
    op.create_index(
        "ix_notif_company_status",
        "notification_records",
        ["company_id", "status"],
    )


def downgrade() -> None:
    op.drop_table("notification_records")
    op.drop_table("compliance_audit_logs")
    op.drop_table("breach_incidents")
    op.drop_table("data_subject_requests")
    op.drop_table("consent_records")
