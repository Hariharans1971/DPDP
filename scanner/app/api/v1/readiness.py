import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import enforce_tenant_match, require_tenant_id
from app.models.enums import FindingCategory, FindingSeverity, FindingStatus
from app.schemas.common import APIResponse
from app.schemas.readiness import (
    FindingResponse,
    FindingUpdateRequest,
    ReadinessScoreResponse,
    TaskPriorityLiteral,
    TaskResponse,
    TaskStatusLiteral,
    TaskUpdateRequest,
)
from app.services.readiness_service import ReadinessService

router = APIRouter(tags=["Readiness & Governance"])


def get_readiness_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ReadinessService:
    """Dependency factory for ReadinessService."""
    return ReadinessService(db=db)


@router.get(
    "/companies/{company_id}/readiness",
    response_model=APIResponse[ReadinessScoreResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Company DPDP Readiness Score",
)
async def get_company_readiness(
    company_id: uuid.UUID,
    service: Annotated[ReadinessService, Depends(get_readiness_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[ReadinessScoreResponse]:
    """Evaluate and return the 100-point DPDP readiness score and category breakdown."""
    enforce_tenant_match(company_id, x_company_id)
    readiness = await service.get_company_readiness(company_id=company_id, sync=True)
    return APIResponse(
        success=True,
        message="DPDP readiness score evaluated successfully.",
        data=readiness,
    )


@router.get(
    "/companies/{company_id}/findings",
    response_model=APIResponse[list[FindingResponse]],
    status_code=status.HTTP_200_OK,
    summary="List Company Compliance Findings",
)
async def list_company_findings(
    company_id: uuid.UUID,
    service: Annotated[ReadinessService, Depends(get_readiness_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    status_filter: Annotated[FindingStatus | None, Query(alias="status")] = None,
    severity: Annotated[FindingSeverity | None, Query()] = None,
    category: Annotated[FindingCategory | None, Query()] = None,
) -> APIResponse[list[FindingResponse]]:
    """List tenant-scoped DPDP compliance findings."""
    enforce_tenant_match(company_id, x_company_id)
    findings = await service.list_company_findings(
        company_id=company_id,
        status=status_filter,
        severity=severity,
        category=category,
    )
    return APIResponse(
        success=True,
        message=f"Retrieved {len(findings)} compliance finding(s).",
        data=findings,
    )


@router.patch(
    "/findings/{finding_id}",
    response_model=APIResponse[FindingResponse],
    status_code=status.HTTP_200_OK,
    summary="Update Compliance Finding",
)
async def update_finding(
    finding_id: uuid.UUID,
    payload: FindingUpdateRequest,
    service: Annotated[ReadinessService, Depends(get_readiness_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[FindingResponse]:
    """Update a finding status and recalculate the organization's readiness score."""
    updated = await service.update_finding(
        finding_id=finding_id,
        payload=payload,
        company_id=x_company_id,
    )
    return APIResponse(
        success=True,
        message="Finding updated and readiness score recalculated.",
        data=updated,
    )


@router.get(
    "/companies/{company_id}/tasks",
    response_model=APIResponse[list[TaskResponse]],
    status_code=status.HTTP_200_OK,
    summary="List Company Compliance Tasks",
)
async def list_company_tasks(
    company_id: uuid.UUID,
    service: Annotated[ReadinessService, Depends(get_readiness_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    status_filter: Annotated[TaskStatusLiteral | None, Query(alias="status")] = None,
    priority: Annotated[TaskPriorityLiteral | None, Query()] = None,
) -> APIResponse[list[TaskResponse]]:
    """List tenant-scoped compliance remediation tasks."""
    enforce_tenant_match(company_id, x_company_id)
    tasks = await service.list_company_tasks(
        company_id=company_id,
        status=status_filter,
        priority=priority,
    )
    return APIResponse(
        success=True,
        message=f"Retrieved {len(tasks)} compliance task(s).",
        data=tasks,
    )


@router.patch(
    "/tasks/{task_id}",
    response_model=APIResponse[TaskResponse],
    status_code=status.HTTP_200_OK,
    summary="Update Compliance Task",
)
async def update_task(
    task_id: uuid.UUID,
    payload: TaskUpdateRequest,
    service: Annotated[ReadinessService, Depends(get_readiness_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[TaskResponse]:
    """Update a compliance task, sync linked finding, and recalculate readiness score."""
    updated = await service.update_task(
        task_id=task_id,
        payload=payload,
        company_id=x_company_id,
    )
    return APIResponse(
        success=True,
        message="Task updated and readiness score recalculated.",
        data=updated,
    )
