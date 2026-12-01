import { NextRequest, NextResponse } from "next/server";
import {
  parseUuidParam,
  parseValidatedBody,
  requireAuthSession,
} from "@/lib/api-route-helpers";
import { GovernanceService } from "@/lib/services/governance-service";
import { updateTaskSchema } from "@/lib/validations/governance";

export async function PATCH(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedId = parseUuidParam(params.id, "taskId");
  if ("response" in parsedId) return parsedId.response;

  const parsed = await parseValidatedBody(req, updateTaskSchema);
  if ("response" in parsed) return parsed.response;

  const updated = await GovernanceService.updateTask(
    auth.ctx.companyId,
    parsedId.id,
    parsed.data
  );
  if (!updated) {
    return NextResponse.json(
      { success: false, error: { message: "Task not found.", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }

  return NextResponse.json({
    success: true,
    message: "Task updated successfully.",
    data: updated,
  });
}
