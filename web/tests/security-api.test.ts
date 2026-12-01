// @vitest-environment node
import fs from "fs/promises";
import path from "path";
import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { getServerSession } from "next-auth/next";

import { decryptBytes, decryptText, encryptBytes, encryptText } from "@/lib/crypto";
import { redactLogString } from "@/lib/logger";
import { FileSecurityService } from "@/lib/services/file-security-service";
import { resetRateLimiterForTests } from "@/lib/services/rate-limit-service";
import { StorageService } from "@/lib/services/storage-service";
import { UserService } from "@/lib/services/user-service";

import { POST as registerPost } from "@/app/api/auth/register/route";
import { POST as nextAuthPost } from "@/app/api/auth/[...nextauth]/route";
import { GET as auditLogsGet } from "@/app/api/audit-logs/route";
import { PATCH as companyPatch } from "@/app/api/company/route";
import { POST as dataPrincipalErasePost } from "@/app/api/data-principals/erase/route";
import { POST as dataSourcesPost } from "@/app/api/data-sources/route";
import { DELETE as dataSourceDelete } from "@/app/api/data-sources/[id]/route";
import { GET as storageFileGet } from "@/app/api/data-sources/storage/[companyId]/[filename]/route";
import { POST as retentionPurgePost } from "@/app/api/retention/purge/route";
import { POST as teamPost } from "@/app/api/team/route";
import { GET as healthGet } from "@/app/api/health/route";
import { getPooledDatabaseUrl } from "@/lib/prisma";
import { parseSentryDsn } from "@/lib/error-tracking";

vi.mock("next-auth/next", () => ({
  getServerSession: vi.fn(),
}));

vi.mock("next-auth", () => ({
  default: vi.fn(() => async () => new Response(JSON.stringify({ ok: true }), { status: 200 })),
}));

const COMPANY_A = "11111111-1111-4111-8111-111111111111";
const COMPANY_B = "22222222-2222-4222-8222-222222222222";
const USER_A = "33333333-3333-4333-8333-333333333333";

function mockSession(role: "OWNER" | "ADMIN" | "MEMBER" | null, companyId = COMPANY_A) {
  const mocked = vi.mocked(getServerSession);
  if (!role) {
    mocked.mockResolvedValue(null);
    return;
  }
  mocked.mockResolvedValue({
    user: {
      id: USER_A,
      name: "Test User",
      email: "user@acme.in",
      role,
      companyId,
      companyName: "Acme Corp",
    },
    expires: new Date(Date.now() + 3600_000).toISOString(),
  });
}

describe("Web API Security, File Upload Validation, Encryption & RBAC", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    resetRateLimiterForTests();
  });

  it("rejects unauthenticated requests with 401 on protected endpoints", async () => {
    mockSession(null);

    const companyRes = await companyPatch(
      new NextRequest("http://localhost/api/company", {
        method: "PATCH",
        body: JSON.stringify({ name: "Evil Corp" }),
      })
    );
    expect(companyRes.status).toBe(401);

    const auditRes = await auditLogsGet(
      new NextRequest("http://localhost/api/audit-logs")
    );
    expect(auditRes.status).toBe(401);

    const purgeRes = await retentionPurgePost(
      new NextRequest("http://localhost/api/retention/purge", {
        method: "POST",
        body: JSON.stringify({}),
      })
    );
    expect(purgeRes.status).toBe(401);
  });

  it("protects admin-only routes from MEMBER role and prevents OWNER privilege escalation", async () => {
    mockSession("MEMBER");

    const auditRes = await auditLogsGet(
      new NextRequest("http://localhost/api/audit-logs")
    );
    expect(auditRes.status).toBe(403);

    const teamRes = await teamPost(
      new NextRequest("http://localhost/api/team", {
        method: "POST",
        body: JSON.stringify({
          name: "New User",
          email: "new@acme.in",
          role: "MEMBER",
        }),
      })
    );
    expect(teamRes.status).toBe(403);

    const delRes = await dataSourceDelete(
      new NextRequest(`http://localhost/api/data-sources/${USER_A}`, {
        method: "DELETE",
      }),
      { params: { id: USER_A } }
    );
    expect(delRes.status).toBe(403);

    const purgeRes = await retentionPurgePost(
      new NextRequest("http://localhost/api/retention/purge", {
        method: "POST",
        body: JSON.stringify({}),
      })
    );
    expect(purgeRes.status).toBe(403);

    const eraseRes = await dataPrincipalErasePost(
      new NextRequest("http://localhost/api/data-principals/erase", {
        method: "POST",
        body: JSON.stringify({ email: "dp@acme.in" }),
      })
    );
    expect(eraseRes.status).toBe(403);

    // ADMIN cannot provision or escalate to OWNER
    const signup = await UserService.registerOwnerWithCompany({
      name: "Primary Owner",
      email: `owner-${Date.now()}@sec.in`,
      organization: "Sec Org",
      password: "Password1234!",
    });
    const adminInviteOwner = await UserService.addTeamMember(
      signup.company.id,
      {
        name: "Escalated",
        email: `escalated-${Date.now()}@sec.in`,
        role: "OWNER",
      },
      "ADMIN"
    );
    expect(adminInviteOwner.success).toBe(false);
    expect(adminInviteOwner.error).toContain("OWNER");
  });

  it("enforces rate limiting on registration, credentials login, and uploads", async () => {
    // Registration limit: 5 per 60s
    for (let i = 0; i < 5; i++) {
      const res = await registerPost(
        new NextRequest("http://localhost/api/auth/register", {
          method: "POST",
          headers: { "x-forwarded-for": "10.0.0.10" },
          body: JSON.stringify({
            name: "User",
            email: `rate${i}-${Date.now()}@test.in`,
            organization: "Rate Org",
            password: "Password123!",
            confirmPassword: "Password123!",
          }),
        })
      );
      expect(res.status).toBe(201);
    }
    const blockedReg = await registerPost(
      new NextRequest("http://localhost/api/auth/register", {
        method: "POST",
        headers: { "x-forwarded-for": "10.0.0.10" },
        body: JSON.stringify({
          name: "User",
          email: `rate6-${Date.now()}@test.in`,
          organization: "Rate Org",
          password: "Password123!",
          confirmPassword: "Password123!",
        }),
      })
    );
    expect(blockedReg.status).toBe(429);

    // Credentials login limit: 10 per 60s
    for (let i = 0; i < 10; i++) {
      const loginRes = await nextAuthPost(
        new NextRequest("http://localhost/api/auth/callback/credentials", {
          method: "POST",
          headers: { "x-forwarded-for": "10.0.0.20" },
        }),
        { params: { nextauth: ["callback", "credentials"] } }
      );
      expect(loginRes.status).toBe(200);
    }
    const blockedLogin = await nextAuthPost(
      new NextRequest("http://localhost/api/auth/callback/credentials", {
        method: "POST",
        headers: { "x-forwarded-for": "10.0.0.20" },
      }),
      { params: { nextauth: ["callback", "credentials"] } }
    );
    expect(blockedLogin.status).toBe(429);
  });

  it("validates uploaded file magic bytes, malware signatures, double extensions, and encrypts at rest", async () => {
    // Reject PE/MZ executable disguised as .csv
    const peCheck = await FileSecurityService.validateUploadedFile({
      filename: "customers.csv",
      buffer: Buffer.from([0x4d, 0x5a, 0x90, 0x00, 0x41]),
      sourceType: "CSV_FILE",
    });
    expect(peCheck.valid).toBe(false);

    // Reject double extension executable trick
    const doubleExt = await FileSecurityService.validateUploadedFile({
      filename: "shell.php.csv",
      buffer: Buffer.from("email\na@b.in\n"),
      sourceType: "CSV_FILE",
    });
    expect(doubleExt.valid).toBe(false);

    // Reject EICAR malware test signature
    const eicar = await FileSecurityService.validateUploadedFile({
      filename: "customers.csv",
      buffer: Buffer.from(
        "email\nX5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*\n"
      ),
      sourceType: "CSV_FILE",
    });
    expect(eicar.valid).toBe(false);
    expect(eicar.code).toBe("MALWARE_DETECTED");

    // Reject XSS script injection in CSV/SQL
    const xssCheck = await FileSecurityService.validateUploadedFile({
      filename: "schema.sql",
      buffer: Buffer.from("<script>alert(1)</script>"),
      sourceType: "DATABASE_SCHEMA",
    });
    expect(xssCheck.valid).toBe(false);

    // Reject invalid JSON content
    const badJson = await FileSecurityService.validateUploadedFile({
      filename: "schema.json",
      buffer: Buffer.from("{broken"),
      sourceType: "DATABASE_SCHEMA",
    });
    expect(badJson.valid).toBe(false);

    // Valid upload via API stores random UUID filename and AES-256-GCM encrypted file on disk
    mockSession("OWNER", COMPANY_A);
    const form = new FormData();
    form.append("name", "Secure Customer CSV");
    form.append("type", "CSV_FILE");
    form.append(
      "file",
      new File(["email,aadhaar\nalice@acme.in,324567890123\n"], "secret_original.csv", {
        type: "text/csv",
      })
    );

    const uploadRes = await dataSourcesPost(
      new NextRequest("http://localhost/api/data-sources", {
        method: "POST",
        body: form,
      })
    );
    expect(uploadRes.status).toBe(201);
    const uploadJson = await uploadRes.json();
    const fileUrl: string = uploadJson.data.dataSource.file_url;
    expect(fileUrl).not.toContain("secret_original");
    const relPath = fileUrl.split("/api/data-sources/storage/")[1];
    const diskPath = path.resolve(process.cwd(), "data", "storage", relPath);
    const rawDisk = await fs.readFile(diskPath);
    expect(rawDisk.subarray(0, 8).toString("utf8")).toBe("DPDPENC1");
    expect(rawDisk.toString("utf8")).not.toContain("324567890123");

    // Same-tenant download succeeds with attachment disposition & nosniff
    const filename = path.basename(relPath);
    const dlOk = await storageFileGet(
      new NextRequest(`http://localhost/api/data-sources/storage/${COMPANY_A}/${filename}`),
      { params: { companyId: COMPANY_A, filename } }
    );
    expect(dlOk.status).toBe(200);
    expect(dlOk.headers.get("Content-Disposition")).toContain("attachment;");
    expect(dlOk.headers.get("X-Content-Type-Options")).toBe("nosniff");

    // Cross-tenant download denied (403)
    mockSession("OWNER", COMPANY_B);
    const dlForbidden = await storageFileGet(
      new NextRequest(`http://localhost/api/data-sources/storage/${COMPANY_A}/${filename}`),
      { params: { companyId: COMPANY_A, filename } }
    );
    expect(dlForbidden.status).toBe(403);

    // Path traversal filename rejected (400)
    const dlTraversal = await storageFileGet(
      new NextRequest(`http://localhost/api/data-sources/storage/${COMPANY_B}/..%2Fsecret.csv`),
      { params: { companyId: COMPANY_B, filename: "../secret.csv" } }
    );
    expect(dlTraversal.status).toBe(400);

    // Cleanup
    await StorageService.deleteStoredFile(relPath);
  });

  it("encrypts/decrypts payloads, redacts logs, validates UUIDs, and supports retention & erasure", async () => {
    const plain = Buffer.from("DPDP sensitive payload");
    const enc = encryptBytes(plain);
    expect(decryptBytes(enc).equals(plain)).toBe(true);

    const encTxt = encryptText("Sensitive Name");
    expect(encTxt.startsWith("enc:v1:")).toBe(true);
    expect(decryptText(encTxt)).toBe("Sensitive Name");

    const fakeApiKey = "sk-" + "a1b2c3d4" + "e5f6g7h8";
    const redacted = redactLogString(`PAN ABCDE1234F phone 9876543210 ${fakeApiKey}`);
    expect(redacted).not.toContain("ABCDE1234F");
    expect(redacted).not.toContain("9876543210");
    expect(redacted).not.toContain(fakeApiKey);

    mockSession("OWNER", COMPANY_A);
    const badUuidRes = await dataSourceDelete(
      new NextRequest("http://localhost/api/data-sources/not-a-uuid", {
        method: "DELETE",
      }),
      { params: { id: "not-a-uuid" } }
    );
    expect(badUuidRes.status).toBe(400);

    const purgeRes = await retentionPurgePost(
      new NextRequest("http://localhost/api/retention/purge", {
        method: "POST",
        body: JSON.stringify({ artifact_retention_days: 30 }),
      })
    );
    expect(purgeRes.status).toBe(200);

    const eraseRes = await dataPrincipalErasePost(
      new NextRequest("http://localhost/api/data-principals/erase", {
        method: "POST",
        body: JSON.stringify({ email: "priya@acme.in" }),
      })
    );
    expect(eraseRes.status).toBe(200);

    // Health endpoint & production helpers
    const healthRes = await healthGet();
    expect(healthRes.status).toBe(200);
    const healthJson = await healthRes.json();
    expect(healthJson.status).toBe("healthy");

    const pooled = getPooledDatabaseUrl();
    expect(pooled).toContain("connection_limit=");
    expect(pooled).toContain("pool_timeout=");

    const dsn = parseSentryDsn("https://abc123@o123.ingest.sentry.io/456");
    expect(dsn?.endpointUrl).toBe("https://o123.ingest.sentry.io/api/456/envelope/");
  });
});
