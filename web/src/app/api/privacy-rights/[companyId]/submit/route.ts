import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { parseUuidParam, parseValidatedBody, safeServerErrorResponse } from "@/lib/api-route-helpers";
import { verifyAndSubmitDataPrincipalRequest } from "@/lib/services/portal-sdk-service";
import { checkRateLimit, getClientIp, rateLimitExceededResponse } from "@/lib/services/rate-limit-service";

const submitRightsSchema = z.object({
  requester_name: z.string().trim().min(2).max(120),
  email: z.string().trim().email(),
  otp: z.string().trim().regex(/^\d{6}$/, "OTP must be 6 digits"),
  request_type: z.enum(["ACCESS", "CORRECTION", "ERASURE", "GRIEVANCE", "PORTABILITY"]),
  notes: z.string().trim().max(1000).optional(),
});

export async function POST(
  req: NextRequest,
  { params }: { params: { companyId: string } }
) {
  const parsedId = parseUuidParam(params.companyId, "companyId");
  if ("response" in parsedId) return parsedId.response;

  const ip = getClientIp(req);
  const rate = await checkRateLimit(`rights-submit:${parsedId.id}:${ip}`, 10, 60);
  if (!rate.allowed) {
    return rateLimitExceededResponse(rate, "Too many rights portal submissions.");
  }

  const parsed = await parseValidatedBody(req, submitRightsSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const result = await verifyAndSubmitDataPrincipalRequest({
      companyId: parsedId.id,
      email: parsed.data.email,
      otp: parsed.data.otp,
      requesterName: parsed.data.requester_name,
      requestType: parsed.data.request_type,
      notes: parsed.data.notes,
    });
    if (!result.ok) {
      return NextResponse.json(
        { success: false, error: { message: result.error, type: "OTP_INVALID" } },
        { status: 400 }
      );
    }
    return NextResponse.json({ success: true, data: result }, { status: 201 });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to submit Data Principal request.", "RIGHTS_PORTAL_ERROR");
  }
}
