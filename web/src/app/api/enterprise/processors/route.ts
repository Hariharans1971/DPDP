import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requirePermission,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { EnterpriseOpsService } from "@/lib/services/enterprise-ops-service";
import { createProcessorSchema } from "@/lib/validations/enterprise";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "processors:read");
  if (permErr) return permErr;

  const items = await EnterpriseOpsService.listProcessors(auth.ctx.companyId);
  return NextResponse.json({ success: true, data: items });
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "processors:write");
  if (permErr) return permErr;

  const parsed = await parseValidatedBody(req, createProcessorSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const created = await EnterpriseOpsService.createProcessor(auth.ctx.companyId, parsed.data);
    return NextResponse.json({ success: true, data: created }, { status: 201 });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to register third-party processor.", "PROCESSOR_ERROR");
  }
}
