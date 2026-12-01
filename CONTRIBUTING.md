# Contributing to DPDP Ready

Thank you for contributing to **DPDP Ready**. Because this application handles compliance telemetry and potential personal identifiers under India's **DPDP Act, 2023**, all contributions must follow strict privacy-by-design and engineering standards.

---

## Engineering & Security Standards

1. **Scope & Modularity**: Keep changes focused on single-responsibility domain services (`web/src/lib/services/`, `scanner/app/services/`). Do not modify unrelated files.
2. **Type Safety**:
   - TypeScript must run in strict mode with zero implicit `any`.
   - Python code must maintain complete type annotations (`Mapped[...]`, Pydantic v2 schemas).
3. **Input Validation**:
   - Validate all user inputs, query parameters, and request bodies with **Zod** (Next.js) and **Pydantic v2** (`extra="forbid"`, bounded strings/arrays) in FastAPI.
   - Validate all path/UUID route parameters (`parseUuidParam` in Next.js, `uuid.UUID` in FastAPI).
4. **Multi-Tenant Isolation & RBAC**:
   - Every database query, storage object, cache key, and Celery task must scope strictly to `company_id`.
   - Enforce `requireAuthSession()` and `requireRole(...)` (`OWNER`, `ADMIN`, `MEMBER`) for privileged operations.
5. **DPDP Data Minimization**:
   - **Never** log raw personal data (Aadhaar, PAN, emails, phones, tokens) — always route logs through `safeLogger` (`web`) or `PiiRedactionFilter` (`scanner`).
   - Hash identifiers (`hash_sample_value` / `hash_identifier`), mask display values, and encrypt stored operational text/files via AES-256-GCM helpers (`crypto.ts` / `crypto.py`).
6. **UI Reliability**:
   - Include explicit loading, empty-state, and error alert states in UI components.

---

## Local Development Workflow

1. Create a feature branch from `main`:
   ```bash
   git checkout -b feat/your-change
   ```
2. Run migrations locally if you changed database schemas in **both** `web/prisma/schema.prisma` and `scanner/app/models/`:
   - Update Prisma migrations (`web/prisma/migrations/`) and Alembic migrations (`scanner/alembic/versions/`) consistently and idempotently.
3. Add or update unit, API integration, and frontend component tests for every new rule, endpoint, or flow.

---

## Pre-PR Verification Checklist

Run **all** checks before opening a Pull Request:

### Web (`web/`)
```bash
cd web
npx tsc --noEmit
pnpm lint
pnpm test
pnpm build
```

### Scanner (`scanner/`)
```bash
cd scanner
ruff check app tests
pytest -v
```

Pull requests trigger `.github/workflows/ci.yml`, which verifies TypeScript, ESLint, Vitest, Ruff, Pytest, and all three production Docker builds (`web`, `scanner`, `worker`).
