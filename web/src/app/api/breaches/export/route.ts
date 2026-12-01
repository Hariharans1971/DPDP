import { NextRequest } from "next/server";
import {
  csvAttachmentResponse,
  parseValidatedQuery,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { listBreachesQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedQuery = parseValidatedQuery(req, listBreachesQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const csvText = await ComplianceOpsService.exportBreachesCsv(
      auth.ctx.companyId,
      parsedQuery.data
    );
    return csvAttachmentResponse(csvText, "breach-incidents.csv");
  } catch (err) {
    return safeServerErrorResponse(
      err,
      "Failed to export breach incidents.",
      "BREACH_EXPORT_ERROR"
    );
  }
}
