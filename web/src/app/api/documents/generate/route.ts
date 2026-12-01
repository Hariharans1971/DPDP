import { NextRequest, NextResponse } from "next/server";
import {
  parseValidatedBody,
  requireAuthSession,
  safeServerErrorResponse,
} from "@/lib/api-route-helpers";
import { DocumentService } from "@/lib/services/document-service";
import { generateDocumentSchema } from "@/lib/validations/document";

export async function POST(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsed = await parseValidatedBody(req, generateDocumentSchema);
  if ("response" in parsed) return parsed.response;

  try {
    const doc = await DocumentService.generateDocument(auth.ctx.companyId, {
      ...parsed.data,
      language: parsed.data.language ?? "EN",
      created_by: auth.ctx.userId,
    });
    return NextResponse.json(
      {
        success: true,
        message: "Document draft generated for internal review.",
        data: doc,
      },
      { status: 201 }
    );
  } catch (err: unknown) {
    return safeServerErrorResponse(
      err,
      "Failed to generate document.",
      "DOCUMENT_GENERATION_ERROR"
    );
  }
}
