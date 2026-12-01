import { NextRequest, NextResponse } from "next/server";
import { parseUuidParam } from "@/lib/api-route-helpers";
import { getWidgetConfig, renderConsentWidgetScript } from "@/lib/services/portal-sdk-service";

export async function GET(
  req: NextRequest,
  { params }: { params: { companyId: string } }
) {
  const parsedId = parseUuidParam(params.companyId, "companyId");
  if ("response" in parsedId) return parsedId.response;

  const format = req.nextUrl.searchParams.get("format");
  if (format === "js") {
    const origin = req.nextUrl.origin || process.env.NEXTAUTH_URL || "http://localhost:3000";
    const js = renderConsentWidgetScript(parsedId.id, origin);
    return new NextResponse(js, {
      status: 200,
      headers: {
        "Content-Type": "application/javascript; charset=utf-8",
        "Access-Control-Allow-Origin": "*",
        "Cache-Control": "public, max-age=300",
      },
    });
  }

  const config = await getWidgetConfig(parsedId.id);
  return NextResponse.json(
    { success: true, data: config },
    {
      status: 200,
      headers: {
        "Access-Control-Allow-Origin": "*",
      },
    }
  );
}
