import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { AiService, AiServiceError } from "@/lib/services/ai-service";
import { suggestRemediationSchema } from "@/lib/validations/ai";

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) {
    return auth.response;
  }

  const parsed = await parseValidatedBody(req, suggestRemediationSchema);
  if ("response" in parsed) {
    return parsed.response;
  }

  try {
    const result = await AiService.suggestRemediation(
      auth.ctx.companyId,
      parsed.data,
      auth.ctx.userId
    );
    return NextResponse.json({ success: true, data: result });
  } catch (err: unknown) {
    if (err instanceof AiServiceError) {
      return NextResponse.json(
        { success: false, error: { message: err.message, type: err.code } },
        { status: err.status }
      );
    }
    return safeServerErrorResponse(err, "Failed to suggest remediation.", "AI_ERROR");
  }
}
