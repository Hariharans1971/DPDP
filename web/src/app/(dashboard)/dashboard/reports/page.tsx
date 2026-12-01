import { ReadinessReportClient } from "@/components/reports/readiness-report-client";

export const metadata = {
  title: "Executive Readiness Report | DPDP Ready",
  description:
    "One-page DPDP Readiness Report for management, auditors, and legal review.",
};

export default function ReportsPage() {
  return <ReadinessReportClient />;
}
