from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.models.enums import DocumentLanguage, DocumentType

DOCUMENT_DISCLAIMER = (
    "This document is a draft for internal review. "
    "Please obtain final legal review before publication."
)

_TEMPLATES_ROOT = Path(__file__).resolve().parent.parent / "templates"

_TEMPLATE_FILE_MAP: dict[DocumentType, str] = {
    DocumentType.PRIVACY_NOTICE: "privacy_notice.md.j2",
    DocumentType.CONSENT_TEXT: "consent_text.md.j2",
    DocumentType.RETENTION_POLICY: "retention_policy.md.j2",
    DocumentType.BREACH_RESPONSE_CHECKLIST: "breach_response_checklist.md.j2",
    DocumentType.DATA_PROCESSING_REGISTER: "data_processing_register.md.j2",
    DocumentType.DATA_SUBJECT_REQUEST_WORKFLOW: "data_subject_request_workflow.md.j2",
}

_DEFAULT_TITLES: dict[DocumentLanguage, dict[DocumentType, str]] = {
    DocumentLanguage.EN: {
        DocumentType.PRIVACY_NOTICE: "DPDP Section 5 Privacy Notice",
        DocumentType.CONSENT_TEXT: "DPDP Section 6 Consent Text",
        DocumentType.RETENTION_POLICY: "Data Retention & Erasure Policy",
        DocumentType.BREACH_RESPONSE_CHECKLIST: "Personal Data Breach Response Checklist",
        DocumentType.DATA_PROCESSING_REGISTER: "Data Processing Register (ROPA)",
        DocumentType.DATA_SUBJECT_REQUEST_WORKFLOW: "Data-Subject Request Workflow",
    },
    DocumentLanguage.TA: {
        DocumentType.PRIVACY_NOTICE: "தனியுரிமை அறிவிப்பு (DPDP பிரிவு 5)",
        DocumentType.CONSENT_TEXT: "ஒப்புதல் அறிவிப்பு மற்றும் சம்மத உரை (DPDP பிரிவு 6)",
        DocumentType.RETENTION_POLICY: "தரவு வைத்திருப்பு மற்றும் நீக்கக் கொள்கை",
        DocumentType.BREACH_RESPONSE_CHECKLIST: "தரவு மீறல் நடவடிக்கை சரிபார்ப்புப் பட்டியல்",
        DocumentType.DATA_PROCESSING_REGISTER: "தரவு செயலாக்கப் பதிவேடு (ROPA)",
        DocumentType.DATA_SUBJECT_REQUEST_WORKFLOW: "தரவு முதன்மையாளர் கோரிக்கை செயல்முறை",
    },
}

_DATA_TYPE_LABELS: dict[str, tuple[str, str]] = {
    "AADHAAR": ("Aadhaar Number", "ஆதார் எண்"),
    "PAN": ("PAN Card Number", "பான் எண்"),
    "PASSPORT": ("Passport Number", "பாஸ்போர்ட் எண்"),
    "DRIVING_LICENSE": ("Driving License", "ஓட்டுநர் உரிமம்"),
    "VOTER_ID": ("Voter ID", "வாக்காளர் அடையாள எண்"),
    "EMAIL": ("Email Address", "மின்னஞ்சல் முகவரி"),
    "PHONE_NUMBER": ("Phone Number", "தொலைபேசி எண்"),
    "PHONE": ("Phone Number", "தொலைபேசி எண்"),
    "FULL_NAME": ("Full Name", "முழுப் பெயர்"),
    "NAME": ("Name", "பெயர்"),
    "ADDRESS": ("Postal Address", "முகவரி"),
    "DATE_OF_BIRTH": ("Date of Birth", "பிறந்த தேதி"),
    "BANK_ACCOUNT": ("Bank Account Number", "வங்கிக் கணக்கு எண்"),
    "IFSC": ("IFSC Code", "IFSC குறியீடு"),
    "UPI_ID": ("UPI ID", "UPI அடையாளம்"),
    "CARD_NUMBER": ("Payment Card Reference", "கட்டண அட்டை விவரம்"),
    "IP_ADDRESS": ("IP Address", "IP முகவரி"),
    "COOKIE_ID": ("Cookie / Analytics ID", "குக்கீ / பகுப்பாய்வு அடையாளம்"),
    "DEVICE_ID": ("Device Identifier", "சாதன அடையாளம்"),
    "HEALTH_RECORD": ("Health Information", "மருத்துவத் தகவல்"),
    "BIOMETRIC": ("Biometric Identifier", "உயிரியல் அடையாளம்"),
}

_SENSITIVITY_TA: dict[str, str] = {
    "CRITICAL": "மிக முக்கியம் (Critical)",
    "HIGH": "உயர் (High)",
    "MEDIUM": "நடுத்தரம் (Medium)",
    "LOW": "குறைவு (Low)",
}

_RETENTION_TA: dict[str, str] = {
    "7_YEARS": "7 ஆண்டுகள்",
    "5_YEARS": "5 ஆண்டுகள்",
    "3_YEARS": "3 ஆண்டுகள்",
    "1_YEAR": "1 ஆண்டு",
    "90_DAYS": "90 நாட்கள்",
    "30_DAYS": "30 நாட்கள்",
}


@dataclass(frozen=True)
class CompanyProfileInput:
    """Normalized non-sensitive company profile for template rendering."""

    name: str
    industry: str = "Digital Services"
    website: str = "https://example.in"
    country: str = "IN"
    state: str = ""
    grievance_officer_name: str = "Data Protection & Grievance Officer"
    grievance_officer_email: str = "privacy@company.in"


@dataclass(frozen=True)
class DetectedFieldInput:
    """Sanitized detected field metadata (never includes raw personal values)."""

    field_name: str
    detected_data_type: str
    sensitivity: str
    source_name: str
    location: str = ""
    purpose: str = "Service delivery and statutory compliance"
    lawful_basis: str = "CONSENT"
    retention_period: str = "As per organization retention policy"
    is_encrypted: bool = False


@dataclass(frozen=True)
class DataSourceInput:
    """Data source inventory item summary."""

    name: str
    type: str
    status: str
    field_count: int = 0


@dataclass(frozen=True)
class ProcessorInput:
    """Third-party processor summary."""

    name: str
    purpose: str
    data_shared: str
    location: str = "India"
    dpa_signed: bool = False


@dataclass(frozen=True)
class RetentionConfigInput:
    """Retention settings context."""

    default_period: str = "3 years after account closure"
    deletion_method: str = "Cryptographic erasure and irreversible anonymization"
    review_cycle: str = "Quarterly"
    category_schedules: list[dict[str, str]] = field(default_factory=list)


class DocumentTemplateEngine:
    """Deterministic Jinja2 template engine for English and Tamil DPDP documents."""

    def __init__(self, templates_dir: Path | None = None) -> None:
        base_dir = templates_dir or _TEMPLATES_ROOT
        self.markdown_env = Environment(
            loader=FileSystemLoader(str(base_dir)),
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.html_env = Environment(
            loader=FileSystemLoader(str(base_dir)),
            autoescape=select_autoescape(["html", "xml", "j2"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    @staticmethod
    def default_title(document_type: DocumentType, language: DocumentLanguage) -> str:
        """Return localized deterministic default document title."""
        return _DEFAULT_TITLES[language][document_type]

    @staticmethod
    def _format_type_label(data_type: str, tamil: bool = False) -> str:
        pair = _DATA_TYPE_LABELS.get(data_type.upper())
        if pair:
            return pair[1] if tamil else pair[0]
        return data_type.replace("_", " ").title()

    @staticmethod
    def _format_retention(retention: str | None, tamil: bool = False) -> str:
        if not retention or retention.strip().upper() in {"UNDEFINED", "NONE"}:
            return "நிறுவனக் கொள்கைப்படி" if tamil else "As per retention policy"
        upper = retention.strip().upper()
        if tamil and upper in _RETENTION_TA:
            return _RETENTION_TA[upper]
        return retention.replace("_", " ").title()

    def build_context(
        self,
        *,
        company: CompanyProfileInput,
        data_sources: list[DataSourceInput],
        detected_fields: list[DetectedFieldInput],
        purposes: list[str],
        third_party_processors: list[ProcessorInput],
        retention_settings: RetentionConfigInput,
        document_version: int = 1,
        generated_at: str | None = None,
    ) -> dict[str, Any]:
        """Assemble normalized Jinja2 rendering context without any raw PII."""
        fields_ctx = [
            {
                "field_name": f.field_name,
                "detected_data_type": f.detected_data_type,
                "type_label": self._format_type_label(f.detected_data_type, tamil=False),
                "type_label_ta": self._format_type_label(f.detected_data_type, tamil=True),
                "sensitivity": f.sensitivity,
                "sensitivity_ta": _SENSITIVITY_TA.get(f.sensitivity, f.sensitivity),
                "source_name": f.source_name,
                "location": f.location,
                "purpose": f.purpose or "Service delivery and regulatory compliance",
                "lawful_basis": f.lawful_basis or "CONSENT",
                "retention_period": self._format_retention(f.retention_period, tamil=False),
                "retention_period_ta": self._format_retention(f.retention_period, tamil=True),
                "is_encrypted": f.is_encrypted,
            }
            for f in detected_fields
        ]
        critical_count = sum(1 for f in detected_fields if f.sensitivity == "CRITICAL")
        unencrypted_critical = sum(
            1
            for f in detected_fields
            if f.sensitivity == "CRITICAL" and not f.is_encrypted
        )

        return {
            "company": {
                "name": company.name,
                "industry": company.industry or "Digital Services",
                "website": company.website or "https://example.in",
                "country": company.country or "IN",
                "state": company.state or "",
                "grievance_officer_name": company.grievance_officer_name,
                "grievance_officer_email": company.grievance_officer_email,
            },
            "data_sources": [
                {
                    "name": ds.name,
                    "type": ds.type,
                    "status": ds.status,
                    "field_count": ds.field_count,
                }
                for ds in data_sources
            ],
            "detected_fields": fields_ctx,
            "purposes": purposes
            or [
                "Customer onboarding, authentication, and service delivery",
                "Statutory KYC, tax, and regulatory compliance",
                "Security monitoring and fraud prevention",
            ],
            "third_party_processors": [
                {
                    "name": tp.name,
                    "purpose": tp.purpose,
                    "data_shared": tp.data_shared,
                    "location": tp.location,
                    "dpa_signed": tp.dpa_signed,
                }
                for tp in third_party_processors
            ],
            "retention_settings": {
                "default_period": retention_settings.default_period,
                "deletion_method": retention_settings.deletion_method,
                "review_cycle": retention_settings.review_cycle,
                "category_schedules": retention_settings.category_schedules,
            },
            "metadata": {
                "generated_at": generated_at or datetime.now(UTC).strftime("%Y-%m-%d"),
                "document_version": document_version,
                "total_sources": len(data_sources),
                "total_fields_count": len(detected_fields),
                "critical_fields_count": critical_count,
                "unencrypted_critical_count": unencrypted_critical,
                "disclaimer": DOCUMENT_DISCLAIMER,
            },
        }

    def render_markdown(
        self,
        document_type: DocumentType,
        language: DocumentLanguage,
        context: dict[str, Any],
    ) -> str:
        """Render a deterministic Markdown draft via Jinja2."""
        lang_folder = language.value.lower()
        template_file = _TEMPLATE_FILE_MAP[document_type]
        template = self.markdown_env.get_template(f"documents/{lang_folder}/{template_file}")
        rendered = template.render(**context).strip()
        if DOCUMENT_DISCLAIMER not in rendered:
            rendered = f"> **Disclaimer:** {DOCUMENT_DISCLAIMER}\n\n{rendered}"
        return rendered + "\n"

    def render_export_html(self, context: dict[str, Any]) -> str:
        """Render standalone printable HTML wrapper via Jinja2."""
        template = self.html_env.get_template("export/document.html.j2")
        return template.render(**context)
