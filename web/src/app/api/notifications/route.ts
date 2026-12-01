import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedQuery,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { listNotificationsQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedQuery = parseValidatedQuery(req, listNotificationsQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const items = await ComplianceOpsService.listNotifications(
      auth.ctx.companyId,
      parsedQuery.data
    );
    return NextResponse.json({ success: true, data: items });
  } catch (err) {
    return safeServerErrorResponse(
      err,
      "Failed to load notifications.",
      "NOTIFICATIONS_ERROR"
    );
  }
}

export async function POST() {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  try {
    const created = await ComplianceOpsService.generateDueDateReminders(
      auth.ctx.companyId
    );
    return NextResponse.json(
      {
        success: true,
        message: `Created ${created.length} due-date reminder record(s) in database.`,
        data: created,
      },
      { status: 201 }
    );
  } catch (err) {
    return safeServerErrorResponse(
      err,
      "Failed to generate due-date reminders.",
      "REMINDER_ERROR"
    );
  }
}
