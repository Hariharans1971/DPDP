"""Data retention enforcement and DPDP secure deletion service."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import NotFoundError
from app.models.ai_log import AiInteractionLog
from app.models.compliance_ops import (
    ComplianceAuditLog,
    ConsentRecord,
    DataSubjectRequest,
)
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import ConsentStatus, DataSubjectRequestStatus
from app.models.scan_job import ScanJob
from app.services.privacy_masking import hash_identifier
from app.storage.base import StorageService

logger = logging.getLogger("dpdp_scanner.retention")

_WEB_STORAGE_FALLBACK_DIR = (
    Path(__file__).resolve().parents[3] / "web" / "data" / "storage"
)
_STORAGE_URL_PREFIXES = (
    "/api/data-sources/storage/",
    "/api/v1/storage/files/",
)


def _extract_storage_key(file_url: str | None) -> str | None:
    if not file_url:
        return None
    cleaned = file_url.strip()
    for prefix in _STORAGE_URL_PREFIXES:
        if cleaned.startswith(prefix):
            return cleaned[len(prefix) :].lstrip("/")
    if "://" in cleaned:
        return None
    return cleaned.lstrip("/")


def _secure_remove_local(path: Path) -> bool:
    if not path.is_file():
        return False
    size = path.stat().st_size
    if size > 0:
        with open(path, "r+b") as f:
            f.seek(0)
            f.write(b"\x00" * size)
            f.flush()
    path.unlink()
    return True


class RetentionService:
    """Enforces scan artifact retention policies and DPDP Section 12 secure erasure."""

    def __init__(self, db: AsyncSession, storage: StorageService) -> None:
        self.db = db
        self.storage = storage

    async def purge_expired_artifacts(
        self,
        *,
        company_id: uuid.UUID | None = None,
        artifact_retention_days: int | None = None,
        ai_log_retention_days: int | None = None,
    ) -> dict[str, int]:
        """Delete expired uploaded scan artifacts and AI interaction logs per retention rules."""
        now = datetime.now(UTC)
        artifact_days = (
            artifact_retention_days
            if artifact_retention_days is not None
            else settings.SCAN_ARTIFACT_RETENTION_DAYS
        )
        ai_days = (
            ai_log_retention_days
            if ai_log_retention_days is not None
            else settings.AI_LOG_RETENTION_DAYS
        )

        artifact_cutoff = now - timedelta(days=max(0, artifact_days))
        ai_cutoff = now - timedelta(days=max(0, ai_days))

        stmt = select(DataSource).where(DataSource.file_url.is_not(None))
        if company_id is not None:
            stmt = stmt.where(DataSource.company_id == company_id)

        ds_res = await self.db.execute(stmt)
        sources = list(ds_res.scalars().all())

        purged_files = 0
        purged_sources = 0
        for ds in sources:
            updated_at = (
                ds.updated_at.replace(tzinfo=UTC)
                if ds.updated_at.tzinfo is None
                else ds.updated_at.astimezone(UTC)
            )
            if updated_at > artifact_cutoff:
                continue
            key = _extract_storage_key(ds.file_url)
            if not key:
                continue
            deleted_primary = await self.storage.delete_file(key)
            deleted_web_fallback = False
            if settings.STORAGE_BACKEND == "local" and _WEB_STORAGE_FALLBACK_DIR.is_dir():
                root = _WEB_STORAGE_FALLBACK_DIR.resolve()
                candidate = (root / key).resolve()
                if candidate.is_relative_to(root) and candidate.is_file():
                    deleted_web_fallback = _secure_remove_local(candidate)
            if deleted_primary or deleted_web_fallback:
                purged_files += 1
            ds.file_url = None
            purged_sources += 1

        ai_stmt = delete(AiInteractionLog).where(AiInteractionLog.created_at < ai_cutoff)
        if company_id is not None:
            ai_stmt = ai_stmt.where(AiInteractionLog.company_id == company_id)
        ai_res = await self.db.execute(ai_stmt)
        purged_ai_logs = int(getattr(ai_res, "rowcount", 0) or 0)

        if company_id is not None:
            self.db.add(
                ComplianceAuditLog(
                    id=uuid.uuid4(),
                    company_id=company_id,
                    entity_type="RETENTION_POLICY",
                    entity_id=company_id,
                    action="RETENTION_PURGE",
                    from_status=None,
                    to_status="COMPLETED",
                    details={
                        "artifact_retention_days": artifact_days,
                        "ai_log_retention_days": ai_days,
                        "purged_files": purged_files,
                        "purged_sources": purged_sources,
                        "purged_ai_logs": purged_ai_logs,
                    },
                    created_at=now,
                )
            )

        await self.db.commit()
        logger.info(
            "Retention purge completed company_id=%s purged_files=%d purged_ai_logs=%d",
            company_id,
            purged_files,
            purged_ai_logs,
        )
        return {
            "purged_files": purged_files,
            "purged_sources": purged_sources,
            "purged_ai_logs": purged_ai_logs,
        }

    async def secure_delete_data_source(
        self, company_id: uuid.UUID, data_source_id: uuid.UUID
    ) -> bool:
        """Securely wipe stored file artifacts and remove DataSource metadata."""
        res = await self.db.execute(
            select(DataSource).where(
                DataSource.id == data_source_id,
                DataSource.company_id == company_id,
            )
        )
        ds = res.scalar_one_or_none()
        if ds is None:
            raise NotFoundError("DataSource", data_source_id)

        key = _extract_storage_key(ds.file_url)
        if key:
            await self.storage.delete_file(key)
            if settings.STORAGE_BACKEND == "local" and _WEB_STORAGE_FALLBACK_DIR.is_dir():
                root = _WEB_STORAGE_FALLBACK_DIR.resolve()
                candidate = (root / key).resolve()
                if candidate.is_relative_to(root) and candidate.is_file():
                    _secure_remove_local(candidate)

        await self.db.execute(
            delete(DataField).where(DataField.data_source_id == data_source_id)
        )
        await self.db.execute(
            delete(ScanJob).where(
                ScanJob.data_source_id == data_source_id,
                ScanJob.company_id == company_id,
            )
        )
        await self.db.execute(
            delete(DataSource).where(
                DataSource.id == data_source_id,
                DataSource.company_id == company_id,
            )
        )
        self.db.add(
            ComplianceAuditLog(
                id=uuid.uuid4(),
                company_id=company_id,
                entity_type="DATA_SOURCE",
                entity_id=data_source_id,
                action="SECURE_DELETED",
                from_status=ds.status.value,
                to_status="DELETED",
                details={"source_name": ds.name},
                created_at=datetime.now(UTC),
            )
        )
        await self.db.commit()
        return True

    async def secure_erase_data_principal(
        self,
        *,
        company_id: uuid.UUID,
        email: str | None = None,
        phone: str | None = None,
        dsr_id: uuid.UUID | None = None,
        actor_id: uuid.UUID | None = None,
    ) -> dict[str, int]:
        """Anonymize/erase Data Principal records across consent and DSR registers."""
        email_hash = hash_identifier(email)
        phone_hash = hash_identifier(phone)
        if not email_hash and not phone_hash and dsr_id is None:
            raise ValueError("Provide email, phone, or dsr_id for secure erasure.")

        now = datetime.now(UTC)
        erased_consents = 0
        erased_requests = 0

        if dsr_id is not None:
            dsr_res = await self.db.execute(
                select(DataSubjectRequest).where(
                    DataSubjectRequest.id == dsr_id,
                    DataSubjectRequest.company_id == company_id,
                )
            )
            dsr = dsr_res.scalar_one_or_none()
            if dsr is None:
                raise NotFoundError("DataSubjectRequest", dsr_id)
            if email_hash is None:
                email_hash = dsr.requester_email_hash
            dsr.requester_name = "[ERASED_DATA_PRINCIPAL]"
            dsr.requester_email = "[ERASED]"
            dsr.requester_email_hash = None
            dsr.notes = None
            dsr.status = DataSubjectRequestStatus.COMPLETED
            dsr.completed_at = dsr.completed_at or now
            dsr.resolution_summary = "Data Principal personal identifiers securely erased."
            dsr.updated_at = now
            erased_requests += 1

        if email_hash or phone_hash:
            c_res = await self.db.execute(
                select(ConsentRecord).where(ConsentRecord.company_id == company_id)
            )
            for rec in c_res.scalars().all():
                match_email = email_hash and rec.data_subject_email_hash == email_hash
                match_phone = phone_hash and rec.data_subject_phone_hash == phone_hash
                if match_email or match_phone:
                    rec.data_subject_name = "[ERASED_DATA_PRINCIPAL]"
                    rec.data_subject_email = "[ERASED]" if rec.data_subject_email else None
                    rec.data_subject_email_hash = None
                    rec.data_subject_phone = "[ERASED]" if rec.data_subject_phone else None
                    rec.data_subject_phone_hash = None
                    rec.consent_status = ConsentStatus.WITHDRAWN
                    rec.withdrawn_at = rec.withdrawn_at or now
                    rec.evidence_url = None
                    rec.updated_at = now
                    erased_consents += 1

        if email_hash and dsr_id is None:
            upd_res = await self.db.execute(
                update(DataSubjectRequest)
                .where(
                    DataSubjectRequest.company_id == company_id,
                    DataSubjectRequest.requester_email_hash == email_hash,
                )
                .values(
                    requester_name="[ERASED_DATA_PRINCIPAL]",
                    requester_email="[ERASED]",
                    requester_email_hash=None,
                    notes=None,
                    updated_at=now,
                )
            )
            erased_requests += int(getattr(upd_res, "rowcount", 0) or 0)

        self.db.add(
            ComplianceAuditLog(
                id=uuid.uuid4(),
                company_id=company_id,
                entity_type="DATA_PRINCIPAL_ERASURE",
                entity_id=dsr_id or company_id,
                action="SECURE_ERASED",
                from_status=None,
                to_status="COMPLETED",
                actor_id=actor_id,
                details={
                    "erased_consents": erased_consents,
                    "erased_requests": erased_requests,
                },
                created_at=now,
            )
        )
        await self.db.commit()
        return {
            "erased_consents": erased_consents,
            "erased_requests": erased_requests,
        }
