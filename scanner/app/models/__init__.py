"""SQLAlchemy models for Scanner microservice."""
import app.models.shared_tables  # noqa: F401 - register shared tables on Base.metadata
from app.models.ai_log import AiInteractionLog
from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.compliance_ops import (
    BreachIncident,
    ComplianceAuditLog,
    ConsentRecord,
    DataSubjectRequest,
    NotificationRecord,
)
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.document_version import DocumentVersion
from app.models.enums import (
    BreachSeverity,
    BreachStatus,
    ConsentSource,
    ConsentStatus,
    ConsentType,
    DataSensitivity,
    DataSourceStatus,
    DataSourceType,
    DataSubjectRequestStatus,
    DataSubjectRequestType,
    DocumentLanguage,
    DocumentStatus,
    DocumentType,
    FindingCategory,
    FindingSeverity,
    FindingStatus,
    ScanJobStatus,
)
from app.models.finding import Finding
from app.models.scan_job import ScanJob

__all__ = [
    "Base",
    "UUIDMixin",
    "TimestampMixin",
    "AiInteractionLog",
    "DataSource",
    "DataField",
    "DocumentVersion",
    "ConsentRecord",
    "DataSubjectRequest",
    "BreachIncident",
    "ComplianceAuditLog",
    "NotificationRecord",
    "Finding",
    "ScanJob",
    "DataSourceType",
    "DataSourceStatus",
    "DataSensitivity",
    "DocumentType",
    "DocumentLanguage",
    "DocumentStatus",
    "ConsentType",
    "ConsentStatus",
    "ConsentSource",
    "DataSubjectRequestType",
    "DataSubjectRequestStatus",
    "BreachSeverity",
    "BreachStatus",
    "FindingCategory",
    "FindingSeverity",
    "FindingStatus",
    "ScanJobStatus",
]
