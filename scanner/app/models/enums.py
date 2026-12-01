import enum


class DataSourceType(enum.StrEnum):
    WEBSITE_FORM = "WEBSITE_FORM"
    DATABASE_SCHEMA = "DATABASE_SCHEMA"
    CSV_FILE = "CSV_FILE"
    APPLICATION = "APPLICATION"
    API = "API"
    MANUAL_ENTRY = "MANUAL_ENTRY"


class DataSourceStatus(enum.StrEnum):
    PENDING = "PENDING"
    SCANNING = "SCANNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class DataSensitivity(enum.StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class FindingCategory(enum.StrEnum):
    CONSENT = "CONSENT"
    RETENTION = "RETENTION"
    ACCESS_CONTROL = "ACCESS_CONTROL"
    PRIVACY_NOTICE = "PRIVACY_NOTICE"
    BREACH_RESPONSE = "BREACH_RESPONSE"
    DATA_SUBJECT_REQUEST = "DATA_SUBJECT_REQUEST"
    THIRD_PARTY_PROCESSING = "THIRD_PARTY_PROCESSING"


class FindingSeverity(enum.StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class FindingStatus(enum.StrEnum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    ACCEPTED_RISK = "ACCEPTED_RISK"


class ScanJobStatus(enum.StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class DocumentType(enum.StrEnum):
    PRIVACY_NOTICE = "PRIVACY_NOTICE"
    CONSENT_TEXT = "CONSENT_TEXT"
    RETENTION_POLICY = "RETENTION_POLICY"
    BREACH_RESPONSE_CHECKLIST = "BREACH_RESPONSE_CHECKLIST"
    DATA_PROCESSING_REGISTER = "DATA_PROCESSING_REGISTER"
    DATA_SUBJECT_REQUEST_WORKFLOW = "DATA_SUBJECT_REQUEST_WORKFLOW"


class DocumentLanguage(enum.StrEnum):
    EN = "EN"
    TA = "TA"


class DocumentStatus(enum.StrEnum):
    DRAFT = "DRAFT"
    REVIEW = "REVIEW"
    APPROVED = "APPROVED"


class ConsentType(enum.StrEnum):
    MARKETING = "MARKETING"
    ANALYTICS = "ANALYTICS"
    COOKIES = "COOKIES"
    DATA_PROCESSING = "DATA_PROCESSING"


class ConsentStatus(enum.StrEnum):
    GRANTED = "GRANTED"
    WITHDRAWN = "WITHDRAWN"
    EXPIRED = "EXPIRED"


class ConsentSource(enum.StrEnum):
    WEB_FORM = "WEB_FORM"
    APP = "APP"
    WHATSAPP = "WHATSAPP"
    OFFLINE = "OFFLINE"


class DataSubjectRequestType(enum.StrEnum):
    ACCESS = "ACCESS"
    CORRECTION = "CORRECTION"
    ERASURE = "ERASURE"
    GRIEVANCE = "GRIEVANCE"
    PORTABILITY = "PORTABILITY"


class DataSubjectRequestStatus(enum.StrEnum):
    RECEIVED = "RECEIVED"
    IN_REVIEW = "IN_REVIEW"
    AWAITING_INFO = "AWAITING_INFO"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"


class BreachSeverity(enum.StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class BreachStatus(enum.StrEnum):
    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    CONTAINED = "CONTAINED"
    RESOLVED = "RESOLVED"
