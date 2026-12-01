import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET() {
  const mem = process.memoryUsage();
  const lines = [
    "# HELP dpdp_web_up Whether the Next.js web application is up",
    "# TYPE dpdp_web_up gauge",
    "dpdp_web_up 1",
    "# HELP dpdp_web_process_resident_memory_bytes Resident memory size in bytes",
    "# TYPE dpdp_web_process_resident_memory_bytes gauge",
    `dpdp_web_process_resident_memory_bytes ${mem.rss}`,
    "# HELP dpdp_web_uptime_seconds Process uptime in seconds",
    "# TYPE dpdp_web_uptime_seconds gauge",
    `dpdp_web_uptime_seconds ${Math.floor(process.uptime())}`,
  ];
  return new NextResponse(lines.join("\n") + "\n", {
    status: 200,
    headers: { "Content-Type": "text/plain; version=0.0.4; charset=utf-8" },
  });
}
