import hashlib
import logging
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.scans import get_scanner_service
from app.core.config import get_settings
from app.main import app
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import DataSourceStatus, DataSourceType, ScanJobStatus
from app.models.scan_job import ScanJob
from app.services.scanner_service import ScannerService
from app.storage.local import LocalStorageService

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@dataclass
class _InMemoryDBState:
    scan_jobs: dict[uuid.UUID, ScanJob] = field(default_factory=dict)
    data_sources: dict[uuid.UUID, DataSource] = field(default_factory=dict)
    data_fields: list[DataField] = field(default_factory=list)


class _ScalarResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> Any:
        return self._items[0] if self._items else None

    def scalars(self) -> "_ScalarResult":
        return self

    def all(self) -> list[Any]:
        return list(self._items)


class _FakeAsyncSession:
    """Minimal in-memory AsyncSession exercising real ScannerService SQLAlchemy queries."""

    def __init__(self, state: _InMemoryDBState) -> None:
        self.state = state
        self._pending_adds: list[Any] = []
        self._pending_deletes: list[uuid.UUID] = []

    def add(self, obj: Any) -> None:
        self._pending_adds.append(obj)

    def add_all(self, objs: list[Any]) -> None:
        for obj in objs:
            if getattr(obj, "id", None) is None:
                obj.id = uuid.uuid4()
            self._pending_adds.append(obj)

    async def flush(self) -> None:
        if self._pending_deletes:
            delete_ids = set(self._pending_deletes)
            self.state.data_fields = [
                df for df in self.state.data_fields if df.data_source_id not in delete_ids
            ]
            self._pending_deletes.clear()

        for obj in self._pending_adds:
            if isinstance(obj, DataField) and obj not in self.state.data_fields:
                self.state.data_fields.append(obj)
        self._pending_adds.clear()

    async def commit(self) -> None:
        await self.flush()

    async def rollback(self) -> None:
        self._pending_adds.clear()
        self._pending_deletes.clear()

    async def execute(self, stmt: Any) -> _ScalarResult:
        # Handle delete(DataField)
        if getattr(stmt, "is_delete", False):
            target_ds_id = self._extract_where_value(stmt, "data_source_id")
            if target_ds_id is not None:
                self._pending_deletes.append(target_ds_id)
            return _ScalarResult([])

        # Handle select(...)
        entity = stmt.column_descriptions[0]["entity"]
        if entity is ScanJob:
            job_id = self._extract_where_value(stmt, "id")
            company_id = self._extract_where_value(stmt, "company_id")
            matches = [
                j
                for j in self.state.scan_jobs.values()
                if (job_id is None or j.id == job_id)
                and (company_id is None or j.company_id == company_id)
            ]
            return _ScalarResult(matches)

        if entity is DataSource:
            ds_id = self._extract_where_value(stmt, "id")
            company_id = self._extract_where_value(stmt, "company_id")
            matches = [
                ds
                for ds in self.state.data_sources.values()
                if (ds_id is None or ds.id == ds_id)
                and (company_id is None or ds.company_id == company_id)
            ]
            return _ScalarResult(matches)

        if entity is DataField:
            ds_id = self._extract_where_value(stmt, "data_source_id")
            matches = [
                df
                for df in self.state.data_fields
                if ds_id is None or df.data_source_id == ds_id
            ]
            return _ScalarResult(matches)

        return _ScalarResult([])

    @staticmethod
    def _extract_where_value(stmt: Any, column_name: str) -> Any:
        for criterion in getattr(stmt, "_where_criteria", ()):
            left = getattr(criterion, "left", None)
            right = getattr(criterion, "right", None)
            if getattr(left, "key", None) == column_name:
                return getattr(right, "value", None)
        return None


@pytest.fixture
def scan_test_env(tmp_path):
    """Provide isolated storage and in-memory DB state for API endpoint tests."""
    state = _InMemoryDBState()
    storage = LocalStorageService(base_path=str(tmp_path))

    def _override_service():
        return ScannerService(db=_FakeAsyncSession(state), storage=storage)

    app.dependency_overrides[get_scanner_service] = _override_service
    yield state, storage
    app.dependency_overrides.pop(get_scanner_service, None)


@pytest.mark.asyncio
async def test_run_csv_scan_and_idempotent_replay(scan_test_env):
    """POST /api/v1/scans/{id}/run scans CSV from storage, stores DataFields, and replays idempotently."""
    state, storage = scan_test_env
    company_id = uuid.uuid4()
    ds_id = uuid.uuid4()
    job_id = uuid.uuid4()

    csv_bytes = (FIXTURES_DIR / "sample_customers.csv").read_bytes()
    storage_key = f"{company_id}/customers.csv"
    await storage.save_file(storage_key, csv_bytes)

    state.data_sources[ds_id] = DataSource(
        id=ds_id,
        company_id=company_id,
        name="Customers CSV",
        type=DataSourceType.CSV_FILE,
        status=DataSourceStatus.PENDING,
        file_url=f"/api/data-sources/storage/{storage_key}",
    )
    state.scan_jobs[job_id] = ScanJob(
        id=job_id,
        company_id=company_id,
        data_source_id=ds_id,
        status=ScanJobStatus.QUEUED,
    )

    transport = ASGITransport(app=app)
    api_key = get_settings().effective_scanner_api_key
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-Scanner-Api-Key": api_key},
    ) as client:
        # First execution
        resp1 = await client.post(
            f"/api/v1/scans/{job_id}/run",
            headers={"X-Company-Id": str(company_id)},
        )
        assert resp1.status_code == 200
        body1 = resp1.json()
        assert body1["success"] is True
        data1 = body1["data"]
        assert data1["status"] == "COMPLETED"
        assert data1["idempotent_replay"] is False
        assert data1["summary"]["total_fields_scanned"] == 13
        assert data1["summary"]["pii_fields_detected"] == 11
        assert data1["summary"]["needs_review_count"] >= 1
        assert state.data_sources[ds_id].status == DataSourceStatus.COMPLETED
        assert len(state.data_fields) == 13

        # Confirm zero raw PII in persisted fields and response
        raw_text = resp1.text
        assert "Aarav Sharma" not in raw_text
        assert "aarav.sharma@example.com" not in raw_text
        assert "3245 6789 0123" not in raw_text
        assert "ABCDE1234F" not in raw_text

        aadhaar_field = next(
            f for f in data1["detected_fields"] if f["field_name"] == "aadhaar_number"
        )
        assert aadhaar_field["sample_value_hash"] == hashlib.sha256(b"3245 6789 0123").hexdigest()
        assert aadhaar_field["sensitivity"] == "CRITICAL"

        # Second call -> idempotent replay (no duplicate rows)
        resp2 = await client.post(
            f"/api/v1/scans/{job_id}/run",
            headers={"X-Company-Id": str(company_id)},
        )
        assert resp2.status_code == 200
        body2 = resp2.json()
        assert body2["data"]["idempotent_replay"] is True
        assert body2["data"]["summary"]["total_fields_scanned"] == 13
        assert len(state.data_fields) == 13

        # Force re-run -> replaces cleanly without duplicate rows
        resp3 = await client.post(
            f"/api/v1/scans/{job_id}/run",
            headers={"X-Company-Id": str(company_id)},
            json={"force": True},
        )
        assert resp3.status_code == 200
        assert resp3.json()["data"]["idempotent_replay"] is False
        assert len(state.data_fields) == 13


@pytest.mark.asyncio
async def test_run_sql_scan_endpoint(scan_test_env):
    """POST /api/v1/scans/{id}/run scans SQL schema file and stores all detected fields."""
    state, storage = scan_test_env
    company_id = uuid.uuid4()
    ds_id = uuid.uuid4()
    job_id = uuid.uuid4()

    sql_bytes = (FIXTURES_DIR / "sample_schema.sql").read_bytes()
    storage_key = f"{company_id}/schema.sql"
    await storage.save_file(storage_key, sql_bytes)

    state.data_sources[ds_id] = DataSource(
        id=ds_id,
        company_id=company_id,
        name="Employees SQL Schema",
        type=DataSourceType.DATABASE_SCHEMA,
        status=DataSourceStatus.PENDING,
        file_url=storage_key,
    )
    state.scan_jobs[job_id] = ScanJob(
        id=job_id,
        company_id=company_id,
        data_source_id=ds_id,
        status=ScanJobStatus.QUEUED,
    )

    transport = ASGITransport(app=app)
    api_key = get_settings().effective_scanner_api_key
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-Scanner-Api-Key": api_key},
    ) as client:
        resp = await client.post(
            f"/api/v1/scans/{job_id}/run",
            headers={"X-Company-Id": str(company_id)},
        )

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["summary"]["total_fields_scanned"] == 26
    assert data["summary"]["sensitivity_breakdown"]["CRITICAL"] >= 7
    assert data["summary"]["sensitivity_breakdown"]["HIGH"] >= 10
    assert data["summary"]["sensitivity_breakdown"]["MEDIUM"] >= 4
    assert data["summary"]["sensitivity_breakdown"]["LOW"] == 2


@pytest.mark.asyncio
async def test_run_manual_fields_and_tenant_isolation(scan_test_env):
    """Verify inline manual fields scan and cross-company isolation."""
    state, _ = scan_test_env
    company_a = uuid.uuid4()
    company_b = uuid.uuid4()
    ds_id = uuid.uuid4()
    job_id = uuid.uuid4()

    state.data_sources[ds_id] = DataSource(
        id=ds_id,
        company_id=company_a,
        name="Manual Onboarding Fields",
        type=DataSourceType.MANUAL_ENTRY,
        status=DataSourceStatus.PENDING,
    )
    state.scan_jobs[job_id] = ScanJob(
        id=job_id,
        company_id=company_a,
        data_source_id=ds_id,
        status=ScanJobStatus.QUEUED,
    )

    transport = ASGITransport(app=app)
    api_key = get_settings().effective_scanner_api_key
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-Scanner-Api-Key": api_key},
    ) as client:
        # Cross-tenant header must be rejected as not found
        cross_resp = await client.post(
            f"/api/v1/scans/{job_id}/run",
            headers={"X-Company-Id": str(company_b)},
        )
        assert cross_resp.status_code == 404

        # Valid tenant with manual_fields payload succeeds
        ok_resp = await client.post(
            f"/api/v1/scans/{job_id}/run",
            headers={"X-Company-Id": str(company_a)},
            json={
                "manual_fields": [
                    {"name": "pan_number", "type": "string", "is_required": True},
                    {"name": "phone_number", "type": "phone", "sample_value": "+919876543210"},
                ]
            },
        )
        assert ok_resp.status_code == 200
        body = ok_resp.json()["data"]
        assert body["summary"]["pii_fields_detected"] == 2
        assert "+919876543210" not in ok_resp.text


@pytest.mark.asyncio
async def test_malformed_file_handled_gracefully_without_leaking_pii(scan_test_env, caplog):
    """Malformed files must mark ScanJob FAILED with 422 and never log raw PII."""
    state, storage = scan_test_env
    company_id = uuid.uuid4()
    ds_id = uuid.uuid4()
    job_id = uuid.uuid4()

    secret_token = "SECRET_RAW_PAN_ABCDE1234F"
    storage_key = f"{company_id}/broken.json"
    await storage.save_file(storage_key, f'{{"bad": "{secret_token}"'.encode())

    state.data_sources[ds_id] = DataSource(
        id=ds_id,
        company_id=company_id,
        name="Broken Form",
        type=DataSourceType.WEBSITE_FORM,
        status=DataSourceStatus.PENDING,
        file_url=storage_key,
    )
    state.scan_jobs[job_id] = ScanJob(
        id=job_id,
        company_id=company_id,
        data_source_id=ds_id,
        status=ScanJobStatus.QUEUED,
    )

    transport = ASGITransport(app=app)
    api_key = get_settings().effective_scanner_api_key
    with caplog.at_level(logging.WARNING):
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={"X-Scanner-Api-Key": api_key},
        ) as client:
            resp = await client.post(
                f"/api/v1/scans/{job_id}/run",
                headers={"X-Company-Id": str(company_id)},
            )

    assert resp.status_code == 422
    err = resp.json()
    assert err["success"] is False
    assert state.scan_jobs[job_id].status == ScanJobStatus.FAILED
    assert state.data_sources[ds_id].status == DataSourceStatus.FAILED
    assert secret_token not in resp.text
    assert secret_token not in caplog.text
