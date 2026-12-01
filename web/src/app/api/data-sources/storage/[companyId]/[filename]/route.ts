import { NextRequest, NextResponse } from "next/server";
import path from "path";
import { parseUuidParam, requireAuthSession } from "@/lib/api-route-helpers";
import { StorageService } from "@/lib/services/storage-service";

export async function GET(
  _req: NextRequest,
  { params }: { params: { companyId: string; filename: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) {
    return new NextResponse("Unauthorized", { status: 401 });
  }

  const parsedCompany = parseUuidParam(params.companyId, "companyId");
  if ("response" in parsedCompany) {
    return new NextResponse("Invalid tenant identifier.", { status: 400 });
  }

  // Company-level isolation: Only allow access to files belonging to user's company
  if (auth.ctx.companyId !== parsedCompany.id) {
    return new NextResponse("Forbidden: Access across company tenants is denied.", {
      status: 403,
    });
  }

  if (!StorageService.isSafeFilenameSegment(params.filename)) {
    return new NextResponse("Invalid filename.", { status: 400 });
  }

  const relativePath = path.join(parsedCompany.id, params.filename);
  const buffer = await StorageService.getStoredFile(relativePath);

  if (!buffer) {
    return new NextResponse("File not found", { status: 404 });
  }

  const ext = path.extname(params.filename).toLowerCase();
  let contentType = "application/octet-stream";
  if (ext === ".csv") contentType = "text/csv; charset=utf-8";
  else if (ext === ".sql") contentType = "application/sql; charset=utf-8";
  else if (ext === ".json") contentType = "application/json; charset=utf-8";

  const safeFilename = StorageService.sanitizeFilename(params.filename);

  return new NextResponse(new Uint8Array(buffer), {
    status: 200,
    headers: {
      "Content-Type": contentType,
      "Content-Disposition": `attachment; filename="${safeFilename}"`,
      "X-Content-Type-Options": "nosniff",
      "Cache-Control": "no-store",
    },
  });
}
