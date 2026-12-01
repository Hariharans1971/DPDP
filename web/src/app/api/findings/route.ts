import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedQuery,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { GovernanceService } from "@/lib/services/governance-service";
import { listFindingsQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedQuery = parseValidatedQuery(req, listFindingsQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const findings = await GovernanceService.getFindings(
      auth.ctx.companyId,
      parsedQuery.data
    );
    return NextResponse.json({ success: true, data: findings });
  } catch (err: unknown) {
    return safeServerErrorResponse(
      err,
      "Failed to load findings.",
      "FINDINGS_ERROR"
    );
  }
}
