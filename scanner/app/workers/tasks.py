import asyncio
import logging
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import settings
from app.services.retention_service import RetentionService
from app.services.scanner_service import ScannerService
from app.storage.factory import get_storage_service

logger = logging.getLogger(__name__)


@asynccontextmanager
async def _worker_session() -> AsyncGenerator[AsyncSession, None]:
    """Create a per-event-loop async session so repeated Celery tasks never reuse stale loops."""
    worker_engine = create_async_engine(
        settings.async_database_url,
        poolclass=NullPool,
        future=True,
    )
    session_factory = async_sessionmaker(
        bind=worker_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise
    finally:
        await worker_engine.dispose()


async def _execute_scan_async(scan_id: str) -> dict[str, Any]:
    """Run deterministic scanner service for a queued scan job."""
    job_uuid = uuid.UUID(scan_id)
    storage = get_storage_service()
    async with _worker_session() as session:
        service = ScannerService(db=session, storage=storage)
        result = await service.run_scan_job(scan_job_id=job_uuid)
        return result.summary.model_dump(mode="json")


@celery_app.task(name="tasks.ping")
def ping_task() -> str:
    """Basic background task to verify worker connectivity."""
    logger.info("Executing celery ping task")
    return "pong"


@celery_app.task(bind=True, name="tasks.sample_data_scan")
def sample_data_scan_task(self, target_resource: str, scan_id: str) -> dict[str, Any]:
    """Execute deterministic DPDP personal-data scan for the given ScanJob ID."""
    logger.info("Starting scan_job_id=%s", scan_id)
    self.update_state(state="PROGRESS", meta={"percent": 25, "status": "Scanning data fields"})
    summary = asyncio.run(_execute_scan_async(scan_id))
    logger.info(
        "Completed scan_job_id=%s pii_fields_detected=%s",
        scan_id,
        summary.get("pii_fields_detected", 0),
    )
    return {
        "scan_id": scan_id,
        "status": "completed",
        "pii_detected_count": summary.get("pii_fields_detected", 0),
        "summary": summary,
    }


async def _purge_retention_async(company_id: str | None = None) -> dict[str, int]:
    storage = get_storage_service()
    parsed_company = uuid.UUID(company_id) if company_id else None
    async with _worker_session() as session:
        service = RetentionService(db=session, storage=storage)
        return await service.purge_expired_artifacts(company_id=parsed_company)


@celery_app.task(name="tasks.purge_expired_scan_artifacts")
def purge_expired_scan_artifacts_task(company_id: str | None = None) -> dict[str, int]:
    """Background task to enforce scan artifact and AI log retention rules."""
    logger.info("Running scheduled retention purge task company_id=%s", company_id)
    return asyncio.run(_purge_retention_async(company_id=company_id))
