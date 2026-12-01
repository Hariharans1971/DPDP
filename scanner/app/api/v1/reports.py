import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import enforce_tenant_match, require_tenant_id
from app.schemas.common import APIResponse
from app.schemas.report import ReadinessReportResponse
from app.services.report_exporter import ReadinessReportExporter
from app.services.report_service import ReportService

router = APIRouter(tags=["Executive Reports"])


def get_report_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ReportService:
    """Dependency factory for ReportService."""
    return ReportService(db=db)


@router.get(
    "/companies/{company_id}/reports/readiness",
    response_model=None,
    status_code=status.HTTP_200_OK,
    summary="Get Executive DPDP Readiness Report (JSON or PDF)",
)
async def get_readiness_report(
    company_id: uuid.UUID,
    service: Annotated[ReportService, Depends(get_report_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    data_source_id: Annotated[uuid.UUID | None, Query()] = None,
    export_format: Annotated[Literal["json", "pdf"], Query(alias="format")] = "json",
) -> APIResponse[ReadinessReportResponse] | Response:
    """Generate an 11-section executive DPDP Readiness Report as JSON or PDF."""
    enforce_tenant_match(company_id, x_company_id)

    if start_date is not None and end_date is not None and start_date > end_date:
        raise AppError(
            message="start_date cannot be after end_date.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    report = await service.generate_readiness_report(
        company_id=company_id,
        start_date=start_date,
        end_date=end_date,
        data_source_id=data_source_id,
    )

    if export_format == "pdf":
        artifact = ReadinessReportExporter().export_pdf(report)
        return Response(
            content=artifact.content,
            media_type=artifact.media_type,
            headers={
                "Content-Disposition": f'attachment; filename="{artifact.filename}"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    return APIResponse(
        success=True,
        message="Executive DPDP readiness report generated successfully.",
        data=report,
    )
