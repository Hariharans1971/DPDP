# Incident & Operations Runbook — DPDP Ready

## 1. Celery Worker Backlog / Scans Stuck in `QUEUED`
1. Check worker health: `docker compose ps` and `docker compose logs --tail=100 worker`.
2. Verify Redis connectivity: `docker compose exec redis redis-cli ping`.
3. Verify shared storage mount (`scanner_storage`) or S3 credentials (`AWS_S3_BUCKET_NAME`) so `worker` can read files written by `web`.
4. Scale worker concurrency if CPU-bound (`--concurrency=4`).

## 2. Database Pool Exhaustion (`QueuePool limit overflow`)
1. Check active connections in PostgreSQL: `SELECT count(*), state FROM pg_stat_activity GROUP BY state;`.
2. Tune `DB_POOL_SIZE` and `DB_MAX_OVERFLOW` (`scanner`) and `DB_POOL_SIZE` / `DB_POOL_TIMEOUT` (`web`) so `(web + scanner + worker) * pool_size < Postgres max_connections`.

## 3. Failed Deployment / Bad Schema Migration Rollback
1. Restore pre-release PostgreSQL snapshot (`pg_restore` / RDS PITR) before reverting application containers.
2. Re-deploy previous known-good immutable container image tag (`dpdp-ready-web:<prev_sha>`, `dpdp-ready-scanner:<prev_sha>`, `dpdp-ready-worker:<prev_sha>`).
3. Verify `/api/health` and `/health` return HTTP 200.

## 4. Suspected Security Incident or Cross-Tenant Alert
1. Immediately suspend affected tenant or revoke compromised API keys (`PATCH /api/admin/tenants` or `DELETE /api/api-keys`).
2. Rotate `SCANNER_API_KEY` and `NEXTAUTH_SECRET` (note: keep previous `DATA_ENCRYPTION_KEY` until encrypted artifacts/fields are re-encrypted or purged).
3. Export `compliance_audit_logs` and preserve JSON logs for forensic review.
