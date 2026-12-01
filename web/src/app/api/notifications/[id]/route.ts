import { NextRequest, NextResponse } from "next/server";
import { parseUuidParam, requireAuthSession } from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";

export async function PATCH(
  _req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedId = parseUuidParam(params.id, "notificationId");
  if ("response" in parsedId) return parsedId.response;

  const updated = await ComplianceOpsService.acknowledgeNotification(
    auth.ctx.companyId,
    parsedId.id
  );
  if (!updated) {
    return NextResponse.json(
      { success: false, error: { message: "Notification record not found.", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }
  return NextResponse.json({
    success: true,
    message: "Notification record acknowledged.",
    data: updated,
  });
}
