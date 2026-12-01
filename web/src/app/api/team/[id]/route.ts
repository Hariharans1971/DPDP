import { NextRequest, NextResponse } from "next/server";
import {
  parseUuidParam,
  parseValidatedBody,
  requireAuthSession,
  requireRole,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { UserService } from "@/lib/services/user-service";
import { updateTeamRoleSchema } from "@/lib/validations/team";

export async function PATCH(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const roleErr = requireRole(auth.ctx, ["OWNER", "ADMIN"]);
  if (roleErr) return roleErr;

  const parsedId = parseUuidParam(params.id, "userId");
  if ("response" in parsedId) return parsedId.response;

  const parsed = await parseValidatedBody(req, updateTeamRoleSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const result = await UserService.updateTeamMemberRole(
      auth.ctx.companyId,
      parsedId.id,
      parsed.data.role,
      auth.ctx.role,
      auth.ctx.userId ?? ""
    );

    if (!result.success) {
      const status = result.error?.startsWith("Forbidden") ? 403 : 400;
      return NextResponse.json(
        { success: false, error: { message: result.error, type: "UPDATE_FAILED" } },
        { status }
      );
    }

    return NextResponse.json({
      success: true,
      message: "Role updated successfully",
      data: result.user,
    });
  } catch (error: unknown) {
    return safeServerErrorResponse(
      error,
      "Failed to update member role.",
      "TEAM_UPDATE_ERROR"
    );
  }
}

export async function DELETE(
  _req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const roleErr = requireRole(auth.ctx, ["OWNER", "ADMIN"]);
  if (roleErr) return roleErr;

  const parsedId = parseUuidParam(params.id, "userId");
  if ("response" in parsedId) return parsedId.response;

  const result = await UserService.removeTeamMember(
    auth.ctx.companyId,
    parsedId.id,
    auth.ctx.role,
    auth.ctx.userId ?? ""
  );

  if (!result.success) {
    const status = result.error?.startsWith("Forbidden") ? 403 : 400;
    return NextResponse.json(
      { success: false, error: { message: result.error, type: "DELETE_FAILED" } },
      { status }
    );
  }

  return NextResponse.json({
    success: true,
    message: "Team member removed from workspace",
  });
}
