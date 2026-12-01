import { NextRequest } from "next/server";
import {
  csvAttachmentResponse,
  parseValidatedQuery,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import { listConsentsQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedQuery = parseValidatedQuery(req, listConsentsQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const csvText = await ComplianceOpsService.exportConsentsCsv(
      auth.ctx.companyId,
      parsedQuery.data
    );
    return csvAttachmentResponse(csvText, "consent-records.csv");
  } catch (err) {
    return safeServerErrorResponse(
      err,
      "Failed to export consent records.",
      "CONSENT_EXPORT_ERROR"
    );
  }
}
