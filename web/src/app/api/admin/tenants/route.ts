import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requirePermission,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { AdminService } from "@/lib/services/admin-service";
import { adminUpdateTenantSchema } from "@/lib/validations/enterprise";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "platform:admin");
  if (permErr) return permErr;

  try {
    const [tenants, flags, tickets] = await Promise.all([
      AdminService.listAllTenants(),
      AdminService.listFeatureFlags(),
      AdminService.listSupportTickets(),
    ]);
    return NextResponse.json({
      success: true,
      data: { tenants, flags, tickets },
    });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to load admin console data.", "ADMIN_ERROR");
  }
}

export async function PATCH(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "platform:admin");
  if (permErr) return permErr;

  const parsed = await parseValidatedBody(req, adminUpdateTenantSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const actorUserId = auth.ctx.userId ?? auth.ctx.companyId;
    if (parsed.data.tenant_status) {
      await AdminService.updateTenantStatus({
        companyId: parsed.data.company_id,
        status: parsed.data.tenant_status,
        actorUserId,
      });
    }
    if (parsed.data.override) {
      await AdminService.overrideTenantEntitlement({
        companyId: parsed.data.company_id,
        featureKey: parsed.data.override.feature_key,
        limitValue: parsed.data.override.limit_value,
        enabled: parsed.data.override.enabled,
        reason: parsed.data.override.reason,
        actorUserId,
      });
    }
    return NextResponse.json({
      success: true,
      message: "Tenant administration update applied and audited.",
    });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to update tenant settings.", "ADMIN_UPDATE_ERROR");
  }
}
