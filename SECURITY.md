# Security Policy

## Reporting a Vulnerability

If you discover a security or privacy vulnerability in **DPDP Ready**, **please do not open a public GitHub issue**.

1. Email security reports to `security@dpdpready.io` (or use your organization's private security advisory channel on GitHub).
2. Include:
   - Affected component (`web`, `scanner`, `worker`, or infrastructure config)
   - Reproduction steps or proof-of-concept
   - Impact assessment (e.g., cross-tenant access, PII exposure, upload bypass)
3. We target:
   - **Acknowledgement**: within 48 hours
   - **Triage & severity classification**: within 5 business days
   - **Remediation & advisory**: prioritized by CVSS severity (Critical/High patched immediately)

Please avoid testing against production customer environments or uploading real personal data during security research.

---

## Security Architecture & Controls

| Area | Control Implemented |
| :--- | :--- |
| **Tenant Isolation** | Mandatory `company_id` scoping across all Prisma queries, SQLAlchemy queries, Next.js API routes, and FastAPI endpoints (`X-Company-Id` validated against path `company_id`). |
| **Service Authentication** | Internal Next.js-to-Scanner calls authenticate using shared constant-time `X-Scanner-Api-Key` (`hmac.compare_digest`), rejecting unauthenticated calls to `/api/v1/*`. |
| **RBAC & Privilege Escalation Prevention** | Session roles (`OWNER`, `ADMIN`, `MEMBER`) enforced server-side. Only `OWNER` can provision or modify `OWNER` accounts or company-wide policies; `MEMBER` users are restricted from admin routes (audit logs, team mutations, retention purge, erasure). |
| **Authentication & Rate Limiting** | NextAuth JWT sessions capped at 24h (`maxAge`). Sliding-window Redis/in-memory rate limiters enforce throttling on registration, NextAuth login, file uploads, and scanner triggers (`429 Retry-After`). |
| **File Upload Defense** | Strict extension allowlist (`.csv`, `.sql`, `.json`), 10 MB limit (`413` above threshold), magic-byte binary rejection, strict UTF-8 decoding, intermediate double-extension blocking, EICAR/XSS signature scanning, optional ClamAV daemon scanning, random UUID filenames outside public web root, and `is_relative_to` / `path.relative` traversal checks. |
| **Encryption & Hashing at Rest** | Uploaded artifacts and sensitive compliance/AI fields encrypted with **AES-256-GCM** (`DPDPENC1` / `enc:v1:`). PII samples hashed with SHA-256; consent/DSR contact hashes support blind lookups without storing raw contact info. |
| **PII-Safe Observability** | `PiiRedactionFilter`, `JsonLogFormatter`, `safeLogger`, and Sentry `before_send` hooks scrub Aadhaar, PAN, emails, phones, and secrets prior to logging or error tracking. |
| **Retention & Secure Deletion** | Configurable TTL purge (`SCAN_ARTIFACT_RETENTION_DAYS`, `AI_LOG_RETENTION_DAYS`), zero-fill overwrite + `fsync` before file unlink, and DPDP Section 12 Data Principal erasure APIs. |
