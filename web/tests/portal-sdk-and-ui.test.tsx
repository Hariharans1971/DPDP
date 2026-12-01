import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { GET as widgetGet } from "@/app/api/widget/[companyId]/route";
import { POST as widgetConsentPost } from "@/app/api/widget/[companyId]/consent/route";
import { POST as rightsOtpPost } from "@/app/api/privacy-rights/[companyId]/otp/route";
import { POST as rightsSubmitPost } from "@/app/api/privacy-rights/[companyId]/submit/route";
import { BillingClient } from "@/components/enterprise/billing-client";
import { EnterpriseGrcClient } from "@/components/enterprise/enterprise-grc-client";
import { MfaSecurityCard } from "@/components/dashboard/mfa-security-card";
import PrivacyRightsPortalPage from "@/app/privacy-rights/[companyId]/page";
import { buildStatutoryBreachTemplates } from "@/lib/services/portal-sdk-service";

const COMPANY_ID = "11111111-1111-4111-8111-111111111111";

describe("Consent Widget SDK, Public OTP Rights Portal & Enterprise UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("serves bilingual EN/TA consent widget JSON & JS script and records consent", async () => {
    const cfgRes = await widgetGet(
      new NextRequest(`http://localhost:3000/api/widget/${COMPANY_ID}`),
      { params: { companyId: COMPANY_ID } }
    );
    expect(cfgRes.status).toBe(200);
    const cfgJson = await cfgRes.json();
    expect(cfgJson.data.languages).toEqual(["EN", "TA"]);

    const jsRes = await widgetGet(
      new NextRequest(`http://localhost:3000/api/widget/${COMPANY_ID}?format=js`),
      { params: { companyId: COMPANY_ID } }
    );
    expect(jsRes.status).toBe(200);
    expect(jsRes.headers.get("Content-Type")).toContain("application/javascript");
    const script = await jsRes.text();
    expect(script).toContain("dpdp-ready-widget");

    const consentRes = await widgetConsentPost(
      new NextRequest(`http://localhost:3000/api/widget/${COMPANY_ID}/consent`, {
        method: "POST",
        body: JSON.stringify({
          data_subject_name: "Karthik Raja",
          data_subject_email: "karthik@example.in",
          purposes: ["DATA_PROCESSING", "ANALYTICS"],
          consent_text_version: "widget-v1-TA",
        }),
      }),
      { params: { companyId: COMPANY_ID } }
    );
    expect(consentRes.status).toBe(201);
    const consentJson = await consentRes.json();
    expect(consentJson.data.recorded_count).toBe(2);
    expect(consentJson.data.receipt_id).toBeTruthy();
  });

  it("enforces OTP verification on public Data Principal Rights Portal and builds CERT-In/DPDP templates", async () => {
    const otpRes = await rightsOtpPost(
      new NextRequest(`http://localhost:3000/api/privacy-rights/${COMPANY_ID}/otp`, {
        method: "POST",
        body: JSON.stringify({ email: "meera@example.in" }),
      }),
      { params: { companyId: COMPANY_ID } }
    );
    expect(otpRes.status).toBe(200);
    const otpCode: string = (await otpRes.json()).data.demo_otp;
    expect(otpCode).toMatch(/^\d{6}$/);

    const badSubmit = await rightsSubmitPost(
      new NextRequest(`http://localhost:3000/api/privacy-rights/${COMPANY_ID}/submit`, {
        method: "POST",
        body: JSON.stringify({
          requester_name: "Meera",
          email: "meera@example.in",
          otp: "000000",
          request_type: "ERASURE",
        }),
      }),
      { params: { companyId: COMPANY_ID } }
    );
    expect(badSubmit.status).toBe(400);

    const okSubmit = await rightsSubmitPost(
      new NextRequest(`http://localhost:3000/api/privacy-rights/${COMPANY_ID}/submit`, {
        method: "POST",
        body: JSON.stringify({
          requester_name: "Meera",
          email: "meera@example.in",
          otp: otpCode,
          request_type: "ERASURE",
        }),
      }),
      { params: { companyId: COMPANY_ID } }
    );
    expect(okSubmit.status).toBe(201);
    expect((await okSubmit.json()).data.receipt_id).toBeTruthy();

    const templates = buildStatutoryBreachTemplates({
      companyName: "Acme FinTech",
      incidentTitle: "API Key Leak",
      severity: "HIGH",
      affectedRecordsCount: 42,
    });
    expect(templates.cert_in_6h_template).toContain("6-HOUR CERT-IN");
    expect(templates.dpdp_72h_template).toContain("72-HOUR DPDP");
  });

  it("renders EnterpriseGrcClient, BillingClient, MfaSecurityCard, and PrivacyRightsPortalPage", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/api/billing")) {
          return new Response(
            JSON.stringify({
              success: true,
              data: {
                catalog: [
                  {
                    tier: "STARTER",
                    name: "Starter",
                    monthlyPriceInr: 4999,
                    monthlyPriceUsd: 79,
                    entitlements: { maxUsers: 5, maxDataSources: 10, maxScansPerMonth: 50, ssoScim: false },
                  },
                ],
                subscription: { tier: "STARTER" },
                invoices: [],
              },
            }),
            { status: 200 }
          );
        }
        return new Response(
          JSON.stringify({
            success: true,
            data: { connectors: [], supported_providers: ["ZOHO_CRM"] },
          }),
          { status: 200 }
        );
      })
    );

    render(<EnterpriseGrcClient companyId={COMPANY_ID} />);
    await waitFor(() => {
      expect(screen.getByText(/Bilingual Consent Widget SDK/i)).toBeInTheDocument();
    });

    render(<BillingClient />);
    await waitFor(() => {
      expect(screen.getByText(/GST Invoices/i)).toBeInTheDocument();
    });

    render(<MfaSecurityCard />);
    expect(screen.getByText(/Multi-Factor Authentication/i)).toBeInTheDocument();

    render(<PrivacyRightsPortalPage params={{ companyId: COMPANY_ID }} />);
    fireEvent.click(screen.getByRole("button", { name: /தமிழ்/i }));
    expect(screen.getByText(/தரவு முதன்மையாளர் உரிமைகள் தளம்/i)).toBeInTheDocument();
  });
});
