# DPDP Ready - API Documentation

The FastAPI Scanner service exposes versioned REST endpoints under `/api/v1` (Swagger/ReDoc enabled only outside `production` at `/docs` and `/redoc`), and the Next.js server exposes version-aliased `/api/v1/*` routes backed by NextAuth JWT authentication.

---

## Versioning, Security & Headers

- **API Versioning**: All Web (`/api/v1/*` -> `/api/*`) and Scanner (`/api/v1/*`) responses include `X-API-Version: 1`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Cache-Control: no-store`.
- **Internal Service Auth (Scanner)**: Every `/api/v1/*` Scanner endpoint requires `X-Scanner-Api-Key` matching `SCANNER_API_KEY`.
- **Tenant Isolation & RBAC**: Every company-scoped request validates `X-Company-Id` against the target `company_id` path parameter (`403` on mismatch), and admin-only routes (`/audit-logs`, `/retention/purge`, `/data-principals/erase`, `/team/*`, `/company`) validate `OWNER` / `ADMIN` permissions.
- **Rate Limits & Payload Caps**: Sliding-window rate limiting (`429 Retry-After`) protects NextAuth credentials login, registration, file uploads, and scanner triggers. Request body size caps return `413` above thresholds (1 MB JSON default, 10 MB uploads, 15 MB scanner `/run` payloads).

---

## Core Health & Governance Endpoints

### 1. Scanner Health Check
- **Method**: `GET`
- **Paths**: `/health`, `/api/v1/health` (unauthenticated probe for container/ALB healthchecks)
- **Response (`200` / `503`)**: Reports operational status of PostgreSQL, Redis, and storage backend (`local` or `s3`).

### 2. Web Health Check
- **Method**: `GET`
- **Paths**: `/api/health`, `/api/v1/health` (unauthenticated probe for container/ALB healthchecks)
- **Response (`200` / `503`)**: Verifies runtime startup env validation and PostgreSQL connectivity.

### 3. Retention Purge & DPDP Section 12 Data Principal Erasure
- `POST /api/retention/purge` (Web, `OWNER`/`ADMIN`) & `POST /api/v1/companies/{company_id}/retention/purge` (Scanner, `OWNER`/`ADMIN`): Securely purges expired scan artifacts (zero-fill overwrite + `fsync` + delete) and expired AI interaction logs.
- `POST /api/data-principals/erase` (Web, `OWNER`/`ADMIN`) & `POST /api/v1/companies/{company_id}/data-principals/erase` (Scanner, `OWNER`/`ADMIN`): Anonymizes matching consent and DSR records by hashed contact identifier (`sha256`), marks erasure requests `COMPLETED`, and writes a compliance audit entry.

---

## API Clients

### Frontend / Server Client (`web/src/lib/api-client.ts`)
Server routes forward authenticated tenant and role headers (`X-Scanner-Api-Key`, `X-Company-Id`, `X-User-Role`) to `SCANNER_INTERNAL_API_URL`.

### Backend Client (`scanner/app/api/v1/client.py`)
Supports optional `api_key`, `company_id`, and `user_role` parameters for typed inter-service calls.
