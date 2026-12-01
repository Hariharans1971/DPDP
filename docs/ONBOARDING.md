# Enterprise Tenant Onboarding Guide — DPDP Ready

1. **Workspace Provisioning**: Create tenant organization (`POST /api/auth/register` or Trident Admin `PATCH /api/admin/tenants`), select `plan_tier` (`STARTER`..`ENTERPRISE`), `data_residency` (`IN`, `EU`, `US`, `SG`), and `isolation_mode` (`SHARED`, `DEDICATED_SCHEMA`, `DEDICATED_DB`).
2. **Identity & Access**: Configure RBAC roles (`TENANT_OWNER`, `TENANT_ADMIN`, `COMPLIANCE_MANAGER`, `DPO`, `IT_ADMIN`, `AUDITOR`, `MEMBER`), enforce TOTP MFA (`/api/auth/mfa`), and issue scoped SCIM 2.0 Bearer API keys (`/api/api-keys` + `/api/scim/v2/Users`).
3. **Connectors & Initial Scan**: Connect CSV/Excel, SQL schemas, REST APIs, or CRM/productivity apps (`/api/enterprise/connectors`), trigger initial personal-data discovery scan, and review masked/hashed findings.
4. **Privacy Operations & Documentation**: Generate bilingual (EN/TA) DPDP notices and policies, configure consent & DSR workflows, and export the baseline Executive Readiness Report.
