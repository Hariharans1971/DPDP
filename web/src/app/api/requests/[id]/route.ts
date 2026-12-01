import { NextRequest, NextResponse } from "next/server";
import {
  parseUuidParam,
  parseValidatedBody,
  requireAuthSession,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { updateDsrSchema } from "@/lib/validations/compliance-ops";

export async function PATCH(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedId = parseUuidParam(params.id, "requestId");
  if ("response" in parsedId) return parsedId.response;

  const parsed = await parseValidatedBody(req, updateDsrSchema);
  if ("response" in parsed) return parsed.response;

  const updated = await ComplianceOpsService.updateRequest(
    auth.ctx.companyId,
    parsedId.id,
    {
      ...parsed.data,
      actor_id: auth.ctx.userId,
      actor_email: auth.ctx.userEmail || undefined,
    }
  );
  if (!updated) {
    return NextResponse.json(
      { success: false, error: { message: "Request not found.", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }
  return NextResponse.json({
    success: true,
    message: "Request updated.",
    data: updated,
  });
}
