# DPDP Ready — Digital Personal Data Protection Compliance Platform

**DPDP Ready** is a multi-tenant compliance readiness, PII discovery, consent & rights operations, and AI-assisted documentation platform built for India's **Digital Personal Data Protection Act, 2023 (DPDP Act)**.

---

## Architecture Overview

DPDP Ready is organized as a containerized multi-service monorepo:

| Service | Stack | Port | Responsibility |
| :--- | :--- | :--- | :--- |
| **`web`** | Next.js 14 (App Router), TypeScript strict, NextAuth.js, Prisma 5, TailwindCSS | `3000` | Multi-tenant web dashboard, RBAC, Zod-validated API routes (`/api/v1/*` & `/api/*`), encrypted file uploads, SSR/RSC UI |
| **`scanner`** | FastAPI, Python 3.11+, SQLAlchemy 2 Async, Pydantic v2, Alembic | `8000` | PII rules engine (Aadhaar, PAN, phone, email, DOB), DPDP readiness scoring, PDF/HTML/Markdown policy generation, retention & erasure APIs |
| **`worker`** | Celery 5, Redis 7 | - | Asynchronous background data-source scanning, PDF/schema extraction, and scheduled artifact retention purge jobs |
| **`db`** | PostgreSQL 16 | `5432` | Primary relational database (strict `company_id` tenant scoping + AES-256-GCM encrypted sensitive text columns) |
| **`redis`** | Redis 7 | `6379` | Celery broker/result backend and distributed sliding-window API rate limiter |

### Key Security & Privacy Controls

- **Multi-Tenant Isolation & RBAC**: Every DB query, API route, background job, and storage artifact enforces `company_id` ownership (`OWNER`, `ADMIN`, `MEMBER`), protecting admin-only endpoints (audit logs, retention purges, team management).
- **Zero Raw PII Storage**: Scanner findings store only masked previews (e.g., `XXXX XXXX 0123`) and deterministic SHA-256 `sample_value_hash` digests (`salt` / `EMAIL` hashes for correlation). Sensitive operational fields and uploaded artifacts are encrypted at rest with **AES-256-GCM** (`DPDPENC1` / `enc:v1:`).
- **Hardened File Uploads**: Strict extension allowlist (`.csv`, `.sql`, `.json`), 10 MB size ceiling, binary magic-byte & UTF-8 validation, double-extension rejection, deterministic EICAR/XSS signature scanning, optional ClamAV daemon (`CLAMAV_HOST`), random UUID storage names outside the web root, and path-traversal protection.
- **PII-Redacted JSON Logging & Telemetry**: Both Web (`safeLogger`) and Scanner/Worker (`JsonLogFormatter` + `PiiRedactionFilter`) emit structured JSON logs in production and scrub Aadhaar, PAN, phones, emails, and API keys before emitting logs or Sentry envelopes.
- **Data Retention & Secure Deletion**: Configurable retention periods (`SCAN_ARTIFACT_RETENTION_DAYS`, `AI_LOG_RETENTION_DAYS`), optional post-scan artifact deletion (`DELETE_ARTIFACTS_AFTER_SCAN`), zero-fill overwrite + `fsync` before unlinking files, and a DPDP Section 12 Data Principal erasure workflow.

---

## Quickstart (Local Development)

### Prerequisites

- **Node.js 20+** and **pnpm 9+**
- **Python 3.11+**
- **PostgreSQL 16** and **Redis 7** (or **Docker Desktop / Docker Engine 24+**)

### 1. Configure Environment Variables

```bash
cp .env.example .env
```

Update `NEXTAUTH_SECRET`, `SCANNER_API_KEY`, `DATA_ENCRYPTION_KEY`, and `SECRET_KEY` (required in production; at least 32 characters).

### 2. Run with Docker Compose (Recommended for Full Stack)

```bash
docker compose up --build -d
```

Then run initial database migrations:

```bash
docker compose exec web npx prisma migrate deploy
docker compose exec scanner alembic upgrade head
```

Open [http://localhost:3000](http://localhost:3000) for the Next.js app and [http://localhost:8000/docs](http://localhost:8000/docs) for FastAPI Swagger docs (disabled in `ENVIRONMENT=production`).

### 3. Run Services Individually (Without Docker)

#### Web App (`web/`)
```bash
cd web
pnpm install
pnpm exec prisma generate
pnpm exec prisma migrate deploy
pnpm dev
```

#### Scanner API & Celery Worker (`scanner/`)
```bash
cd scanner
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
# In a second terminal:
celery -A app.core.celery_app worker --loglevel=info
```

---

## Environment Variables Reference

| Variable | Service(s) | Required (Prod) | Default / Description |
| :--- | :--- | :--- | :--- |
| `NODE_ENV` | Web | Yes | `development` \| `test` \| `production` |
| `ENVIRONMENT` | Scanner, Worker | Yes | `development` \| `staging` \| `production` \| `test` |
| `DATABASE_URL` | All | Yes | PostgreSQL connection URI (`postgresql://` for Prisma, `postgresql+asyncpg://` for Scanner) |
| `SYNC_DATABASE_URL` | Scanner, Worker | Yes | `postgresql+psycopg2://...` used by Alembic migrations |
| `DB_POOL_SIZE` | All | No | `10` (PostgreSQL pool size per process) |
| `DB_MAX_OVERFLOW` | Scanner, Worker | No | `20` (SQLAlchemy burst connections) |
| `DB_POOL_TIMEOUT` | All | No | `30` seconds |
| `DB_POOL_RECYCLE` | Scanner, Worker | No | `1800` seconds |
| `REDIS_URL` | All | Yes | `redis://...` broker & rate-limiter store |
| `CELERY_BROKER_URL` | Scanner, Worker | Yes | Redis URL for Celery task queue |
| `CELERY_RESULT_BACKEND` | Scanner, Worker | Yes | Redis DB URL for Celery task results |
| `NEXTAUTH_URL` | Web | Yes | Public canonical URL of the Next.js app (e.g., `https://app.example.com`) |
| `NEXTAUTH_SECRET` | Web | Yes | Min 32-char random secret for signing JWT sessions |
| `SECRET_KEY` | Scanner, Worker | Yes | Min 32-char random secret |
| `SCANNER_API_KEY` | All | Yes | Min 24-char shared service key (`X-Scanner-Api-Key`) |
| `DATA_ENCRYPTION_KEY` | All | Yes | Min 24-char secret deriving AES-256-GCM encryption keys |
| `SCANNER_INTERNAL_API_URL` | Web | Yes | Server-to-server Scanner URL (e.g., `http://scanner:8000/api/v1`) |
| `NEXT_PUBLIC_SCANNER_API_URL` | Web | Yes | Public API URL fallback |
| `CORS_ORIGINS` | Scanner | Yes | Explicit JSON array or comma-separated allowed origins (wildcard `*` rejected) |
| `STORAGE_BACKEND` | Scanner, Worker, Web | Yes | `local` \| `s3` |
| `LOCAL_STORAGE_PATH` | All | No | `./data/storage` (or `/app/data/storage` in container) |
| `AWS_S3_BUCKET_NAME` | Scanner, Worker | If `s3` | Private encrypted S3 bucket for scan artifacts |
| `CLAMAV_HOST` / `CLAMAV_PORT` | Web | No | Optional ClamAV daemon host and port (`3310`) |
| `SCAN_ARTIFACT_RETENTION_DAYS` | Scanner, Worker | No | `30` days before scheduled artifact purge |
| `AI_LOG_RETENTION_DAYS` | Scanner, Worker | No | `90` days before scheduled AI log purge |
| `DELETE_ARTIFACTS_AFTER_SCAN` | Scanner, Worker | No | `true` recommended in prod to erase raw upload immediately post-scan |
| `LOG_FORMAT` | All | No | `auto` (`json` in production/staging, `text` in dev) |
| `LOG_LEVEL` | Scanner, Worker | No | `INFO` |
| `SENTRY_DSN` | All | No | Sentry DSN for server/worker exception capture (PII scrubbed) |
| `NEXT_PUBLIC_SENTRY_DSN` | Web | No | Sentry client-safe DSN |
| `SENTRY_ENVIRONMENT` | All | No | Environment tag (e.g., `production`) |
| `SENTRY_TRACES_SAMPLE_RATE` | All | No | `0.0` to `1.0` |
| `AI_ENABLED` / `AI_API_KEY` | Scanner | No | Controlled AI assistant configuration |

---

## Testing & Code Quality

### Frontend & Next.js APIs (`web/`)
```bash
cd web
npx tsc --noEmit     # Strict TypeScript check
pnpm lint            # ESLint
pnpm test            # Vitest unit, API security & component flow tests
pnpm build           # Production Next.js build verification
```

### Scanner & Compliance Engine (`scanner/`)
```bash
cd scanner
ruff check app tests # Python linting
pytest -v            # Pytest rule engine, API security & retention tests
```

---

## Production Deployment & Enterprise Documentation

Production deployment artifacts and enterprise runbooks live in:
- [`docker-compose.prod.yml`](./docker-compose.prod.yml) — Hardened multi-container production topology
- [`web/Dockerfile`](./web/Dockerfile) — Multi-stage Next.js standalone image with non-root user & healthcheck
- [`scanner/Dockerfile`](./scanner/Dockerfile) — Multi-stage FastAPI scanner image with non-root user & healthcheck
- [`scanner/Dockerfile.worker`](./scanner/Dockerfile.worker) — Multi-stage Celery worker image with ping healthcheck
- [`infra/terraform/`](./infra/terraform/main.tf) — Terraform AWS VPC, KMS S3, and ECS cluster blueprint
- [`ops/prometheus/prometheus.yml`](./ops/prometheus/prometheus.yml) & [`ops/grafana/dashboards/dpdp-ready-overview.json`](./ops/grafana/dashboards/dpdp-ready-overview.json) — Observability configs
- [`.github/workflows/ci.yml`](./.github/workflows/ci.yml) — CI checks, Trivy/dependency scans, Docker builds (manual approval required for release)
- **Architecture & Security**: [`docs/architecture.md`](./docs/architecture.md), [`SECURITY.md`](./SECURITY.md), [`docs/PRIVACY.md`](./docs/PRIVACY.md), [`docs/SECURITY_QUESTIONNAIRE.md`](./docs/SECURITY_QUESTIONNAIRE.md)
- **Operations & Deployment**: [`docs/deployment.md`](./docs/deployment.md), [`docs/deployment-checklist.md`](./docs/deployment-checklist.md), [`docs/OPERATIONS.md`](./docs/OPERATIONS.md), [`docs/RUNBOOK.md`](./docs/RUNBOOK.md)
- **Enterprise SaaS & Trident Commercial**: [`docs/api.md`](./docs/api.md), [`docs/INTEGRATIONS.md`](./docs/INTEGRATIONS.md), [`docs/BILLING.md`](./docs/BILLING.md), [`docs/ONBOARDING.md`](./docs/ONBOARDING.md), [`docs/CLIENT_ONBOARDING_CHECKLIST.md`](./docs/CLIENT_ONBOARDING_CHECKLIST.md), [`docs/DPA_TEMPLATE.md`](./docs/DPA_TEMPLATE.md), [`docs/SUBPROCESSORS.md`](./docs/SUBPROCESSORS.md), [`docs/TRIDENT_SALES_ONEPAGER.md`](./docs/TRIDENT_SALES_ONEPAGER.md), [`docs/IMPLEMENTATION_PLAN_TEMPLATE.md`](./docs/IMPLEMENTATION_PLAN_TEMPLATE.md), [`docs/SUPPORT_AND_SLA.md`](./docs/SUPPORT_AND_SLA.md), [`CHANGELOG.md`](./CHANGELOG.md), [`CONTRIBUTING.md`](./CONTRIBUTING.md)

### Legal Disclaimer & Roadmap
> **Disclaimer:** DPDP Ready provides compliance-readiness tooling, discovery, and draft documentation for internal review. It does not constitute legal advice or guarantee compliance/certification (DPDP, SOC 2, or ISO 27001).

- **Roadmap**: SAML 2.0 IdP-initiated assertion consumer, Temporal workflow runner adapter, TimescaleDB scan-trend partitioning, and automated external audit evidence bundles.
- **License**: Proprietary — Trident Solutions Enterprise SaaS Foundation.
