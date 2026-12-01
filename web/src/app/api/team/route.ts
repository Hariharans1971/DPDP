import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  requireRole,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { UserService } from "@/lib/services/user-service";
import { addTeamMemberSchema } from "@/lib/validations/team";

export async function GET() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const team = await UserService.getCompanyTeam(auth.ctx.companyId);
  return NextResponse.json({
    success: true,
    data: team,
  });
}

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const roleErr = requireRole(auth.ctx, ["OWNER", "ADMIN"]);
  if (roleErr) return roleErr;

  const parsed = await parseValidatedBody(req, addTeamMemberSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const result = await UserService.addTeamMember(
      auth.ctx.companyId,
      {
        name: parsed.data.name,
        email: parsed.data.email,
        role: parsed.data.role,
        tempPassword: parsed.data.tempPassword,
      },
      auth.ctx.role
    );

    if (!result.success) {
      const status = result.error?.startsWith("Forbidden") ? 403 : 400;
      return NextResponse.json(
        { success: false, error: { message: result.error, type: "INVITE_FAILED" } },
        { status }
      );
    }

    return NextResponse.json(
      {
        success: true,
        message: "Team member added successfully",
        data: result.user,
      },
      { status: 201 }
    );
  } catch (error: unknown) {
    return safeServerErrorResponse(
      error,
      "Failed to add team member.",
      "TEAM_INVITE_ERROR"
    );
  }
}
