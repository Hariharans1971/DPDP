import { NextResponse } from "next/server";
import { validateServerEnv } from "@/lib/env";
import prisma from "@/lib/prisma";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    validateServerEnv();
  } catch {
    return NextResponse.json(
      {
        success: false,
        status: "unhealthy",
        service: "dpdp-ready-web",
        timestamp: new Date().toISOString(),
      },
      { status: 503 }
    );
  }

  let dbStatus = "in_memory";
  if (process.env.USE_IN_MEMORY_DB !== "true") {
    try {
      await prisma.$queryRaw`SELECT 1`;
      dbStatus = "healthy";
    } catch {
      return NextResponse.json(
        {
          success: false,
          status: "degraded",
          service: "dpdp-ready-web",
          database: "unreachable",
          timestamp: new Date().toISOString(),
        },
        { status: 503 }
      );
    }
  }

  return NextResponse.json({
    success: true,
    status: "healthy",
    service: "dpdp-ready-web",
    database: dbStatus,
    timestamp: new Date().toISOString(),
  });
}
