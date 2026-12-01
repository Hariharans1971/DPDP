import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";

import { ReadinessOverviewClient } from "@/components/dashboard/readiness-overview-client";
import { FindingsClient } from "@/components/dashboard/findings-client";
import { TasksClient } from "@/components/dashboard/tasks-client";
import { getReadinessTheme } from "@/lib/readiness-colors";
import { DataSourceService } from "@/lib/services/data-source-service";
import { GovernanceService } from "@/lib/services/governance-service";
import { updateFindingSchema, updateTaskSchema } from "@/lib/validations/governance";

describe("DPDP Readiness Scoring & Governance UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("maps readiness scores to exact Green/Yellow/Orange/Red color bands", () => {
    expect(getReadinessTheme(90).band).toBe("GREEN");
    expect(getReadinessTheme(80).band).toBe("GREEN");
    expect(getReadinessTheme(79).band).toBe("YELLOW");
    expect(getReadinessTheme(50).band).toBe("YELLOW");
    expect(getReadinessTheme(49).band).toBe("ORANGE");
    expect(getReadinessTheme(30).band).toBe("ORANGE");
    expect(getReadinessTheme(29).band).toBe("RED");
    expect(getReadinessTheme(0).band).toBe("RED");
  });

  it("validates finding and task update payloads with Zod", () => {
    expect(updateFindingSchema.safeParse({ status: "RESOLVED" }).success).toBe(true);
    expect(updateFindingSchema.safeParse({ status: "INVALID" }).success).toBe(false);
    expect(updateTaskSchema.safeParse({ status: "DONE" }).success).toBe(true);
    expect(updateTaskSchema.safeParse({}).success).toBe(false);
  });

  it("returns score 0 when no data inventory exists and enforces tenant isolation", async () => {
    const emptyCompanyId = "e1000000-0000-0000-0000-000000000001";
    const activeCompanyId = "e2000000-0000-0000-0000-000000000002";

    const emptyReadiness = await GovernanceService.getReadiness(emptyCompanyId);
    expect(emptyReadiness.overall_score).toBe(0);
    expect(emptyReadiness.has_data_inventory).toBe(false);
    expect(emptyReadiness.color_band).toBe("RED");

    // Add a data source to activeCompanyId and verify score, findings, and task resolution
    await DataSourceService.createDataSource({
      companyId: activeCompanyId,
      name: "Customer Onboarding CSV",
      type: "CSV_FILE",
      file: {
        originalName: "customers.csv",
        buffer: Buffer.from("email,phone\na@b.com,9876543210\n", "utf-8"),
      },
    });

    const initial = await GovernanceService.getReadiness(activeCompanyId);
    expect(initial.has_data_inventory).toBe(true);
    expect(initial.overall_score).toBeGreaterThan(0);

    const findings = await GovernanceService.getFindings(activeCompanyId);
    expect(findings.length).toBeGreaterThan(0);

    // Cross-company update must return null (tenant isolation)
    const crossUpdate = await GovernanceService.updateFinding(
      emptyCompanyId,
      findings[0].id,
      { status: "RESOLVED" }
    );
    expect(crossUpdate).toBeNull();

    // Completing all tasks for activeCompanyId raises readiness score
    const tasks = await GovernanceService.getTasks(activeCompanyId);
    for (const task of tasks) {
      await GovernanceService.updateTask(activeCompanyId, task.id, { status: "DONE" });
    }
    const updated = await GovernanceService.getReadiness(activeCompanyId);
    expect(updated.overall_score).toBeGreaterThanOrEqual(80);
    expect(updated.color_band).toBe("GREEN");
  });

  it("renders Overview, Findings, and Tasks UI components cleanly", async () => {
    const sampleReadiness = await GovernanceService.getReadiness(
      "a0000000-0000-0000-0000-000000000001"
    );
    const sampleFindings = await GovernanceService.getFindings(
      "a0000000-0000-0000-0000-000000000001"
    );
    const sampleTasks = await GovernanceService.getTasks(
      "a0000000-0000-0000-0000-000000000001"
    );

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/readiness")) {
          return new Response(JSON.stringify({ success: true, data: sampleReadiness }), {
            status: 200,
          });
        }
        if (url.includes("/api/findings")) {
          return new Response(JSON.stringify({ success: true, data: sampleFindings }), {
            status: 200,
          });
        }
        return new Response(JSON.stringify({ success: true, data: sampleTasks }), {
          status: 200,
        });
      })
    );

    render(<ReadinessOverviewClient companyName="Acme FinTech" />);
    await waitFor(() => {
      expect(screen.getByText(/DPDP Readiness Overview/i)).toBeInTheDocument();
      expect(screen.getByText(/Score Breakdown by DPDP Area/i)).toBeInTheDocument();
      expect(screen.getByRole("progressbar")).toBeInTheDocument();
    });

    render(<FindingsClient />);
    await waitFor(() => {
      expect(screen.getByText(/Compliance Findings/i)).toBeInTheDocument();
    });

    render(<TasksClient />);
    await waitFor(() => {
      expect(screen.getByText(/Compliance Tasks/i)).toBeInTheDocument();
    });
  });
});
