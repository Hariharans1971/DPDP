"""Lightweight SQLAlchemy Core table definitions for Prisma-owned shared tables.

Kept on a separate MetaData instance so Alembic migrations only manage
scanner-owned tables (data_sources, data_fields, findings, scan_jobs).
"""

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Table,
    Text,
)
from sqlalchemy import (
    Enum as SQLEnum,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.models.base import Base
from app.models.enums import DocumentLanguage, DocumentStatus, DocumentType

shared_metadata = Base.metadata

companies_table = Table(
    "companies",
    shared_metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("name", String(255), nullable=False),
    Column("industry", String(255), nullable=True),
    Column("website", String(255), nullable=True),
    Column("country", String(16), nullable=False),
    Column("state", String(255), nullable=True),
    Column("brand_color", String(16), nullable=True),
    Column("ai_enabled", Boolean, nullable=False, default=True),
    Column("dpdp_readiness_score", Float, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    info={"skip_autogenerate": True},
)

documents_table = Table(
    "documents",
    shared_metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("company_id", UUID(as_uuid=True), nullable=False),
    Column("type", SQLEnum(DocumentType, name="DocumentType", create_type=False), nullable=False),
    Column("language", SQLEnum(DocumentLanguage, name="DocumentLanguage", create_type=False), nullable=False),
    Column("title", String(255), nullable=False),
    Column("content", Text, nullable=False),
    Column("status", SQLEnum(DocumentStatus, name="DocumentStatus", create_type=False), nullable=False),
    Column("current_version", Integer, nullable=False, default=1),
    Column("reviewed_by", UUID(as_uuid=True), nullable=True),
    Column("reviewed_at", DateTime(timezone=True), nullable=True),
    Column(
        "generation_inputs",
        JSON().with_variant(JSONB(astext_type=Text()), "postgresql"),
        nullable=True,
    ),
    Column("created_by", UUID(as_uuid=True), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    info={"skip_autogenerate": True},
)

compliance_tasks_table = Table(
    "compliance_tasks",
    shared_metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("company_id", UUID(as_uuid=True), nullable=False),
    Column("finding_id", UUID(as_uuid=True), nullable=True),
    Column("title", String(255), nullable=False),
    Column("description", Text, nullable=True),
    Column("owner_id", UUID(as_uuid=True), nullable=True),
    Column("status", SQLEnum("TODO", "IN_PROGRESS", "DONE", "BLOCKED", name="TaskStatus", create_type=False), nullable=False),
    Column("priority", SQLEnum("LOW", "MEDIUM", "HIGH", "CRITICAL", name="TaskPriority", create_type=False), nullable=False),
    Column("due_date", DateTime(timezone=True), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    info={"skip_autogenerate": True},
)

users_table = Table(
    "users",
    shared_metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("name", String(255), nullable=False),
    Column("email", String(255), nullable=False),
    Column("role", SQLEnum("OWNER", "ADMIN", "MEMBER", "SUPER_ADMIN", "TENANT_OWNER", "TENANT_ADMIN", "COMPLIANCE_MANAGER", "DPO", "IT_ADMIN", "AUDITOR", name="UserRole", create_type=False), nullable=False),
    Column("company_id", UUID(as_uuid=True), nullable=False),
    info={"skip_autogenerate": True},
)
