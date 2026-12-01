import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { parseUuidParam, parseValidatedBody } from "@/lib/api-route-helpers";
import { issueDataPrincipalOtp } from "@/lib/services/portal-sdk-service";
import { checkRateLimit, getClientIp, rateLimitExceededResponse } from "@/lib/services/rate-limit-service";

const otpRequestSchema = z.object({
  email: z.string().trim().email("Please provide a valid email address"),
});

export async function POST(
  req: NextRequest,
  { params }: { params: { companyId: string } }
) {
  const parsedId = parseUuidParam(params.companyId, "companyId");
  if ("response" in parsedId) return parsedId.response;

  const ip = getClientIp(req);
  const rate = await checkRateLimit(`rights-otp:${parsedId.id}:${ip}`, 5, 60);
  if (!rate.allowed) {
    return rateLimitExceededResponse(rate, "Too many OTP requests. Please wait before retrying.");
  }

  const parsed = await parseValidatedBody(req, otpRequestSchema);
  if ("response" in parsed) return parsed.response;

  const result = issueDataPrincipalOtp(parsedId.id, parsed.data.email);
  return NextResponse.json({
    success: true,
    message: "Verification OTP issued.",
    data: result,
  });
}
