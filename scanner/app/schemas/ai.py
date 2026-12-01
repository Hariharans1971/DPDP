import uuid

from pydantic import BaseModel, Field

from app.models.enums import DocumentLanguage, DocumentType

AI_DISCLAIMER = (
    "AI-generated guidance is for informational and drafting support only. "
    "It does not constitute legal advice and does not make final compliance or legal decisions. "
    "Please consult a qualified legal professional before acting or publishing."
)


class TokenUsageSummary(BaseModel):
    """Token and cost telemetry for an AI assistant invocation."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0


class ExplainFindingRequest(BaseModel):
    """Payload for POST /api/v1/ai/explain-finding."""

    company_id: uuid.UUID
    finding_id: uuid.UUID
    question: str | None = Field(default=None, max_length=500)


class ExplainFindingResponse(BaseModel):
    """Plain-English AI explanation grounded in company context."""

    finding_id: uuid.UUID
    explanation: str
    business_impact_summary: str
    practical_next_steps: list[str] = Field(default_factory=list)
    referenced_fields: list[str] = Field(default_factory=list)
    model_name: str
    token_usage: TokenUsageSummary
    latency_ms: int
    disclaimer: str = AI_DISCLAIMER
    is_legal_advice: bool = False


class AiGenerateDocumentRequest(BaseModel):
    """Payload for POST /api/v1/ai/generate-document."""

    company_id: uuid.UUID
    document_id: uuid.UUID | None = None
    document_type: DocumentType | None = None
    language: DocumentLanguage = DocumentLanguage.EN
    current_content: str | None = Field(default=None, max_length=12000)
    instructions: str | None = Field(default=None, max_length=800)


class AiGenerateDocumentResponse(BaseModel):
    """Improved DPDP compliance document draft for human review."""

    document_id: uuid.UUID | None = None
    improved_title: str
    improved_content: str
    improvement_notes: list[str] = Field(default_factory=list)
    model_name: str
    token_usage: TokenUsageSummary
    latency_ms: int
    disclaimer: str = AI_DISCLAIMER
    is_legal_advice: bool = False


class SuggestRemediationRequest(BaseModel):
    """Payload for POST /api/v1/ai/suggest-remediation."""

    company_id: uuid.UUID
    task_id: uuid.UUID
    context_notes: str | None = Field(default=None, max_length=500)


class SuggestRemediationResponse(BaseModel):
    """Practical remediation steps grounded in task and company inventory context."""

    task_id: uuid.UUID
    summary: str
    implementation_steps: list[str] = Field(default_factory=list)
    verification_checklist: list[str] = Field(default_factory=list)
    estimated_effort: str
    model_name: str
    token_usage: TokenUsageSummary
    latency_ms: int
    disclaimer: str = AI_DISCLAIMER
    is_legal_advice: bool = False
