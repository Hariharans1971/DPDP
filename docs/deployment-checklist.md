# Production Deployment Checklist — DPDP Ready

Complete and sign off every item before promoting a build to production. **Never deploy automatically without manual approval.**

---

## 1. Secrets & Environment Validation

- [ ] `NODE_ENV=production` (`web`) and `ENVIRONMENT=production` (`scanner`, `worker`) set.
- [ ] `NEXTAUTH_SECRET` (>= 32 random bytes, rotated independently of dev).
- [ ] `SECRET_KEY` (>= 32 random bytes, rotated independently of dev).
- [ ] `SCANNER_API_KEY` (>= 24 random bytes, identical across `web`, `scanner`, `worker`).
- [ ] `DATA_ENCRYPTION_KEY` (>= 24 random bytes, identical across `web`, `scanner`, `worker`, backed up securely in secret manager).
- [ ] `NEXTAUTH_URL` uses `https://` matching the canonical production domain.
- [ ] `CORS_ORIGINS` explicitly lists only production origin(s); zero `*` wildcards.
- [ ] `REDIS_PASSWORD` set and Redis is unreachable from the public internet.
- [ ] Swagger/OpenAPI docs verified disabled in production (`ENVIRONMENT=production`).

## 2. Database, Pooling & Migrations

- [ ] PostgreSQL 16 automated backups & Point-in-Time Recovery (PITR) enabled and tested.
- [ ] Pre-deployment database snapshot taken before running migrations.
- [ ] Connection pool bounds verified (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`) against PostgreSQL `max_connections`.
- [ ] `prisma migrate deploy` succeeded cleanly (`web-migrate` / pre-deploy step).
- [ ] `alembic upgrade head` succeeded cleanly (`scanner` / pre-deploy step).

## 3. Storage, Retention & Security Hardening

- [ ] `STORAGE_BACKEND=s3` configured for multi-container platforms with S3 Block Public Access + SSE-AES256/KMS enabled (or encrypted persistent volume for single-VPS).
- [ ] `DELETE_ARTIFACTS_AFTER_SCAN=true` and `SCAN_ARTIFACT_RETENTION_DAYS` / `AI_LOG_RETENTION_DAYS` aligned with organizational retention policy.
- [ ] Optional `CLAMAV_HOST` / `CLAMAV_PORT` configured if centralized AV scanning daemon is deployed.
- [ ] Public ingress terminates TLS 1.2+ (`HSTS` enabled); only `web` (`3000`) is internet-facing while `scanner`, `worker`, `db`, and `redis` stay on private networks.

## 4. Observability & Error Tracking

- [ ] `LOG_FORMAT=json` active across `web`, `scanner`, and `worker`.
- [ ] `SENTRY_DSN` (and `NEXT_PUBLIC_SENTRY_DSN`, `SENTRY_ENVIRONMENT`, `SENTRY_RELEASE`) configured and verified to drop raw PII via scrubbing hooks.
- [ ] Health checks returning HTTP 200:
  - Web: `GET /api/health`
  - Scanner: `GET /health`
  - Worker: `celery -A app.core.celery_app inspect ping`

## 5. CI Verification & Manual Release Gate

- [ ] GitHub Actions CI (`.github/workflows/ci.yml`) passed on exact release commit:
  - [ ] TypeScript type check (`npx tsc --noEmit`)
  - [ ] ESLint (`pnpm run lint`)
  - [ ] Frontend Vitest suite (`pnpm test`)
  - [ ] Production Next.js build (`pnpm run build`)
  - [ ] Python Ruff lint (`ruff check app tests`)
  - [ ] Python Pytest suite (`pytest -v`)
  - [ ] Docker image builds (`web/Dockerfile`, `scanner/Dockerfile`, `scanner/Dockerfile.worker`)
- [ ] Manual production approval granted by release owner before pushing images / applying release.

## 6. Post-Deploy Smoke Checks & Rollback Readiness

- [ ] Sign-in, organization creation, and tenant isolation verified with a non-privileged smoke account.
- [ ] Sample CSV upload triggers scan job, stores `DPDPENC1` encrypted file or deletes artifact cleanly, and logs show JSON format without raw PII.
- [ ] Previous container image tags and DB snapshot ID recorded for rapid rollback.
