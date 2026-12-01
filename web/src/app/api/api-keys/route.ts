import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requirePermission,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { ApiKeyService } from "@/lib/services/api-key-service";
import { createApiKeySchema, revokeApiKeySchema } from "@/lib/validations/enterprise";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "api_keys:manage");
  if (permErr) return permErr;

  const keys = await ApiKeyService.listApiKeys(auth.ctx.companyId);
  return NextResponse.json({ success: true, data: keys });
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "api_keys:manage");
  if (permErr) return permErr;

  const parsed = await parseValidatedBody(req, createApiKeySchema);
  if ("response" in parsed) return parsed.response;

  try {
    const result = await ApiKeyService.createApiKey({
      companyId: auth.ctx.companyId,
      userId: auth.ctx.userId,
      name: parsed.data.name,
      scopes: parsed.data.scopes,
      expiresInDays: parsed.data.expires_in_days,
    });
    return NextResponse.json(
      {
        success: true,
        message: "API key created. Store the plaintext key securely; it will not be shown again.",
        data: result,
      },
      { status: 201 }
    );
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to create API key.", "API_KEY_ERROR");
  }
}

export async function DELETE(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "api_keys:manage");
  if (permErr) return permErr;

  const parsed = await parseValidatedBody(req, revokeApiKeySchema);
  if ("response" in parsed) return parsed.response;

  const revoked = await ApiKeyService.revokeApiKey(auth.ctx.companyId, parsed.data.id);
  if (!revoked) {
    return NextResponse.json(
      { success: false, error: { message: "API key not found.", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }
  return NextResponse.json({ success: true, message: "API key revoked." });
}
