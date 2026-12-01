import logging
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.classifiers.field_classifier import ClassificationResult, FieldClassifier
from app.core.config import settings
from app.core.crypto import decrypt_bytes
from app.core.errors import AppError, NotFoundError, StorageError
from app.detectors import (
    CsvDetector,
    JsonFormDetector,
    ManualEntryDetector,
    ParseResult,
    ScanParseError,
    SqlSchemaDetector,
)
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import (
    DataSensitivity,
    DataSourceStatus,
    DataSourceType,
    ScanJobStatus,
)
from app.models.scan_job import ScanJob
from app.rules.catalog import DEFAULT_BUSINESS_RULE, get_rule_for_type
from app.schemas.scan import (
    DetectedFieldResponse,
    ManualFieldEntryInput,
    ScanRunResponse,
    ScanSummaryResponse,
)
from app.services.privacy_masking import sanitize_for_llm
from app.storage.base import StorageService

logger = logging.getLogger("dpdp_scanner.service")

_WEB_STORAGE_FALLBACK_DIR = (
    Path(__file__).resolve().parents[3] / "web" / "data" / "storage"
)
_STORAGE_URL_PREFIXES = (
    "/api/data-sources/storage/",
    "/api/v1/storage/files/",
)


class ScannerService:
    """Orchestrates deterministic personal-data scans with tenant isolation and idempotency."""

    def __init__(
        self,
        db: AsyncSession,
        storage: StorageService,
        classifier: FieldClassifier | None = None,
    ) -> None:
        self.db = db
        self.storage = storage
        self.classifier = classifier or FieldClassifier()
        self.csv_detector = CsvDetector()
        self.sql_detector = SqlSchemaDetector()
        self.json_detector = JsonFormDetector()
        self.manual_detector = ManualEntryDetector()

    async def run_scan_job(
        self,
        scan_job_id: uuid.UUID,
        company_id: uuid.UUID | None = None,
        content: str | None = None,
        file_path: str | None = None,
        manual_fields: Sequence[ManualFieldEntryInput] | None = None,
        force: bool = False,
    ) -> ScanRunResponse:
        """Execute (or idempotently replay) a ScanJob and persist DataField records."""
        scan_job = await self._load_scan_job(scan_job_id, company_id)
        data_source = await self._load_data_source(
            scan_job.data_source_id, scan_job.company_id
        )

        # Idempotent replay if already completed and force is False
        if scan_job.status == ScanJobStatus.COMPLETED and not force:
            logger.info(
                "Idempotent replay for completed scan_job_id=%s company_id=%s",
                scan_job.id,
                scan_job.company_id,
            )
            return await self._build_existing_response(scan_job, data_source)

        if scan_job.status == ScanJobStatus.RUNNING:
            raise AppError(
                message="Scan job is already running.",
                status_code=409,
                details={"scan_job_id": str(scan_job.id), "status": ScanJobStatus.RUNNING.value},
            )

        started_at = datetime.now(UTC)
        scan_job.status = ScanJobStatus.RUNNING
        scan_job.started_at = started_at
        scan_job.error_message = None
        data_source.status = DataSourceStatus.SCANNING
        await self.db.flush()

        try:
            parse_result = await self._parse_source(
                data_source=data_source,
                company_id=scan_job.company_id,
                inline_content=content,
                override_file_path=file_path,
                manual_fields=manual_fields,
            )

            classifications = self._classify_and_deduplicate(parse_result)
            persisted_fields = await self._replace_data_fields(
                data_source_id=data_source.id,
                classifications=classifications,
            )

            completed_at = datetime.now(UTC)
            summary = self._build_summary(
                scan_job_id=scan_job.id,
                data_source=data_source,
                classifications=classifications,
                warnings=parse_result.warnings,
                idempotent_replay=False,
            )

            scan_job.status = ScanJobStatus.COMPLETED
            scan_job.completed_at = completed_at
            scan_job.error_message = None
            scan_job.result_summary = summary.model_dump(mode="json")
            data_source.status = DataSourceStatus.COMPLETED

            if settings.DELETE_ARTIFACTS_AFTER_SCAN and data_source.file_url:
                try:
                    storage_key = self._resolve_tenant_storage_key(
                        data_source.file_url, scan_job.company_id
                    )
                    await self.storage.delete_file(storage_key)
                    data_source.file_url = None
                except Exception:
                    logger.warning(
                        "Post-scan artifact cleanup skipped for scan_job_id=%s",
                        scan_job.id,
                    )

            await self.db.commit()
            logger.info(
                "Completed scan_job_id=%s company_id=%s total_fields=%d pii_fields=%d needs_review=%d",
                scan_job.id,
                scan_job.company_id,
                summary.total_fields_scanned,
                summary.pii_fields_detected,
                summary.needs_review_count,
            )

            field_responses = [
                self._to_field_response(db_field, cls_result)
                for db_field, cls_result in zip(persisted_fields, classifications, strict=True)
            ]

            return ScanRunResponse(
                scan_job_id=scan_job.id,
                company_id=scan_job.company_id,
                data_source_id=data_source.id,
                status=scan_job.status,
                started_at=scan_job.started_at,
                completed_at=scan_job.completed_at,
                idempotent_replay=False,
                summary=summary,
                detected_fields=field_responses,
            )

        except (ScanParseError, StorageError, ValueError) as exc:
            sanitized_msg = self._sanitize_error_message(str(exc))
            logger.warning(
                "Scan failed gracefully scan_job_id=%s company_id=%s error=%s",
                scan_job.id,
                scan_job.company_id,
                sanitized_msg,
            )
            await self._mark_scan_failed(scan_job.id, data_source.id, sanitized_msg)
            raise AppError(
                message=sanitized_msg,
                status_code=422,
                details={
                    "scan_job_id": str(scan_job.id),
                    "status": ScanJobStatus.FAILED.value,
                },
            ) from exc

        except Exception as exc:
            err_type = type(exc).__name__
            logger.error(
                "Unexpected scanner failure scan_job_id=%s company_id=%s exception_type=%s",
                scan_job.id,
                scan_job.company_id,
                err_type,
            )
            await self._mark_scan_failed(
                scan_job.id,
                data_source.id,
                f"Internal scan failure ({err_type}).",
            )
            raise AppError(
                message="Scan execution failed due to an unexpected internal error.",
                status_code=500,
                details={
                    "scan_job_id": str(scan_job.id),
                    "status": ScanJobStatus.FAILED.value,
                },
            ) from exc

    def scan_bytes(
        self,
        source_type: DataSourceType,
        raw_bytes: bytes,
        source_name: str = "source",
    ) -> tuple[list[ClassificationResult], ParseResult]:
        """Stateless deterministic scan over raw bytes (used by workers/tests)."""
        detector = self._select_detector(source_type, source_name)
        parse_result = detector.detect(raw_bytes, source_name=source_name)
        classifications = self._classify_and_deduplicate(parse_result)
        return classifications, parse_result

    async def _load_scan_job(
        self, scan_job_id: uuid.UUID, company_id: uuid.UUID | None
    ) -> ScanJob:
        stmt = select(ScanJob).where(ScanJob.id == scan_job_id)
        if company_id is not None:
            stmt = stmt.where(ScanJob.company_id == company_id)
        result = await self.db.execute(stmt)
        scan_job = result.scalar_one_or_none()
        if scan_job is None:
            raise NotFoundError("ScanJob", scan_job_id)
        return scan_job

    async def _load_data_source(
        self, data_source_id: uuid.UUID, company_id: uuid.UUID
    ) -> DataSource:
        stmt = select(DataSource).where(
            DataSource.id == data_source_id,
            DataSource.company_id == company_id,
        )
        result = await self.db.execute(stmt)
        data_source = result.scalar_one_or_none()
        if data_source is None:
            raise NotFoundError("DataSource", data_source_id)
        return data_source

    async def _parse_source(
        self,
        data_source: DataSource,
        company_id: uuid.UUID,
        inline_content: str | None,
        override_file_path: str | None,
        manual_fields: Sequence[ManualFieldEntryInput] | None,
    ) -> ParseResult:
        if manual_fields is not None:
            entries = [item.model_dump() for item in manual_fields]
            return self.manual_detector.detect_from_entries(
                entries, source_name=data_source.name
            )

        target_location = override_file_path or data_source.file_url
        if inline_content is not None:
            raw_bytes = inline_content.encode("utf-8")
            detector = self._select_detector(
                data_source.type, target_location or data_source.name
            )
            return detector.detect(raw_bytes, source_name=data_source.name)

        if not target_location:
            raise ScanParseError(
                "Data source has no file_url, inline content, or manual fields to scan."
            )

        storage_key = self._resolve_tenant_storage_key(target_location, company_id)
        raw_bytes = await self._read_storage_bytes(storage_key)
        detector = self._select_detector(data_source.type, storage_key)
        return detector.detect(raw_bytes, source_name=Path(storage_key).name)

    def _select_detector(self, source_type: DataSourceType, source_ref: str):
        lower_ref = source_ref.lower()
        if source_type == DataSourceType.CSV_FILE or lower_ref.endswith(".csv"):
            return self.csv_detector
        if source_type == DataSourceType.DATABASE_SCHEMA or lower_ref.endswith(".sql"):
            return self.sql_detector
        if source_type == DataSourceType.MANUAL_ENTRY:
            return self.manual_detector
        return self.json_detector

    def _resolve_tenant_storage_key(
        self, raw_path: str, company_id: uuid.UUID
    ) -> str:
        """Normalize file_url/path and enforce company-level tenant isolation."""
        cleaned = raw_path.strip()
        for prefix in _STORAGE_URL_PREFIXES:
            if cleaned.startswith(prefix):
                cleaned = cleaned[len(prefix) :]
                break

        cleaned = cleaned.lstrip("/").replace("\\", "/")
        posix = PurePosixPath(cleaned)
        if not cleaned or ".." in posix.parts or posix.is_absolute():
            raise StorageError("Invalid or unsafe storage file path.")

        # Enforce company prefix when path includes a UUID directory segment
        first_part = posix.parts[0]
        try:
            parsed_uuid = uuid.UUID(first_part)
            if parsed_uuid != company_id:
                raise StorageError(
                    "Access denied: storage key does not belong to the scan job's organization."
                )
        except ValueError:
            # Non-UUID relative path: keep scoped cleanly inside storage root
            pass

        return cleaned

    async def _read_storage_bytes(self, storage_key: str) -> bytes:
        try:
            return await self.storage.get_file(storage_key)
        except StorageError:
            # In local dev monorepo mode, web uploads may live under web/data/storage
            if (
                settings.STORAGE_BACKEND == "local"
                and _WEB_STORAGE_FALLBACK_DIR.is_dir()
            ):
                candidate = (_WEB_STORAGE_FALLBACK_DIR / storage_key).resolve()
                root_resolved = _WEB_STORAGE_FALLBACK_DIR.resolve()
                if candidate.is_relative_to(root_resolved) and candidate.is_file():
                    return decrypt_bytes(candidate.read_bytes())
            raise

    def _classify_and_deduplicate(
        self, parse_result: ParseResult
    ) -> list[ClassificationResult]:
        deduped: dict[tuple[str, str], ClassificationResult] = {}
        ordered_keys: list[tuple[str, str]] = []

        for extracted in parse_result.fields:
            classified = self.classifier.classify(extracted)
            key = (classified.field_name, classified.location)
            existing = deduped.get(key)
            if existing is None:
                deduped[key] = classified
                ordered_keys.append(key)
            elif classified.confidence_score > existing.confidence_score:
                deduped[key] = classified

        return [deduped[k] for k in ordered_keys]

    async def _replace_data_fields(
        self,
        data_source_id: uuid.UUID,
        classifications: Sequence[ClassificationResult],
    ) -> list[DataField]:
        """Idempotently replace DataField records for the scanned DataSource."""
        await self.db.execute(
            delete(DataField).where(DataField.data_source_id == data_source_id)
        )

        db_fields: list[DataField] = []
        for item in classifications:
            db_field = DataField(
                data_source_id=data_source_id,
                field_name=item.field_name[:255],
                detected_data_type=item.detected_data_type[:100],
                category=item.category[:64],
                confidence_score=item.confidence_score,
                needs_review=item.needs_review,
                sensitivity=item.sensitivity,
                sample_value_hash=item.sample_value_hash,
                location=item.location[:255] if item.location else None,
                purpose=item.recommended_purpose[:255],
                lawful_basis=item.recommended_lawful_basis[:100],
                retention_period=item.recommended_retention_period[:100],
                recommended_controls=item.recommended_controls,
                is_encrypted=item.is_encrypted,
                is_required=item.is_required,
            )
            db_fields.append(db_field)

        self.db.add_all(db_fields)
        await self.db.flush()
        return db_fields

    async def _mark_scan_failed(
        self,
        scan_job_id: uuid.UUID,
        data_source_id: uuid.UUID,
        sanitized_message: str,
    ) -> None:
        await self.db.rollback()
        now = datetime.now(UTC)
        job_res = await self.db.execute(
            select(ScanJob).where(ScanJob.id == scan_job_id)
        )
        job = job_res.scalar_one_or_none()
        if job is not None:
            job.status = ScanJobStatus.FAILED
            job.completed_at = now
            job.error_message = sanitized_message
            job.result_summary = {
                "status": ScanJobStatus.FAILED.value,
                "error": sanitized_message,
            }

        ds_res = await self.db.execute(
            select(DataSource).where(DataSource.id == data_source_id)
        )
        ds = ds_res.scalar_one_or_none()
        if ds is not None:
            ds.status = DataSourceStatus.FAILED

        await self.db.commit()

    async def _build_existing_response(
        self, scan_job: ScanJob, data_source: DataSource
    ) -> ScanRunResponse:
        fields_res = await self.db.execute(
            select(DataField)
            .where(DataField.data_source_id == data_source.id)
            .order_by(DataField.created_at.asc(), DataField.field_name.asc())
        )
        existing_fields = list(fields_res.scalars().all())

        field_responses: list[DetectedFieldResponse] = []
        sensitivity_breakdown = {s.value: 0 for s in DataSensitivity}
        category_breakdown: dict[str, int] = {}
        needs_review_count = 0
        pii_count = 0

        for df in existing_fields:
            rule = get_rule_for_type(df.detected_data_type)
            category = df.category or rule.category.value
            sensitivity_breakdown[df.sensitivity.value] = (
                sensitivity_breakdown.get(df.sensitivity.value, 0) + 1
            )
            category_breakdown[category] = category_breakdown.get(category, 0) + 1
            if df.needs_review:
                needs_review_count += 1
            if df.detected_data_type != DEFAULT_BUSINESS_RULE.data_type:
                pii_count += 1

            field_responses.append(
                DetectedFieldResponse(
                    id=df.id,
                    field_name=df.field_name,
                    detected_data_type=df.detected_data_type,
                    category=category,
                    confidence_score=df.confidence_score,
                    needs_review=df.needs_review,
                    sensitivity=df.sensitivity,
                    location=df.location,
                    sample_value_hash=df.sample_value_hash,
                    recommended_purpose=df.purpose or rule.recommended_purpose,
                    recommended_lawful_basis=df.lawful_basis or rule.recommended_lawful_basis,
                    recommended_retention_period=df.retention_period or rule.recommended_retention_period,
                    recommended_controls=(
                        list(df.recommended_controls)
                        if df.recommended_controls is not None
                        else list(rule.recommended_controls)
                    ),
                    is_encrypted=df.is_encrypted,
                    is_required=df.is_required,
                )
            )

        stored_summary: dict[str, Any] = scan_job.result_summary or {}
        summary = ScanSummaryResponse(
            scan_job_id=scan_job.id,
            data_source_id=data_source.id,
            data_source_type=data_source.type,
            total_fields_scanned=len(field_responses),
            pii_fields_detected=pii_count,
            non_personal_fields_count=len(field_responses) - pii_count,
            needs_review_count=needs_review_count,
            sensitivity_breakdown=sensitivity_breakdown,
            category_breakdown=category_breakdown,
            warnings=list(stored_summary.get("warnings", [])),
            idempotent_replay=True,
        )

        return ScanRunResponse(
            scan_job_id=scan_job.id,
            company_id=scan_job.company_id,
            data_source_id=data_source.id,
            status=scan_job.status,
            started_at=scan_job.started_at,
            completed_at=scan_job.completed_at,
            idempotent_replay=True,
            summary=summary,
            detected_fields=field_responses,
        )

    @staticmethod
    def _build_summary(
        scan_job_id: uuid.UUID,
        data_source: DataSource,
        classifications: Sequence[ClassificationResult],
        warnings: Sequence[str],
        idempotent_replay: bool,
    ) -> ScanSummaryResponse:
        sensitivity_breakdown = {s.value: 0 for s in DataSensitivity}
        category_breakdown: dict[str, int] = {}
        needs_review_count = 0
        pii_count = 0

        for item in classifications:
            sensitivity_breakdown[item.sensitivity.value] = (
                sensitivity_breakdown.get(item.sensitivity.value, 0) + 1
            )
            category_breakdown[item.category] = category_breakdown.get(item.category, 0) + 1
            if item.needs_review:
                needs_review_count += 1
            if item.detected_data_type != DEFAULT_BUSINESS_RULE.data_type:
                pii_count += 1

        return ScanSummaryResponse(
            scan_job_id=scan_job_id,
            data_source_id=data_source.id,
            data_source_type=data_source.type,
            total_fields_scanned=len(classifications),
            pii_fields_detected=pii_count,
            non_personal_fields_count=len(classifications) - pii_count,
            needs_review_count=needs_review_count,
            sensitivity_breakdown=sensitivity_breakdown,
            category_breakdown=category_breakdown,
            warnings=list(warnings),
            idempotent_replay=idempotent_replay,
        )

    @staticmethod
    def _to_field_response(
        db_field: DataField, cls_result: ClassificationResult
    ) -> DetectedFieldResponse:
        return DetectedFieldResponse(
            id=db_field.id,
            field_name=cls_result.field_name,
            detected_data_type=cls_result.detected_data_type,
            category=cls_result.category,
            confidence_score=cls_result.confidence_score,
            needs_review=cls_result.needs_review,
            sensitivity=cls_result.sensitivity,
            location=cls_result.location,
            sample_value_hash=cls_result.sample_value_hash,
            recommended_purpose=cls_result.recommended_purpose,
            recommended_lawful_basis=cls_result.recommended_lawful_basis,
            recommended_retention_period=cls_result.recommended_retention_period,
            recommended_controls=cls_result.recommended_controls,
            is_encrypted=cls_result.is_encrypted,
            is_required=cls_result.is_required,
        )

    @staticmethod
    def _sanitize_error_message(message: str) -> str:
        """Keep error messages concise and free of raw sample payloads or PII."""
        clean = sanitize_for_llm(" ".join(message.split()))
        return clean[:400] if clean else "Malformed or unreadable data source."
