import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  parseValidatedQuery,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { createConsentSchema } from "@/lib/validations/compliance-ops";
import { listConsentsQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedQuery = parseValidatedQuery(req, listConsentsQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const items = await ComplianceOpsService.listConsents(
      auth.ctx.companyId,
      parsedQuery.data
    );
    return NextResponse.json({ success: true, data: items });
  } catch (err: unknown) {
    return safeServerErrorResponse(
      err,
      "Failed to load consent records.",
      "CONSENT_LIST_ERROR"
    );
  }
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsed = await parseValidatedBody(req, createConsentSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const created = await ComplianceOpsService.createConsent(auth.ctx.companyId, {
      ...parsed.data,
      data_subject_email: parsed.data.data_subject_email || undefined,
      data_subject_phone: parsed.data.data_subject_phone || undefined,
      evidence_url: parsed.data.evidence_url || undefined,
      actor_id: auth.ctx.userId,
      actor_email: auth.ctx.userEmail || undefined,
    });
    return NextResponse.json(
      { success: true, message: "Consent recorded.", data: created },
      { status: 201 }
    );
  } catch (err: unknown) {
    return safeServerErrorResponse(
      err,
      "Failed to save consent record.",
      "CONSENT_CREATE_ERROR"
    );
  }
}
