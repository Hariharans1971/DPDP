import { DocumentLanguage, DocumentType } from "@/types";

export interface TokenUsageSummary {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
}

export interface ExplainFindingPayload {
  finding_id: string;
  question?: string;
}

export interface ExplainFindingResponse {
  finding_id: string;
  explanation: string;
  business_impact_summary: string;
  practical_next_steps: string[];
  referenced_fields: string[];
  model_name: string;
  token_usage: TokenUsageSummary;
  latency_ms: number;
  disclaimer: string;
  is_legal_advice: boolean;
}

export interface AiGenerateDocumentPayload {
  document_id?: string;
  document_type?: DocumentType;
  language?: DocumentLanguage;
  current_content?: string;
  instructions?: string;
}

export interface AiGenerateDocumentResponse {
  document_id?: string | null;
  improved_title: string;
  improved_content: string;
  improvement_notes: string[];
  model_name: string;
  token_usage: TokenUsageSummary;
  latency_ms: number;
  disclaimer: string;
  is_legal_advice: boolean;
}

export interface SuggestRemediationPayload {
  task_id: string;
  context_notes?: string;
}

export interface SuggestRemediationResponse {
  task_id: string;
  summary: string;
  implementation_steps: string[];
  verification_checklist: string[];
  estimated_effort: string;
  model_name: string;
  token_usage: TokenUsageSummary;
  latency_ms: number;
  disclaimer: string;
  is_legal_advice: boolean;
}
