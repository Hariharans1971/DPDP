import { NextRequest, NextResponse } from "next/server";
import { parseUuidParam, requireAuthSession } from "@/lib/api-route-helpers";
import { DataSourceService } from "@/lib/services/data-source-service";
import {
  checkRateLimit,
  getClientIp,
  rateLimitExceededResponse,
} from "@/lib/services/rate-limit-service";

export async function POST(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const ip = getClientIp(req);
  const rate = await checkRateLimit(`scan:${auth.ctx.companyId}:${ip}`, 20, 60);
  if (!rate.allowed) {
    return rateLimitExceededResponse(
      rate,
      "Scan trigger rate limit exceeded. Please wait before retrying."
    );
  }

  const parsedId = parseUuidParam(params.id, "dataSourceId");
  if ("response" in parsedId) return parsedId.response;

  const result = await DataSourceService.triggerScan(auth.ctx.companyId, parsedId.id);
  if (!result.success) {
    return NextResponse.json(
      { success: false, error: { message: result.error, type: "TRIGGER_FAILED" } },
      { status: 400 }
    );
  }

  return NextResponse.json({
    success: true,
    message: "New scan job queued to Celery.",
    data: result.scanJob,
  });
}
