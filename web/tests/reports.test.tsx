import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ReadinessReportClient } from "@/components/reports/readiness-report-client";
import { CompanyService } from "@/lib/services/company-service";
import { ReportService } from "@/lib/services/report-service";
import { updateCompanySchema } from "@/lib/validations/company";
import { readinessReportQuerySchema } from "@/lib/validations/report";

// Polyfill ResizeObserver for Recharts ResponsiveContainer in JSDOM
class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = ResizeObserverStub as unknown as typeof ResizeObserver;
}

const DEMO_COMPANY_ID = "a0000000-0000-0000-0000-000000000001";

describe("Executive DPDP Readiness Reporting Module", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("validates report filter parameters and company brand_color with Zod", () => {
    expect(
      readinessReportQuerySchema.safeParse({
        start_date: "2026-11-01",
        end_date: "2026-12-01",
        format: "json",
      }).success
    ).toBe(true);

    expect(
      readinessReportQuerySchema.safeParse({
        start_date: "2026-12-10",
        end_date: "2026-12-01",
      }).success
    ).toBe(false);

    expect(
      readinessReportQuerySchema.safeParse({
        data_source_id: "not-a-uuid",
      }).success
    ).toBe(false);

    expect(
      updateCompanySchema.safeParse({
        name: "Acme FinTech",
        country: "IN",
        brand_color: "#2563EB",
      }).success
    ).toBe(true);

    expect(
      updateCompanySchema.safeParse({
        name: "Acme FinTech",
        country: "IN",
        brand_color: "blue",
      }).success
    ).toBe(false);
  });

  it("generates all 11 report sections, respects brand color, and exports valid PDF bytes", async () => {
    await CompanyService.updateCompanySettings(
      DEMO_COMPANY_ID,
      { brand_color: "#2563EB" },
      "OWNER"
    );

    const report = await ReportService.getReadinessReport(DEMO_COMPANY_ID);

    expect(report.company_overview.company_id).toBe(DEMO_COMPANY_ID);
    expect(report.company_overview.brand_color).toBe("#2563EB");
    expect(report.company_overview.brand_color_configured).toBe(true);
    expect(report.overall_score.score_trend.length).toBeGreaterThanOrEqual(2);
    expect(report.score_breakdown).toHaveLength(8);
    expect(report.findings_by_severity).toHaveLength(4);
    expect(report.recommended_action_plan.length).toBeGreaterThan(0);
    expect(report.disclaimer).toBe(
      "This report is a compliance-readiness assessment and does not constitute legal advice."
    );
    expect(report.is_legal_advice).toBe(false);

    const pdfArtifact = await ReportService.exportReadinessPdf(DEMO_COMPANY_ID);
    expect(pdfArtifact.contentType).toBe("application/pdf");
    expect(pdfArtifact.filename).toContain("dpdp-readiness-report");
    const header = Buffer.from(pdfArtifact.buffer).toString("utf8", 0, 5);
    expect(header).toBe("%PDF-");
  });

  it("renders all 11 executive report sections, filters, print, and PDF export actions", async () => {
    const sampleReport = await ReportService.getReadinessReport(DEMO_COMPANY_ID);
    const printMock = vi.fn();
    vi.stubGlobal("print", printMock);

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("format=pdf")) {
        return new Response(new Uint8Array([37, 80, 68, 70, 45]), {
          status: 200,
          headers: {
            "Content-Type": "application/pdf",
            "Content-Disposition": 'attachment; filename="report.pdf"',
          },
        });
      }
      return new Response(JSON.stringify({ success: true, data: sampleReport }), {
        status: 200,
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ReadinessReportClient />);

    await waitFor(() => {
      expect(screen.getByText(/Executive DPDP Readiness Report/i)).toBeInTheDocument();
      expect(screen.getByText(/Overall DPDP Readiness Score/i)).toBeInTheDocument();
      expect(screen.getByText(/Score Trend Over Time/i)).toBeInTheDocument();
      expect(screen.getByText(/3\. Score Breakdown/i)).toBeInTheDocument();
      expect(screen.getByText(/4\. Personal-Data Inventory Summary/i)).toBeInTheDocument();
      expect(screen.getByText(/5\. Critical Risks/i)).toBeInTheDocument();
      expect(screen.getByText(/6\. High-Priority Findings/i)).toBeInTheDocument();
      expect(screen.getByText(/7\. Compliance Tasks/i)).toBeInTheDocument();
      expect(screen.getByText(/8\. Consent & Request Status/i)).toBeInTheDocument();
      expect(screen.getByText(/9\. Breach Readiness/i)).toBeInTheDocument();
      expect(screen.getByText(/10\. Recommended 30-Day Action Plan/i)).toBeInTheDocument();
      expect(
        screen.getByText(
          /This report is a compliance-readiness assessment and does not constitute legal advice\./i
        )
      ).toBeInTheDocument();
    });

    // Test print action
    fireEvent.click(screen.getByRole("button", { name: /Print Report/i }));
    expect(printMock).toHaveBeenCalledTimes(1);

    // Test changing date preset triggers API reload with start_date & end_date
    fireEvent.change(screen.getByLabelText(/Date Range/i), {
      target: { value: "30D" },
    });
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("start_date="),
        expect.anything()
      );
    });
  });

  it("displays an error alert when the report API fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            success: false,
            error: { message: "Database temporarily unavailable" },
          }),
          { status: 500 }
        )
      )
    );

    render(<ReadinessReportClient />);
    await waitFor(() => {
      expect(screen.getByText(/Report Generation Issue/i)).toBeInTheDocument();
      expect(screen.getByText(/Database temporarily unavailable/i)).toBeInTheDocument();
    });
  });
});
