import { NextRequest, NextResponse } from "next/server";
import { parseUuidParam, requireAuthSession } from "@/lib/api-route-helpers";
import { DocumentService } from "@/lib/services/document-service";
import { exportDocumentSchema } from "@/lib/validations/document";

export async function POST(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedId = parseUuidParam(params.id, "documentId");
  if ("response" in parsedId) return parsedId.response;

  let body: unknown = { format: "markdown" };
  try {
    const raw = await req.text();
    if (Buffer.byteLength(raw, "utf8") > 64 * 1024) {
      return NextResponse.json(
        { success: false, error: { message: "Payload too large.", type: "PAYLOAD_TOO_LARGE" } },
        { status: 413 }
      );
    }
    if (raw.trim()) {
      body = JSON.parse(raw);
    }
  } catch {
    return NextResponse.json(
      { success: false, error: { message: "Invalid JSON payload.", type: "INVALID_JSON" } },
      { status: 400 }
    );
  }

  const parsed = exportDocumentSchema.safeParse(body);
  if (!parsed.success) {
    return NextResponse.json(
      {
        success: false,
        error: {
          message: "Validation failed",
          type: "VALIDATION_ERROR",
          details: parsed.error.flatten().fieldErrors,
        },
      },
      { status: 400 }
    );
  }

  const artifact = await DocumentService.exportDocument(
    auth.ctx.companyId,
    parsedId.id,
    parsed.data.format
  );
  if (!artifact) {
    return NextResponse.json(
      { success: false, error: { message: "Document not found.", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }

  const safeFilename = artifact.filename.replace(/[^a-zA-Z0-9._-]/g, "_");
  return new NextResponse(new Uint8Array(artifact.buffer), {
    status: 200,
    headers: {
      "Content-Type": artifact.contentType,
      "Content-Disposition": `attachment; filename="${safeFilename}"`,
      "X-Content-Type-Options": "nosniff",
      "Cache-Control": "no-store",
    },
  });
}
