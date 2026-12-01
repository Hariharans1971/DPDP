import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedQuery,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { DocumentService } from "@/lib/services/document-service";
import { listDocumentsQuerySchema } from "@/lib/validations/query";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedQuery = parseValidatedQuery(req, listDocumentsQuerySchema);
  if ("response" in parsedQuery) return parsedQuery.response;

  try {
    const docs = await DocumentService.listDocuments(
      auth.ctx.companyId,
      parsedQuery.data
    );
    return NextResponse.json({ success: true, data: docs });
  } catch (err: unknown) {
    return safeServerErrorResponse(
      err,
      "Failed to load compliance documents.",
      "DOCUMENTS_ERROR"
    );
  }
}
