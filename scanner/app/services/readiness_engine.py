import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field

from app.models.enums import (
    DataSensitivity,
    DataSourceStatus,
    DataSourceType,
    FindingCategory,
    FindingSeverity,
    FindingStatus,
)
from app.schemas.readiness import (
    CategoryScoreDetail,
    CategoryStatus,
    ReadinessColorBand,
    RelatedDataFieldSummary,
    SuggestedTaskSummary,
)

CATEGORY_LABEL_MAP: dict[FindingCategory, str] = {
    FindingCategory.ACCESS_CONTROL: "DPDP Section 8(5) - Access Control & Security Safeguards",
    FindingCategory.CONSENT: "DPDP Section 6 - Consent Management",
    FindingCategory.RETENTION: "DPDP Section 8(7) - Data Retention & Erasure",
    FindingCategory.PRIVACY_NOTICE: "DPDP Section 5 - Privacy Notice",
    FindingCategory.BREACH_RESPONSE: "DPDP Section 8(6) - Breach Notification & Response",
    FindingCategory.DATA_SUBJECT_REQUEST: "DPDP Sections 11-13 - Data Principal Rights",
    FindingCategory.THIRD_PARTY_PROCESSING: "DPDP Section 8(2) - Third-Party Data Processors",
}

_THIRD_PARTY_SOURCE_TYPES = frozenset(
    {DataSourceType.API, DataSourceType.WEBSITE_FORM, DataSourceType.APPLICATION}
)
_THIRD_PARTY_FIELD_TYPES = frozenset(
    {"COOKIE_ID", "DEVICE_ID", "USER_AGENT", "UPI_ID", "CARD_NUMBER"}
)


@dataclass(frozen=True)
class FieldSignal:
    """Non-sensitive field attributes used for readiness scoring."""

    field_name: str
    detected_data_type: str
    sensitivity: DataSensitivity
    location: str | None = None
    data_source_id: uuid.UUID | None = None
    retention_period: str | None = None
    is_encrypted: bool = False
    needs_review: bool = False


@dataclass(frozen=True)
class DataSourceSignal:
    """DataSource metadata used for readiness scoring."""

    id: uuid.UUID
    type: DataSourceType
    status: DataSourceStatus


@dataclass(frozen=True)
class DocumentSignal:
    """Governance document signal from Prisma-owned documents table."""

    doc_type: str
    status: str
    language: str = "EN"
    content_length: int = 0


@dataclass(frozen=True)
class ExistingFindingSignal:
    """Existing persisted finding status keyed by rule_code."""

    id: uuid.UUID
    rule_code: str
    status: FindingStatus


@dataclass(frozen=True)
class ComplianceContext:
    """All tenant-scoped inputs required for deterministic DPDP scoring."""

    company_id: uuid.UUID
    data_sources: Sequence[DataSourceSignal] = ()
    fields: Sequence[FieldSignal] = ()
    documents: Sequence[DocumentSignal] = ()
    existing_findings: dict[str, ExistingFindingSignal] = field(default_factory=dict)
    completed_rule_codes_via_tasks: frozenset[str] = frozenset()


@dataclass(frozen=True)
class GeneratedFindingSpec:
    """Deterministic compliance finding specification."""

    rule_code: str
    category: FindingCategory
    dpdp_control_category: str
    severity: FindingSeverity
    title: str
    description: str
    business_impact: str
    recommendation: str
    related_data_fields: list[RelatedDataFieldSummary]
    suggested_task: SuggestedTaskSummary
    data_source_id: uuid.UUID | None = None


@dataclass
class EvaluationOutput:
    """Result of evaluating readiness score and active findings."""

    overall_score: float
    color_band: ReadinessColorBand
    readiness_label: str
    has_data_inventory: bool
    data_sources_scanned: int
    total_data_sources: int
    personal_data_fields_detected: int
    critical_fields_count: int
    categories: list[CategoryScoreDetail]
    finding_specs: list[GeneratedFindingSpec]


def get_color_band(score: float) -> tuple[ReadinessColorBand, str]:
    """Map 0-100 readiness score to UI color band and plain-English label."""
    if score >= 80:
        return "GREEN", "Strong Readiness"
    if score >= 50:
        return "YELLOW", "Needs Attention"
    if score >= 30:
        return "ORANGE", "At Risk"
    return "RED", "Action Required"


def _cat_status(score: float, max_score: int) -> CategoryStatus:
    pct = (score / max_score) * 100 if max_score > 0 else 0
    if pct >= 80:
        return "PASS"
    if pct >= 45:
        return "WARNING"
    return "GAP"


def _is_rule_remediated(ctx: ComplianceContext, rule_code: str) -> bool:
    existing = ctx.existing_findings.get(rule_code)
    if existing and existing.status in {
        FindingStatus.RESOLVED,
        FindingStatus.ACCEPTED_RISK,
    }:
        return True
    return rule_code in ctx.completed_rule_codes_via_tasks


def _to_related_summaries(
    fields: Sequence[FieldSignal], limit: int = 12
) -> list[RelatedDataFieldSummary]:
    return [
        RelatedDataFieldSummary(
            field_name=f.field_name,
            detected_data_type=f.detected_data_type,
            sensitivity=f.sensitivity.value,
            location=f.location,
        )
        for f in fields[:limit]
    ]


def evaluate_company_readiness(ctx: ComplianceContext) -> EvaluationOutput:
    """Deterministically score DPDP readiness (0-100) and generate findings."""
    total_sources = len(ctx.data_sources)
    scanned_sources = sum(
        1 for ds in ctx.data_sources if ds.status == DataSourceStatus.COMPLETED
    )
    personal_fields = [
        f for f in ctx.fields if f.detected_data_type != "NON_PERSONAL_BUSINESS_DATA"
    ]
    critical_fields = [
        f for f in personal_fields if f.sensitivity == DataSensitivity.CRITICAL
    ]

    has_inventory = total_sources > 0 and (scanned_sources > 0 or len(ctx.fields) > 0)

    # Business Rule: If no data inventory exists, score is 0.
    if not has_inventory:
        zero_categories = [
            CategoryScoreDetail(
                category_key=key,
                label=label,
                description=desc,
                score=0.0,
                max_score=max_pts,
                percentage=0.0,
                status="GAP",
                reason="Connect and scan at least one data source to unlock your DPDP score.",
            )
            for key, label, desc, max_pts in (
                ("data_inventory", "Data Inventory", "Knowing what customer and employee data you store and where it lives.", 20),
                ("consent_management", "Consent Management", "Getting clear customer permission before collecting or messaging them.", 15),
                ("privacy_notice", "Privacy Notice", "Telling people in plain language why you collect their data.", 15),
                ("data_retention", "Data Retention", "Deleting old customer records instead of keeping them forever.", 10),
                ("access_control", "Access Control", "Encrypting sensitive IDs and limiting who can open them.", 15),
                ("breach_response", "Breach Response", "Having a step-by-step plan if a data leak happens.", 10),
                ("data_subject_requests", "Data Subject Requests", "Letting customers view, correct, or delete their personal data.", 10),
                ("third_party_processing", "Third-Party Processing", "Tracking vendors and tools that receive your customers' data.", 5),
            )
        ]
        color_band, label = get_color_band(0.0)
        return EvaluationOutput(
            overall_score=0.0,
            color_band=color_band,
            readiness_label=label,
            has_data_inventory=False,
            data_sources_scanned=scanned_sources,
            total_data_sources=total_sources,
            personal_data_fields_detected=len(personal_fields),
            critical_fields_count=len(critical_fields),
            categories=zero_categories,
            finding_specs=[],
        )

    findings: list[GeneratedFindingSpec] = []
    categories: list[CategoryScoreDetail] = []

    # -------------------------------------------------------------------------
    # 1. Data Inventory (20 points)
    # -------------------------------------------------------------------------
    coverage_ratio = scanned_sources / total_sources if total_sources > 0 else 0.0
    if scanned_sources == 0 and len(ctx.fields) > 0:
        coverage_ratio = 0.5
    review_fields = [f for f in personal_fields if f.needs_review]
    review_penalty = min(4.0, len(review_fields) * 1.0)
    inventory_score = round(max(4.0, (10.0 + 10.0 * coverage_ratio) - review_penalty), 1)
    inventory_reason = (
        f"{scanned_sources} of {total_sources} data source(s) scanned; "
        f"{len(personal_fields)} personal-data field(s) mapped."
    )
    if review_fields:
        inventory_reason += f" {len(review_fields)} field(s) need quick human review."
    categories.append(
        CategoryScoreDetail(
            category_key="data_inventory",
            label="Data Inventory",
            description="Knowing what customer and employee data you store and where it lives.",
            score=inventory_score,
            max_score=20,
            percentage=round((inventory_score / 20) * 100, 1),
            status=_cat_status(inventory_score, 20),
            reason=inventory_reason,
        )
    )

    # -------------------------------------------------------------------------
    # 2. Consent Management (15 points)
    # -------------------------------------------------------------------------
    contact_fields = [
        f
        for f in personal_fields
        if f.detected_data_type in {"EMAIL", "PHONE_NUMBER", "PHONE"}
    ]
    approved_consent = any(
        d.doc_type == "CONSENT_TEXT" and d.status == "APPROVED" for d in ctx.documents
    )
    draft_consent = any(d.doc_type == "CONSENT_TEXT" for d in ctx.documents)
    consent_remediated = _is_rule_remediated(ctx, "CONSENT_EMAIL_PHONE")

    if not contact_fields:
        consent_score = 15.0
        consent_reason = "No direct email or phone fields detected requiring marketing consent."
    elif approved_consent or consent_remediated:
        consent_score = 15.0
        consent_reason = "Clear consent capture is documented and active for contact fields."
    else:
        consent_score = 4.0 if draft_consent else 0.0
        consent_reason = (
            "Email or phone fields are collected without approved consent records."
        )
        findings.append(
            GeneratedFindingSpec(
                rule_code="CONSENT_EMAIL_PHONE",
                category=FindingCategory.CONSENT,
                dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.CONSENT],
                severity=FindingSeverity.HIGH,
                title="Marketing consent not captured for email/phone fields",
                description=(
                    f"Detected {len(contact_fields)} email/phone field(s) without an approved "
                    "DPDP consent notice or verifiable opt-in record."
                ),
                business_impact=(
                    "Sending promotions or onboarding messages without clear consent violates "
                    "DPDP Section 6 and risks regulatory penalties."
                ),
                recommendation=(
                    "Add an unticked consent checkbox with clear purpose text wherever "
                    "email or phone numbers are collected, and log consent timestamps."
                ),
                related_data_fields=_to_related_summaries(contact_fields),
                suggested_task=SuggestedTaskSummary(
                    title="Enable clear consent capture for email and phone forms",
                    description=(
                        "Add a DPDP-compliant consent checkbox and store consent timestamps "
                        "for all customer email and phone collection points."
                    ),
                    priority="HIGH",
                    dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.CONSENT],
                ),
                data_source_id=contact_fields[0].data_source_id,
            )
        )

    categories.append(
        CategoryScoreDetail(
            category_key="consent_management",
            label="Consent Management",
            description="Getting clear customer permission before collecting or messaging them.",
            score=consent_score,
            max_score=15,
            percentage=round((consent_score / 15) * 100, 1),
            status=_cat_status(consent_score, 15),
            reason=consent_reason,
        )
    )

    # -------------------------------------------------------------------------
    # 3. Privacy Notice (15 points)
    # -------------------------------------------------------------------------
    approved_notice = any(
        d.doc_type == "PRIVACY_NOTICE"
        and d.status == "APPROVED"
        and d.content_length >= 80
        for d in ctx.documents
    )
    partial_notice = any(d.doc_type == "PRIVACY_NOTICE" for d in ctx.documents)
    notice_remediated = _is_rule_remediated(ctx, "PRIVACY_NOTICE_MISSING")

    if approved_notice or notice_remediated:
        notice_score = 15.0
        notice_reason = "Approved privacy notice is published and covers collected data."
    else:
        notice_score = 6.0 if partial_notice else 0.0
        notice_reason = (
            "Privacy notice is in draft or incomplete."
            if partial_notice
            else "No privacy notice has been published for customers."
        )
        findings.append(
            GeneratedFindingSpec(
                rule_code="PRIVACY_NOTICE_MISSING",
                category=FindingCategory.PRIVACY_NOTICE,
                dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.PRIVACY_NOTICE],
                severity=FindingSeverity.HIGH,
                title="Privacy notice missing or incomplete",
                description=(
                    "Your organization does not yet have an approved DPDP Section 5 privacy "
                    "notice explaining what personal data is collected and why."
                ),
                business_impact=(
                    "Without a clear upfront notice, customer consent may be legally invalid "
                    "under the DPDP Act."
                ),
                recommendation=(
                    "Publish an approved privacy notice listing collected data categories, "
                    "purpose, Data Protection Officer contact details, and withdrawal rights."
                ),
                related_data_fields=_to_related_summaries(personal_fields, limit=8),
                suggested_task=SuggestedTaskSummary(
                    title="Publish approved DPDP privacy notice",
                    description=(
                        "Draft, review, and publish a plain-language privacy notice on your "
                        "website and customer onboarding screens."
                    ),
                    priority="HIGH",
                    dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.PRIVACY_NOTICE],
                ),
                data_source_id=personal_fields[0].data_source_id if personal_fields else None,
            )
        )

    categories.append(
        CategoryScoreDetail(
            category_key="privacy_notice",
            label="Privacy Notice",
            description="Telling people in plain language why you collect their data.",
            score=notice_score,
            max_score=15,
            percentage=round((notice_score / 15) * 100, 1),
            status=_cat_status(notice_score, 15),
            reason=notice_reason,
        )
    )

    # -------------------------------------------------------------------------
    # 4. Data Retention (10 points)
    # -------------------------------------------------------------------------
    missing_retention_fields = [
        f
        for f in personal_fields
        if not f.retention_period
        or f.retention_period.strip().upper() in {"UNDEFINED", "NONE", "AS_PER_BUSINESS_POLICY"}
    ]
    approved_retention_policy = any(
        d.doc_type == "RETENTION_POLICY" and d.status == "APPROVED" for d in ctx.documents
    )
    draft_retention_policy = any(
        d.doc_type == "RETENTION_POLICY" for d in ctx.documents
    )
    retention_remediated = _is_rule_remediated(ctx, "RETENTION_MISSING_PERIOD")

    if not personal_fields:
        retention_score = 10.0
        retention_reason = "No personal-data fields require retention schedules."
    elif (approved_retention_policy and not missing_retention_fields) or retention_remediated:
        retention_score = 10.0
        retention_reason = "Retention timelines are approved and mapped for personal data."
    else:
        if missing_retention_fields:
            retention_score = 2.0 if draft_retention_policy else 0.0
        else:
            # Scanner suggested retention periods, but company hasn't approved policy yet
            retention_score = 5.0 if draft_retention_policy else 3.0
        retention_reason = (
            "Personal data fields lack a confirmed retention and deletion schedule."
        )
        affected_retention = missing_retention_fields or personal_fields
        findings.append(
            GeneratedFindingSpec(
                rule_code="RETENTION_MISSING_PERIOD",
                category=FindingCategory.RETENTION,
                dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.RETENTION],
                severity=FindingSeverity.HIGH,
                title="No retention period defined for customer data",
                description=(
                    f"{len(affected_retention)} personal-data field(s) do not have an approved "
                    "organizational retention policy and automated deletion timeline."
                ),
                business_impact=(
                    "Keeping customer records indefinitely increases breach exposure and "
                    "violates DPDP Section 8(7) storage limitation obligations."
                ),
                recommendation=(
                    "Approve a data retention policy and configure automated purge or "
                    "anonymization rules once business or legal obligations expire."
                ),
                related_data_fields=_to_related_summaries(affected_retention),
                suggested_task=SuggestedTaskSummary(
                    title="Define and approve customer data retention timelines",
                    description=(
                        "Set deletion timeframes for customer, KYC, and log records and "
                        "approve the Retention Policy document."
                    ),
                    priority="HIGH",
                    dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.RETENTION],
                ),
                data_source_id=affected_retention[0].data_source_id,
            )
        )

    categories.append(
        CategoryScoreDetail(
            category_key="data_retention",
            label="Data Retention",
            description="Deleting old customer records instead of keeping them forever.",
            score=retention_score,
            max_score=10,
            percentage=round((retention_score / 10) * 100, 1),
            status=_cat_status(retention_score, 10),
            reason=retention_reason,
        )
    )

    # -------------------------------------------------------------------------
    # 5. Access Control (15 points)
    # -------------------------------------------------------------------------
    unencrypted_critical = [f for f in critical_fields if not f.is_encrypted]
    access_remediated = _is_rule_remediated(ctx, "ACCESS_CONTROL_CRITICAL_PII")

    if not critical_fields:
        access_score = 15.0
        access_reason = "No critical personal identifiers (e.g. Aadhaar, PAN, health) detected."
    elif access_remediated and not unencrypted_critical:
        access_score = 15.0
        access_reason = "Access controls and encryption are verified for critical fields."
    elif access_remediated:
        access_score = 12.0
        access_reason = "Documented access-control policy verified for critical data."
    else:
        access_score = 0.0 if unencrypted_critical else 5.0
        access_reason = (
            f"{len(critical_fields)} critical personal-data field(s) detected without "
            "documented access controls or verified encryption."
        )
        findings.append(
            GeneratedFindingSpec(
                rule_code="ACCESS_CONTROL_CRITICAL_PII",
                category=FindingCategory.ACCESS_CONTROL,
                dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.ACCESS_CONTROL],
                severity=FindingSeverity.CRITICAL,
                title="Critical personal data detected without documented access controls",
                description=(
                    f"Detected {len(critical_fields)} critical personal-data field(s) "
                    "(such as Aadhaar, PAN, passport, financial, or health data) without "
                    "documented role-based access controls and verified encryption."
                ),
                business_impact=(
                    "Unauthorized access to critical personal data carries the highest "
                    "statutory penalties under DPDP Section 8(5) (up to ₹250 Crore)."
                ),
                recommendation=(
                    "Enforce encryption at rest (AES-256), mask sensitive values in UIs "
                    "and logs, restrict access to essential staff via RBAC, and document your access policy."
                ),
                related_data_fields=_to_related_summaries(critical_fields),
                suggested_task=SuggestedTaskSummary(
                    title="Restrict access and encrypt critical personal data fields",
                    description=(
                        "Document an access-control policy, enforce role-based access, and "
                        "enable masking/encryption for Aadhaar, PAN, health, and bank fields."
                    ),
                    priority="CRITICAL",
                    dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.ACCESS_CONTROL],
                ),
                data_source_id=critical_fields[0].data_source_id,
            )
        )

    categories.append(
        CategoryScoreDetail(
            category_key="access_control",
            label="Access Control",
            description="Encrypting sensitive IDs and limiting who can open them.",
            score=access_score,
            max_score=15,
            percentage=round((access_score / 15) * 100, 1),
            status=_cat_status(access_score, 15),
            reason=access_reason,
        )
    )

    # -------------------------------------------------------------------------
    # 6. Breach Response (10 points)
    # -------------------------------------------------------------------------
    approved_breach = any(
        d.doc_type == "BREACH_RESPONSE_CHECKLIST" and d.status == "APPROVED"
        for d in ctx.documents
    )
    draft_breach = any(
        d.doc_type == "BREACH_RESPONSE_CHECKLIST" for d in ctx.documents
    )
    breach_remediated = _is_rule_remediated(ctx, "BREACH_RESPONSE_WORKFLOW")

    if approved_breach or breach_remediated:
        breach_score = 10.0
        breach_reason = "Breach-response checklist and notification workflow are active."
    else:
        breach_score = 4.0 if draft_breach else 0.0
        breach_reason = "No approved breach-response workflow configured."
        findings.append(
            GeneratedFindingSpec(
                rule_code="BREACH_RESPONSE_WORKFLOW",
                category=FindingCategory.BREACH_RESPONSE,
                dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.BREACH_RESPONSE],
                severity=FindingSeverity.HIGH,
                title="No breach-response workflow configured",
                description=(
                    "No approved incident triage or regulatory breach-notification "
                    "workflow is configured for your organization."
                ),
                business_impact=(
                    "DPDP Section 8(6) requires prompt notification to the Data Protection "
                    "Board of India and affected individuals during a security breach."
                ),
                recommendation=(
                    "Approve a breach-response playbook designating an incident owner, "
                    "72-hour assessment steps, and customer/DPBI notification templates."
                ),
                related_data_fields=_to_related_summaries(critical_fields or personal_fields, limit=6),
                suggested_task=SuggestedTaskSummary(
                    title="Configure data breach response and notification checklist",
                    description=(
                        "Approve a breach-response workflow with clear escalation contacts "
                        "and notification templates."
                    ),
                    priority="HIGH",
                    dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.BREACH_RESPONSE],
                ),
                data_source_id=None,
            )
        )

    categories.append(
        CategoryScoreDetail(
            category_key="breach_response",
            label="Breach Response",
            description="Having a step-by-step plan if a data leak happens.",
            score=breach_score,
            max_score=10,
            percentage=round((breach_score / 10) * 100, 1),
            status=_cat_status(breach_score, 10),
            reason=breach_reason,
        )
    )

    # -------------------------------------------------------------------------
    # 7. Data Subject Requests (10 points)
    # -------------------------------------------------------------------------
    approved_dsr = any(
        d.doc_type == "DATA_SUBJECT_REQUEST_WORKFLOW" and d.status == "APPROVED"
        for d in ctx.documents
    )
    draft_dsr = any(
        d.doc_type == "DATA_SUBJECT_REQUEST_WORKFLOW" for d in ctx.documents
    )
    dsr_remediated = _is_rule_remediated(ctx, "DSR_DELETION_WORKFLOW")
    if approved_dsr or dsr_remediated:
        dsr_score = 10.0
        dsr_reason = "Customer correction and data deletion request workflow is active."
    else:
        dsr_score = 4.0 if draft_dsr else 0.0
        dsr_reason = "No customer data deletion or correction request workflow configured."
        findings.append(
            GeneratedFindingSpec(
                rule_code="DSR_DELETION_WORKFLOW",
                category=FindingCategory.DATA_SUBJECT_REQUEST,
                dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.DATA_SUBJECT_REQUEST],
                severity=FindingSeverity.MEDIUM,
                title="No data deletion request workflow configured",
                description=(
                    "There is no documented workflow for customers or employees to request "
                    "correction or erasure of their personal data."
                ),
                business_impact=(
                    "Under DPDP Sections 11-13, failing to honor data correction or erasure "
                    "requests leads to user complaints and regulatory inquiries."
                ),
                recommendation=(
                    "Set up a dedicated privacy support email/portal and internal SLA to "
                    "verify identity and delete or correct records across systems."
                ),
                related_data_fields=_to_related_summaries(personal_fields, limit=6),
                suggested_task=SuggestedTaskSummary(
                    title="Set up customer data deletion & correction request process",
                    description=(
                        "Publish a contact channel for deletion/correction requests and "
                        "document the internal fulfillment steps."
                    ),
                    priority="MEDIUM",
                    dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.DATA_SUBJECT_REQUEST],
                ),
                data_source_id=None,
            )
        )

    categories.append(
        CategoryScoreDetail(
            category_key="data_subject_requests",
            label="Data Subject Requests",
            description="Letting customers view, correct, or delete their personal data.",
            score=dsr_score,
            max_score=10,
            percentage=round((dsr_score / 10) * 100, 1),
            status=_cat_status(dsr_score, 10),
            reason=dsr_reason,
        )
    )

    # -------------------------------------------------------------------------
    # 8. Third-Party Processing (5 points)
    # -------------------------------------------------------------------------
    uses_third_party = any(
        ds.type in _THIRD_PARTY_SOURCE_TYPES for ds in ctx.data_sources
    ) or any(f.detected_data_type in _THIRD_PARTY_FIELD_TYPES for f in personal_fields)

    approved_register = any(
        d.doc_type == "DATA_PROCESSING_REGISTER" and d.status == "APPROVED"
        for d in ctx.documents
    )
    draft_register = any(
        d.doc_type == "DATA_PROCESSING_REGISTER" for d in ctx.documents
    )
    tp_remediated = _is_rule_remediated(ctx, "THIRD_PARTY_PROCESSOR_UNDOCUMENTED")

    if not uses_third_party:
        tp_score = 5.0
        tp_reason = "No external third-party processor integrations detected."
    elif approved_register or tp_remediated:
        tp_score = 5.0
        tp_reason = "Third-party data processors are documented in your processing register."
    else:
        tp_score = 2.0 if draft_register else 0.0
        tp_reason = "Third-party processors or external APIs are used without vendor documentation."
        tp_fields = [
            f for f in personal_fields if f.detected_data_type in _THIRD_PARTY_FIELD_TYPES
        ] or personal_fields
        findings.append(
            GeneratedFindingSpec(
                rule_code="THIRD_PARTY_PROCESSOR_UNDOCUMENTED",
                category=FindingCategory.THIRD_PARTY_PROCESSING,
                dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.THIRD_PARTY_PROCESSING],
                severity=FindingSeverity.MEDIUM,
                title="Third-party processor not documented",
                description=(
                    "External APIs, web trackers, or payment/analytics processors appear to "
                    "handle personal data without an approved Data Processing Register."
                ),
                business_impact=(
                    "Under DPDP Section 8(2), your company remains legally responsible for "
                    "breaches at undocumented third-party vendors."
                ),
                recommendation=(
                    "List all third-party vendors (cloud, CRM, analytics, payments) in a "
                    "Data Processing Register and verify data-processing agreements."
                ),
                related_data_fields=_to_related_summaries(tp_fields, limit=6),
                suggested_task=SuggestedTaskSummary(
                    title="Document third-party vendors handling personal data",
                    description=(
                        "Create and approve a Data Processing Register listing each external "
                        "vendor, shared data fields, and security terms."
                    ),
                    priority="MEDIUM",
                    dpdp_control_category=CATEGORY_LABEL_MAP[FindingCategory.THIRD_PARTY_PROCESSING],
                ),
                data_source_id=tp_fields[0].data_source_id if tp_fields else None,
            )
        )

    categories.append(
        CategoryScoreDetail(
            category_key="third_party_processing",
            label="Third-Party Processing",
            description="Tracking vendors and tools that receive your customers' data.",
            score=tp_score,
            max_score=5,
            percentage=round((tp_score / 5) * 100, 1),
            status=_cat_status(tp_score, 5),
            reason=tp_reason,
        )
    )

    overall_score = round(sum(c.score for c in categories), 1)
    color_band, readiness_label = get_color_band(overall_score)

    return EvaluationOutput(
        overall_score=overall_score,
        color_band=color_band,
        readiness_label=readiness_label,
        has_data_inventory=True,
        data_sources_scanned=scanned_sources,
        total_data_sources=total_sources,
        personal_data_fields_detected=len(personal_fields),
        critical_fields_count=len(critical_fields),
        categories=categories,
        finding_specs=findings,
    )
