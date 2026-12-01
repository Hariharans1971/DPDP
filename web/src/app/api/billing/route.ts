import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requirePermission,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { BillingService } from "@/lib/services/billing-service";
import { changePlanSchema } from "@/lib/validations/enterprise";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "billing:read");
  if (permErr) return permErr;

  try {
    const summary = await BillingService.getTenantSubscriptionSummary(auth.ctx.companyId);
    return NextResponse.json({
      success: true,
      data: {
        catalog: BillingService.getCatalog(),
        ...summary,
      },
    });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to load billing summary.", "BILLING_ERROR");
  }
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "billing:write");
  if (permErr) return permErr;

  const parsed = await parseValidatedBody(req, changePlanSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const result = await BillingService.changePlan({
      companyId: auth.ctx.companyId,
      tier: parsed.data.tier,
      provider: parsed.data.provider ?? "RAZORPAY",
      gstinCustomer: parsed.data.gstin_customer,
    });
    return NextResponse.json({
      success: true,
      message: `Subscription updated to ${parsed.data.tier} plan.`,
      data: result,
    });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to update subscription plan.", "BILLING_UPDATE_ERROR");
  }
}
