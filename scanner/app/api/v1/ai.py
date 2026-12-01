import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import enforce_tenant_match, require_tenant_id
from app.schemas.ai import (
    AiGenerateDocumentRequest,
    AiGenerateDocumentResponse,
    ExplainFindingRequest,
    ExplainFindingResponse,
    SuggestRemediationRequest,
    SuggestRemediationResponse,
)
from app.schemas.common import APIResponse
from app.services.ai_service import AiAssistantService

router = APIRouter(prefix="/ai", tags=["Controlled AI Assistant"])


def get_ai_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AiAssistantService:
    """Dependency factory for AiAssistantService."""
    return AiAssistantService(db=db)


@router.post(
    "/explain-finding",
    response_model=APIResponse[ExplainFindingResponse],
    status_code=status.HTTP_200_OK,
    summary="Explain a Compliance Finding in Plain English",
)
async def explain_finding(
    payload: ExplainFindingRequest,
    service: Annotated[AiAssistantService, Depends(get_ai_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    x_user_id: Annotated[uuid.UUID | None, Header(alias="X-User-Id")] = None,
) -> APIResponse[ExplainFindingResponse]:
    """Explain a DPDP compliance finding using masked company inventory context."""
    enforce_tenant_match(payload.company_id, x_company_id)
    result = await service.explain_finding(payload=payload, user_id=x_user_id)
    return APIResponse(
        success=True,
        message="AI finding explanation generated (not legal advice).",
        data=result,
    )


@router.post(
    "/generate-document",
    response_model=APIResponse[AiGenerateDocumentResponse],
    status_code=status.HTTP_200_OK,
    summary="Improve or Draft a Compliance Document",
)
async def generate_document(
    payload: AiGenerateDocumentRequest,
    service: Annotated[AiAssistantService, Depends(get_ai_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    x_user_id: Annotated[uuid.UUID | None, Header(alias="X-User-Id")] = None,
) -> APIResponse[AiGenerateDocumentResponse]:
    """Improve a compliance document draft grounded in masked company context."""
    enforce_tenant_match(payload.company_id, x_company_id)
    result = await service.generate_document_draft(payload=payload, user_id=x_user_id)
    return APIResponse(
        success=True,
        message="AI document improvement generated for human review.",
        data=result,
    )


@router.post(
    "/suggest-remediation",
    response_model=APIResponse[SuggestRemediationResponse],
    status_code=status.HTTP_200_OK,
    summary="Suggest Practical Remediation Steps for a Task",
)
async def suggest_remediation(
    payload: SuggestRemediationRequest,
    service: Annotated[AiAssistantService, Depends(get_ai_service)],
    x_company_id: Annotated[uuid.UUID, Depends(require_tenant_id)],
    x_user_id: Annotated[uuid.UUID | None, Header(alias="X-User-Id")] = None,
) -> APIResponse[SuggestRemediationResponse]:
    """Suggest remediation steps for a compliance task using masked company context."""
    enforce_tenant_match(payload.company_id, x_company_id)
    result = await service.suggest_remediation(payload=payload, user_id=x_user_id)
    return APIResponse(
        success=True,
        message="AI remediation guidance generated (not legal advice).",
        data=result,
    )
