"""Admin-only data retention and DPDP secure deletion endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    enforce_tenant_match,
    require_admin_role,
    require_tenant_id,
)
from app.schemas.common import APIResponse
from app.services.retention_service import RetentionService
from app.storage.base import StorageService
from app.storage.factory import get_storage_service

router = APIRouter(tags=["Retention & Secure Deletion"])


class RetentionPurgeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    artifact_retention_days: int | None = Field(default=None, ge=0, le=3650)
    ai_log_retention_days: int | None = Field(default=None, ge=0, le=3650)


class DataPrincipalErasureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    dsr_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def require_identifier(self) -> DataPrincipalErasureRequest:
        if not self.email and not self.phone and self.dsr_id is None:
            raise ValueError("Provide email, phone, or dsr_id for secure erasure.")
        return self


def get_retention_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    storage: Annotated[StorageService, Depends(get_storage_service)],
) -> RetentionService:
    return RetentionService(db=db, storage=storage)


@router.post(
    "/companies/{company_id}/retention/purge",
    response_model=APIResponse[dict[str, int]],
    status_code=status.HTTP_200_OK,
    summary="Purge Expired Scan Artifacts & AI Logs (Admin Only)",
)
async def purge_company_artifacts(
    company_id: uuid.UUID,
    payload: RetentionPurgeRequest,
    service: Annotated[RetentionService, Depends(get_retention_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    _role: Annotated[str, Depends(require_admin_role)],
) -> APIResponse[dict[str, int]]:
    enforce_tenant_match(company_id, x_company_id)
    summary = await service.purge_expired_artifacts(
        company_id=company_id,
        artifact_retention_days=payload.artifact_retention_days,
        ai_log_retention_days=payload.ai_log_retention_days,
    )
    return APIResponse(
        success=True,
        message="Expired scan artifacts and logs purged.",
        data=summary,
    )


@router.delete(
    "/companies/{company_id}/data-sources/{data_source_id}",
    response_model=APIResponse[dict[str, bool]],
    status_code=status.HTTP_200_OK,
    summary="Securely Delete Data Source & Wipe Artifacts (Admin Only)",
)
async def secure_delete_data_source(
    company_id: uuid.UUID,
    data_source_id: uuid.UUID,
    service: Annotated[RetentionService, Depends(get_retention_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    _role: Annotated[str, Depends(require_admin_role)],
) -> APIResponse[dict[str, bool]]:
    enforce_tenant_match(company_id, x_company_id)
    deleted = await service.secure_delete_data_source(
        company_id=company_id,
        data_source_id=data_source_id,
    )
    return APIResponse(
        success=True,
        message="Data source and storage artifacts securely wiped.",
        data={"deleted": deleted},
    )


@router.post(
    "/companies/{company_id}/data-principals/erase",
    response_model=APIResponse[dict[str, int]],
    status_code=status.HTTP_200_OK,
    summary="Securely Erase Data Principal Identifiers (Admin Only)",
)
async def secure_erase_data_principal(
    company_id: uuid.UUID,
    payload: DataPrincipalErasureRequest,
    service: Annotated[RetentionService, Depends(get_retention_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    _role: Annotated[str, Depends(require_admin_role)],
    x_user_id: Annotated[uuid.UUID | None, Header(alias="X-User-Id")] = None,
) -> APIResponse[dict[str, int]]:
    enforce_tenant_match(company_id, x_company_id)
    summary = await service.secure_erase_data_principal(
        company_id=company_id,
        email=payload.email,
        phone=payload.phone,
        dsr_id=payload.dsr_id,
        actor_id=x_user_id,
    )
    return APIResponse(
        success=True,
        message="Data Principal identifiers securely erased.",
        data=summary,
    )
