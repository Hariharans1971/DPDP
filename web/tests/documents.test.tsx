import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";

import { DocumentsClient } from "@/components/documents/documents-client";
import { DocumentEditorClient } from "@/components/documents/document-editor-client";
import {
  DOCUMENT_DISCLAIMER,
  DocumentService,
} from "@/lib/services/document-service";
import {
  exportDocumentSchema,
  generateDocumentSchema,
  updateDocumentSchema,
} from "@/lib/validations/document";

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    refresh: vi.fn(),
  }),
}));

describe("Document Generation Module", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("validates generate, update, and export payloads with Zod", () => {
    expect(
      generateDocumentSchema.safeParse({
        document_type: "DATA_SUBJECT_REQUEST_WORKFLOW",
        language: "TA",
      }).success
    ).toBe(true);

    expect(
      generateDocumentSchema.safeParse({
        document_type: "INVALID_TYPE",
        language: "EN",
      }).success
    ).toBe(false);

    expect(updateDocumentSchema.safeParse({}).success).toBe(false);
    expect(updateDocumentSchema.safeParse({ status: "REVIEW" }).success).toBe(true);
    expect(exportDocumentSchema.safeParse({ format: "pdf" }).success).toBe(true);
    expect(exportDocumentSchema.safeParse({ format: "docx" }).success).toBe(false);
  });

  it("enforces tenant isolation, versioning, language switch, review, and export in DocumentService", async () => {
    const companyA = "d1000000-0000-0000-0000-000000000001";
    const companyB = "d2000000-0000-0000-0000-000000000002";

    const created = await DocumentService.generateDocument(companyA, {
      document_type: "PRIVACY_NOTICE",
      language: "EN",
      purposes: ["Customer onboarding"],
      third_party_processors: [{ name: "PayU", purpose: "Payments" }],
    });

    expect(created.status).toBe("DRAFT");
    expect(created.current_version).toBe(1);
    expect(created.is_legal_advice).toBe(false);
    expect(created.content).toContain(DOCUMENT_DISCLAIMER);
    expect(created.versions).toHaveLength(1);

    // Cross-tenant isolation
    expect(await DocumentService.getDocument(companyB, created.id)).toBeNull();
    expect(await DocumentService.listDocuments(companyB)).toHaveLength(0);

    // Edit draft -> v2
    const edited = await DocumentService.updateDocument(companyA, created.id, {
      content: `${created.content}\n## Extra Clause\nInternal note.`,
      change_summary: "Added custom clause",
    });
    expect(edited?.current_version).toBe(2);
    expect(edited?.versions).toHaveLength(2);

    // Language switch to Tamil -> v3
    const tamil = await DocumentService.updateDocument(companyA, created.id, {
      language: "TA",
    });
    expect(tamil?.language).toBe("TA");
    expect(tamil?.current_version).toBe(3);
    expect(tamil?.content).toMatch(/[\u0B80-\u0BFF]/);

    // Mark as reviewed -> v4
    const reviewed = await DocumentService.updateDocument(companyA, created.id, {
      status: "REVIEW",
    });
    expect(reviewed?.status).toBe("REVIEW");
    expect(reviewed?.current_version).toBe(4);
    expect(reviewed?.versions).toHaveLength(4);

    // Export MD, HTML, PDF
    const md = await DocumentService.exportDocument(companyA, created.id, "markdown");
    const html = await DocumentService.exportDocument(companyA, created.id, "html");
    const pdf = await DocumentService.exportDocument(companyA, created.id, "pdf");

    expect(md?.filename.endsWith(".md")).toBe(true);
    expect(html?.buffer.toString("utf8")).toContain("<!DOCTYPE html>");
    expect(pdf?.buffer.toString("utf8").startsWith("%PDF-")).toBe(true);
  });

  it("renders DocumentsClient and DocumentEditorClient with disclaimer and version history", async () => {
    const companyId = "a0000000-0000-0000-0000-000000000001";
    const sampleDoc = await DocumentService.generateDocument(companyId, {
      document_type: "CONSENT_TEXT",
      language: "EN",
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url === "/api/documents") {
          return new Response(JSON.stringify({ success: true, data: [sampleDoc] }), {
            status: 200,
          });
        }
        return new Response(JSON.stringify({ success: true, data: sampleDoc }), {
          status: 200,
        });
      })
    );

    render(<DocumentsClient />);
    await waitFor(() => {
      expect(screen.getByText(/Compliance Documents/i)).toBeInTheDocument();
      expect(screen.getByText(sampleDoc.title)).toBeInTheDocument();
      expect(screen.getByText(new RegExp(DOCUMENT_DISCLAIMER, "i"))).toBeInTheDocument();
    });

    render(<DocumentEditorClient documentId={sampleDoc.id} />);
    await waitFor(() => {
      expect(screen.getByText(/Edit Document Draft/i)).toBeInTheDocument();
      expect(screen.getByText(/Version History \(1\)/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Mark as Reviewed/i })).toBeInTheDocument();
    });
  });
});
