import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  parseValidatedQuery,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { createBreachSchema } from "@/lib/validations/compliance-ops";
import { listBreachesQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedQuery = parseValidatedQuery(req, listBreachesQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const items = await ComplianceOpsService.listBreaches(
      auth.ctx.companyId,
      parsedQuery.data
    );
    return NextResponse.json({ success: true, data: items });
  } catch (err: unknown) {
    return safeServerErrorResponse(
      err,
      "Failed to load breach incidents.",
      "BREACH_LIST_ERROR"
    );
  }
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsed = await parseValidatedBody(req, createBreachSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const created = await ComplianceOpsService.createBreach(auth.ctx.companyId, {
      ...parsed.data,
      affected_data_categories: parsed.data.affected_data_categories ?? [],
      affected_data_subject_count: parsed.data.affected_data_subject_count ?? 0,
      detected_at: parsed.data.detected_at || undefined,
      created_by: auth.ctx.userId,
      actor_email: auth.ctx.userEmail || undefined,
    });
    return NextResponse.json(
      { success: true, message: "Breach incident recorded.", data: created },
      { status: 201 }
    );
  } catch (err: unknown) {
    return safeServerErrorResponse(
      err,
      "Failed to log breach incident.",
      "BREACH_CREATE_ERROR"
    );
  }
}
