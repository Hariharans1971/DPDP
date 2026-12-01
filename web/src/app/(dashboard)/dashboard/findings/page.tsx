import { FindingsClient } from "@/components/dashboard/findings-client";

export const metadata = {
  title: "Findings & Vulnerabilities | DPDP Ready",
  description: "Compliance findings, business impact, affected fields, and remediation steps",
};

export default function FindingsPage() {
  return <FindingsClient />;
}
