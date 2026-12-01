import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requirePermission,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { ApiKeyService } from "@/lib/services/api-key-service";
import { createWebhookSchema } from "@/lib/validations/enterprise";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "api_keys:manage");
  if (permErr) return permErr;

  const hooks = await ApiKeyService.listWebhooks(auth.ctx.companyId);
  return NextResponse.json({ success: true, data: hooks });
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "api_keys:manage");
  if (permErr) return permErr;

  const parsed = await parseValidatedBody(req, createWebhookSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const result = await ApiKeyService.createWebhook({
      companyId: auth.ctx.companyId,
      url: parsed.data.url,
      events: parsed.data.events,
    });
    return NextResponse.json(
      {
        success: true,
        message: "Webhook endpoint registered with HMAC-SHA256 signing secret.",
        data: result,
      },
      { status: 201 }
    );
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to register webhook.", "WEBHOOK_ERROR");
  }
}
