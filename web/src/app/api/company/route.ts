import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requireRole,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { CompanyService } from "@/lib/services/company-service";
import { updateCompanySchema } from "@/lib/validations/company";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const company = await CompanyService.getCompanyById(auth.ctx.companyId);
  if (!company) {
    return NextResponse.json(
      { success: false, error: { message: "Company not found", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }

  return NextResponse.json({
    success: true,
    data: company,
  });
}

export async function PATCH(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const roleErr = requireRole(auth.ctx, ["OWNER", "ADMIN"]);
  if (roleErr) return roleErr;

  const parsed = await parseValidatedBody(req, updateCompanySchema);
  if ("response" in parsed) return parsed.response;

  try {
    const result = await CompanyService.updateCompanySettings(
      auth.ctx.companyId,
      {
        name: parsed.data.name,
        industry: parsed.data.industry || undefined,
        website: parsed.data.website || undefined,
        country: parsed.data.country,
        state: parsed.data.state || undefined,
        brand_color: parsed.data.brand_color ? parsed.data.brand_color : null,
        ai_enabled: parsed.data.ai_enabled,
      },
      auth.ctx.role
    );

    if (!result.success) {
      return NextResponse.json(
        { success: false, error: { message: result.error, type: "UPDATE_FAILED" } },
        { status: 400 }
      );
    }

    return NextResponse.json({
      success: true,
      message: "Company settings updated successfully",
      data: result.company,
    });
  } catch (error: unknown) {
    return safeServerErrorResponse(
      error,
      "Failed to update company settings.",
      "COMPANY_UPDATE_ERROR"
    );
  }
}
