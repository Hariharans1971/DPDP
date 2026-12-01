import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requirePermission,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import {
  EnterpriseOpsService,
  SUPPORTED_CONNECTOR_PROVIDERS,
} from "@/lib/services/enterprise-ops-service";
import { createConnectorSchema } from "@/lib/validations/enterprise";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "integrations:read");
  if (permErr) return permErr;

  const connectors = await EnterpriseOpsService.listConnectors(auth.ctx.companyId);
  return NextResponse.json({
    success: true,
    data: {
      supported_providers: SUPPORTED_CONNECTOR_PROVIDERS,
      connectors,
    },
  });
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "integrations:write");
  if (permErr) return permErr;

  const parsed = await parseValidatedBody(req, createConnectorSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const created = await EnterpriseOpsService.createConnector(auth.ctx.companyId, parsed.data);
    return NextResponse.json({ success: true, data: created }, { status: 201 });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to configure connector.", "CONNECTOR_ERROR");
  }
}
