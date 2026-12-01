from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.document_version import DocumentVersion
from app.models.enums import (
    DataSourceType,
    DocumentLanguage,
    DocumentStatus,
    DocumentType,
)
from app.models.shared_tables import companies_table, documents_table
from app.schemas.document import (
    DocumentDetailResponse,
    DocumentGenerateRequest,
    DocumentSummaryResponse,
    DocumentUpdateRequest,
    DocumentVersionResponse,
)
from app.services.document_exporter import DocumentExporter, ExportArtifact
from app.services.document_template_engine import (
    DOCUMENT_DISCLAIMER,
    CompanyProfileInput,
    DataSourceInput,
    DetectedFieldInput,
    DocumentTemplateEngine,
    ProcessorInput,
    RetentionConfigInput,
)

logger = logging.getLogger("dpdp_scanner.documents")

_THIRD_PARTY_SOURCE_TYPES = frozenset(
    {DataSourceType.API, DataSourceType.WEBSITE_FORM, DataSourceType.APPLICATION}
)


def _derive_privacy_email(website: str | None) -> str:
    if website:
        parsed = urlparse(website if "://" in website else f"https://{website}")
        host = (parsed.hostname or "").removeprefix("www.")
        if host and "." in host:
            return f"privacy@{host}"
    return "privacy@company.in"


class DocumentService:
    """Tenant-isolated service for deterministic DPDP document generation, versioning, and export."""

    def __init__(
        self,
        db: AsyncSession,
        template_engine: DocumentTemplateEngine | None = None,
        exporter: DocumentExporter | None = None,
    ) -> None:
        self.db = db
        self.template_engine = template_engine or DocumentTemplateEngine()
        self.exporter = exporter or DocumentExporter(self.template_engine)

    async def generate_document(
        self,
        company_id: uuid.UUID,
        payload: DocumentGenerateRequest,
    ) -> DocumentDetailResponse:
        """Generate a deterministic compliance document draft from company inventory and scan results."""
        company_row = await self._get_company_row(company_id)
        sources, fields = await self._load_inventory(company_id)

        inputs_snapshot = self._build_inputs_snapshot(company_row, payload)
        context = self._build_template_context(
            company_row=company_row,
            sources=sources,
            fields=fields,
            inputs_snapshot=inputs_snapshot,
            version_number=1,
        )

        title = payload.title or self.template_engine.default_title(
            payload.document_type, payload.language
        )
        content = self.template_engine.render_markdown(
            payload.document_type, payload.language, context
        )

        now = datetime.now(UTC)
        doc_id = uuid.uuid4()
        await self.db.execute(
            insert(documents_table).values(
                id=doc_id,
                company_id=company_id,
                type=payload.document_type.value,
                language=payload.language.value,
                title=title,
                content=content,
                status=DocumentStatus.DRAFT.value,
                current_version=1,
                reviewed_by=None,
                reviewed_at=None,
                generation_inputs=inputs_snapshot,
                created_by=payload.created_by,
                created_at=now,
                updated_at=now,
            )
        )

        version = DocumentVersion(
            id=uuid.uuid4(),
            document_id=doc_id,
            company_id=company_id,
            version_number=1,
            language=payload.language.value,
            title=title,
            content=content,
            status=DocumentStatus.DRAFT.value,
            change_summary="Initial deterministic draft generated from data inventory",
            created_by=payload.created_by,
            created_at=now,
        )
        self.db.add(version)
        await self.db.commit()

        logger.info(
            "Generated document_id=%s type=%s lang=%s company_id=%s",
            doc_id,
            payload.document_type.value,
            payload.language.value,
            company_id,
        )
        return await self.get_document(doc_id, company_id=company_id)

    async def list_company_documents(
        self,
        company_id: uuid.UUID,
        document_type: DocumentType | None = None,
        language: DocumentLanguage | None = None,
        status: DocumentStatus | None = None,
    ) -> list[DocumentSummaryResponse]:
        """List all tenant-scoped compliance documents ordered by most recently updated."""
        stmt = select(documents_table).where(documents_table.c.company_id == company_id)
        if document_type is not None:
            stmt = stmt.where(documents_table.c.type == document_type.value)
        if language is not None:
            stmt = stmt.where(documents_table.c.language == language.value)
        if status is not None:
            stmt = stmt.where(documents_table.c.status == status.value)

        res = await self.db.execute(stmt)
        rows = [dict(r._mapping) for r in res.fetchall()]
        rows.sort(key=lambda r: r["updated_at"], reverse=True)
        return [self._row_to_summary(row) for row in rows]

    async def get_document(
        self,
        document_id: uuid.UUID,
        company_id: uuid.UUID | None = None,
    ) -> DocumentDetailResponse:
        """Fetch a document and its full version history (tenant-isolated)."""
        row = await self._get_document_row(document_id, company_id=company_id)
        ver_res = await self.db.execute(
            select(DocumentVersion).where(
                DocumentVersion.document_id == document_id,
                DocumentVersion.company_id == row["company_id"],
            )
        )
        versions = list(ver_res.scalars().all())
        versions.sort(key=lambda v: v.version_number, reverse=True)

        summary = self._row_to_summary(row)
        return DocumentDetailResponse(
            **summary.model_dump(),
            generation_inputs=row.get("generation_inputs"),
            versions=[self._version_to_response(v) for v in versions],
        )

    async def update_document(
        self,
        document_id: uuid.UUID,
        payload: DocumentUpdateRequest,
        company_id: uuid.UUID | None = None,
    ) -> DocumentDetailResponse:
        """Edit draft content/title, switch language, or mark document as reviewed/approved."""
        row = await self._get_document_row(document_id, company_id=company_id)
        doc_company_id = row["company_id"]
        doc_type = DocumentType(row["type"])
        current_lang = DocumentLanguage(row["language"])
        new_lang = payload.language or current_lang

        next_version = int(row.get("current_version") or 1) + 1
        new_title = payload.title if payload.title is not None else row["title"]
        new_content = payload.content if payload.content is not None else row["content"]
        new_status = payload.status.value if payload.status is not None else row["status"]
        change_reasons: list[str] = []

        # Regenerate from template when language changes and explicit content was not supplied
        if payload.language is not None and payload.language != current_lang:
            change_reasons.append(f"Changed language from {current_lang.value} to {new_lang.value}")
            if payload.regenerate_on_language_change and payload.content is None:
                company_row = await self._get_company_row(doc_company_id)
                sources, fields = await self._load_inventory(doc_company_id)
                inputs_snapshot = row.get("generation_inputs") or {}
                context = self._build_template_context(
                    company_row=company_row,
                    sources=sources,
                    fields=fields,
                    inputs_snapshot=inputs_snapshot,
                    version_number=next_version,
                )
                new_content = self.template_engine.render_markdown(
                    doc_type, new_lang, context
                )
                if payload.title is None:
                    prev_default = self.template_engine.default_title(doc_type, current_lang)
                    if row["title"] == prev_default:
                        new_title = self.template_engine.default_title(doc_type, new_lang)

        if payload.content is not None:
            change_reasons.append("Updated draft content")
        if payload.title is not None:
            change_reasons.append("Updated document title")
        if payload.status is not None and payload.status.value != row["status"]:
            change_reasons.append(f"Status changed to {new_status}")

        now = datetime.now(UTC)
        updates: dict[str, Any] = {
            "language": new_lang.value,
            "title": new_title,
            "content": new_content,
            "status": new_status,
            "current_version": next_version,
            "updated_at": now,
        }
        if payload.status in {DocumentStatus.REVIEW, DocumentStatus.APPROVED}:
            updates["reviewed_at"] = now
            if payload.updated_by is not None:
                updates["reviewed_by"] = payload.updated_by

        await self.db.execute(
            update(documents_table)
            .where(
                documents_table.c.id == document_id,
                documents_table.c.company_id == doc_company_id,
            )
            .values(**updates)
        )

        summary_note = payload.change_summary or (
            "; ".join(change_reasons) if change_reasons else "Updated document draft"
        )
        version = DocumentVersion(
            id=uuid.uuid4(),
            document_id=document_id,
            company_id=doc_company_id,
            version_number=next_version,
            language=new_lang.value,
            title=new_title,
            content=new_content,
            status=new_status,
            change_summary=summary_note[:500],
            created_by=payload.updated_by,
            created_at=now,
        )
        self.db.add(version)
        await self.db.commit()

        return await self.get_document(document_id, company_id=doc_company_id)

    async def export_document(
        self,
        document_id: uuid.UUID,
        export_format: str,
        company_id: uuid.UUID | None = None,
    ) -> ExportArtifact:
        """Export a document as Markdown, HTML, or PDF."""
        row = await self._get_document_row(document_id, company_id=company_id)
        company_row = await self._get_company_row(row["company_id"])
        return self.exporter.export(
            title=row["title"],
            content_markdown=row["content"],
            document_type=row["type"],
            language=row["language"],
            version_number=int(row.get("current_version") or 1),
            status=row["status"],
            company_name=company_row["name"],
            export_format=export_format,
        )

    async def _get_company_row(self, company_id: uuid.UUID) -> dict[str, Any]:
        res = await self.db.execute(
            select(companies_table).where(companies_table.c.id == company_id)
        )
        row = res.fetchone()
        if row is None:
            raise NotFoundError("Company", company_id)
        return dict(row._mapping)

    async def _get_document_row(
        self,
        document_id: uuid.UUID,
        company_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        stmt = select(documents_table).where(documents_table.c.id == document_id)
        if company_id is not None:
            stmt = stmt.where(documents_table.c.company_id == company_id)
        res = await self.db.execute(stmt)
        row = res.fetchone()
        if row is None:
            raise NotFoundError("Document", document_id)
        return dict(row._mapping)

    async def _load_inventory(
        self, company_id: uuid.UUID
    ) -> tuple[list[DataSource], list[DataField]]:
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
        return sources, fields

    @staticmethod
    def _build_inputs_snapshot(
        company_row: dict[str, Any], payload: DocumentGenerateRequest
    ) -> dict[str, Any]:
        default_email = _derive_privacy_email(company_row.get("website"))
        return {
            "purposes": payload.purposes or [],
            "third_party_processors": [
                tp.model_dump() for tp in (payload.third_party_processors or [])
            ],
            "retention_settings": (
                payload.retention_settings.model_dump()
                if payload.retention_settings
                else RetentionConfigInput().__dict__
            ),
            "grievance_officer_name": (
                payload.grievance_officer_name or "Data Protection & Grievance Officer"
            ),
            "grievance_officer_email": payload.grievance_officer_email or default_email,
        }

    def _build_template_context(
        self,
        *,
        company_row: dict[str, Any],
        sources: list[DataSource],
        fields: list[DataField],
        inputs_snapshot: dict[str, Any],
        version_number: int,
    ) -> dict[str, Any]:
        source_name_map = {ds.id: ds.name for ds in sources}
        field_counts: dict[uuid.UUID, int] = {}
        for f in fields:
            field_counts[f.data_source_id] = field_counts.get(f.data_source_id, 0) + 1

        company_input = CompanyProfileInput(
            name=company_row["name"],
            industry=company_row.get("industry") or "Digital Services",
            website=company_row.get("website") or "https://example.in",
            country=company_row.get("country") or "IN",
            state=company_row.get("state") or "",
            grievance_officer_name=inputs_snapshot.get(
                "grievance_officer_name", "Data Protection & Grievance Officer"
            ),
            grievance_officer_email=inputs_snapshot.get(
                "grievance_officer_email",
                _derive_privacy_email(company_row.get("website")),
            ),
        )

        ds_inputs = [
            DataSourceInput(
                name=ds.name,
                type=ds.type.value if hasattr(ds.type, "value") else str(ds.type),
                status=ds.status.value if hasattr(ds.status, "value") else str(ds.status),
                field_count=field_counts.get(ds.id, 0),
            )
            for ds in sources
        ]

        personal_fields = [
            f for f in fields if f.detected_data_type != "NON_PERSONAL_BUSINESS_DATA"
        ]
        detected_inputs = [
            DetectedFieldInput(
                field_name=f.field_name,
                detected_data_type=f.detected_data_type,
                sensitivity=(
                    f.sensitivity.value
                    if hasattr(f.sensitivity, "value")
                    else str(f.sensitivity)
                ),
                source_name=source_name_map.get(f.data_source_id, "Data Source"),
                location=f.location or "",
                purpose=f.purpose or "Service delivery and regulatory compliance",
                lawful_basis=f.lawful_basis or "CONSENT",
                retention_period=f.retention_period or "As per retention policy",
                is_encrypted=bool(f.is_encrypted),
            )
            for f in personal_fields
        ]

        # Merge explicit purposes with scanned field purposes (deduplicated, order-preserving)
        purposes: list[str] = list(inputs_snapshot.get("purposes") or [])
        for f in personal_fields:
            if f.purpose and f.purpose not in purposes:
                purposes.append(f.purpose)

        # Merge explicit third-party processors with inferred API/web/app sources
        raw_processors = inputs_snapshot.get("third_party_processors") or []
        processors = [
            ProcessorInput(
                name=tp["name"],
                purpose=tp["purpose"],
                data_shared=tp.get("data_shared", "Personal data metadata"),
                location=tp.get("location", "India"),
                dpa_signed=bool(tp.get("dpa_signed", False)),
            )
            for tp in raw_processors
        ]
        if not processors:
            for ds in sources:
                if ds.type in _THIRD_PARTY_SOURCE_TYPES:
                    processors.append(
                        ProcessorInput(
                            name=f"External integration ({ds.name})",
                            purpose="Application / API data exchange",
                            data_shared=f"{field_counts.get(ds.id, 0)} mapped personal data field(s)",
                            location="India",
                            dpa_signed=False,
                        )
                    )

        ret_raw = inputs_snapshot.get("retention_settings") or {}
        retention_config = RetentionConfigInput(
            default_period=ret_raw.get("default_period", "3 years after account closure"),
            deletion_method=ret_raw.get(
                "deletion_method",
                "Cryptographic erasure and irreversible anonymization",
            ),
            review_cycle=ret_raw.get("review_cycle", "Quarterly"),
            category_schedules=ret_raw.get("category_schedules", []),
        )

        return self.template_engine.build_context(
            company=company_input,
            data_sources=ds_inputs,
            detected_fields=detected_inputs,
            purposes=purposes,
            third_party_processors=processors,
            retention_settings=retention_config,
            document_version=version_number,
        )

    @staticmethod
    def _row_to_summary(row: dict[str, Any]) -> DocumentSummaryResponse:
        return DocumentSummaryResponse(
            id=row["id"],
            company_id=row["company_id"],
            type=DocumentType(row["type"]),
            language=DocumentLanguage(row["language"]),
            title=row["title"],
            content=row["content"],
            status=DocumentStatus(row["status"]),
            current_version=int(row.get("current_version") or 1),
            reviewed_by=row.get("reviewed_by"),
            reviewed_at=row.get("reviewed_at"),
            disclaimer=DOCUMENT_DISCLAIMER,
            is_legal_advice=False,
            created_by=row.get("created_by"),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    @staticmethod
    def _version_to_response(ver: DocumentVersion) -> DocumentVersionResponse:
        return DocumentVersionResponse(
            id=ver.id,
            document_id=ver.document_id,
            company_id=ver.company_id,
            version_number=ver.version_number,
            language=DocumentLanguage(ver.language),
            title=ver.title,
            content=ver.content,
            status=DocumentStatus(ver.status),
            change_summary=ver.change_summary,
            created_by=ver.created_by,
            created_at=ver.created_at,
        )
