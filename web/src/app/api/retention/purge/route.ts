import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requireRole,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { RetentionService } from "@/lib/services/retention-service";
import { retentionPurgeBodySchema } from "@/lib/validations/query";

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const roleErr = requireRole(auth.ctx, ["OWNER", "ADMIN"]);
  if (roleErr) return roleErr;

  const parsed = await parseValidatedBody(req, retentionPurgeBodySchema);
  if ("response" in parsed) return parsed.response;

  try {
    const result = await RetentionService.purgeExpiredArtifacts(
      auth.ctx.companyId,
      auth.ctx.role,
      parsed.data
    );
    return NextResponse.json({
      success: true,
      message: "Retention purge completed successfully.",
      data: result,
    });
  } catch (err) {
    return safeServerErrorResponse(
      err,
      "Failed to execute data retention purge.",
      "RETENTION_PURGE_ERROR"
    );
  }
}
