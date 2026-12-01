import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedQuery,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { GovernanceService } from "@/lib/services/governance-service";
import { listTasksQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedQuery = parseValidatedQuery(req, listTasksQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const tasks = await GovernanceService.getTasks(
      auth.ctx.companyId,
      parsedQuery.data
    );
    return NextResponse.json({ success: true, data: tasks });
  } catch (err: unknown) {
    return safeServerErrorResponse(err, "Failed to load tasks.", "TASKS_ERROR");
  }
}
