import { NextRequest, NextResponse } from "next/server";
import {
  parseUuidParam,
  requireAuthSession,
  requireRole,
} from "@/lib/api-route-helpers";
import { DataSourceService } from "@/lib/services/data-source-service";

export async function GET(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const parsedId = parseUuidParam(params.id, "dataSourceId");
  if ("response" in parsedId) return parsedId.response;

  const { searchParams } = new URL(req.url);
  const shouldPoll = searchParams.get("poll") === "true";

  const result = shouldPoll
    ? await DataSourceService.getUpdatedScanStatus(auth.ctx.companyId, parsedId.id)
    : await DataSourceService.getDataSourceWithJobs(auth.ctx.companyId, parsedId.id);

  if (!result.dataSource) {
    return NextResponse.json(
      { success: false, error: { message: "Data source not found", type: "NOT_FOUND" } },
      { status: 404 }
    );
  }

  return NextResponse.json({
    success: true,
    data: {
      dataSource: result.dataSource,
      scanJobs: result.scanJobs,
    },
  });
}

export async function DELETE(
  _req: NextRequest,
  { params }: { params: { id: string } }
) {
  const auth = await requireAuthSession();
  if ("response" in auth) return auth.response;

  const roleErr = requireRole(auth.ctx, ["OWNER", "ADMIN"]);
  if (roleErr) return roleErr;

  const parsedId = parseUuidParam(params.id, "dataSourceId");
  if ("response" in parsedId) return parsedId.response;

  const result = await DataSourceService.deleteDataSource(auth.ctx.companyId, parsedId.id);
  if (!result.success) {
    return NextResponse.json(
      { success: false, error: { message: result.error, type: "DELETE_FAILED" } },
      { status: 400 }
    );
  }

  return NextResponse.json({
    success: true,
    message: "Data source and storage artifacts successfully deleted.",
  });
}
