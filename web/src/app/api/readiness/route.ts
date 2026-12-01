import { NextResponse } from "next/server";
import { requireAuthSession, safeServerErrorResponse } from "@/lib/api-route-helpers";
import { GovernanceService } from "@/lib/services/governance-service";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  try {
    const readiness = await GovernanceService.getReadiness(auth.ctx.companyId);
    return NextResponse.json({ success: true, data: readiness });
  } catch (err: unknown) {
    return safeServerErrorResponse(
      err,
      "Failed to load readiness score.",
      "READINESS_ERROR"
    );
  }
}
