import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { FindingsClient } from "@/components/dashboard/findings-client";
import { TasksClient } from "@/components/dashboard/tasks-client";
import { DocumentEditorClient } from "@/components/documents/document-editor-client";
import { AI_DISCLAIMER, AiService, sanitizeForLlm } from "@/lib/services/ai-service";
import { CompanyService } from "@/lib/services/company-service";
import { DocumentService } from "@/lib/services/document-service";
import { GovernanceService } from "@/lib/services/governance-service";
import {
  aiGenerateDocumentSchema,
  explainFindingSchema,
  suggestRemediationSchema,
} from "@/lib/validations/ai";

const DEMO_COMPANY_ID = "a0000000-0000-0000-0000-000000000001";

describe("Controlled AI Assistant", () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    await CompanyService.updateCompanySettings(
      DEMO_COMPANY_ID,
      { ai_enabled: true },
      "OWNER"
    );
  });

  it("validates AI payloads with Zod and masks raw PII patterns", () => {
    expect(
      explainFindingSchema.safeParse({ finding_id: DEMO_COMPANY_ID }).success
    ).toBe(true);
    expect(
      explainFindingSchema.safeParse({ finding_id: "invalid" }).success
    ).toBe(false);
    expect(
      aiGenerateDocumentSchema.safeParse({ document_type: "PRIVACY_NOTICE" }).success
    ).toBe(true);
    expect(
      suggestRemediationSchema.safeParse({ task_id: DEMO_COMPANY_ID }).success
    ).toBe(true);

    const masked = sanitizeForLlm(
      "Reach user@domain.in or 9876543210 for PAN ABCDE1234F and Aadhaar 1234 5678 9012"
    );
    expect(masked).not.toContain("user@domain.in");
    expect(masked).not.toContain("9876543210");
    expect(masked).not.toContain("ABCDE1234F");
    expect(masked).not.toContain("1234 5678 9012");
  });

  it("enforces per-company AI disable toggle and returns advisory responses with disclaimer", async () => {
    const findings = await GovernanceService.getFindings(DEMO_COMPANY_ID);
    const tasks = await GovernanceService.getTasks(DEMO_COMPANY_ID);

    const explanation = await AiService.explainFinding(DEMO_COMPANY_ID, {
      finding_id: findings[0].id,
    });
    expect(explanation.is_legal_advice).toBe(false);
    expect(explanation.disclaimer).toBe(AI_DISCLAIMER);

    const remediation = await AiService.suggestRemediation(DEMO_COMPANY_ID, {
      task_id: tasks[0].id,
    });
    expect(remediation.implementation_steps.length).toBeGreaterThan(0);
    expect(remediation.disclaimer).toBe(AI_DISCLAIMER);

    await CompanyService.updateCompanySettings(
      DEMO_COMPANY_ID,
      { ai_enabled: false },
      "OWNER"
    );

    await expect(
      AiService.explainFinding(DEMO_COMPANY_ID, { finding_id: findings[0].id })
    ).rejects.toMatchObject({ status: 403 });
  });

  it("renders AI buttons on Findings, Documents, and Tasks pages and displays responses", async () => {
    const sampleFindings = await GovernanceService.getFindings(DEMO_COMPANY_ID);
    const sampleTasks = await GovernanceService.getTasks(DEMO_COMPANY_ID);
    const sampleDoc = await DocumentService.generateDocument(DEMO_COMPANY_ID, {
      document_type: "PRIVACY_NOTICE",
      language: "EN",
    });

    const explainResp = await AiService.explainFinding(DEMO_COMPANY_ID, {
      finding_id: sampleFindings[0].id,
    });
    const improveResp = await AiService.generateDocument(DEMO_COMPANY_ID, {
      document_id: sampleDoc.id,
      current_content: sampleDoc.content,
    });
    const remediateResp = await AiService.suggestRemediation(DEMO_COMPANY_ID, {
      task_id: sampleTasks[0].id,
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/company")) {
          return new Response(
            JSON.stringify({ success: true, data: { ai_enabled: true } }),
            { status: 200 }
          );
        }
        if (url.includes("/api/findings")) {
          return new Response(
            JSON.stringify({ success: true, data: sampleFindings.slice(0, 1) }),
            { status: 200 }
          );
        }
        if (url.includes("/api/ai/explain-finding")) {
          return new Response(
            JSON.stringify({ success: true, data: explainResp }),
            { status: 200 }
          );
        }
        if (url.includes(`/api/documents/${sampleDoc.id}`)) {
          return new Response(
            JSON.stringify({ success: true, data: sampleDoc }),
            { status: 200 }
          );
        }
        if (url.includes("/api/ai/generate-document")) {
          return new Response(
            JSON.stringify({ success: true, data: improveResp }),
            { status: 200 }
          );
        }
        if (url.includes("/api/tasks")) {
          return new Response(
            JSON.stringify({ success: true, data: sampleTasks.slice(0, 1) }),
            { status: 200 }
          );
        }
        if (url.includes("/api/ai/suggest-remediation")) {
          return new Response(
            JSON.stringify({ success: true, data: remediateResp }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify({ success: false }), { status: 404 });
      })
    );

    // 1. Findings -> Explain this finding
    const { unmount: unmountFindings } = render(<FindingsClient />);
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: /Explain this finding/i })
      ).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Explain this finding/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/Plain-English Finding Explanation/i)
      ).toBeInTheDocument();
    });
    unmountFindings();

    // 2. Document Editor -> Improve this document
    const { unmount: unmountDoc } = render(
      <DocumentEditorClient documentId={sampleDoc.id} />
    );
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: /Improve this document/i })
      ).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Improve this document/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/AI-Improved Draft Suggestion/i)
      ).toBeInTheDocument();
    });
    unmountDoc();

    // 3. Tasks -> Suggest remediation
    render(<TasksClient />);
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: /Suggest remediation/i })
      ).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Suggest remediation/i }));
    await waitFor(() => {
      expect(screen.getByText(/Suggested Remediation Plan/i)).toBeInTheDocument();
    });
  });
});
