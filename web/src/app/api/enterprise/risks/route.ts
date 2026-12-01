import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requirePermission,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { EnterpriseOpsService } from "@/lib/services/enterprise-ops-service";
import { createRiskSchema } from "@/lib/validations/enterprise";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "risks:read");
  if (permErr) return permErr;

  const items = await EnterpriseOpsService.listRisks(auth.ctx.companyId);
  return NextResponse.json({ success: true, data: items });
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "risks:write");
  if (permErr) return permErr;

  const parsed = await parseValidatedBody(req, createRiskSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const created = await EnterpriseOpsService.createRisk(auth.ctx.companyId, parsed.data);
    return NextResponse.json({ success: true, data: created }, { status: 201 });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to create risk register entry.", "RISK_ERROR");
  }
}
