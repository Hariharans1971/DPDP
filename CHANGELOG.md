# Changelog

## [1.0.0-enterprise] - 2026-12-01
### Added
- Enterprise multi-tenant SaaS foundation: `TenantStatus`, `IsolationMode`, `BusinessUnit`, `Location`, `RoleDefinition`, `UserSession`, `ApiKey`, `WebhookEndpoint`, `Connector`, `ThirdPartyProcessor`, `RiskRegisterItem`, `ControlItem`, `WorkflowDefinition`, `Plan`, `Subscription`, `EntitlementOverride`, `UsageMetric`, `Invoice`, `SupportTicket`, `FeatureFlag`.
- 8-role RBAC permission engine (`SUPER_ADMIN`, `TENANT_OWNER`, `TENANT_ADMIN`, `COMPLIANCE_MANAGER`, `DPO`, `IT_ADMIN`, `AUDITOR`, `MEMBER`) + backward-compatible `OWNER`/`ADMIN` aliases.
- RFC 6238 TOTP MFA (`/api/auth/mfa`), SCIM 2.0 Bearer provisioning (`/api/scim/v2/Users`), HMAC-SHA256 webhooks, and commercial GST billing (`Starter`, `Growth`, `Business`, `Enterprise`).
- Trident `SUPER_ADMIN` console APIs (`/api/admin/tenants`, `/api/admin/flags`).
- Prometheus `/metrics` & `/api/metrics`, Grafana dashboard, Sentry-compatible PII-scrubbed telemetry, JSON structured logging, and Terraform AWS infrastructure blueprint (`infra/terraform/`).
- Pure-Python `.xlsx` & OpenAPI 3.x detectors plus Health, Biometric, and Children's special-category DPDP rules.
- Multi-stage Dockerfiles (`web/Dockerfile`, `scanner/Dockerfile`, `scanner/Dockerfile.worker`), `docker-compose.prod.yml`, and hardened `.github/workflows/ci.yml` with Trivy & dependency audits.

### Fixed
- SQLAlchemy `shared_tables.py` metadata registration & PostgreSQL enum alignment across Prisma and Alembic.
- Celery worker per-event-loop `asyncpg` `NullPool` lifecycle preventing cross-loop `RuntimeError` across consecutive scans.
- Validated bcrypt password hash and sample data-field seeding in `web/prisma/seed.ts`.
