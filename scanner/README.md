# DPDP Ready - Scanner Service

High-performance Python FastAPI service for personal data discovery, compliance verification, and audit scanning aligned with India's Digital Personal Data Protection (DPDP) Act, 2023.

## Tech Stack

- **Runtime**: Python 3.11+
- **Framework**: FastAPI
- **Validation**: Pydantic v2
- **ORM & Migrations**: SQLAlchemy 2.0 (Async) + Alembic
- **Database**: PostgreSQL 16
- **Cache & Jobs**: Redis + Celery
- **Storage**: Pluggable storage abstraction (Local filesystem for MVP, AWS S3 ready)
- **Testing & Quality**: Pytest, Asyncio, Ruff, Black

## Directory Structure

```
scanner/
├── app/
│   ├── api/             # API routes & backend client
│   │   └── v1/
│   │       ├── health.py
│   │       ├── router.py
│   │       └── client.py
│   ├── core/            # Configuration, database engine, celery, errors
│   ├── models/          # SQLAlchemy ORM declarative models
│   ├── schemas/         # Pydantic v2 request/response schemas
│   ├── storage/         # Storage abstraction (Local & S3)
│   ├── workers/         # Celery async background tasks
│   └── main.py          # Application entrypoint
├── alembic/             # Database migration scripts
├── tests/               # Pytest suite
├── Dockerfile
└── requirements.txt
```

## Running Locally

1. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements-dev.txt
   ```

3. Run the development server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

4. Run tests:
   ```bash
   pytest
   ```
