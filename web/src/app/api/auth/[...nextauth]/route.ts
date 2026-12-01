import NextAuth from "next-auth";
import { NextRequest } from "next/server";
import { authOptions } from "@/lib/auth";
import {
  checkRateLimit,
  getClientIp,
  rateLimitExceededResponse,
} from "@/lib/services/rate-limit-service";

const handler = NextAuth(authOptions);

export async function GET(
  req: NextRequest,
  context: { params: { nextauth: string[] } }
) {
  return handler(req, context);
}

export async function POST(
  req: NextRequest,
  context: { params: { nextauth: string[] } }
) {
  const segments = context.params?.nextauth || [];
  const isCredentialsLogin =
    segments[0] === "callback" && segments[1] === "credentials";

  if (isCredentialsLogin) {
    const ip = getClientIp(req);
    const rate = await checkRateLimit(`login:${ip}`, 10, 60);
    if (!rate.allowed) {
      return rateLimitExceededResponse(
        rate,
        "Too many login attempts. Please wait before trying again."
      );
    }
  }

  return handler(req, context);
}
