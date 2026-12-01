import { NextRequest, NextResponse } from "next/server";
import {
  parseUuidParam,
  parseValidatedBody,
  requireAuthSession,
} from "@/lib/api-route-helpers";
import { DocumentService } from "@/lib/services/document-service";
import { updateDocumentSchema } from "@/lib/validations/document";

export async function GET(
  _req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedId = parseUuidParam(params.id, "documentId");
  if ("response" in parsedId) return parsedId.response;

  const doc = await DocumentService.getDocument(auth.ctx.companyId, parsedId.id);
  if (!doc) {
    return NextResponse.json(
      { success: false, error: { message: "Document not found.", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }

  return NextResponse.json({ success: true, data: doc });
}

export async function PATCH(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedId = parseUuidParam(params.id, "documentId");
  if ("response" in parsedId) return parsedId.response;

  const parsed = await parseValidatedBody(req, updateDocumentSchema);
  if ("response" in parsed) return parsed.response;

  const updated = await DocumentService.updateDocument(
    auth.ctx.companyId,
    parsedId.id,
    {
      ...parsed.data,
      updated_by: auth.ctx.userId,
    }
  );
  if (!updated) {
    return NextResponse.json(
      { success: false, error: { message: "Document not found.", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }

  return NextResponse.json({
    success: true,
    message: "Document updated and version saved.",
    data: updated,
  });
}
