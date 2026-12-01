from __future__ import annotations

import re
import uuid
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.compliance_ops import (
    BreachIncident,
    ConsentRecord,
    DataSubjectRequest,
)
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import (
    BreachSeverity,
    BreachStatus,
    ConsentStatus,
    DataSensitivity,
    DataSourceStatus,
    DataSubjectRequestStatus,
    FindingSeverity,
    FindingStatus,
)
from app.models.finding import Finding
from app.models.shared_tables import (
    companies_table,
    compliance_tasks_table,
    documents_table,
)
from app.rules.catalog import DataCategory, get_rule_for_type
from app.schemas.readiness import CategoryScoreDetail, TaskPriorityLiteral
from app.schemas.report import (
    REPORT_DISCLAIMER,
    ActionPlanItem,
    BreachReadinessSection,
    CompanyOverviewSection,
    ComplianceTasksSummarySection,
    ConsentAndRequestsSection,
    ConsentStatusSummary,
    CriticalRisksSummary,
    DataInventorySummarySection,
    DataSubjectRequestsSummary,
    LabelCountItem,
    OverallScoreSection,
    PersonalDataCategoryCount,
    PersonalDataTypeCount,
    ReadinessReportResponse,
    ReportDataSourceOption,
    ReportFindingItem,
    ReportTaskItem,
    ScoreTrendPoint,
    SeverityCountItem,
    TaskPriorityBreakdown,
)
from app.services.readiness_engine import (
    CATEGORY_LABEL_MAP,
    ComplianceContext,
    DataSourceSignal,
    DocumentSignal,
    ExistingFindingSignal,
    FieldSignal,
    evaluate_company_readiness,
)

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_DEFAULT_BRAND_COLOR = "#059669"

_DATA_CATEGORY_LABELS: dict[str, str] = {
    DataCategory.DIRECT_IDENTIFIER.value: "Direct Identifiers",
    DataCategory.FINANCIAL_DATA.value: "Financial Data",
    DataCategory.SENSITIVE_PERSONAL_DATA.value: "Sensitive Personal Data",
    DataCategory.TECHNICAL_IDENTIFIER.value: "Technical Identifiers",
    DataCategory.EMPLOYMENT_DATA.value: "Employment Data",
    DataCategory.BUSINESS_DATA.value: "Business / Other",
}

_OPEN_FINDING_STATUSES = frozenset({FindingStatus.OPEN, FindingStatus.IN_PROGRESS})
_RESOLVED_FINDING_STATUSES = frozenset(
    {FindingStatus.RESOLVED, FindingStatus.ACCEPTED_RISK}
)
_OPEN_DSR_STATUSES = frozenset(
    {
        DataSubjectRequestStatus.RECEIVED,
        DataSubjectRequestStatus.IN_REVIEW,
        DataSubjectRequestStatus.AWAITING_INFO,
    }
)


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def sanitize_brand_color(raw: str | None) -> tuple[str, bool]:
    """Return a validated 6-digit hex color or fallback default."""
    if raw and _HEX_COLOR_RE.fullmatch(raw.strip()):
        return raw.strip().upper(), True
    return _DEFAULT_BRAND_COLOR, False


class ReportService:
    """Tenant-isolated executive DPDP Readiness Report generator (deterministic)."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def generate_readiness_report(
        self,
        company_id: uuid.UUID,
        start_date: date | None = None,
        end_date: date | None = None,
        data_source_id: uuid.UUID | None = None,
    ) -> ReadinessReportResponse:
        """Assemble the 11-section executive readiness report for a company."""
        now = datetime.now(UTC)
        start_dt = (
            datetime.combine(start_date, time.min, tzinfo=UTC)
            if start_date is not None
            else None
        )
        end_dt = (
            datetime.combine(end_date, time.max, tzinfo=UTC)
            if end_date is not None
            else None
        )

        # 1. Load Company record (tenant check)
        company_res = await self.db.execute(
            select(companies_table).where(companies_table.c.id == company_id)
        )
        company_row = company_res.fetchone()
        if company_row is None:
            raise NotFoundError("Company", company_id)
        company = dict(company_row._mapping)

        brand_color, brand_configured = sanitize_brand_color(company.get("brand_color"))

        # 2. Load DataSources & validate optional data_source_id filter
        ds_res = await self.db.execute(
            select(DataSource).where(DataSource.company_id == company_id)
        )
        all_sources = list(ds_res.scalars().all())
        all_sources.sort(key=lambda s: _ensure_utc(s.created_at))

        selected_source: DataSource | None = None
        if data_source_id is not None:
            selected_source = next(
                (s for s in all_sources if s.id == data_source_id), None
            )
            if selected_source is None:
                raise NotFoundError("DataSource", data_source_id)

        filtered_sources = [selected_source] if selected_source else list(all_sources)
        if end_dt is not None:
            filtered_sources = [
                s for s in filtered_sources if _ensure_utc(s.created_at) <= end_dt
            ]
        source_ids = [s.id for s in filtered_sources]

        # 3. Load DataFields scoped to filtered data sources
        all_fields: list[DataField] = []
        if source_ids:
            df_res = await self.db.execute(
                select(DataField).where(DataField.data_source_id.in_(source_ids))
            )
            all_fields = list(df_res.scalars().all())
        filtered_fields = [
            f
            for f in all_fields
            if end_dt is None or _ensure_utc(f.created_at) <= end_dt
        ]

        # 4. Load Governance Documents
        doc_res = await self.db.execute(
            select(documents_table).where(documents_table.c.company_id == company_id)
        )
        all_docs = [dict(r._mapping) for r in doc_res.fetchall()]
        filtered_docs = [
            d
            for d in all_docs
            if end_dt is None or _ensure_utc(d["created_at"]) <= end_dt
        ]

        # 5. Load Findings & Tasks (scoped by company, optional data_source_id, and date range)
        finding_res = await self.db.execute(
            select(Finding).where(Finding.company_id == company_id)
        )
        all_findings = list(finding_res.scalars().all())

        task_res = await self.db.execute(
            select(compliance_tasks_table).where(
                compliance_tasks_table.c.company_id == company_id
            )
        )
        all_tasks = [dict(r._mapping) for r in task_res.fetchall()]

        scoped_findings = [
            f
            for f in all_findings
            if (data_source_id is None or f.data_source_id == data_source_id)
            and self._in_date_window(f.created_at, start_dt, end_dt)
        ]
        scoped_finding_ids = {f.id for f in scoped_findings}
        scoped_tasks = [
            t
            for t in all_tasks
            if (
                data_source_id is None
                or (t.get("finding_id") in scoped_finding_ids)
            )
            and self._in_date_window(t["created_at"], start_dt, end_dt)
        ]

        # 6. Load Consent, DSR, and Breach Incidents (filtered by date range)
        consent_res = await self.db.execute(
            select(ConsentRecord).where(ConsentRecord.company_id == company_id)
        )
        consents = [
            c
            for c in consent_res.scalars().all()
            if self._in_date_window(c.captured_at, start_dt, end_dt)
        ]

        dsr_res = await self.db.execute(
            select(DataSubjectRequest).where(
                DataSubjectRequest.company_id == company_id
            )
        )
        requests = [
            r
            for r in dsr_res.scalars().all()
            if self._in_date_window(r.received_at, start_dt, end_dt)
        ]

        breach_res = await self.db.execute(
            select(BreachIncident).where(BreachIncident.company_id == company_id)
        )
        breaches = [
            b
            for b in breach_res.scalars().all()
            if self._in_date_window(b.detected_at, start_dt, end_dt)
        ]

        # 7. Evaluate Readiness Score & Trend
        current_eval = self._evaluate_at(
            company_id=company_id,
            sources=filtered_sources,
            fields=filtered_fields,
            docs=filtered_docs,
            findings=scoped_findings,
            tasks=scoped_tasks,
            as_of=end_dt or now,
        )
        score_trend = self._build_score_trend(
            company_id=company_id,
            sources=filtered_sources,
            fields=filtered_fields,
            docs=filtered_docs,
            findings=scoped_findings,
            tasks=scoped_tasks,
            start_dt=start_dt,
            end_dt=end_dt or now,
        )
        score_delta = (
            round(current_eval.overall_score - score_trend[0].score, 1)
            if score_trend
            else 0.0
        )

        # 8. Build Report Sections
        company_overview = CompanyOverviewSection(
            company_id=company_id,
            company_name=str(company["name"]),
            industry=company.get("industry"),
            website=company.get("website"),
            country=str(company.get("country") or "IN"),
            state=company.get("state"),
            brand_color=brand_color,
            brand_color_configured=brand_configured,
            generated_at=now,
            date_range_start=start_date,
            date_range_end=end_date,
            selected_data_source_id=selected_source.id if selected_source else None,
            selected_data_source_name=selected_source.name if selected_source else None,
            available_data_sources=[
                ReportDataSourceOption(
                    id=s.id,
                    name=s.name,
                    type=s.type.value,
                    status=s.status.value,
                )
                for s in all_sources
            ],
        )

        overall_score_section = OverallScoreSection(
            overall_score=current_eval.overall_score,
            max_score=100,
            color_band=current_eval.color_band,
            readiness_label=current_eval.readiness_label,
            has_data_inventory=current_eval.has_data_inventory,
            score_delta=score_delta,
            evaluated_at=now,
            score_trend=score_trend,
        )

        inventory_summary = self._build_inventory_summary(
            sources=filtered_sources, fields=filtered_fields
        )
        (
            critical_summary,
            critical_risks,
            findings_by_severity,
            high_priority_findings,
        ) = self._build_findings_sections(scoped_findings)
        tasks_summary = self._build_tasks_summary(scoped_tasks, now=now)
        consent_and_requests = self._build_consent_and_requests(
            consents=consents, requests=requests, now=now
        )
        breach_category = next(
            (
                c
                for c in current_eval.categories
                if c.category_key == "breach_response"
            ),
            CategoryScoreDetail(
                category_key="breach_response",
                label="Breach Response",
                description="Having a step-by-step plan if a data leak happens.",
                score=0.0,
                max_score=10,
                percentage=0.0,
                status="GAP",
                reason="No breach response workflow evaluated.",
            ),
        )
        breach_readiness = self._build_breach_readiness(
            breaches=breaches,
            docs=filtered_docs,
            breach_category=breach_category,
            now=now,
        )
        action_plan = self._build_30_day_action_plan(
            has_inventory=current_eval.has_data_inventory,
            critical_risks=critical_risks,
            high_priority_findings=high_priority_findings,
            all_findings=scoped_findings,
            inventory_summary=inventory_summary,
            consent_and_requests=consent_and_requests,
            breach_readiness=breach_readiness,
            docs=filtered_docs,
        )

        return ReadinessReportResponse(
            company_overview=company_overview,
            overall_score=overall_score_section,
            score_breakdown=current_eval.categories,
            data_inventory_summary=inventory_summary,
            critical_risks_summary=critical_summary,
            critical_risks=critical_risks,
            findings_by_severity=findings_by_severity,
            high_priority_findings=high_priority_findings,
            compliance_tasks=tasks_summary,
            consent_and_requests=consent_and_requests,
            breach_readiness=breach_readiness,
            recommended_action_plan=action_plan,
            disclaimer=REPORT_DISCLAIMER,
            is_legal_advice=False,
        )

    @staticmethod
    def _in_date_window(
        dt: datetime | None,
        start_dt: datetime | None,
        end_dt: datetime | None,
    ) -> bool:
        if dt is None:
            return True
        utc_dt = _ensure_utc(dt)
        if start_dt is not None and utc_dt < start_dt:
            return False
        if end_dt is not None and utc_dt > end_dt:
            return False
        return True

    @staticmethod
    def _evaluate_at(
        *,
        company_id: uuid.UUID,
        sources: list[DataSource],
        fields: list[DataField],
        docs: list[dict[str, Any]],
        findings: list[Finding],
        tasks: list[dict[str, Any]],
        as_of: datetime,
    ):
        as_of_sources = [
            DataSourceSignal(
                id=s.id,
                type=s.type,
                status=(
                    s.status
                    if (
                        s.status == DataSourceStatus.COMPLETED
                        and _ensure_utc(s.updated_at) <= as_of
                    )
                    or _ensure_utc(s.created_at) <= as_of
                    and s.status == DataSourceStatus.COMPLETED
                    and _ensure_utc(s.updated_at) <= as_of
                    else DataSourceStatus.PENDING
                ),
            )
            for s in sources
            if _ensure_utc(s.created_at) <= as_of
        ]
        # Keep active source ids only
        active_source_ids = {s.id for s in as_of_sources}
        as_of_fields = [
            FieldSignal(
                field_name=f.field_name,
                detected_data_type=f.detected_data_type,
                sensitivity=f.sensitivity,
                location=f.location,
                data_source_id=f.data_source_id,
                retention_period=f.retention_period,
                is_encrypted=f.is_encrypted,
                needs_review=f.needs_review,
            )
            for f in fields
            if f.data_source_id in active_source_ids
            and _ensure_utc(f.created_at) <= as_of
        ]

        as_of_docs = []
        for d in docs:
            if _ensure_utc(d["created_at"]) > as_of:
                continue
            raw_status = str(d["status"])
            approved_at = d.get("reviewed_at") or d.get("updated_at") or d["created_at"]
            eff_status = (
                raw_status
                if raw_status != "APPROVED" or _ensure_utc(approved_at) <= as_of
                else "DRAFT"
            )
            as_of_docs.append(
                DocumentSignal(
                    doc_type=str(d["type"]),
                    status=eff_status,
                    language=str(d.get("language", "EN")),
                    content_length=len(str(d.get("content") or "").strip()),
                )
            )

        existing_findings: dict[str, ExistingFindingSignal] = {}
        finding_id_to_rule: dict[uuid.UUID, str] = {}
        for f in findings:
            if _ensure_utc(f.created_at) > as_of or not f.rule_code:
                continue
            eff_status = (
                f.status
                if f.status not in _RESOLVED_FINDING_STATUSES
                or _ensure_utc(f.updated_at) <= as_of
                else FindingStatus.OPEN
            )
            existing_findings[f.rule_code] = ExistingFindingSignal(
                id=f.id, rule_code=f.rule_code, status=eff_status
            )
            finding_id_to_rule[f.id] = f.rule_code

        completed_rules_via_tasks = frozenset(
            finding_id_to_rule[t["finding_id"]]
            for t in tasks
            if t.get("status") == "DONE"
            and _ensure_utc(t["updated_at"]) <= as_of
            and t.get("finding_id") in finding_id_to_rule
        )

        ctx = ComplianceContext(
            company_id=company_id,
            data_sources=as_of_sources,
            fields=as_of_fields,
            documents=as_of_docs,
            existing_findings=existing_findings,
            completed_rule_codes_via_tasks=completed_rules_via_tasks,
        )
        return evaluate_company_readiness(ctx)

    def _build_score_trend(
        self,
        *,
        company_id: uuid.UUID,
        sources: list[DataSource],
        fields: list[DataField],
        docs: list[dict[str, Any]],
        findings: list[Finding],
        tasks: list[dict[str, Any]],
        start_dt: datetime | None,
        end_dt: datetime,
    ) -> list[ScoreTrendPoint]:
        """Build a chronological series of deterministic score checkpoints."""
        window_end = end_dt
        window_start = start_dt or (window_end - timedelta(days=30))
        if window_start > window_end:
            window_start = window_end

        # Build 6 evenly spaced daily checkpoints across the reporting window
        total_seconds = max(1.0, (window_end - window_start).total_seconds())
        checkpoints: list[datetime] = []
        steps = 5
        for idx in range(steps + 1):
            cp = window_start + timedelta(seconds=(total_seconds * idx) / steps)
            checkpoints.append(cp)

        # Deduplicate by calendar day while keeping the latest timestamp per day
        by_day: dict[str, datetime] = {}
        for cp in checkpoints:
            day_key = cp.date().isoformat()
            if day_key not in by_day or cp > by_day[day_key]:
                by_day[day_key] = cp
        by_day[window_end.date().isoformat()] = window_end

        points: list[ScoreTrendPoint] = []
        for day_key in sorted(by_day.keys()):
            cp = by_day[day_key]
            ev = self._evaluate_at(
                company_id=company_id,
                sources=sources,
                fields=fields,
                docs=docs,
                findings=findings,
                tasks=tasks,
                as_of=cp,
            )
            open_findings_at = sum(
                1
                for f in findings
                if _ensure_utc(f.created_at) <= cp
                and (
                    f.status in _OPEN_FINDING_STATUSES
                    or _ensure_utc(f.updated_at) > cp
                )
            )
            completed_tasks_at = sum(
                1
                for t in tasks
                if _ensure_utc(t["created_at"]) <= cp
                and t.get("status") == "DONE"
                and _ensure_utc(t["updated_at"]) <= cp
            )
            points.append(
                ScoreTrendPoint(
                    date=day_key,
                    label=cp.strftime("%b %d"),
                    score=ev.overall_score,
                    open_findings=open_findings_at,
                    completed_tasks=completed_tasks_at,
                )
            )
        return points

    @staticmethod
    def _build_inventory_summary(
        sources: list[DataSource], fields: list[DataField]
    ) -> DataInventorySummarySection:
        personal_fields = [
            f for f in fields if f.detected_data_type != "NON_PERSONAL_BUSINESS_DATA"
        ]
        critical_fields = [
            f for f in personal_fields if f.sensitivity == DataSensitivity.CRITICAL
        ]
        high_fields = [
            f for f in personal_fields if f.sensitivity == DataSensitivity.HIGH
        ]
        medium_fields = [
            f for f in personal_fields if f.sensitivity == DataSensitivity.MEDIUM
        ]
        low_fields = [
            f for f in personal_fields if f.sensitivity == DataSensitivity.LOW
        ]
        encrypted_critical = sum(1 for f in critical_fields if f.is_encrypted)
        needs_review = sum(1 for f in personal_fields if f.needs_review)

        cat_counts: Counter[str] = Counter()
        cat_critical: Counter[str] = Counter()
        type_counts: Counter[str] = Counter()
        type_sensitivity: dict[str, str] = {}

        for f in personal_fields:
            cat_key = f.category or get_rule_for_type(f.detected_data_type).category.value
            cat_counts[cat_key] += 1
            if f.sensitivity == DataSensitivity.CRITICAL:
                cat_critical[cat_key] += 1
            type_counts[f.detected_data_type] += 1
            type_sensitivity[f.detected_data_type] = f.sensitivity.value

        total_personal = len(personal_fields)
        categories = [
            PersonalDataCategoryCount(
                category_key=cat_key,
                label=_DATA_CATEGORY_LABELS.get(
                    cat_key, cat_key.replace("_", " ").title()
                ),
                field_count=count,
                critical_count=cat_critical.get(cat_key, 0),
                percentage=round((count / total_personal) * 100, 1)
                if total_personal > 0
                else 0.0,
            )
            for cat_key, count in cat_counts.most_common()
        ]

        top_types = [
            PersonalDataTypeCount(
                data_type=dt,
                count=cnt,
                sensitivity=type_sensitivity.get(dt, "MEDIUM"),
            )
            for dt, cnt in type_counts.most_common(8)
        ]

        return DataInventorySummarySection(
            total_data_sources=len(sources),
            scanned_data_sources=sum(
                1 for s in sources if s.status == DataSourceStatus.COMPLETED
            ),
            total_fields_detected=len(fields),
            personal_data_fields_count=total_personal,
            critical_fields_count=len(critical_fields),
            high_fields_count=len(high_fields),
            medium_fields_count=len(medium_fields),
            low_fields_count=len(low_fields),
            encrypted_critical_fields_count=encrypted_critical,
            needs_review_count=needs_review,
            categories=categories,
            top_data_types=top_types,
        )

    @staticmethod
    def _build_findings_sections(
        findings: list[Finding],
    ) -> tuple[
        CriticalRisksSummary,
        list[ReportFindingItem],
        list[SeverityCountItem],
        list[ReportFindingItem],
    ]:
        severity_order = [
            FindingSeverity.CRITICAL,
            FindingSeverity.HIGH,
            FindingSeverity.MEDIUM,
            FindingSeverity.LOW,
        ]
        by_severity: list[SeverityCountItem] = []
        for sev in severity_order:
            sev_items = [f for f in findings if f.severity == sev]
            open_cnt = sum(1 for f in sev_items if f.status in _OPEN_FINDING_STATUSES)
            res_cnt = sum(
                1 for f in sev_items if f.status in _RESOLVED_FINDING_STATUSES
            )
            by_severity.append(
                SeverityCountItem(
                    severity=sev,
                    open_count=open_cnt,
                    resolved_count=res_cnt,
                    total_count=len(sev_items),
                )
            )

        def to_item(f: Finding) -> ReportFindingItem:
            return ReportFindingItem(
                id=f.id,
                rule_code=f.rule_code,
                data_source_id=f.data_source_id,
                title=f.title,
                dpdp_control_category=CATEGORY_LABEL_MAP.get(
                    f.category, f.category.value
                ),
                severity=f.severity,
                status=f.status,
                business_impact=f.business_impact
                or "Unresolved compliance gaps expose the organization to DPDP Act penalties.",
                recommendation=f.recommendation,
                affected_fields_count=len(f.related_data_fields or []),
                due_date=f.due_date,
                created_at=f.created_at,
            )

        def sort_findings(items: list[Finding]) -> list[Finding]:
            return sorted(
                items,
                key=lambda item: (
                    0 if item.status in _OPEN_FINDING_STATUSES else 1,
                    -_ensure_utc(item.created_at).timestamp(),
                ),
            )

        critical_all = sort_findings(
            [f for f in findings if f.severity == FindingSeverity.CRITICAL]
        )
        critical_summary = CriticalRisksSummary(
            open_count=sum(1 for f in critical_all if f.status == FindingStatus.OPEN),
            in_progress_count=sum(
                1 for f in critical_all if f.status == FindingStatus.IN_PROGRESS
            ),
            resolved_count=sum(
                1 for f in critical_all if f.status in _RESOLVED_FINDING_STATUSES
            ),
            total_count=len(critical_all),
        )
        critical_items = [to_item(f) for f in critical_all[:8]]

        high_all = sort_findings(
            [f for f in findings if f.severity == FindingSeverity.HIGH]
        )
        high_items = [to_item(f) for f in high_all[:10]]

        return critical_summary, critical_items, by_severity, high_items

    @staticmethod
    def _build_tasks_summary(
        tasks: list[dict[str, Any]], now: datetime
    ) -> ComplianceTasksSummarySection:
        total = len(tasks)
        completed = sum(1 for t in tasks if t["status"] == "DONE")
        in_progress = sum(1 for t in tasks if t["status"] == "IN_PROGRESS")
        todo = sum(1 for t in tasks if t["status"] == "TODO")
        blocked = sum(1 for t in tasks if t["status"] == "BLOCKED")
        overdue = sum(
            1
            for t in tasks
            if t["status"] != "DONE"
            and t.get("due_date") is not None
            and _ensure_utc(t["due_date"]) < now
        )
        completion_rate = round((completed / total) * 100, 1) if total > 0 else 0.0

        priorities: list[TaskPriorityLiteral] = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
        by_priority = [
            TaskPriorityBreakdown(
                priority=prio,
                total=sum(1 for t in tasks if t["priority"] == prio),
                completed=sum(
                    1
                    for t in tasks
                    if t["priority"] == prio and t["status"] == "DONE"
                ),
            )
            for prio in priorities
        ]

        prio_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        sorted_tasks = sorted(
            tasks,
            key=lambda t: (
                0 if t["status"] != "DONE" else 1,
                prio_rank.get(str(t["priority"]), 9),
                -_ensure_utc(t["updated_at"]).timestamp(),
            ),
        )
        task_items = [
            ReportTaskItem(
                id=t["id"],
                title=t["title"],
                status=t["status"],
                priority=t["priority"],
                due_date=t.get("due_date"),
                updated_at=t["updated_at"],
            )
            for t in sorted_tasks[:10]
        ]

        return ComplianceTasksSummarySection(
            total_tasks=total,
            completed_tasks=completed,
            in_progress_tasks=in_progress,
            todo_tasks=todo,
            blocked_tasks=blocked,
            overdue_tasks=overdue,
            completion_rate=completion_rate,
            by_priority=by_priority,
            tasks=task_items,
        )

    @staticmethod
    def _build_consent_and_requests(
        consents: list[ConsentRecord],
        requests: list[DataSubjectRequest],
        now: datetime,
    ) -> ConsentAndRequestsSection:
        total_consents = len(consents)
        granted = sum(1 for c in consents if c.consent_status == ConsentStatus.GRANTED)
        withdrawn = sum(
            1 for c in consents if c.consent_status == ConsentStatus.WITHDRAWN
        )
        expired = sum(1 for c in consents if c.consent_status == ConsentStatus.EXPIRED)
        active_rate = (
            round((granted / total_consents) * 100, 1) if total_consents > 0 else 0.0
        )

        type_counter = Counter(c.consent_type.value for c in consents)
        source_counter = Counter(c.source.value for c in consents)

        consent_summary = ConsentStatusSummary(
            total_records=total_consents,
            granted_count=granted,
            withdrawn_count=withdrawn,
            expired_count=expired,
            active_rate=active_rate,
            by_type=[
                LabelCountItem(
                    key=k, label=k.replace("_", " ").title(), count=v
                )
                for k, v in type_counter.most_common()
            ],
            by_source=[
                LabelCountItem(
                    key=k, label=k.replace("_", " ").title(), count=v
                )
                for k, v in source_counter.most_common()
            ],
        )

        total_reqs = len(requests)
        open_reqs = [r for r in requests if r.status in _OPEN_DSR_STATUSES]
        completed_reqs = sum(
            1 for r in requests if r.status == DataSubjectRequestStatus.COMPLETED
        )
        rejected_reqs = sum(
            1 for r in requests if r.status == DataSubjectRequestStatus.REJECTED
        )
        overdue_reqs = sum(
            1 for r in open_reqs if _ensure_utc(r.due_date) < now
        )
        due_soon_reqs = sum(
            1
            for r in open_reqs
            if _ensure_utc(r.due_date) >= now
            and (_ensure_utc(r.due_date).date() - now.date()).days <= 3
        )
        sla_rate = (
            round(((total_reqs - overdue_reqs) / total_reqs) * 100, 1)
            if total_reqs > 0
            else 100.0
        )
        req_type_counter = Counter(r.request_type.value for r in requests)

        dsr_summary = DataSubjectRequestsSummary(
            total_requests=total_reqs,
            open_requests=len(open_reqs),
            completed_requests=completed_reqs,
            rejected_requests=rejected_reqs,
            overdue_requests=overdue_reqs,
            due_soon_requests=due_soon_reqs,
            sla_compliance_rate=sla_rate,
            by_type=[
                LabelCountItem(
                    key=k, label=k.replace("_", " ").title(), count=v
                )
                for k, v in req_type_counter.most_common()
            ],
        )

        return ConsentAndRequestsSection(
            consent=consent_summary,
            requests=dsr_summary,
        )

    @staticmethod
    def _build_breach_readiness(
        breaches: list[BreachIncident],
        docs: list[dict[str, Any]],
        breach_category: CategoryScoreDetail,
        now: datetime,
    ) -> BreachReadinessSection:
        breach_docs = [
            d for d in docs if str(d.get("type")) == "BREACH_RESPONSE_CHECKLIST"
        ]
        if any(str(d.get("status")) == "APPROVED" for d in breach_docs):
            playbook_status = "APPROVED"
        elif any(str(d.get("status")) == "REVIEW" for d in breach_docs):
            playbook_status = "REVIEW"
        elif breach_docs:
            playbook_status = "DRAFT"
        else:
            playbook_status = "MISSING"

        readiness_status = (
            "READY"
            if breach_category.status == "PASS"
            else "PARTIAL"
            if breach_category.status == "WARNING"
            else "GAP"
        )

        overdue_72h = sum(
            1
            for b in breaches
            if b.status != BreachStatus.RESOLVED
            and b.reported_at is None
            and now > (_ensure_utc(b.detected_at) + timedelta(hours=72))
        )

        return BreachReadinessSection(
            playbook_status=playbook_status,
            breach_score=breach_category.score,
            breach_max_score=breach_category.max_score,
            readiness_status=readiness_status,
            total_incidents=len(breaches),
            open_incidents=sum(1 for b in breaches if b.status == BreachStatus.OPEN),
            investigating_incidents=sum(
                1 for b in breaches if b.status == BreachStatus.INVESTIGATING
            ),
            contained_incidents=sum(
                1 for b in breaches if b.status == BreachStatus.CONTAINED
            ),
            resolved_incidents=sum(
                1 for b in breaches if b.status == BreachStatus.RESOLVED
            ),
            overdue_72h_count=overdue_72h,
            high_or_critical_count=sum(
                1
                for b in breaches
                if b.severity in {BreachSeverity.HIGH, BreachSeverity.CRITICAL}
            ),
            total_affected_subjects=sum(
                int(b.affected_data_subject_count or 0) for b in breaches
            ),
        )

    @staticmethod
    def _build_30_day_action_plan(
        *,
        has_inventory: bool,
        critical_risks: list[ReportFindingItem],
        high_priority_findings: list[ReportFindingItem],
        all_findings: list[Finding],
        inventory_summary: DataInventorySummarySection,
        consent_and_requests: ConsentAndRequestsSection,
        breach_readiness: BreachReadinessSection,
        docs: list[dict[str, Any]],
    ) -> list[ActionPlanItem]:
        """Deterministically construct a prioritized 30-day action plan (no LLM)."""
        plan: list[ActionPlanItem] = []
        seen_titles: set[str] = set()

        def add_item(item: ActionPlanItem) -> None:
            key = item.title.strip().lower()
            if key not in seen_titles:
                seen_titles.add(key)
                plan.append(item)

        # Phase 1: Days 1-7 — Immediate containment & critical risk remediation
        if not has_inventory:
            add_item(
                ActionPlanItem(
                    phase="DAYS_1_7",
                    phase_label="Days 1–7: Immediate Risk Containment",
                    priority="CRITICAL",
                    title="Connect and scan primary customer data sources",
                    dpdp_reference="DPDP Section 4 & Data Inventory Baseline",
                    owner_role="IT / Engineering Lead",
                    rationale="No scanned data inventory exists yet; mapping personal data unlocks full compliance scoring.",
                )
            )

        if breach_readiness.overdue_72h_count > 0:
            add_item(
                ActionPlanItem(
                    phase="DAYS_1_7",
                    phase_label="Days 1–7: Immediate Risk Containment",
                    priority="CRITICAL",
                    title="Escalate overdue 72-hour breach incident notifications",
                    dpdp_reference="DPDP Section 8(6) - Breach Notification",
                    owner_role="DPO / Incident Owner",
                    rationale=f"{breach_readiness.overdue_72h_count} active breach incident(s) have exceeded the 72-hour notification window.",
                )
            )

        for crit in critical_risks:
            if crit.status in _OPEN_FINDING_STATUSES:
                add_item(
                    ActionPlanItem(
                        phase="DAYS_1_7",
                        phase_label="Days 1–7: Immediate Risk Containment",
                        priority="CRITICAL",
                        title=crit.title,
                        dpdp_reference=crit.dpdp_control_category,
                        owner_role="Security & Engineering Lead",
                        rationale=crit.recommendation,
                    )
                )

        if consent_and_requests.requests.overdue_requests > 0:
            add_item(
                ActionPlanItem(
                    phase="DAYS_1_7",
                    phase_label="Days 1–7: Immediate Risk Containment",
                    priority="HIGH",
                    title="Clear overdue Data Principal rights requests",
                    dpdp_reference="DPDP Sections 11–13 - Data Principal Rights",
                    owner_role="Privacy Operations / Support",
                    rationale=f"{consent_and_requests.requests.overdue_requests} Data Principal request(s) are past their statutory SLA due date.",
                )
            )

        # Phase 2: Days 8-15 — High-priority findings & statutory policies
        for high in high_priority_findings:
            if high.status in _OPEN_FINDING_STATUSES:
                add_item(
                    ActionPlanItem(
                        phase="DAYS_8_15",
                        phase_label="Days 8–15: Policies & Consent Controls",
                        priority="HIGH",
                        title=high.title,
                        dpdp_reference=high.dpdp_control_category,
                        owner_role="Compliance / Legal Reviewer",
                        rationale=high.recommendation,
                    )
                )

        if breach_readiness.playbook_status != "APPROVED":
            add_item(
                ActionPlanItem(
                    phase="DAYS_8_15",
                    phase_label="Days 8–15: Policies & Consent Controls",
                    priority="HIGH",
                    title="Finalize and approve Breach Response Checklist",
                    dpdp_reference="DPDP Section 8(6) - Breach Notification",
                    owner_role="DPO / Management",
                    rationale=f"Breach response playbook is currently {breach_readiness.playbook_status}. Approve escalation contacts and DPBI templates.",
                )
            )

        # Phase 3: Days 16-30 — Operational workflows, vendor governance & audit readiness
        for f in all_findings:
            if (
                f.severity in {FindingSeverity.MEDIUM, FindingSeverity.LOW}
                and f.status in _OPEN_FINDING_STATUSES
            ):
                add_item(
                    ActionPlanItem(
                        phase="DAYS_16_30",
                        phase_label="Days 16–30: Workflows & Audit Readiness",
                        priority="MEDIUM",
                        title=f.title,
                        dpdp_reference=CATEGORY_LABEL_MAP.get(
                            f.category, f.category.value
                        ),
                        owner_role="Operations & Vendor Lead",
                        rationale=f.recommendation,
                    )
                )

        if inventory_summary.needs_review_count > 0:
            add_item(
                ActionPlanItem(
                    phase="DAYS_16_30",
                    phase_label="Days 16–30: Workflows & Audit Readiness",
                    priority="MEDIUM",
                    title="Verify uncertain personal-data field classifications",
                    dpdp_reference="DPDP Section 8(7) - Data Minimization",
                    owner_role="Data Steward",
                    rationale=f"{inventory_summary.needs_review_count} detected field(s) are flagged for human verification in Data Inventory.",
                )
            )

        approved_docs_count = sum(
            1 for d in docs if str(d.get("status")) == "APPROVED"
        )
        add_item(
            ActionPlanItem(
                phase="DAYS_16_30",
                phase_label="Days 16–30: Workflows & Audit Readiness",
                priority="LOW",
                title="Complete management sign-off and quarterly audit archive",
                dpdp_reference="DPDP Accountability & Audit Readiness",
                owner_role="Business Owner / Legal Reviewer",
                rationale=f"{approved_docs_count} statutory document(s) currently approved. Review updated readiness score and archive evidence.",
            )
        )

        return plan[:10]
