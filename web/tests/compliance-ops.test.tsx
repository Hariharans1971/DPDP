import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";

import { ConsentClient } from "@/components/compliance/consent-client";
import { RequestsClient } from "@/components/compliance/requests-client";
import { BreachesClient } from "@/components/compliance/breaches-client";
import { ComplianceOpsService } from "@/lib/services/compliance-ops-service";
import {
  createBreachSchema,
  createConsentSchema,
  createDsrSchema,
  updateBreachSchema,
  updateConsentSchema,
  updateDsrSchema,
} from "@/lib/validations/compliance-ops";

describe("Consent Management, DSR & Breach Tracking", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("validates consent, DSR, and breach payloads with Zod", () => {
    expect(
      createConsentSchema.safeParse({
        data_subject_name: "Priya",
        data_subject_email: "priya@acme.in",
        consent_type: "MARKETING",
        consent_text_version: "v1.0",
        source: "WEB_FORM",
      }).success
    ).toBe(true);

    // Must provide at least email or phone
    expect(
      createConsentSchema.safeParse({
        data_subject_name: "Priya",
        consent_type: "MARKETING",
        consent_text_version: "v1.0",
        source: "WEB_FORM",
      }).success
    ).toBe(false);

    expect(updateConsentSchema.safeParse({}).success).toBe(false);
    expect(
      createDsrSchema.safeParse({
        request_type: "ERASURE",
        requester_name: "Arjun",
        requester_email: "arjun@acme.in",
      }).success
    ).toBe(true);
    expect(updateDsrSchema.safeParse({ status: "COMPLETED" }).success).toBe(true);
    expect(
      createBreachSchema.safeParse({
        title: "API Key Leak",
        description: "Temporary key exposed in logs",
        severity: "HIGH",
      }).success
    ).toBe(true);
    expect(updateBreachSchema.safeParse({ record_notification: true }).success).toBe(
      true
    );
  });

  it("enforces masking, tenant isolation, audit logs, reminders, and CSV export", async () => {
    const companyA = "f1000000-0000-0000-0000-000000000001";
    const companyB = "f2000000-0000-0000-0000-000000000002";

    // Consent + masking + withdrawal + audit log
    const consent = await ComplianceOpsService.createConsent(companyA, {
      data_subject_name: "Priya Nair",
      data_subject_email: "priya.nair@acme.in",
      data_subject_phone: "+919876543210",
      consent_type: "MARKETING",
      consent_text_version: "v1.0",
      source: "WEB_FORM",
    });
    expect(consent.data_subject_email).toBe("pr***@acme.in");
    expect(consent.data_subject_phone).toBe("********3210");

    // Cross-tenant update blocked
    expect(
      await ComplianceOpsService.updateConsent(companyB, consent.id, {
        consent_status: "WITHDRAWN",
      })
    ).toBeNull();

    const withdrawn = await ComplianceOpsService.updateConsent(companyA, consent.id, {
      consent_status: "WITHDRAWN",
    });
    expect(withdrawn?.consent_status).toBe("WITHDRAWN");
    expect(withdrawn?.withdrawn_at).toBeTruthy();

    // DSR + overdue reminder in DB
    const pastDue = new Date(Date.now() - 2 * 24 * 3600 * 1000).toISOString();
    const dsr = await ComplianceOpsService.createRequest(companyA, {
      request_type: "ERASURE",
      requester_name: "Karthik",
      requester_email: "karthik@acme.in",
      due_date: pastDue,
      notes: "PAN ABCDE1234F",
    });
    expect(dsr.is_overdue).toBe(true);
    expect(dsr.notes).not.toContain("ABCDE1234F");

    const reminders = await ComplianceOpsService.generateDueDateReminders(companyA);
    expect(reminders.some((r) => r.notification_type === "OVERDUE_ALERT")).toBe(true);

    const completedDsr = await ComplianceOpsService.updateRequest(companyA, dsr.id, {
      status: "COMPLETED",
      resolution_summary: "Account erased.",
    });
    expect(completedDsr?.status).toBe("COMPLETED");
    expect(completedDsr?.completed_at).toBeTruthy();

    // Breach + notification count + CSV
    const breach = await ComplianceOpsService.createBreach(companyA, {
      title: "Log Exposure",
      description: "Exposed phone 9876543210",
      affected_data_categories: ["PHONE"],
      affected_data_subject_count: 15,
      severity: "HIGH",
    });
    expect(breach.description).not.toContain("9876543210");

    const updatedBreach = await ComplianceOpsService.updateBreach(
      companyA,
      breach.id,
      { status: "CONTAINED", record_notification: true }
    );
    expect(updatedBreach?.notifications_sent).toBe(2);

    const logs = await ComplianceOpsService.listAuditLogs(companyA);
    expect(logs.length).toBeGreaterThanOrEqual(6);

    const csv = await ComplianceOpsService.exportConsentsCsv(companyA);
    expect(csv).toContain("pr***@acme.in");
    expect(csv).not.toContain("priya.nair@acme.in");
    expect(await ComplianceOpsService.listConsents(companyB)).toHaveLength(0);
  });

  it("renders ConsentClient, RequestsClient, and BreachesClient UI pages", async () => {
    const companyId = "a0000000-0000-0000-0000-000000000001";
    const consent = await ComplianceOpsService.createConsent(companyId, {
      data_subject_name: "Meena S",
      data_subject_email: "meena@acme.in",
      consent_type: "COOKIES",
      consent_text_version: "v1.0",
      source: "APP",
    });
    const dsr = await ComplianceOpsService.createRequest(companyId, {
      request_type: "ACCESS",
      requester_name: "Vikram R",
      requester_email: "vikram@acme.in",
    });
    const breach = await ComplianceOpsService.createBreach(companyId, {
      title: "Bucket Policy Misconfiguration",
      description: "Read access briefly open on backup bucket.",
      affected_data_categories: ["EMAIL"],
      affected_data_subject_count: 10,
      severity: "MEDIUM",
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.startsWith("/api/consent")) {
          return new Response(JSON.stringify({ success: true, data: [consent] }), {
            status: 200,
          });
        }
        if (url.startsWith("/api/requests")) {
          return new Response(JSON.stringify({ success: true, data: [dsr] }), {
            status: 200,
          });
        }
        if (url.startsWith("/api/breaches")) {
          return new Response(JSON.stringify({ success: true, data: [breach] }), {
            status: 200,
          });
        }
        return new Response(JSON.stringify({ success: true, data: [] }), {
          status: 200,
        });
      })
    );

    render(<ConsentClient />);
    await waitFor(() => {
      expect(screen.getByText(/Consent Management/i)).toBeInTheDocument();
      expect(screen.getByText("Meena S")).toBeInTheDocument();
    });

    render(<RequestsClient />);
    await waitFor(() => {
      expect(screen.getByText(/Data Subject Requests/i)).toBeInTheDocument();
      expect(screen.getByText(/Vikram R/i)).toBeInTheDocument();
    });

    render(<BreachesClient />);
    await waitFor(() => {
      expect(screen.getByText(/Breach Incidents/i)).toBeInTheDocument();
      expect(screen.getByText("Bucket Policy Misconfiguration")).toBeInTheDocument();
    });
  });
});
