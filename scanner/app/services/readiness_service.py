import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFoundError
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import FindingCategory, FindingSeverity, FindingStatus
from app.models.finding import Finding
from app.models.shared_tables import (
    companies_table,
    compliance_tasks_table,
    documents_table,
    users_table,
)
from app.schemas.readiness import (
    FindingResponse,
    FindingUpdateRequest,
    ReadinessScoreResponse,
    RelatedDataFieldSummary,
    SuggestedTaskSummary,
    TaskResponse,
    TaskUpdateRequest,
)
from app.services.readiness_engine import (
    CATEGORY_LABEL_MAP,
    ComplianceContext,
    DataSourceSignal,
    DocumentSignal,
    ExistingFindingSignal,
    FieldSignal,
    GeneratedFindingSpec,
    evaluate_company_readiness,
)

logger = logging.getLogger("dpdp_scanner.readiness")


class ReadinessService:
    """Tenant-isolated DPDP readiness scoring, findings, and tasks service."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_company_readiness(
        self, company_id: uuid.UUID, sync: bool = True
    ) -> ReadinessScoreResponse:
        """Evaluate DPDP readiness score, optionally syncing findings/tasks and persisting score."""
        ctx, existing_findings, all_tasks = await self._load_context(company_id)
        evaluation = evaluate_company_readiness(ctx)

        if sync:
            await self._sync_findings_and_tasks(
                company_id=company_id,
                specs=evaluation.finding_specs,
                existing_findings=existing_findings,
                existing_tasks=all_tasks,
            )
            await self._persist_company_score(company_id, evaluation.overall_score)
            await self.db.commit()
            # Refresh finding/task counts after sync
            _, existing_findings, all_tasks = await self._load_context(company_id)

        open_findings = [
            f
            for f in existing_findings
            if f.status in {FindingStatus.OPEN, FindingStatus.IN_PROGRESS}
        ]
        critical_findings = [
            f for f in open_findings if f.severity == FindingSeverity.CRITICAL
        ]
        open_tasks = [
            t for t in all_tasks if t["status"] in {"TODO", "IN_PROGRESS", "BLOCKED"}
        ]

        return ReadinessScoreResponse(
            company_id=company_id,
            overall_score=evaluation.overall_score,
            max_score=100,
            color_band=evaluation.color_band,
            readiness_label=evaluation.readiness_label,
            has_data_inventory=evaluation.has_data_inventory,
            data_sources_scanned=evaluation.data_sources_scanned,
            total_data_sources=evaluation.total_data_sources,
            personal_data_fields_detected=evaluation.personal_data_fields_detected,
            critical_fields_count=evaluation.critical_fields_count,
            open_findings_count=len(open_findings),
            critical_findings_count=len(critical_findings),
            open_tasks_count=len(open_tasks),
            categories=evaluation.categories,
            evaluated_at=datetime.now(UTC),
        )

    async def list_company_findings(
        self,
        company_id: uuid.UUID,
        status: FindingStatus | None = None,
        severity: FindingSeverity | None = None,
        category: FindingCategory | None = None,
    ) -> list[FindingResponse]:
        """Sync and return tenant-scoped findings ordered by severity and recency."""
        await self.get_company_readiness(company_id, sync=True)

        stmt = select(Finding).where(Finding.company_id == company_id)
        if status is not None:
            stmt = stmt.where(Finding.status == status)
        if severity is not None:
            stmt = stmt.where(Finding.severity == severity)
        if category is not None:
            stmt = stmt.where(Finding.category == category)

        result = await self.db.execute(stmt)
        findings = list(result.scalars().all())
        severity_order = {
            FindingSeverity.CRITICAL: 0,
            FindingSeverity.HIGH: 1,
            FindingSeverity.MEDIUM: 2,
            FindingSeverity.LOW: 3,
        }
        findings.sort(
            key=lambda f: (severity_order.get(f.severity, 9), -f.created_at.timestamp())
        )
        return [self._to_finding_response(f) for f in findings]

    async def update_finding(
        self,
        finding_id: uuid.UUID,
        payload: FindingUpdateRequest,
        company_id: uuid.UUID | None = None,
    ) -> FindingResponse:
        """Update finding status/due_date and recalculate company readiness score."""
        stmt = select(Finding).where(Finding.id == finding_id)
        if company_id is not None:
            stmt = stmt.where(Finding.company_id == company_id)
        res = await self.db.execute(stmt)
        finding = res.scalar_one_or_none()
        if finding is None:
            raise NotFoundError("Finding", finding_id)

        finding.status = payload.status
        if payload.due_date is not None:
            finding.due_date = payload.due_date
        finding.updated_at = datetime.now(UTC)

        # If finding is resolved, mark linked open compliance tasks DONE
        if payload.status in {FindingStatus.RESOLVED, FindingStatus.ACCEPTED_RISK}:
            await self.db.execute(
                update(compliance_tasks_table)
                .where(
                    compliance_tasks_table.c.finding_id == finding.id,
                    compliance_tasks_table.c.company_id == finding.company_id,
                    compliance_tasks_table.c.status != "DONE",
                )
                .values(status="DONE", updated_at=datetime.now(UTC))
            )

        await self.db.flush()
        readiness = await self.get_company_readiness(finding.company_id, sync=False)
        await self._persist_company_score(finding.company_id, readiness.overall_score)
        await self.db.commit()
        logger.info(
            "Updated finding_id=%s company_id=%s status=%s new_score=%.1f",
            finding.id,
            finding.company_id,
            finding.status.value,
            readiness.overall_score,
        )
        return self._to_finding_response(finding)

    async def list_company_tasks(
        self,
        company_id: uuid.UUID,
        status: str | None = None,
        priority: str | None = None,
    ) -> list[TaskResponse]:
        """Sync findings/tasks and return all compliance tasks for the company."""
        await self.get_company_readiness(company_id, sync=True)

        stmt = select(compliance_tasks_table).where(
            compliance_tasks_table.c.company_id == company_id
        )
        if status is not None:
            stmt = stmt.where(compliance_tasks_table.c.status == status)
        if priority is not None:
            stmt = stmt.where(compliance_tasks_table.c.priority == priority)

        res = await self.db.execute(stmt)
        rows = [dict(r._mapping) for r in res.fetchall()]
        priority_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        rows.sort(
            key=lambda r: (
                0 if r["status"] != "DONE" else 1,
                priority_order.get(r["priority"], 9),
            )
        )
        return [TaskResponse.model_validate(r) for r in rows]

    async def update_task(
        self,
        task_id: uuid.UUID,
        payload: TaskUpdateRequest,
        company_id: uuid.UUID | None = None,
    ) -> TaskResponse:
        """Update a compliance task, sync linked finding if DONE, and recalculate score."""
        stmt = select(compliance_tasks_table).where(compliance_tasks_table.c.id == task_id)
        if company_id is not None:
            stmt = stmt.where(compliance_tasks_table.c.company_id == company_id)
        res = await self.db.execute(stmt)
        row = res.fetchone()
        if row is None:
            raise NotFoundError("Task", task_id)

        task_dict = dict(row._mapping)
        updates: dict[str, Any] = {"updated_at": datetime.now(UTC)}
        if payload.status is not None:
            updates["status"] = payload.status
        if payload.priority is not None:
            updates["priority"] = payload.priority
        if payload.owner_id is not None:
            user_res = await self.db.execute(
                select(users_table.c.id).where(
                    users_table.c.id == payload.owner_id,
                    users_table.c.company_id == task_dict["company_id"],
                )
            )
            if user_res.fetchone() is None:
                raise AppError(
                    message="Task owner does not belong to this organization.",
                    status_code=403,
                )
            updates["owner_id"] = payload.owner_id
        if payload.due_date is not None:
            updates["due_date"] = payload.due_date

        await self.db.execute(
            update(compliance_tasks_table)
            .where(
                compliance_tasks_table.c.id == task_id,
                compliance_tasks_table.c.company_id == task_dict["company_id"],
            )
            .values(**updates)
        )

        # Completing a linked task resolves the underlying finding
        if payload.status == "DONE" and task_dict.get("finding_id") is not None:
            finding_res = await self.db.execute(
                select(Finding).where(
                    Finding.id == task_dict["finding_id"],
                    Finding.company_id == task_dict["company_id"],
                )
            )
            linked_finding = finding_res.scalar_one_or_none()
            if linked_finding is not None:
                linked_finding.status = FindingStatus.RESOLVED
                linked_finding.updated_at = datetime.now(UTC)
        elif payload.status in {"TODO", "IN_PROGRESS", "BLOCKED"} and task_dict.get("finding_id") is not None:
            finding_res = await self.db.execute(
                select(Finding).where(
                    Finding.id == task_dict["finding_id"],
                    Finding.company_id == task_dict["company_id"],
                )
            )
            linked_finding = finding_res.scalar_one_or_none()
            if linked_finding is not None and linked_finding.status == FindingStatus.RESOLVED:
                linked_finding.status = (
                    FindingStatus.IN_PROGRESS
                    if payload.status == "IN_PROGRESS"
                    else FindingStatus.OPEN
                )
                linked_finding.updated_at = datetime.now(UTC)

        await self.db.flush()
        readiness = await self.get_company_readiness(task_dict["company_id"], sync=False)
        await self._persist_company_score(task_dict["company_id"], readiness.overall_score)
        await self.db.commit()

        refreshed = await self.db.execute(
            select(compliance_tasks_table).where(
                compliance_tasks_table.c.id == task_id,
                compliance_tasks_table.c.company_id == task_dict["company_id"],
            )
        )
        updated_row = dict(refreshed.fetchone()._mapping)
        return TaskResponse.model_validate(updated_row)

    async def _load_context(
        self, company_id: uuid.UUID
    ) -> tuple[ComplianceContext, list[Finding], list[dict[str, Any]]]:
        ds_res = await self.db.execute(
            select(DataSource).where(DataSource.company_id == company_id)
        )
        sources = list(ds_res.scalars().all())
        source_ids = [ds.id for ds in sources]

        fields: list[DataField] = []
        if source_ids:
            df_res = await self.db.execute(
                select(DataField).where(DataField.data_source_id.in_(source_ids))
            )
            fields = list(df_res.scalars().all())

        doc_res = await self.db.execute(
            select(documents_table).where(documents_table.c.company_id == company_id)
        )
        doc_rows = [dict(r._mapping) for r in doc_res.fetchall()]

        finding_res = await self.db.execute(
            select(Finding).where(Finding.company_id == company_id)
        )
        findings = list(finding_res.scalars().all())

        task_res = await self.db.execute(
            select(compliance_tasks_table).where(
                compliance_tasks_table.c.company_id == company_id
            )
        )
        tasks = [dict(r._mapping) for r in task_res.fetchall()]

        findings_by_rule: dict[str, ExistingFindingSignal] = {}
        finding_id_to_rule: dict[uuid.UUID, str] = {}
        for f in findings:
            if f.rule_code:
                findings_by_rule[f.rule_code] = ExistingFindingSignal(
                    id=f.id, rule_code=f.rule_code, status=f.status
                )
                finding_id_to_rule[f.id] = f.rule_code

        completed_rules_via_tasks = frozenset(
            finding_id_to_rule[t["finding_id"]]
            for t in tasks
            if t.get("status") == "DONE" and t.get("finding_id") in finding_id_to_rule
        )

        ctx = ComplianceContext(
            company_id=company_id,
            data_sources=[
                DataSourceSignal(id=ds.id, type=ds.type, status=ds.status)
                for ds in sources
            ],
            fields=[
                FieldSignal(
                    field_name=df.field_name,
                    detected_data_type=df.detected_data_type,
                    sensitivity=df.sensitivity,
                    location=df.location,
                    data_source_id=df.data_source_id,
                    retention_period=df.retention_period,
                    is_encrypted=df.is_encrypted,
                    needs_review=df.needs_review,
                )
                for df in fields
            ],
            documents=[
                DocumentSignal(
                    doc_type=str(d["type"]),
                    status=str(d["status"]),
                    language=str(d.get("language", "EN")),
                    content_length=len(str(d.get("content") or "").strip()),
                )
                for d in doc_rows
            ],
            existing_findings=findings_by_rule,
            completed_rule_codes_via_tasks=completed_rules_via_tasks,
        )
        return ctx, findings, tasks

    async def _sync_findings_and_tasks(
        self,
        company_id: uuid.UUID,
        specs: list[GeneratedFindingSpec],
        existing_findings: list[Finding],
        existing_tasks: list[dict[str, Any]],
    ) -> None:
        by_rule: dict[str, Finding] = {
            f.rule_code: f for f in existing_findings if f.rule_code
        }
        tasks_by_finding_id = {
            t["finding_id"]: t for t in existing_tasks if t.get("finding_id") is not None
        }
        now = datetime.now(UTC)

        for spec in specs:
            related_json = [item.model_dump(mode="json") for item in spec.related_data_fields]
            task_json = spec.suggested_task.model_dump(mode="json")

            existing = by_rule.get(spec.rule_code)
            if existing is None:
                finding = Finding(
                    id=uuid.uuid4(),
                    company_id=company_id,
                    data_source_id=spec.data_source_id,
                    rule_code=spec.rule_code,
                    category=spec.category,
                    severity=spec.severity,
                    title=spec.title,
                    description=spec.description,
                    business_impact=spec.business_impact,
                    recommendation=spec.recommendation,
                    related_data_fields=related_json,
                    suggested_task=task_json,
                    status=FindingStatus.OPEN,
                    due_date=now + timedelta(days=14),
                )
                self.db.add(finding)
                await self.db.flush()
                by_rule[spec.rule_code] = finding
            else:
                finding = existing
                # Refresh affected field metadata without overwriting user status
                finding.description = spec.description
                finding.business_impact = spec.business_impact
                finding.recommendation = spec.recommendation
                finding.related_data_fields = related_json
                finding.suggested_task = task_json

            if finding.id not in tasks_by_finding_id:
                await self.db.execute(
                    insert(compliance_tasks_table).values(
                        id=uuid.uuid4(),
                        company_id=company_id,
                        finding_id=finding.id,
                        title=spec.suggested_task.title,
                        description=spec.suggested_task.description,
                        status="DONE"
                        if finding.status
                        in {FindingStatus.RESOLVED, FindingStatus.ACCEPTED_RISK}
                        else "TODO",
                        priority=spec.suggested_task.priority,
                        due_date=now + timedelta(days=14),
                        created_at=now,
                        updated_at=now,
                    )
                )

    async def _persist_company_score(
        self, company_id: uuid.UUID, score: float
    ) -> None:
        await self.db.execute(
            update(companies_table)
            .where(companies_table.c.id == company_id)
            .values(dpdp_readiness_score=score, updated_at=datetime.now(UTC))
        )

    @staticmethod
    def _to_finding_response(finding: Finding) -> FindingResponse:
        related = [
            RelatedDataFieldSummary.model_validate(item)
            for item in (finding.related_data_fields or [])
        ]
        suggested = (
            SuggestedTaskSummary.model_validate(finding.suggested_task)
            if finding.suggested_task
            else None
        )
        return FindingResponse(
            id=finding.id,
            company_id=finding.company_id,
            data_source_id=finding.data_source_id,
            rule_code=finding.rule_code,
            category=finding.category,
            dpdp_control_category=CATEGORY_LABEL_MAP.get(
                finding.category, finding.category.value
            ),
            severity=finding.severity,
            title=finding.title,
            description=finding.description,
            business_impact=finding.business_impact
            or "Unresolved compliance gaps expose the company to statutory penalties under the DPDP Act, 2023.",
            recommendation=finding.recommendation,
            related_data_fields=related,
            suggested_task=suggested,
            status=finding.status,
            due_date=finding.due_date,
            created_at=finding.created_at,
            updated_at=finding.updated_at,
        )
