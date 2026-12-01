import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  parseValidatedQuery,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { createDsrSchema } from "@/lib/validations/compliance-ops";
import { listRequestsQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedQuery = parseValidatedQuery(req, listRequestsQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const items = await ComplianceOpsService.listRequests(
      auth.ctx.companyId,
      parsedQuery.data
    );
    return NextResponse.json({ success: true, data: items });
  } catch (err: unknown) {
    return safeServerErrorResponse(
      err,
      "Failed to load data subject requests.",
      "DSR_LIST_ERROR"
    );
  }
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsed = await parseValidatedBody(req, createDsrSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const created = await ComplianceOpsService.createRequest(auth.ctx.companyId, {
      ...parsed.data,
      due_date: parsed.data.due_date || undefined,
      actor_id: auth.ctx.userId,
      actor_email: auth.ctx.userEmail || undefined,
    });
    return NextResponse.json(
      { success: true, message: "Data subject request created.", data: created },
      { status: 201 }
    );
  } catch (err: unknown) {
    return safeServerErrorResponse(
      err,
      "Failed to create data subject request.",
      "DSR_CREATE_ERROR"
    );
  }
}
