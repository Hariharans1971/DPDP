import { NextRequest, NextResponse } from "next/server";
import {
  parseUuidParam,
  parseValidatedBody,
  requireAuthSession,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { updateBreachSchema } from "@/lib/validations/compliance-ops";

export async function PATCH(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedId = parseUuidParam(params.id, "breachId");
  if ("response" in parsedId) return parsedId.response;

  const parsed = await parseValidatedBody(req, updateBreachSchema);
  if ("response" in parsed) return parsed.response;

  const updated = await ComplianceOpsService.updateBreach(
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
      { success: false, error: { message: "Breach incident not found.", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }
  return NextResponse.json({
    success: true,
    message: "Breach incident updated.",
    data: updated,
  });
}
