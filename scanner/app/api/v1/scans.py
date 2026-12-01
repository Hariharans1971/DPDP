import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import enforce_scan_rate_limit, require_tenant_id
from app.schemas.common import APIResponse
from app.schemas.scan import ScanRunRequest, ScanRunResponse
from app.services.scanner_service import ScannerService
from app.storage.base import StorageService
from app.storage.factory import get_storage_service

router = APIRouter(prefix="/scans", tags=["Scans"])


def get_scanner_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    storage: Annotated[StorageService, Depends(get_storage_service)],
) -> ScannerService:
    """Dependency factory for ScannerService."""
    return ScannerService(db=db, storage=storage)


@router.post(
    "/{scan_job_id}/run",
    response_model=APIResponse[ScanRunResponse],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(enforce_scan_rate_limit)],
    summary="Execute Personal Data Scan",
    description=(
        "Idempotently execute deterministic DPDP personal-data scanning for a ScanJob "
        "(supports CSV, SQL schema, JSON form definitions, and manual field entries)."
    ),
)
async def run_scan(
    scan_job_id: uuid.UUID,
    service: Annotated[ScannerService, Depends(get_scanner_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    payload: Annotated[ScanRunRequest | None, Body()] = None,
) -> APIResponse[ScanRunResponse]:
    """Run or idempotently replay a scan job and return detected fields and summary."""
    req = payload or ScanRunRequest()
    result = await service.run_scan_job(
        scan_job_id=scan_job_id,
        company_id=x_company_id,
        content=req.content,
        file_path=req.file_path,
        manual_fields=req.manual_fields,
        force=req.force,
    )
    message = (
        "Scan already completed; returning idempotent cached results."
        if result.idempotent_replay
        else "Personal-data scan completed successfully."
    )
    return APIResponse(success=True, message=message, data=result)
