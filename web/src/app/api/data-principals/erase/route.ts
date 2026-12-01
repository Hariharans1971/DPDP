import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requireRole,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { RetentionService } from "@/lib/services/retention-service";
import { dataPrincipalErasureSchema } from "@/lib/validations/query";

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const roleErr = requireRole(auth.ctx, ["OWNER", "ADMIN"]);
  if (roleErr) return roleErr;

  const parsed = await parseValidatedBody(req, dataPrincipalErasureSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const result = await RetentionService.secureEraseDataPrincipal(
      auth.ctx.companyId,
      auth.ctx.role,
      parsed.data,
      { userId: auth.ctx.userId, email: auth.ctx.userEmail }
    );
    return NextResponse.json({
      success: true,
      message: "Data Principal identifiers securely erased.",
      data: result,
    });
  } catch (err) {
    return safeServerErrorResponse(
      err,
      "Failed to erase Data Principal records.",
      "ERASURE_ERROR"
    );
  }
}
