import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedQuery,
  requireAuthSession,
  requireRole,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { listAuditLogsQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const roleErr = requireRole(auth.ctx, ["OWNER", "ADMIN"]);
  if (roleErr) return roleErr;

  const parsedQuery = parseValidatedQuery(req, listAuditLogsQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const logs = await ComplianceOpsService.listAuditLogs(
      auth.ctx.companyId,
      parsedQuery.data,
      auth.ctx.role
    );
    return NextResponse.json({ success: true, data: logs });
  } catch (err) {
    return safeServerErrorResponse(
      err,
      "Failed to load compliance audit logs.",
      "AUDIT_LOG_ERROR"
    );
  }
}
