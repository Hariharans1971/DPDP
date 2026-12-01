import { DocumentEditorClient } from "@/components/documents/document-editor-client";

export const metadata = {
  title: "Edit Document Draft | DPDP Ready",
  description:
    "Edit DPDP compliance draft, switch language, review version history, and export",
};

export default function DocumentDetailPage({
  params,
}: {
  params: { id: string };
}) {
  return <DocumentEditorClient documentId={params.id} />;
}
