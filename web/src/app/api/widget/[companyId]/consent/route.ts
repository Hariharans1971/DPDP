import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { parseUuidParam, parseValidatedBody, safeServerErrorResponse } from "@/lib/api-route-helpers";
import { recordWidgetConsent } from "@/lib/services/portal-sdk-service";
import { checkRateLimit, getClientIp, rateLimitExceededResponse } from "@/lib/services/rate-limit-service";

const widgetConsentSchema = z.object({
  data_subject_name: z.string().trim().min(1).max(120).default("Web Visitor"),
  data_subject_email: z.string().trim().email().optional(),
  purposes: z
    .array(z.enum(["MARKETING", "ANALYTICS", "COOKIES", "DATA_PROCESSING"]))
    .min(1)
    .max(4),
  consent_text_version: z.string().trim().min(1).max(64).default("widget-v1-EN"),
});

export async function POST(
  req: NextRequest,
  { params }: { params: { companyId: string } }
) {
  const parsedId = parseUuidParam(params.companyId, "companyId");
  if ("response" in parsedId) return parsedId.response;

  const ip = getClientIp(req);
  const rate = await checkRateLimit(`widget-consent:${parsedId.id}:${ip}`, 30, 60);
  if (!rate.allowed) {
    return rateLimitExceededResponse(rate, "Too many consent submissions. Please retry shortly.");
  }

  const parsed = await parseValidatedBody(req, widgetConsentSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const result = await recordWidgetConsent({
      companyId: parsedId.id,
      dataSubjectName: parsed.data.data_subject_name ?? "Web Visitor",
      dataSubjectEmail: parsed.data.data_subject_email,
      purposes: parsed.data.purposes,
      consentTextVersion: parsed.data.consent_text_version ?? "widget-v1-EN",
    });
    return NextResponse.json(
      { success: true, data: result },
      { status: 201, headers: { "Access-Control-Allow-Origin": "*" } }
    );
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to record widget consent.", "WIDGET_CONSENT_ERROR");
  }
}
