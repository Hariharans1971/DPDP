import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requirePermission,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { AdminService } from "@/lib/services/admin-service";
import { featureFlagSchema } from "@/lib/validations/enterprise";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "platform:admin");
  if (permErr) return permErr;

  const flags = await AdminService.listFeatureFlags();
  return NextResponse.json({ success: true, data: flags });
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const permErr = requirePermission(auth.ctx, "platform:admin");
  if (permErr) return permErr;

  const parsed = await parseValidatedBody(req, featureFlagSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const flag = await AdminService.upsertFeatureFlag(parsed.data);
    return NextResponse.json({ success: true, data: flag });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to update feature flag.", "FEATURE_FLAG_ERROR");
  }
}
