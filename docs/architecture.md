# DPDP Ready - System Architecture

## High-Level Architecture Overview

DPDP Ready is designed as a cloud-native, modular monorepo tailored for compliance with India's **Digital Personal Data Protection (DPDP) Act, 2023**. The system decouples the user-facing compliance portal (Next.js) from the asynchronous data discovery and audit engine (FastAPI + Celery).

```mermaid
flowchart TD
    subgraph ClientLayer["Client & Web Tier"]
        Browser["User Browser"] --> WebApp["Next.js 14 Web App<br/>(App Router, TypeScript Strict, Tailwind)"]
        NextAuth["NextAuth.js<br/>(Credentials + Google OAuth)"] --- WebApp
    end

    subgraph ApiLayer["Scanning & Processing Engine"]
        WebApp -- "Frontend API Client<br/>HTTP REST" --> FastApi["FastAPI Scanner Service<br/>(Pydantic v2, Python 3.11+)"]
        Worker["Celery Worker<br/>(Background Data Scanning)"]
        BackendClient["Python API Client<br/>(Internal Services)"] -.-> FastApi
    end

    subgraph DataLayer["Persistence & Queue Infrastructure"]
        FastApi -- "SQLAlchemy 2.0 (Async)" --> Postgres[("PostgreSQL 16<br/>Audit & Identity Tables")]
        FastApi -- "Async I/O" --> Storage["Storage Abstraction Layer<br/>(Local Storage / AWS S3)"]
        FastApi -- "Job Enqueue" --> Redis[("Redis 7<br/>Broker & Cache")]
        Redis -- "Task Execution" --> Worker
        Worker -- "Audit Logs" --> Postgres
        Worker -- "Artifact Storage" --> Storage
    end
```

---

## Core Components

### 1. Web Application (`/web`)
- **Next.js 14 App Router**: Implements server-side rendering, layout nesting, and protected route wrappers.
- **TypeScript Strict Mode**: Enforces strict typing with zero implicit `any`.
- **shadcn/ui & Tailwind CSS**: Accessible, responsive enterprise UI components.
- **NextAuth.js**: Authentication supporting Email/Password and Google OAuth, with JWT session caching.
- **Separate Frontend API Client**: Dedicated HTTP client wrapper (`src/lib/api-client.ts`) for resilient communication with backend services.

### 2. Scanner Microservice (`/scanner`)
- **FastAPI**: Asynchronous Python REST API providing `/health` and data governance endpoints.
- **Pydantic v2**: High-performance data parsing and schema validation with strict serialization.
- **SQLAlchemy 2.0 Async**: Non-blocking database session management with connection pooling.
- **Alembic**: Database schema migrations supporting versioned rollbacks and online executions.
- **Separate Backend API Client**: `ScannerApiClient` (`app/api/v1/client.py`) allowing internal CLI tools and worker scripts to interact with the API independently.

### 3. Background Processing & Cache
- **Celery**: Distributed task queue for executing heavy data scans without blocking web requests.
- **Redis 7**: High-speed message broker for Celery and caching layer for rate limiting and status checks.

### 4. Pluggable Storage Abstraction
- Unified `StorageService` interface defining `save_file`, `get_file`, `delete_file`, and `get_url`.
- **LocalStorageService**: Filesystem-backed storage for MVP development and offline testing.
- **S3StorageService**: AWS S3 compatible storage ready for cloud deployment.
- Dynamic factory (`get_storage_service()`) determined by `STORAGE_BACKEND` environment variable.
