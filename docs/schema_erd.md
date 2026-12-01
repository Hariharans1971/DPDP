# DPDP Ready - Core Database Schema & Entity Relationship Diagram (ERD)

## Architecture & Shared Database Ownership

Both the **Next.js Web Application** and the **FastAPI Scanner Microservice** connect to the same PostgreSQL 16 database (`dpdp_ready`). To maintain strict single-responsibility boundaries and eliminate table ownership collisions:

- **Web Domain (Prisma)** owns tenant accounts, authentication, governance documents, and remediation tasks.
- **Scanner Domain (SQLAlchemy & Alembic)** owns discovery targets, discovered data fields, compliance findings, and asynchronous scan jobs.

---

## Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    %% ==========================================
    %% Web Domain Entities (Managed by Prisma)
    %% ==========================================
    Company ||--o{ User : "employs"
    Company ||--o{ ComplianceTask : "assigns"
    Company ||--o{ Document : "maintains"
    User ||--o{ ComplianceTask : "owns"
    User ||--o{ Document : "authors"

    %% ==========================================
    %% Scanner Domain Entities (Managed by Alembic)
    %% ==========================================
    Company ||--o{ DataSource : "configures"
    Company ||--o{ Finding : "incurs"
    Company ||--o{ ScanJob : "runs"
    User ||--o{ DataSource : "registers"
    DataSource ||--o{ DataField : "contains"
    DataSource ||--o{ Finding : "triggers"
    DataSource ||--o{ ScanJob : "executes"
    Finding ||--o{ ComplianceTask : "remediated_by"

    Company {
        uuid id PK
        string name
        string industry
        string website
        string country "Default: 'IN'"
        string state
        float dpdp_readiness_score
        timestamp created_at
        timestamp updated_at
    }

    User {
        uuid id PK
        uuid company_id FK
        string name
        string email UK
        string password_hash
        enum role "OWNER, ADMIN, MEMBER"
        timestamp created_at
        timestamp updated_at
    }

    ComplianceTask {
        uuid id PK
        uuid company_id FK
        uuid finding_id FK "Cross-boundary link to Finding"
        uuid owner_id FK
        string title
        text description
        enum status "TODO, IN_PROGRESS, DONE, BLOCKED"
        enum priority "LOW, MEDIUM, HIGH, CRITICAL"
        timestamp due_date
        timestamp created_at
        timestamp updated_at
    }

    Document {
        uuid id PK
        uuid company_id FK
        uuid created_by FK
        enum type "PRIVACY_NOTICE, CONSENT_TEXT, RETENTION_POLICY, BREACH_RESPONSE_CHECKLIST, DATA_PROCESSING_REGISTER"
        enum language "EN, TA"
        string title
        text content
        enum status "DRAFT, REVIEW, APPROVED"
        timestamp created_at
        timestamp updated_at
    }

    DataSource {
        uuid id PK
        uuid company_id FK
        uuid created_by FK
        string name
        enum type "WEBSITE_FORM, DATABASE_SCHEMA, CSV_FILE, APPLICATION, API, MANUAL_ENTRY"
        enum status "PENDING, SCANNING, COMPLETED, FAILED"
        string file_url
        timestamp created_at
        timestamp updated_at
    }

    DataField {
        uuid id PK
        uuid data_source_id FK
        string field_name
        string detected_data_type "e.g. AADHAAR, PAN, EMAIL, PHONE"
        enum sensitivity "LOW, MEDIUM, HIGH, CRITICAL"
        string sample_value_hash "SHA-256 (Rule 8: Zero raw PII samples)"
        string location
        string purpose
        string lawful_basis
        string retention_period
        boolean is_encrypted
        boolean is_required
        timestamp created_at
        timestamp updated_at
    }

    Finding {
        uuid id PK
        uuid company_id FK
        uuid data_source_id FK
        enum category "CONSENT, RETENTION, ACCESS_CONTROL, PRIVACY_NOTICE, BREACH_RESPONSE, DATA_SUBJECT_REQUEST, THIRD_PARTY_PROCESSING"
        enum severity "LOW, MEDIUM, HIGH, CRITICAL"
        string title
        text description
        text recommendation
        enum status "OPEN, IN_PROGRESS, RESOLVED, ACCEPTED_RISK"
        timestamp due_date
        timestamp created_at
        timestamp updated_at
    }

    ScanJob {
        uuid id PK
        uuid company_id FK
        uuid data_source_id FK
        enum status "QUEUED, RUNNING, COMPLETED, FAILED"
        timestamp started_at
        timestamp completed_at
        text error_message
        jsonb result_summary
        timestamp created_at
        timestamp updated_at
    }
```

---

## Migration & Seeding Commands

### 1. Web Application (Prisma)
From `web/`:
```bash
# Generate Prisma Client
pnpm exec prisma generate

# Apply migrations in production/staging
pnpm exec prisma migrate deploy

# Seed demo company and admin user
pnpm db:seed
```

### 2. Scanner Service (SQLAlchemy / Alembic)
From `scanner/`:
```bash
# Run Alembic migrations to create scanner tables
alembic upgrade head

# Seed scanner demonstration records (Data source, PII fields, findings, scan job)
python -m app.core.seed
```
