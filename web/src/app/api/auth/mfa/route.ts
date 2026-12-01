import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import prisma from "@/lib/prisma";
import {
  buildOtpAuthUri,
  decryptMfaSecret,
  encryptMfaSecret,
  generateTotpSecret,
  verifyTotpCode,
} from "@/lib/services/mfa-service";
import { mfaActionSchema } from "@/lib/validations/enterprise";

const memMfaSecrets = new Map<string, { secretEnc: string; enabled: boolean }>();

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsed = await parseValidatedBody(req, mfaActionSchema);
  if ("response" in parsed) return parsed.response;

  const userId = auth.ctx.userId ?? auth.ctx.companyId;
  const email = auth.ctx.userEmail ?? "user@dpdpready.io";

  try {
    if (parsed.data.action === "enroll") {
      const secret = generateTotpSecret();
      const secretEnc = encryptMfaSecret(secret);
      if (process.env.USE_IN_MEMORY_DB === "true") {
        memMfaSecrets.set(userId, { secretEnc, enabled: false });
      } else {
        await prisma.user.update({
          where: { id: userId },
          data: { mfa_secret_encrypted: secretEnc, mfa_enabled: false },
        });
      }
      return NextResponse.json({
        success: true,
        data: {
          otpauth_uri: buildOtpAuthUri({ secret, email }),
          mfa_enabled: false,
        },
      });
    }

    let secretEnc: string | null = null;
    if (process.env.USE_IN_MEMORY_DB === "true") {
      secretEnc = memMfaSecrets.get(userId)?.secretEnc ?? null;
    } else {
      const user = await prisma.user.findUnique({
        where: { id: userId },
        select: { mfa_secret_encrypted: true },
      });
      secretEnc = user?.mfa_secret_encrypted ?? null;
    }

    if (!secretEnc) {
      return NextResponse.json(
        {
          success: false,
          error: { message: "MFA enrollment has not been initiated.", type: "MFA_NOT_ENROLLED" },
        },
        { status: 400 }
      );
    }

    const secret = decryptMfaSecret(secretEnc);
    if (!verifyTotpCode(secret, parsed.data.code)) {
      return NextResponse.json(
        { success: false, error: { message: "Invalid TOTP verification code.", type: "INVALID_TOTP" } },
        { status: 400 }
      );
    }

    const enabled = parsed.data.action === "verify";
    if (process.env.USE_IN_MEMORY_DB === "true") {
      memMfaSecrets.set(userId, { secretEnc: enabled ? secretEnc : "", enabled });
    } else {
      await prisma.user.update({
        where: { id: userId },
        data: {
          mfa_enabled: enabled,
          ...(enabled ? {} : { mfa_secret_encrypted: null }),
        },
      });
    }

    return NextResponse.json({
      success: true,
      data: { mfa_enabled: enabled },
    });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "MFA operation failed.", "MFA_ERROR");
  }
}
