import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import enforce_tenant_match, require_tenant_id
from app.models.enums import DocumentLanguage, DocumentStatus, DocumentType
from app.schemas.common import APIResponse
from app.schemas.document import (
    DocumentDetailResponse,
    DocumentExportRequest,
    DocumentGenerateRequest,
    DocumentSummaryResponse,
    DocumentUpdateRequest,
)
from app.services.document_service import DocumentService

router = APIRouter(tags=["Compliance Documents"])


def get_document_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DocumentService:
    """Dependency factory for DocumentService."""
    return DocumentService(db=db)


@router.post(
    "/companies/{company_id}/documents/generate",
    response_model=APIResponse[DocumentDetailResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Generate DPDP Compliance Document Draft",
)
async def generate_document(
    company_id: uuid.UUID,
    payload: DocumentGenerateRequest,
    service: Annotated[DocumentService, Depends(get_document_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[DocumentDetailResponse]:
    """Generate a deterministic Jinja2 draft document from company inventory and scan results."""
    enforce_tenant_match(company_id, x_company_id)
    doc = await service.generate_document(company_id=company_id, payload=payload)
    return APIResponse(
        success=True,
        message="Compliance document draft generated for internal review.",
        data=doc,
    )


@router.get(
    "/companies/{company_id}/documents",
    response_model=APIResponse[list[DocumentSummaryResponse]],
    status_code=status.HTTP_200_OK,
    summary="List Company Compliance Documents",
)
async def list_company_documents(
    company_id: uuid.UUID,
    service: Annotated[DocumentService, Depends(get_document_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    document_type: Annotated[DocumentType | None, Query(alias="type")] = None,
    language: Annotated[DocumentLanguage | None, Query()] = None,
    doc_status: Annotated[DocumentStatus | None, Query(alias="status")] = None,
) -> APIResponse[list[DocumentSummaryResponse]]:
    """List tenant-scoped generated compliance documents."""
    enforce_tenant_match(company_id, x_company_id)
    docs = await service.list_company_documents(
        company_id=company_id,
        document_type=document_type,
        language=language,
        status=doc_status,
    )
    return APIResponse(
        success=True,
        message=f"Retrieved {len(docs)} compliance document(s).",
        data=docs,
    )


@router.get(
    "/documents/{document_id}",
    response_model=APIResponse[DocumentDetailResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Compliance Document & Version History",
)
async def get_document(
    document_id: uuid.UUID,
    service: Annotated[DocumentService, Depends(get_document_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[DocumentDetailResponse]:
    """Retrieve a single compliance document and all stored versions."""
    doc = await service.get_document(document_id=document_id, company_id=x_company_id)
    return APIResponse(
        success=True,
        message="Compliance document retrieved successfully.",
        data=doc,
    )


@router.patch(
    "/documents/{document_id}",
    response_model=APIResponse[DocumentDetailResponse],
    status_code=status.HTTP_200_OK,
    summary="Edit Draft, Switch Language, or Mark Document Reviewed",
)
async def update_document(
    document_id: uuid.UUID,
    payload: DocumentUpdateRequest,
    service: Annotated[DocumentService, Depends(get_document_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> APIResponse[DocumentDetailResponse]:
    """Update draft content, change language, or transition review status while saving a new version."""
    doc = await service.update_document(
        document_id=document_id,
        payload=payload,
        company_id=x_company_id,
    )
    return APIResponse(
        success=True,
        message="Compliance document updated and new version stored.",
        data=doc,
    )


@router.post(
    "/documents/{document_id}/export",
    status_code=status.HTTP_200_OK,
    summary="Export Compliance Document (Markdown, HTML, PDF)",
)
async def export_document(
    document_id: uuid.UUID,
    payload: DocumentExportRequest,
    service: Annotated[DocumentService, Depends(get_document_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
) -> Response:
    """Export a compliance document draft as Markdown, HTML, or PDF."""
    artifact = await service.export_document(
        document_id=document_id,
        export_format=payload.format,
        company_id=x_company_id,
    )
    return Response(
        content=artifact.content,
        media_type=artifact.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{artifact.filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
