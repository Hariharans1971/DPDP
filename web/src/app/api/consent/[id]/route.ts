import { NextRequest, NextResponse } from "next/server";
import {
  parseUuidParam,
  parseValidatedBody,
  requireAuthSession,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { updateConsentSchema } from "@/lib/validations/compliance-ops";

export async function PATCH(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedId = parseUuidParam(params.id, "consentId");
  if ("response" in parsedId) return parsedId.response;

  const parsed = await parseValidatedBody(req, updateConsentSchema);
  if ("response" in parsed) return parsed.response;

  const updated = await ComplianceOpsService.updateConsent(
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
      { success: false, error: { message: "Consent record not found.", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }
  return NextResponse.json({
    success: true,
    message: "Consent record updated.",
    data: updated,
  });
}
