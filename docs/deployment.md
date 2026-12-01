# DPDP Ready — Production Deployment & Operations Guide

This guide covers containerized production architecture, PostgreSQL backup & disaster recovery, and deployment workflows for **Railway**, **Render**, **AWS**, and **VPS**.

---

## 1. Production Architecture (`docker-compose.prod.yml`)

DPDP Ready deploys five core workloads in an isolated private network (`dpdp_internal`), exposing **only** the Next.js web application (`3000`, behind TLS reverse proxy / load balancer):

1. **`db`** (`postgres:16-alpine`): Internal-only PostgreSQL 16 with healthchecks and persistent storage.
2. **`redis`** (`redis:7-alpine`): Password-authenticated (`--requirepass`) Redis 7 with AOF persistence for Celery and API rate limiting.
3. **`web-migrate`** (one-shot): Executes `prisma migrate deploy` safely once PostgreSQL is healthy, before backend/frontend boot.
4. **`scanner`** (`scanner/Dockerfile`): Multi-stage Python 3.11 FastAPI container (`non-root` `scanner` user), validates env at startup, runs `alembic upgrade head`, serves JSON logs, runs with configurable Uvicorn workers and SQLAlchemy connection pooling, and exposes `/health`.
5. **`worker`** (`scanner/Dockerfile.worker`): Multi-stage Python 3.11 Celery worker (`non-root` `worker` user), processes background PII scans and scheduled retention purges, and exposes a Celery `inspect ping` healthcheck.
6. **`web`** (`web/Dockerfile`): Multi-stage Node 20 Alpine Next.js standalone image (`non-root` `nextjs` user), validates env via `src/instrumentation.ts`, runs pooled Prisma queries, exposes `/api/health`.

> **Shared Storage Note**: In multi-instance or PaaS deployments (Railway/Render/AWS ECS), set `STORAGE_BACKEND=s3` so `web`, `scanner`, and `worker` share encrypted scan artifacts via a private encrypted S3 bucket instead of container-local disk.

### Running with `docker-compose.prod.yml`

```bash
# 1. Create production .env from template and populate strong secrets (>= 32 chars)
cp .env.example .env

# 2. Validate compose configuration
docker compose -f docker-compose.prod.yml config

# 3. Build and launch stack safely (runs web-migrate -> scanner alembic -> worker & web)
docker compose -f docker-compose.prod.yml up --build -d

# 4. Verify all services report healthy
docker compose -f docker-compose.prod.yml ps
```

---

## 2. Database Migration Strategy

Migrations always execute safely **before** application traffic shifts:

1. **Prisma first**: `prisma migrate deploy` (creates core `companies`, `users`, `compliance_tasks`, `documents` tables idempotently).
2. **Alembic second**: `alembic upgrade head` (creates `data_sources`, `data_fields`, `findings`, `scan_jobs`, `consent_records`, `data_subject_requests`, `breach_incidents`, `compliance_audit_logs`, `notification_records`, `ai_interaction_logs`, and encrypted column widths).
3. Both standalone container entrypoints (`web/docker-entrypoint.sh` and `scanner/docker-entrypoint.sh`) support `RUN_DB_MIGRATIONS=true|false` so PaaS single-container releases can run migrations automatically on startup, while multi-replica deployments can set `RUN_DB_MIGRATIONS=false` on app replicas and run a dedicated pre-deploy migration task.

---

## 3. PostgreSQL Backup & Disaster Recovery Strategy

### Backup Policy (Recommended Production Baseline)

| Layer | Cadence | Retention | Mechanism |
| :--- | :--- | :--- | :--- |
| **Continuous WAL Archiving (PITR)** | Continuous (< 5 min RPO) | 7–30 days | Managed RDS/Cloud SQL WAL archiving or `pgBackRest` / `wal-g` to encrypted S3 (`AES-256` / KMS) |
| **Automated Daily Logical Dump** | Daily at 02:00 UTC | 35 days | `pg_dump --format=custom --compress=9` encrypted at rest with GPG/KMS |
| **Pre-Release Migration Snapshot** | Before every schema migration | 14 days | Managed DB snapshot or `pg_dump` prior to `prisma migrate deploy` / `alembic upgrade head` |

### Manual Encrypted Backup (Self-Hosted / VPS)

```bash
BACKUP_FILE="dpdp_ready_$(date -u +%Y%m%dT%H%M%SZ).dump"
docker compose -f docker-compose.prod.yml exec -T db \
  pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner > "$BACKUP_FILE"

# Encrypt backup artifact before off-site S3 upload (DPDP data protection)
gpg --batch --yes --symmetric --cipher-algo AES256 --passphrase-file /etc/dpdp/backup.key "$BACKUP_FILE"
rm -P "$BACKUP_FILE" 2>/dev/null || shred -u "$BACKUP_FILE"
```

### Restore & Verification Procedure (Quarterly Drill)

```bash
gpg --decrypt --batch --passphrase-file /etc/dpdp/backup.key "${BACKUP_FILE}.gpg" > restore.dump
pg_restore --clean --if-exists --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB" restore.dump
shred -u restore.dump
```

Always test restores quarterly into a staging database and verify `SELECT COUNT(*) FROM companies;`, `alembic current`, and `prisma migrate status`.

---

## 4. Cloud & Platform Deployment Guides

### Option A: Railway

1. Create a Railway project with **PostgreSQL**, **Redis**, and three services from this repository:
   - **`web`**: Root Directory `web`, Dockerfile Path `Dockerfile`, Healthcheck `/api/health`, `RUN_DB_MIGRATIONS=true`
   - **`scanner`**: Root Directory `scanner`, Dockerfile Path `Dockerfile`, Healthcheck `/health`, `RUN_DB_MIGRATIONS=true`
   - **`worker`**: Root Directory `scanner`, Dockerfile Path `Dockerfile.worker`, `RUN_DB_MIGRATIONS=false`
2. Configure shared secrets (`NEXTAUTH_SECRET`, `SECRET_KEY`, `SCANNER_API_KEY`, `DATA_ENCRYPTION_KEY`), `STORAGE_BACKEND=s3`, and private networking (`SCANNER_INTERNAL_API_URL=http://scanner.railway.internal:8000/api/v1`).
3. Ensure `web` starts/migrates first (or trigger `prisma migrate deploy` in Railway's pre-deploy command for `web`), followed by `scanner` (`alembic upgrade head`).

### Option B: Render

1. Provision **Render PostgreSQL** (enable PITR backups) and **Render Key Value / Redis**.
2. Create three **Docker Web/Background Services**:
   - **Web Service (`dpdp-web`)**: Context `./web`, Dockerfile `./web/Dockerfile`, Pre-Deploy Command `npx prisma migrate deploy`, `RUN_DB_MIGRATIONS=false`, Health Check `/api/health`.
   - **Private Service (`dpdp-scanner`)**: Context `./scanner`, Dockerfile `./scanner/Dockerfile`, Pre-Deploy Command `alembic upgrade head`, `RUN_DB_MIGRATIONS=false`, Health Check `/health`.
   - **Background Worker (`dpdp-worker`)**: Context `./scanner`, Dockerfile `./scanner/Dockerfile.worker`.
3. Attach Render's secret environment group with matching `SCANNER_API_KEY`, `DATA_ENCRYPTION_KEY`, `STORAGE_BACKEND=s3`, and `LOG_FORMAT=json`.

### Option C: AWS (ECS Fargate + RDS + ElastiCache + S3 + ALB)

1. **Data Layer**:
   - **RDS PostgreSQL 16** (Multi-AZ, automated backups >= 14 days, KMS encryption, private subnets).
   - **ElastiCache Redis 7** (TLS/AUTH enabled, private subnets).
   - **Amazon S3** bucket (`dpdp-ready-artifacts-prod`) with Block Public Access, SSE-KMS/SSE-S3 encryption, and lifecycle expiry rule matching `SCAN_ARTIFACT_RETENTION_DAYS`.
2. **Container Registry & Secrets**:
   - Push `dpdp-ready-web`, `dpdp-ready-scanner`, and `dpdp-ready-worker` images built from CI to **Amazon ECR**.
   - Store secrets in **AWS Secrets Manager** (`NEXTAUTH_SECRET`, `SECRET_KEY`, `SCANNER_API_KEY`, `DATA_ENCRYPTION_KEY`, DB credentials).
3. **ECS Fargate Services**:
   - Run one-off ECS Task for `prisma migrate deploy`, then `alembic upgrade head` before rolling new task revisions.
   - Terminate TLS at an **Application Load Balancer (ALB)** forwarding HTTPS `443 -> web:3000` (healthcheck `/api/health`); keep `scanner:8000` on an internal Cloud Map DNS (`http://scanner.dpdp.local:8000/api/v1`) unreachable from the public internet.
   - Ship container stdout JSON logs to **CloudWatch Logs** and configure alarms on 5xx spikes and Sentry issues.

### Option D: Single VPS (Ubuntu 24.04 + Docker + Caddy/Nginx TLS)

1. Harden server firewall (`ufw allow 22,80,443/tcp; ufw enable`), install Docker Engine + Compose v2.
2. Clone repo and configure `/opt/dpdp-ready/.env` with `chmod 600 .env`.
3. Put **Caddy** (automatic Let's Encrypt HTTPS) in front of `127.0.0.1:3000`:
   ```caddyfile
   compliance.example.com {
     reverse_proxy 127.0.0.1:3000
     header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload"
   }
   ```
4. Set `WEB_PORT=127.0.0.1:3000` in `.env` so port `3000` is never exposed directly without TLS.
5. Start with `docker compose -f docker-compose.prod.yml up -d --build` and schedule daily cron jobs for encrypted `pg_dump` backups and `POST /api/v1/companies/.../retention/purge` (or Celery Beat retention purge).
