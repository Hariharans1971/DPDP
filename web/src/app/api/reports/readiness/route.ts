import { NextRequest, NextResponse } from "next/server";
import { requireAuthSession, safeServerErrorResponse } from "@/lib/api-route-helpers";
import { ReportService } from "@/lib/services/report-service";
import { readinessReportQuerySchema } from "@/lib/validations/report";

export async function GET(req: NextRequest) {
  const auth = await requireAuthSession();
  if ("response" in auth) {
    return auth.response;
  }

  const sp = req.nextUrl.searchParams;
  const rawQuery = {
    start_date: sp.get("start_date") || undefined,
    end_date: sp.get("end_date") || undefined,
    data_source_id: sp.get("data_source_id") || undefined,
    format: sp.get("format") || "json",
  };

  const parsed = readinessReportQuerySchema.safeParse(rawQuery);
  if (!parsed.success) {
    return NextResponse.json(
      {
        success: false,
        error: {
          message: "Invalid report filter parameters.",
          type: "VALIDATION_ERROR",
          details: parsed.error.flatten().fieldErrors,
        },
      },
      { status: 400 }
    );
  }

  const filters = {
    start_date: parsed.data.start_date,
    end_date: parsed.data.end_date,
    data_source_id: parsed.data.data_source_id,
  };

  try {
    if (parsed.data.format === "pdf") {
      const artifact = await ReportService.exportReadinessPdf(
        auth.ctx.companyId,
        filters
      );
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

    const report = await ReportService.getReadinessReport(
      auth.ctx.companyId,
      filters
    );
    return NextResponse.json({
      success: true,
      data: report,
    });
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : "";
    if (message.toLowerCase().includes("not found")) {
      return NextResponse.json(
        {
          success: false,
          error: {
            message: "Requested report resource was not found.",
            type: "NOT_FOUND",
          },
        },
        { status: 404 }
      );
    }
    return safeServerErrorResponse(
      err,
      "Failed to generate readiness report.",
      "REPORT_ERROR"
    );
  }
}
