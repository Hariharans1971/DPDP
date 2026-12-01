import { RequestsClient } from "@/components/compliance/requests-client";

export const metadata = {
  title: "Data Subject Requests | DPDP Ready",
  description: "Manage DPDP access, correction, erasure, grievance, and portability requests",
};

export default function RequestsPage() {
  return <RequestsClient />;
}
