import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    enforce_tenant_match,
    require_admin_role,
    require_tenant_id,
)
from app.models.enums import (
    BreachSeverity,
    BreachStatus,
    ConsentSource,
    ConsentStatus,
    ConsentType,
    DataSubjectRequestStatus,
    DataSubjectRequestType,
)
from app.schemas.common import APIResponse
from app.schemas.compliance_ops import (
    AuditLogResponse,
    BreachCreateRequest,
    BreachIncidentResponse,
    BreachUpdateRequest,
    ConsentCreateRequest,
    ConsentRecordResponse,
    ConsentUpdateRequest,
    DsrCreateRequest,
    DsrResponse,
    DsrUpdateRequest,
    NotificationAcknowledgeRequest,
    NotificationRecordResponse,
)
from app.services.compliance_ops_service import ComplianceOpsService

router = APIRouter(tags=["Consent, DSR & Breach Operations"])


def get_compliance_ops_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ComplianceOpsService:
    """Dependency factory for ComplianceOpsService."""
    return ComplianceOpsService(db=db)


# ---------------------------------------------------------------------------
# Consent Records
# ---------------------------------------------------------------------------


@router.post(
    "/companies/{company_id}/consent",
    response_model=APIResponse[ConsentRecordResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Record Data Principal Consent",
)
async def create_consent(
    company_id: uuid.UUID,
    payload: ConsentCreateRequest,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[ConsentRecordResponse]:
    enforce_tenant_match(company_id, x_company_id)
    record = await service.create_consent(company_id=company_id, payload=payload)
    return APIResponse(
        success=True,
        message="Consent record saved.",
        data=record,
    )


@router.get(
    "/companies/{company_id}/consent",
    response_model=APIResponse[list[ConsentRecordResponse]],
    status_code=status.HTTP_200_OK,
    summary="List Consent Records",
)
async def list_consents(
    company_id: uuid.UUID,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    consent_type: Annotated[ConsentType | None, Query()] = None,
    consent_status: Annotated[ConsentStatus | None, Query()] = None,
    source: Annotated[ConsentSource | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
) -> APIResponse[list[ConsentRecordResponse]]:
    enforce_tenant_match(company_id, x_company_id)
    items = await service.list_consents(
        company_id=company_id,
        consent_type=consent_type,
        consent_status=consent_status,
        source=source,
        search=search,
    )
    return APIResponse(
        success=True,
        message=f"Retrieved {len(items)} consent record(s).",
        data=items,
    )


@router.get(
    "/companies/{company_id}/consent/export",
    status_code=status.HTTP_200_OK,
    summary="Export Consent Records to CSV",
)
async def export_consents_csv(
    company_id: uuid.UUID,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    consent_type: Annotated[ConsentType | None, Query()] = None,
    consent_status: Annotated[ConsentStatus | None, Query()] = None,
    source: Annotated[ConsentSource | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
) -> Response:
    enforce_tenant_match(company_id, x_company_id)
    csv_bytes = await service.export_consents_csv(
        company_id=company_id,
        consent_type=consent_type,
        consent_status=consent_status,
        source=source,
        search=search,
    )
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="consent-records.csv"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.patch(
    "/consent/{consent_id}",
    response_model=APIResponse[ConsentRecordResponse],
    status_code=status.HTTP_200_OK,
    summary="Update Consent Record Status",
)
async def update_consent(
    consent_id: uuid.UUID,
    payload: ConsentUpdateRequest,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[ConsentRecordResponse]:
    updated = await service.update_consent(
        consent_id=consent_id, payload=payload, company_id=x_company_id
    )
    return APIResponse(
        success=True,
        message="Consent record updated and audited.",
        data=updated,
    )


# ---------------------------------------------------------------------------
# Data Subject Requests
# ---------------------------------------------------------------------------


@router.post(
    "/companies/{company_id}/requests",
    response_model=APIResponse[DsrResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create Data Subject Request",
)
async def create_request(
    company_id: uuid.UUID,
    payload: DsrCreateRequest,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[DsrResponse]:
    enforce_tenant_match(company_id, x_company_id)
    created = await service.create_request(company_id=company_id, payload=payload)
    return APIResponse(
        success=True,
        message="Data subject request recorded.",
        data=created,
    )


@router.get(
    "/companies/{company_id}/requests",
    response_model=APIResponse[list[DsrResponse]],
    status_code=status.HTTP_200_OK,
    summary="List Data Subject Requests",
)
async def list_requests(
    company_id: uuid.UUID,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    request_type: Annotated[DataSubjectRequestType | None, Query()] = None,
    status_filter: Annotated[DataSubjectRequestStatus | None, Query(alias="status")] = None,
    overdue_only: Annotated[bool, Query()] = False,
    search: Annotated[str | None, Query(max_length=120)] = None,
) -> APIResponse[list[DsrResponse]]:
    enforce_tenant_match(company_id, x_company_id)
    items = await service.list_requests(
        company_id=company_id,
        request_type=request_type,
        status=status_filter,
        overdue_only=overdue_only,
        search=search,
    )
    return APIResponse(
        success=True,
        message=f"Retrieved {len(items)} data subject request(s).",
        data=items,
    )


@router.get(
    "/companies/{company_id}/requests/export",
    status_code=status.HTTP_200_OK,
    summary="Export Data Subject Requests to CSV",
)
async def export_requests_csv(
    company_id: uuid.UUID,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    request_type: Annotated[DataSubjectRequestType | None, Query()] = None,
    status_filter: Annotated[DataSubjectRequestStatus | None, Query(alias="status")] = None,
    overdue_only: Annotated[bool, Query()] = False,
    search: Annotated[str | None, Query(max_length=120)] = None,
) -> Response:
    enforce_tenant_match(company_id, x_company_id)
    csv_bytes = await service.export_requests_csv(
        company_id=company_id,
        request_type=request_type,
        status=status_filter,
        overdue_only=overdue_only,
        search=search,
    )
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="data-subject-requests.csv"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.patch(
    "/requests/{request_id}",
    response_model=APIResponse[DsrResponse],
    status_code=status.HTTP_200_OK,
    summary="Update Data Subject Request",
)
async def update_request(
    request_id: uuid.UUID,
    payload: DsrUpdateRequest,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[DsrResponse]:
    updated = await service.update_request(
        request_id=request_id, payload=payload, company_id=x_company_id
    )
    return APIResponse(
        success=True,
        message="Data subject request updated and audited.",
        data=updated,
    )


# ---------------------------------------------------------------------------
# Breach Incidents
# ---------------------------------------------------------------------------


@router.post(
    "/companies/{company_id}/breaches",
    response_model=APIResponse[BreachIncidentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Log Breach Incident",
)
async def create_breach(
    company_id: uuid.UUID,
    payload: BreachCreateRequest,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[BreachIncidentResponse]:
    enforce_tenant_match(company_id, x_company_id)
    created = await service.create_breach(company_id=company_id, payload=payload)
    return APIResponse(
        success=True,
        message="Breach incident logged with notification record.",
        data=created,
    )


@router.get(
    "/companies/{company_id}/breaches",
    response_model=APIResponse[list[BreachIncidentResponse]],
    status_code=status.HTTP_200_OK,
    summary="List Breach Incidents",
)
async def list_breaches(
    company_id: uuid.UUID,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    severity: Annotated[BreachSeverity | None, Query()] = None,
    status_filter: Annotated[BreachStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
) -> APIResponse[list[BreachIncidentResponse]]:
    enforce_tenant_match(company_id, x_company_id)
    items = await service.list_breaches(
        company_id=company_id,
        severity=severity,
        status=status_filter,
        search=search,
    )
    return APIResponse(
        success=True,
        message=f"Retrieved {len(items)} breach incident(s).",
        data=items,
    )


@router.get(
    "/companies/{company_id}/breaches/export",
    status_code=status.HTTP_200_OK,
    summary="Export Breach Incidents to CSV",
)
async def export_breaches_csv(
    company_id: uuid.UUID,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    severity: Annotated[BreachSeverity | None, Query()] = None,
    status_filter: Annotated[BreachStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
) -> Response:
    enforce_tenant_match(company_id, x_company_id)
    csv_bytes = await service.export_breaches_csv(
        company_id=company_id,
        severity=severity,
        status=status_filter,
        search=search,
    )
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="breach-incidents.csv"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.patch(
    "/breaches/{breach_id}",
    response_model=APIResponse[BreachIncidentResponse],
    status_code=status.HTTP_200_OK,
    summary="Update Breach Incident & Record Notifications",
)
async def update_breach(
    breach_id: uuid.UUID,
    payload: BreachUpdateRequest,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[BreachIncidentResponse]:
    updated = await service.update_breach(
        breach_id=breach_id, payload=payload, company_id=x_company_id
    )
    return APIResponse(
        success=True,
        message="Breach incident updated and audited.",
        data=updated,
    )


# ---------------------------------------------------------------------------
# Audit Logs & DB Notification Records
# ---------------------------------------------------------------------------


@router.get(
    "/companies/{company_id}/audit-logs",
    response_model=APIResponse[list[AuditLogResponse]],
    status_code=status.HTTP_200_OK,
    summary="List Compliance Audit Logs (Admin Only)",
)
async def list_audit_logs(
    company_id: uuid.UUID,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    _role: Annotated[str, Depends(require_admin_role)],
    entity_type: Annotated[str | None, Query(max_length=64)] = None,
    entity_id: Annotated[uuid.UUID | None, Query()] = None,
) -> APIResponse[list[AuditLogResponse]]:
    enforce_tenant_match(company_id, x_company_id)
    logs = await service.list_audit_logs(
        company_id=company_id, entity_type=entity_type, entity_id=entity_id
    )
    return APIResponse(
        success=True,
        message=f"Retrieved {len(logs)} audit log entry(ies).",
        data=logs,
    )


@router.get(
    "/companies/{company_id}/notifications",
    response_model=APIResponse[list[NotificationRecordResponse]],
    status_code=status.HTTP_200_OK,
    summary="List Persisted Notification & Reminder Records",
)
async def list_notifications(
    company_id: uuid.UUID,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    entity_type: Annotated[str | None, Query(max_length=64)] = None,
    status_filter: Annotated[str | None, Query(alias="status", max_length=32)] = None,
) -> APIResponse[list[NotificationRecordResponse]]:
    enforce_tenant_match(company_id, x_company_id)
    items = await service.list_notifications(
        company_id=company_id, entity_type=entity_type, status=status_filter
    )
    return APIResponse(
        success=True,
        message=f"Retrieved {len(items)} notification record(s).",
        data=items,
    )


@router.post(
    "/companies/{company_id}/notifications/reminders",
    response_model=APIResponse[list[NotificationRecordResponse]],
    status_code=status.HTTP_201_CREATED,
    summary="Generate Due-Date Reminder Records in Database",
)
async def generate_due_date_reminders(
    company_id: uuid.UUID,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[list[NotificationRecordResponse]]:
    enforce_tenant_match(company_id, x_company_id)
    created = await service.generate_due_date_reminders(company_id=company_id)
    return APIResponse(
        success=True,
        message=f"Generated {len(created)} due-date reminder record(s).",
        data=created,
    )


@router.patch(
    "/notifications/{notification_id}",
    response_model=APIResponse[NotificationRecordResponse],
    status_code=status.HTTP_200_OK,
    summary="Acknowledge Notification Record",
)
async def acknowledge_notification(
    notification_id: uuid.UUID,
    _payload: NotificationAcknowledgeRequest,
    service: Annotated[ComplianceOpsService, Depends(get_compliance_ops_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[NotificationRecordResponse]:
    updated = await service.acknowledge_notification(
        notification_id=notification_id, company_id=x_company_id
    )
    return APIResponse(
        success=True,
        message="Notification record acknowledged.",
        data=updated,
    )
