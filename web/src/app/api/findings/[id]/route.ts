import { NextRequest, NextResponse } from "next/server";
import {
  parseUuidParam,
  parseValidatedBody,
  requireAuthSession,
} from "@/lib/api-route-helpers";
import { GovernanceService } from "@/lib/services/governance-service";
import { updateFindingSchema } from "@/lib/validations/governance";

export async function PATCH(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedId = parseUuidParam(params.id, "findingId");
  if ("response" in parsedId) return parsedId.response;

  const parsed = await parseValidatedBody(req, updateFindingSchema);
  if ("response" in parsed) return parsed.response;

  const updated = await GovernanceService.updateFinding(
    auth.ctx.companyId,
    parsedId.id,
    parsed.data
  );
  if (!updated) {
    return NextResponse.json(
      { success: false, error: { message: "Finding not found.", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }

  return NextResponse.json({
    success: true,
    message: "Finding updated successfully.",
    data: updated,
  });
}
