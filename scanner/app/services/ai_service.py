from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import AppError, NotFoundError
from app.models.ai_log import AiInteractionLog
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import DocumentLanguage, DocumentType
from app.models.finding import Finding
from app.models.shared_tables import (
    companies_table,
    compliance_tasks_table,
    documents_table,
)
from app.rules.catalog import get_rule_for_type
from app.schemas.ai import (
    AI_DISCLAIMER,
    AiGenerateDocumentRequest,
    AiGenerateDocumentResponse,
    ExplainFindingRequest,
    ExplainFindingResponse,
    SuggestRemediationRequest,
    SuggestRemediationResponse,
    TokenUsageSummary,
)
from app.services.ai_client import OpenAICompatibleClient
from app.services.privacy_masking import sanitize_for_llm
from app.services.readiness_engine import CATEGORY_LABEL_MAP

logger = logging.getLogger("dpdp_scanner.ai")

STRICT_DPDP_SYSTEM_PROMPT = (
    "You are a controlled DPDP compliance-readiness assistant helping small and medium businesses "
    "understand compliance findings and improve internal draft policies.\n"
    "STRICT RULES (MANDATORY):\n"
    "1. Do NOT provide definitive legal advice or make final legal decisions.\n"
    "2. Always recommend consulting a qualified legal professional before finalizing policies or legal decisions.\n"
    "3. Use simple, clear, plain-English language suitable for non-lawyer business owners.\n"
    "4. Reference ONLY the provided company context (field names, data categories, sensitivity, purpose, and compliance status).\n"
    "5. Do NOT invent regulations, statutory section numbers, court rulings, or regulatory deadlines not stated in the context.\n"
    "6. Never request, repeat, or fabricate raw personal data (emails, phone numbers, Aadhaar, PAN, bank numbers).\n"
    "7. Respond strictly as valid JSON matching the requested schema."
)


class AiAssistantService:
    """Tenant-isolated, privacy-safe controlled AI assistant service."""

    def __init__(
        self,
        db: AsyncSession,
        llm_client: OpenAICompatibleClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.llm_client = llm_client or OpenAICompatibleClient(settings=self.settings)

    async def explain_finding(
        self, payload: ExplainFindingRequest, user_id: uuid.UUID | None = None
    ) -> ExplainFindingResponse:
        """Explain a tenant finding in plain English using masked company inventory context."""
        company, context = await self._authorize_and_load_context(
            company_id=payload.company_id,
            endpoint="explain-finding",
            target_id=payload.finding_id,
            user_id=user_id,
        )

        f_res = await self.db.execute(
            select(Finding).where(
                Finding.id == payload.finding_id,
                Finding.company_id == payload.company_id,
            )
        )
        finding = f_res.scalar_one_or_none()
        if finding is None:
            raise NotFoundError("Finding", payload.finding_id)

        related_fields = [
            {
                "field_name": sanitize_for_llm(str(rf.get("field_name", ""))),
                "data_type": sanitize_for_llm(str(rf.get("detected_data_type", ""))),
                "sensitivity": sanitize_for_llm(str(rf.get("sensitivity", ""))),
            }
            for rf in (finding.related_data_fields or [])[:12]
        ]

        finding_payload = {
            "finding": {
                "title": sanitize_for_llm(finding.title),
                "category": finding.category.value,
                "control": CATEGORY_LABEL_MAP.get(finding.category, finding.category.value),
                "severity": finding.severity.value,
                "status": finding.status.value,
                "description": sanitize_for_llm(finding.description),
                "business_impact": sanitize_for_llm(finding.business_impact),
                "recommendation": sanitize_for_llm(finding.recommendation),
                "related_fields": related_fields,
            },
            "question": sanitize_for_llm(payload.question)
            or "Explain what this finding means for our business and what practical steps we should take.",
            "company_context": context,
        }

        user_prompt = (
            "Return JSON with keys: "
            '"explanation" (string), '
            '"business_impact_summary" (string), '
            '"practical_next_steps" (array of 3-5 concise strings), '
            '"referenced_fields" (array of field_name strings from context).\n'
            f"Context:\n{json.dumps(finding_payload, ensure_ascii=True)}"
        )

        result = await self._invoke_and_log(
            company_id=company["id"],
            user_id=user_id,
            endpoint="explain-finding",
            target_id=finding.id,
            user_prompt=user_prompt,
        )

        parsed = self._safe_parse_json(
            result.content,
            fallback={
                "explanation": sanitize_for_llm(result.content),
                "business_impact_summary": sanitize_for_llm(finding.business_impact),
                "practical_next_steps": [sanitize_for_llm(finding.recommendation)],
                "referenced_fields": [rf["field_name"] for rf in related_fields if rf["field_name"]],
            },
        )

        return ExplainFindingResponse(
            finding_id=finding.id,
            explanation=sanitize_for_llm(
                str(parsed.get("explanation") or finding.description)
            ),
            business_impact_summary=sanitize_for_llm(
                str(parsed.get("business_impact_summary") or finding.business_impact or "")
            ),
            practical_next_steps=[
                sanitize_for_llm(str(step))
                for step in (parsed.get("practical_next_steps") or [])
                if str(step).strip()
            ][:6],
            referenced_fields=[
                sanitize_for_llm(str(fn))
                for fn in (parsed.get("referenced_fields") or [])
                if str(fn).strip()
            ][:12],
            model_name=result.model_name,
            token_usage=TokenUsageSummary(
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                estimated_cost_usd=result.estimated_cost_usd,
            ),
            latency_ms=result.latency_ms,
            disclaimer=AI_DISCLAIMER,
            is_legal_advice=False,
        )

    async def generate_document_draft(
        self, payload: AiGenerateDocumentRequest, user_id: uuid.UUID | None = None
    ) -> AiGenerateDocumentResponse:
        """Improve or draft compliance document text grounded in masked company inventory."""
        company, context = await self._authorize_and_load_context(
            company_id=payload.company_id,
            endpoint="generate-document",
            target_id=payload.document_id,
            user_id=user_id,
        )

        doc_record: dict[str, Any] | None = None
        if payload.document_id is not None:
            d_res = await self.db.execute(
                select(documents_table).where(
                    documents_table.c.id == payload.document_id,
                    documents_table.c.company_id == payload.company_id,
                )
            )
            row = d_res.fetchone()
            if row is None:
                raise NotFoundError("Document", payload.document_id)
            doc_record = dict(row._mapping)

        doc_type = (
            str(doc_record["type"])
            if doc_record
            else (
                payload.document_type.value
                if payload.document_type
                else DocumentType.PRIVACY_NOTICE.value
            )
        )
        language = (
            str(doc_record.get("language") or DocumentLanguage.EN.value)
            if doc_record
            else payload.language.value
        )
        raw_content = (
            payload.current_content
            if payload.current_content is not None
            else (str(doc_record.get("content") or "") if doc_record else "")
        )
        raw_title = (
            str(doc_record.get("title") or "")
            if doc_record
            else doc_type.replace("_", " ").title()
        )

        doc_payload = {
            "document_type": doc_type,
            "language": language,
            "current_title": sanitize_for_llm(raw_title),
            "current_content_masked": sanitize_for_llm(raw_content)[:4500],
            "instructions": sanitize_for_llm(payload.instructions)
            or "Improve clarity, plain-language readability, and alignment with the company's mapped data categories and purposes. Keep a draft disclaimer.",
            "company_context": context,
        }

        user_prompt = (
            "Return JSON with keys: "
            '"improved_title" (string), '
            '"improved_content" (Markdown string), '
            '"improvement_notes" (array of 3-5 concise strings explaining what was improved).\n'
            f"Context:\n{json.dumps(doc_payload, ensure_ascii=True)}"
        )

        result = await self._invoke_and_log(
            company_id=company["id"],
            user_id=user_id,
            endpoint="generate-document",
            target_id=payload.document_id,
            user_prompt=user_prompt,
        )

        parsed = self._safe_parse_json(
            result.content,
            fallback={
                "improved_title": sanitize_for_llm(raw_title),
                "improved_content": sanitize_for_llm(result.content),
                "improvement_notes": ["Draft refined using company data inventory context."],
            },
        )

        return AiGenerateDocumentResponse(
            document_id=payload.document_id,
            improved_title=sanitize_for_llm(
                str(parsed.get("improved_title") or raw_title)
            ),
            improved_content=sanitize_for_llm(
                str(parsed.get("improved_content") or raw_content)
            ),
            improvement_notes=[
                sanitize_for_llm(str(note))
                for note in (parsed.get("improvement_notes") or [])
                if str(note).strip()
            ][:6],
            model_name=result.model_name,
            token_usage=TokenUsageSummary(
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                estimated_cost_usd=result.estimated_cost_usd,
            ),
            latency_ms=result.latency_ms,
            disclaimer=AI_DISCLAIMER,
            is_legal_advice=False,
        )

    async def suggest_remediation(
        self, payload: SuggestRemediationRequest, user_id: uuid.UUID | None = None
    ) -> SuggestRemediationResponse:
        """Suggest practical remediation steps for a compliance task using masked context."""
        company, context = await self._authorize_and_load_context(
            company_id=payload.company_id,
            endpoint="suggest-remediation",
            target_id=payload.task_id,
            user_id=user_id,
        )

        t_res = await self.db.execute(
            select(compliance_tasks_table).where(
                compliance_tasks_table.c.id == payload.task_id,
                compliance_tasks_table.c.company_id == payload.company_id,
            )
        )
        t_row = t_res.fetchone()
        if t_row is None:
            raise NotFoundError("Task", payload.task_id)
        task = dict(t_row._mapping)

        linked_finding_ctx: dict[str, Any] | None = None
        if task.get("finding_id"):
            f_res = await self.db.execute(
                select(Finding).where(
                    Finding.id == task["finding_id"],
                    Finding.company_id == payload.company_id,
                )
            )
            linked = f_res.scalar_one_or_none()
            if linked is not None:
                linked_finding_ctx = {
                    "title": sanitize_for_llm(linked.title),
                    "severity": linked.severity.value,
                    "category": linked.category.value,
                    "recommendation": sanitize_for_llm(linked.recommendation),
                    "related_fields": [
                        {
                            "field_name": sanitize_for_llm(str(rf.get("field_name", ""))),
                            "data_type": sanitize_for_llm(str(rf.get("detected_data_type", ""))),
                            "sensitivity": sanitize_for_llm(str(rf.get("sensitivity", ""))),
                        }
                        for rf in (linked.related_data_fields or [])[:10]
                    ],
                }

        task_payload = {
            "task": {
                "title": sanitize_for_llm(str(task["title"])),
                "description": sanitize_for_llm(str(task.get("description") or "")),
                "priority": str(task["priority"]),
                "status": str(task["status"]),
            },
            "linked_finding": linked_finding_ctx,
            "context_notes": sanitize_for_llm(payload.context_notes),
            "company_context": context,
        }

        user_prompt = (
            "Return JSON with keys: "
            '"summary" (string), '
            '"implementation_steps" (array of 3-6 practical technical/operational steps), '
            '"verification_checklist" (array of 2-4 verification checks), '
            '"estimated_effort" (short string like "1-2 hours" or "1-2 days").\n'
            f"Context:\n{json.dumps(task_payload, ensure_ascii=True)}"
        )

        result = await self._invoke_and_log(
            company_id=company["id"],
            user_id=user_id,
            endpoint="suggest-remediation",
            target_id=payload.task_id,
            user_prompt=user_prompt,
        )

        parsed = self._safe_parse_json(
            result.content,
            fallback={
                "summary": sanitize_for_llm(result.content),
                "implementation_steps": [
                    sanitize_for_llm(str(task.get("description") or task["title"]))
                ],
                "verification_checklist": [
                    "Confirm change with engineering and consult legal reviewer before closing."
                ],
                "estimated_effort": "1-2 days",
            },
        )

        return SuggestRemediationResponse(
            task_id=payload.task_id,
            summary=sanitize_for_llm(str(parsed.get("summary") or task["title"])),
            implementation_steps=[
                sanitize_for_llm(str(s))
                for s in (parsed.get("implementation_steps") or [])
                if str(s).strip()
            ][:8],
            verification_checklist=[
                sanitize_for_llm(str(c))
                for c in (parsed.get("verification_checklist") or [])
                if str(c).strip()
            ][:6],
            estimated_effort=sanitize_for_llm(
                str(parsed.get("estimated_effort") or "1-2 days")
            ),
            model_name=result.model_name,
            token_usage=TokenUsageSummary(
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                estimated_cost_usd=result.estimated_cost_usd,
            ),
            latency_ms=result.latency_ms,
            disclaimer=AI_DISCLAIMER,
            is_legal_advice=False,
        )

    async def _authorize_and_load_context(
        self,
        *,
        company_id: uuid.UUID,
        endpoint: str,
        target_id: uuid.UUID | None,
        user_id: uuid.UUID | None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Verify company existence, per-company AI enablement, daily cost caps, and load masked metadata."""
        comp_res = await self.db.execute(
            select(companies_table).where(companies_table.c.id == company_id)
        )
        comp_row = comp_res.fetchone()
        if comp_row is None:
            raise NotFoundError("Company", company_id)
        company = dict(comp_row._mapping)

        if not self.settings.AI_ENABLED or not bool(company.get("ai_enabled", True)):
            await self._record_log(
                company_id=company_id,
                user_id=user_id,
                endpoint=endpoint,
                target_id=target_id,
                model_name=self.settings.AI_MODEL,
                system_prompt=STRICT_DPDP_SYSTEM_PROMPT,
                user_prompt="",
                response_text="",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                estimated_cost_usd=0.0,
                latency_ms=0,
                status="BLOCKED_DISABLED",
                error_message="AI assistant is disabled for this company.",
            )
            await self.db.commit()
            raise AppError(
                message="AI assistant features are disabled for this company.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        # Cost & rate control check over last 24h
        since = datetime.now(UTC) - timedelta(hours=24)
        logs_res = await self.db.execute(
            select(AiInteractionLog).where(
                AiInteractionLog.company_id == company_id,
                AiInteractionLog.created_at >= since,
                AiInteractionLog.status == "SUCCESS",
            )
        )
        recent_logs = list(logs_res.scalars().all())
        daily_requests = len(recent_logs)
        daily_cost = sum(float(log_item.estimated_cost_usd or 0.0) for log_item in recent_logs)

        if (
            daily_requests >= self.settings.AI_DAILY_REQUEST_LIMIT
            or daily_cost >= self.settings.AI_DAILY_COST_LIMIT_USD
        ):
            await self._record_log(
                company_id=company_id,
                user_id=user_id,
                endpoint=endpoint,
                target_id=target_id,
                model_name=self.settings.AI_MODEL,
                system_prompt=STRICT_DPDP_SYSTEM_PROMPT,
                user_prompt="",
                response_text="",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                estimated_cost_usd=0.0,
                latency_ms=0,
                status="BLOCKED_BUDGET",
                error_message="Daily AI usage or cost limit reached for this company.",
            )
            await self.db.commit()
            raise AppError(
                message="Daily AI usage or cost limit reached for your organization.",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        # Build strictly allowlisted inventory & compliance status context (NEVER raw PII)
        ds_res = await self.db.execute(
            select(DataSource).where(DataSource.company_id == company_id)
        )
        sources = list(ds_res.scalars().all())
        source_ids = [s.id for s in sources]

        fields: list[DataField] = []
        if source_ids:
            df_res = await self.db.execute(
                select(DataField).where(DataField.data_source_id.in_(source_ids))
            )
            fields = list(df_res.scalars().all())

        f_res = await self.db.execute(
            select(Finding).where(Finding.company_id == company_id)
        )
        findings = list(f_res.scalars().all())

        allowlisted_fields = [
            {
                "field_name": sanitize_for_llm(df.field_name),
                "data_category": df.category
                or get_rule_for_type(df.detected_data_type).category.value,
                "detected_data_type": df.detected_data_type,
                "sensitivity": df.sensitivity.value,
                "purpose": sanitize_for_llm(df.purpose or "Not specified"),
                "lawful_basis": sanitize_for_llm(df.lawful_basis or "Not specified"),
                "retention_period": sanitize_for_llm(
                    df.retention_period or "Not specified"
                ),
                "is_encrypted": bool(df.is_encrypted),
            }
            for df in fields[:40]
            if df.detected_data_type != "NON_PERSONAL_BUSINESS_DATA"
        ]

        compliance_summary = {
            "industry": sanitize_for_llm(str(company.get("industry") or "General SMB")),
            "country": str(company.get("country") or "IN"),
            "state": sanitize_for_llm(str(company.get("state") or "")),
            "dpdp_readiness_score": float(company.get("dpdp_readiness_score") or 0.0),
            "data_sources_count": len(sources),
            "mapped_personal_fields": allowlisted_fields,
            "findings_status_summary": [
                {
                    "title": sanitize_for_llm(f.title),
                    "severity": f.severity.value,
                    "status": f.status.value,
                }
                for f in findings[:15]
            ],
        }
        return company, compliance_summary

    async def _invoke_and_log(
        self,
        *,
        company_id: uuid.UUID,
        user_id: uuid.UUID | None,
        endpoint: str,
        target_id: uuid.UUID | None,
        user_prompt: str,
    ):
        masked_prompt = sanitize_for_llm(user_prompt)
        try:
            result = await self.llm_client.complete(
                system_prompt=STRICT_DPDP_SYSTEM_PROMPT,
                user_prompt=masked_prompt,
                expect_json=True,
            )
            masked_response = sanitize_for_llm(result.content)
            await self._record_log(
                company_id=company_id,
                user_id=user_id,
                endpoint=endpoint,
                target_id=target_id,
                model_name=result.model_name,
                system_prompt=STRICT_DPDP_SYSTEM_PROMPT,
                user_prompt=masked_prompt,
                response_text=masked_response,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                estimated_cost_usd=result.estimated_cost_usd,
                latency_ms=result.latency_ms,
                status="SUCCESS",
                error_message=None,
            )
            await self.db.commit()
            logger.info(
                "AI completion endpoint=%s company_id=%s model=%s tokens=%d cost_usd=%.6f latency_ms=%d",
                endpoint,
                company_id,
                result.model_name,
                result.total_tokens,
                result.estimated_cost_usd,
                result.latency_ms,
            )
            return result
        except AppError as exc:
            await self._record_log(
                company_id=company_id,
                user_id=user_id,
                endpoint=endpoint,
                target_id=target_id,
                model_name=self.settings.AI_MODEL,
                system_prompt=STRICT_DPDP_SYSTEM_PROMPT,
                user_prompt=masked_prompt,
                response_text="",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                estimated_cost_usd=0.0,
                latency_ms=0,
                status="ERROR",
                error_message=sanitize_for_llm(exc.message),
            )
            await self.db.commit()
            raise

    async def _record_log(
        self,
        *,
        company_id: uuid.UUID,
        user_id: uuid.UUID | None,
        endpoint: str,
        target_id: uuid.UUID | None,
        model_name: str,
        system_prompt: str,
        user_prompt: str,
        response_text: str,
        prompt_tokens: int,
        completion_tokens: int,
        total_tokens: int,
        estimated_cost_usd: float,
        latency_ms: int,
        status: str,
        error_message: str | None,
    ) -> None:
        log_row = AiInteractionLog(
            id=uuid.uuid4(),
            company_id=company_id,
            user_id=user_id,
            endpoint=endpoint,
            target_id=target_id,
            model_name=model_name,
            system_prompt=sanitize_for_llm(system_prompt),
            user_prompt=sanitize_for_llm(user_prompt),
            response_text=sanitize_for_llm(response_text),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=estimated_cost_usd,
            latency_ms=latency_ms,
            status=status,
            error_message=sanitize_for_llm(error_message) if error_message else None,
        )
        self.db.add(log_row)

    @staticmethod
    def _safe_parse_json(
        raw_content: str, fallback: dict[str, Any]
    ) -> dict[str, Any]:
        try:
            return OpenAICompatibleClient.parse_json_content(raw_content)
        except Exception:
            return fallback
