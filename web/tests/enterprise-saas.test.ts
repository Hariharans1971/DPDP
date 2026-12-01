// @vitest-environment node
import { NextRequest } from "next/server";
import { getServerSession } from "next-auth/next";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { GET as adminFlagsGet, POST as adminFlagsPost } from "@/app/api/admin/flags/route";
import { GET as adminTenantsGet, PATCH as adminTenantsPatch } from "@/app/api/admin/tenants/route";
import { DELETE as apiKeyDelete, GET as apiKeysGet, POST as apiKeysPost } from "@/app/api/api-keys/route";
import { POST as mfaPost } from "@/app/api/auth/mfa/route";
import { GET as billingGet, POST as billingPost } from "@/app/api/billing/route";
import { GET as connectorsGet, POST as connectorsPost } from "@/app/api/enterprise/connectors/route";
import { GET as processorsGet, POST as processorsPost } from "@/app/api/enterprise/processors/route";
import { GET as risksGet, POST as risksPost } from "@/app/api/enterprise/risks/route";
import { GET as metricsGet } from "@/app/api/metrics/route";
import { GET as governanceGet, POST as governancePost } from "@/app/api/enterprise/governance/route";
import { GET as scimUsersGet, POST as scimUsersPost } from "@/app/api/scim/v2/Users/route";
import { POST as webhooksPost } from "@/app/api/webhooks/route";
import { hasPermission } from "@/lib/rbac";
import {
  signWebhookPayload,
  verifyWebhookSignature,
} from "@/lib/services/api-key-service";
import {
  BillingService,
  calculateGstInvoice,
  verifyPaymentWebhookSignature,
} from "@/lib/services/billing-service";
import { generateTotpCode } from "@/lib/services/mfa-service";
import { UserRole } from "@/types/next-auth";

vi.mock("next-auth/next", () => ({
  getServerSession: vi.fn(),
}));

const TENANT_A = "aaaa1111-1111-4111-8111-111111111111";
const USER_1 = "bbbb1111-1111-4111-8111-111111111111";

function mockRole(role: UserRole, companyId = TENANT_A) {
  vi.mocked(getServerSession).mockResolvedValue({
    user: {
      id: USER_1,
      name: "Enterprise User",
      email: "user@trident.in",
      role,
      companyId,
      companyName: "Trident Client",
    },
    expires: new Date(Date.now() + 3600_000).toISOString(),
  });
}

describe("Enterprise SaaS RBAC, MFA, Billing, Admin, Connectors & Metrics", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("enforces 8-role RBAC permission matrix and protects Trident SUPER_ADMIN console", async () => {
    expect(hasPermission("SUPER_ADMIN", "platform:admin")).toBe(true);
    expect(hasPermission("TENANT_OWNER", "billing:write")).toBe(true);
    expect(hasPermission("TENANT_ADMIN", "billing:write")).toBe(false);
    expect(hasPermission("DPO", "documents:approve")).toBe(true);
    expect(hasPermission("AUDITOR", "audit:read")).toBe(true);
    expect(hasPermission("AUDITOR", "findings:write")).toBe(false);
    expect(hasPermission("IT_ADMIN", "integrations:write")).toBe(true);
    expect(hasPermission("COMPLIANCE_MANAGER", "risks:write")).toBe(true);

    // Tenant owner & member MUST be blocked from Trident admin routes
    for (const role of ["OWNER", "TENANT_OWNER", "ADMIN", "AUDITOR", "MEMBER"] as UserRole[]) {
      mockRole(role);
      const res = await adminTenantsGet();
      expect(res.status).toBe(403);
      const flagsRes = await adminFlagsGet();
      expect(flagsRes.status).toBe(403);
    }

    // SUPER_ADMIN can manage tenants, entitlement overrides, and feature flags
    mockRole("SUPER_ADMIN");
    const patchRes = await adminTenantsPatch(
      new NextRequest("http://localhost/api/admin/tenants", {
        method: "PATCH",
        body: JSON.stringify({
          company_id: TENANT_A,
          tenant_status: "SUSPENDED",
          override: {
            feature_key: "maxUsers",
            limit_value: 250,
            enabled: true,
            reason: "Enterprise deal expansion",
          },
        }),
      })
    );
    expect(patchRes.status).toBe(200);

    const flagRes = await adminFlagsPost(
      new NextRequest("http://localhost/api/admin/flags", {
        method: "POST",
        body: JSON.stringify({ key: "temporal_workflows", enabled: true }),
      })
    );
    expect(flagRes.status).toBe(200);
  });

  it("supports TOTP MFA enrollment, verification, and invalid code rejection", async () => {
    mockRole("DPO");
    const enrollRes = await mfaPost(
      new NextRequest("http://localhost/api/auth/mfa", {
        method: "POST",
        body: JSON.stringify({ action: "enroll" }),
      })
    );
    expect(enrollRes.status).toBe(200);
    const enrollJson = await enrollRes.json();
    const uri: string = enrollJson.data.otpauth_uri;
    expect(uri).toContain("otpauth://totp/");
    const secret = new URL(uri).searchParams.get("secret")!;

    const badVerify = await mfaPost(
      new NextRequest("http://localhost/api/auth/mfa", {
        method: "POST",
        body: JSON.stringify({ action: "verify", code: "000000" }),
      })
    );
    expect(badVerify.status).toBe(400);

    const validCode = generateTotpCode(secret);
    const okVerify = await mfaPost(
      new NextRequest("http://localhost/api/auth/mfa", {
        method: "POST",
        body: JSON.stringify({ action: "verify", code: validCode }),
      })
    );
    expect(okVerify.status).toBe(200);
    expect((await okVerify.json()).data.mfa_enabled).toBe(true);
  });

  it("manages scoped API keys, SCIM 2.0 provisioning, and HMAC webhooks", async () => {
    mockRole("IT_ADMIN");
    const createKeyRes = await apiKeysPost(
      new NextRequest("http://localhost/api/api-keys", {
        method: "POST",
        body: JSON.stringify({ name: "Okta SCIM", scopes: ["scim:users"] }),
      })
    );
    expect(createKeyRes.status).toBe(201);
    const { key, plaintextKey } = (await createKeyRes.json()).data;
    expect(plaintextKey).toMatch(/^dpdp_live_/);

    // SCIM unauthorized without Bearer token
    const scimUnauth = await scimUsersGet(new NextRequest("http://localhost/api/scim/v2/Users"));
    expect(scimUnauth.status).toBe(401);

    // SCIM create & list with valid scoped Bearer token
    const scimCreate = await scimUsersPost(
      new NextRequest("http://localhost/api/scim/v2/Users", {
        method: "POST",
        headers: { Authorization: `Bearer ${plaintextKey}` },
        body: JSON.stringify({ userName: "scim.user@trident.in", displayName: "SCIM User" }),
      })
    );
    expect(scimCreate.status).toBe(201);

    const scimList = await scimUsersGet(
      new NextRequest("http://localhost/api/scim/v2/Users", {
        headers: { Authorization: `Bearer ${plaintextKey}` },
      })
    );
    expect(scimList.status).toBe(200);

    // Webhook HMAC verification
    const hookRes = await webhooksPost(
      new NextRequest("http://localhost/api/webhooks", {
        method: "POST",
        body: JSON.stringify({
          url: "https://hooks.client.in/dpdp",
          events: ["scan.completed", "breach.created"],
        }),
      })
    );
    expect(hookRes.status).toBe(201);
    const { signingSecret } = (await hookRes.json()).data;
    const payload = JSON.stringify({ event: "scan.completed" });
    const ts = "1700000000";
    const sig = signWebhookPayload(signingSecret, payload, ts);
    expect(verifyWebhookSignature(signingSecret, payload, ts, sig)).toBe(true);
    expect(verifyWebhookSignature(signingSecret, payload, ts, "bad".padEnd(sig.length, "0"))).toBe(false);

    // Revoke key
    const delRes = await apiKeyDelete(
      new NextRequest("http://localhost/api/api-keys", {
        method: "DELETE",
        body: JSON.stringify({ id: key.id }),
      })
    );
    expect(delRes.status).toBe(200);
    const listKeys = await apiKeysGet();
    expect((await listKeys.json()).data[0].revoked_at).not.toBeNull();
  });

  it("handles billing plans, GST invoices, usage metering, entitlement overrides & payment webhooks", async () => {
    const gst = calculateGstInvoice({ amountMajor: 14999, currency: "INR" });
    expect(gst.gstRatePct).toBe(18);
    expect(gst.totalMinor).toBe(gst.subtotalMinor + gst.gstMinor);

    expect(
      verifyPaymentWebhookSignature({
        provider: "RAZORPAY",
        rawBody: '{"event":"payment.captured"}',
        signatureHeader: "invalid",
        secret: "wh_secret",
      })
    ).toBe(false);

    mockRole("TENANT_OWNER");
    const getRes = await billingGet();
    expect(getRes.status).toBe(200);

    const upgradeRes = await billingPost(
      new NextRequest("http://localhost/api/billing", {
        method: "POST",
        body: JSON.stringify({
          tier: "ENTERPRISE",
          provider: "RAZORPAY",
          gstin_customer: "29ABCDE1234F1Z5",
        }),
      })
    );
    expect(upgradeRes.status).toBe(200);

    const usageCount = await BillingService.incrementUsage(TENANT_A, "scans_completed", 3);
    expect(usageCount).toBeGreaterThanOrEqual(3);

    const ent = await BillingService.checkEntitlement(TENANT_A, "dedicatedIsolation");
    expect(ent.allowed).toBe(true);
  });

  it("manages processors, risk register, connectors, and Prometheus /api/metrics", async () => {
    mockRole("COMPLIANCE_MANAGER");
    const procRes = await processorsPost(
      new NextRequest("http://localhost/api/enterprise/processors", {
        method: "POST",
        body: JSON.stringify({
          name: "Razorpay",
          purpose: "Payment processing",
          data_categories: ["FINANCIAL", "CONTACT"],
          location: "IN",
          dpa_signed: true,
        }),
      })
    );
    expect(procRes.status).toBe(201);
    expect((await (await processorsGet()).json()).data.length).toBeGreaterThanOrEqual(1);

    const riskRes = await risksPost(
      new NextRequest("http://localhost/api/enterprise/risks", {
        method: "POST",
        body: JSON.stringify({
          title: "Missing DPA with Analytics Vendor",
          category: "THIRD_PARTY",
          likelihood: 4,
          impact: 5,
        }),
      })
    );
    expect(riskRes.status).toBe(201);
    expect((await riskRes.json()).data.residual_score).toBe(20);
    expect((await (await risksGet()).json()).data.length).toBeGreaterThanOrEqual(1);

    mockRole("IT_ADMIN");
    const connRes = await connectorsPost(
      new NextRequest("http://localhost/api/enterprise/connectors", {
        method: "POST",
        body: JSON.stringify({
          provider: "ZOHO_CRM",
          name: "Zoho Production CRM",
          credentials_payload: { refresh_token: "secret-token" },
        }),
      })
    );
    expect(connRes.status).toBe(201);
    expect((await (await connectorsGet()).json()).data.supported_providers).toContain("SALESFORCE");

    const metricsRes = await metricsGet();
    expect(metricsRes.status).toBe(200);
    expect(await metricsRes.text()).toContain("dpdp_web_up 1");

    // Hash-chained Evidence Vault, Shadow AI Registry, Privacy Risk Detective & Regulatory Catalogue
    mockRole("COMPLIANCE_MANAGER");
    const evRes = await governancePost(
      new NextRequest("http://localhost/api/enterprise/governance", {
        method: "POST",
        body: JSON.stringify({
          action: "add_evidence",
          control_code: "CTRL-AES256-RBAC",
          title: "S3 Bucket SSE-KMS & RBAC Verified",
          verification_method: "AUTOMATED_SNAPSHOT",
          source: "aws-s3-inspector",
        }),
      })
    );
    expect(evRes.status).toBe(201);

    const aiRes = await governancePost(
      new NextRequest("http://localhost/api/enterprise/governance", {
        method: "POST",
        body: JSON.stringify({
          action: "register_ai_tool",
          name: "Unapproved External Chatbot",
          vendor: "External",
          approval_status: "SHADOW_UNAPPROVED",
          pii_redaction_enforced: false,
        }),
      })
    );
    expect(aiRes.status).toBe(201);
    expect((await aiRes.json()).data.risk_level).toBe("CRITICAL");

    const govRes = await governanceGet();
    expect(govRes.status).toBe(200);
    const govJson = await govRes.json();
    expect(govJson.data.chain_integrity.valid).toBe(true);
    expect(govJson.data.regulatory_catalogue.some((f: { id: string }) => f.id === "DPDP_RULES_2025")).toBe(true);
    expect(govJson.data.detective_findings.some((f: { code: string }) => f.code === "RISK-SHADOW-AI-PII")).toBe(true);
  });
});
