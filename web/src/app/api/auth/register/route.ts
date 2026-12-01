import { NextRequest, NextResponse } from "next/server";
import { parseValidatedBody, safeServerErrorResponse } from "@/lib/api-route-helpers";
import {
  checkRateLimit,
  getClientIp,
  rateLimitExceededResponse,
} from "@/lib/services/rate-limit-service";
import { UserService } from "@/lib/services/user-service";
import { signupSchema } from "@/lib/validations/auth";

export async function POST(req: NextRequest) {
  const ip = getClientIp(req);
  const rate = await checkRateLimit(`register:${ip}`, 5, 60);
  if (!rate.allowed) {
    return rateLimitExceededResponse(
      rate,
      "Too many registration attempts. Please try again later."
    );
  }

  const parsed = await parseValidatedBody(req, signupSchema);
  if ("response" in parsed) {
    return parsed.response;
  }

  try {
    const { name, email, organization, password } = parsed.data;
    const result = await UserService.registerOwnerWithCompany({
      name,
      email,
      organization,
      password,
    });

    return NextResponse.json(
      {
        success: true,
        message: "Organization registered and OWNER account provisioned.",
        data: {
          user: result.user,
          company: result.company,
        },
      },
      { status: 201 }
    );
  } catch (error: unknown) {
    const err = error as Error;
    if (err.message?.includes("already exists")) {
      return NextResponse.json(
        {
          success: false,
          error: {
            message: "An account with this email already exists.",
            type: "REGISTRATION_CONFLICT",
          },
        },
        { status: 409 }
      );
    }
    return safeServerErrorResponse(
      error,
      "Failed to complete registration.",
      "REGISTRATION_ERROR"
    );
  }
}
