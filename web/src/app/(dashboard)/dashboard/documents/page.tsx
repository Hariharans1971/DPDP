import { DocumentsClient } from "@/components/documents/documents-client";

export const metadata = {
  title: "Compliance Documents | DPDP Ready",
  description:
    "Generate and manage DPDP privacy notices, consent drafts, retention policies, and workflows",
};

export default function DocumentsPage() {
  return <DocumentsClient />;
}
