import { NextRequest } from "next/server";
import {
  csvAttachmentResponse,
  parseValidatedQuery,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { listRequestsQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedQuery = parseValidatedQuery(req, listRequestsQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const csvText = await ComplianceOpsService.exportRequestsCsv(
      auth.ctx.companyId,
      parsedQuery.data
    );
    return csvAttachmentResponse(csvText, "data-subject-requests.csv");
  } catch (err) {
    return safeServerErrorResponse(
      err,
      "Failed to export data subject requests.",
      "DSR_EXPORT_ERROR"
    );
  }
}
