"""Security, encryption, retention, and RBAC integration & unit tests."""

from __future__ import annotations

import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.retention import get_retention_service
from app.core.config import Settings, get_settings
from app.core.crypto import (
    EncryptedText,
    decrypt_bytes,
    decrypt_text,
    encrypt_bytes,
    encrypt_text,
)
from app.core.errors import StorageError
from app.core.logging_filters import PiiRedactionFilter
from app.core.security import scan_rate_limiter
from app.main import app
from app.models.ai_log import AiInteractionLog
from app.models.compliance_ops import (
    ComplianceAuditLog,
    ConsentRecord,
    DataSubjectRequest,
)
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import (
    ConsentSource,
    ConsentStatus,
    ConsentType,
    DataSourceStatus,
    DataSourceType,
    DataSubjectRequestStatus,
    DataSubjectRequestType,
)
from app.models.scan_job import ScanJob
from app.services.retention_service import RetentionService
from app.storage.local import LocalStorageService


def test_production_config_rejects_insecure_defaults():
    with pytest.raises(ValueError):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="insecure-secret-key-for-development-only-change-in-prod",
            SCANNER_API_KEY="dev-test-" + ("x" * 24),
            DATA_ENCRYPTION_KEY="dev-test-" + ("y" * 24),
        )

    with pytest.raises(ValueError):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="a" * 40,
            SCANNER_API_KEY="b" * 32,
            DATA_ENCRYPTION_KEY="c" * 32,
            CORS_ORIGINS=["*"],
        )


def test_encryption_at_rest_bytes_and_text_type_decorator():
    secret = "test-shared-encryption-secret-32-chars"
    raw = b"email,aadhaar\na@b.com,3245 6789 0123\n"
    enc = encrypt_bytes(raw, secret=secret)
    assert enc.startswith(b"DPDPENC1")
    assert b"3245 6789 0123" not in enc
    assert decrypt_bytes(enc, secret=secret) == raw

    enc_txt = encrypt_text("Priya Nair", secret=secret)
    assert enc_txt is not None and enc_txt.startswith("enc:v1:")
    assert "Priya" not in enc_txt
    assert decrypt_text(enc_txt, secret=secret) == "Priya Nair"

    col_type = EncryptedText()
    bound = col_type.process_bind_param("Sensitive Note", None)
    assert bound is not None and bound.startswith("enc:v1:")
    assert "Sensitive Note" not in bound
    assert col_type.process_result_value(bound, None) == "Sensitive Note"


def test_pii_redaction_logging_filter():
    filt = PiiRedactionFilter()
    fake_key = "sk-" + "a1b2c3d4" + "e5f6g7h8"
    record = logging.LogRecord(
        name="dpdp_test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=f"User %s Aadhaar 1234 5678 9012 PAN ABCDE1234F phone +91 9876543210 key {fake_key}",
        args=("priya@example.in",),
        exc_info=None,
    )
    assert filt.filter(record) is True
    formatted = record.getMessage()
    assert "priya@example.in" not in formatted
    assert "1234 5678 9012" not in formatted
    assert "ABCDE1234F" not in formatted
    assert "9876543210" not in formatted
    assert fake_key not in formatted


@pytest.mark.asyncio
async def test_local_storage_encryption_traversal_and_secure_delete(tmp_path):
    storage_dir = tmp_path / "storage"
    sibling_dir = tmp_path / "storage_evil"
    sibling_dir.mkdir(parents=True)
    (sibling_dir / "secret.txt").write_bytes(b"outside")

    service = LocalStorageService(base_path=str(storage_dir))
    saved = await service.save_file("comp1/data.csv", b"aadhaar,email\n123456789012,a@b.in\n")
    raw_on_disk = Path(saved).read_bytes()
    assert raw_on_disk.startswith(b"DPDPENC1")
    assert b"123456789012" not in raw_on_disk

    decrypted = await service.get_file("comp1/data.csv")
    assert b"123456789012" in decrypted

    # Sibling-prefix traversal and .. traversal must fail
    with pytest.raises(StorageError):
        await service.get_file("../storage_evil/secret.txt")
    with pytest.raises(StorageError):
        await service.get_file("comp1/../../etc/passwd")

    assert await service.delete_file("comp1/data.csv") is True
    assert await service.file_exists("comp1/data.csv") is False


@pytest.mark.asyncio
async def test_scanner_api_auth_tenant_rbac_rate_limit_and_size_limits():
    company_id = uuid.uuid4()
    other_id = uuid.uuid4()
    api_key = get_settings().effective_scanner_api_key
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Missing internal API key -> 401
        no_key = await client.get(
            f"/api/v1/companies/{company_id}/readiness",
            headers={"X-Company-Id": str(company_id)},
        )
        assert no_key.status_code == 401
        assert no_key.headers.get("X-API-Version") == "1"

        # 2. Invalid internal API key -> 401
        bad_key = await client.get(
            f"/api/v1/companies/{company_id}/readiness",
            headers={
                "X-Scanner-Api-Key": "wrong-key",
                "X-Company-Id": str(company_id),
            },
        )
        assert bad_key.status_code == 401

        # 3. Missing X-Company-Id -> 401
        no_tenant = await client.get(
            f"/api/v1/companies/{company_id}/readiness",
            headers={"X-Scanner-Api-Key": api_key},
        )
        assert no_tenant.status_code == 401

        # 4. Cross-tenant mismatch -> 403
        mismatch = await client.get(
            f"/api/v1/companies/{company_id}/readiness",
            headers={
                "X-Scanner-Api-Key": api_key,
                "X-Company-Id": str(other_id),
            },
        )
        assert mismatch.status_code == 403

        # 5. Admin-only route blocks MEMBER -> 403
        member_audit = await client.get(
            f"/api/v1/companies/{company_id}/audit-logs",
            headers={
                "X-Scanner-Api-Key": api_key,
                "X-Company-Id": str(company_id),
                "X-User-Role": "MEMBER",
            },
        )
        assert member_audit.status_code == 403

        member_purge = await client.post(
            f"/api/v1/companies/{company_id}/retention/purge",
            headers={
                "X-Scanner-Api-Key": api_key,
                "X-Company-Id": str(company_id),
                "X-User-Role": "MEMBER",
            },
            json={},
        )
        assert member_purge.status_code == 403

        # 6. Oversized Content-Length rejected -> 413
        oversized = await client.post(
            f"/api/v1/companies/{company_id}/retention/purge",
            headers={
                "X-Scanner-Api-Key": api_key,
                "X-Company-Id": str(company_id),
                "X-User-Role": "OWNER",
                "Content-Length": str(5 * 1024 * 1024),
            },
            content=b"{}",
        )
        assert oversized.status_code == 413

        # 7. CORS preflight restricts methods & origins
        cors_ok = await client.options(
            f"/api/v1/companies/{company_id}/readiness",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert cors_ok.headers.get("access-control-allow-origin") == "http://localhost:3000"

        cors_bad = await client.options(
            f"/api/v1/companies/{company_id}/readiness",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert "access-control-allow-origin" not in cors_bad.headers

        # 8. Rate limiting on scan endpoint -> 429
        scan_rate_limiter.reset()
        try:
            limit = get_settings().SCAN_RATE_LIMIT_PER_MINUTE
            for _ in range(limit):
                allowed, _ = scan_rate_limiter.check(f"scan:{company_id}", limit=limit)
                assert allowed is True
            rate_resp = await client.post(
                f"/api/v1/scans/{uuid.uuid4()}/run",
                headers={
                    "X-Scanner-Api-Key": api_key,
                    "X-Company-Id": str(company_id),
                },
                json={},
            )
            assert rate_resp.status_code == 429
        finally:
            scan_rate_limiter.reset()


@dataclass
class _RetentionMemDB:
    data_sources: dict[uuid.UUID, DataSource] = field(default_factory=dict)
    data_fields: list[DataField] = field(default_factory=list)
    scan_jobs: dict[uuid.UUID, ScanJob] = field(default_factory=dict)
    ai_logs: list[AiInteractionLog] = field(default_factory=list)
    consents: list[ConsentRecord] = field(default_factory=list)
    requests: dict[uuid.UUID, DataSubjectRequest] = field(default_factory=dict)
    audit_logs: list[ComplianceAuditLog] = field(default_factory=list)


class _RetResult:
    def __init__(self, items: list[Any], rowcount: int = 0) -> None:
        self._items = items
        self.rowcount = rowcount

    def scalars(self) -> _RetResult:
        return self

    def all(self) -> list[Any]:
        return list(self._items)

    def scalar_one_or_none(self) -> Any:
        return self._items[0] if self._items else None


class _RetentionFakeSession:
    def __init__(self, store: _RetentionMemDB) -> None:
        self.store = store

    def add(self, obj: Any) -> None:
        if isinstance(obj, ComplianceAuditLog):
            self.store.audit_logs.append(obj)

    async def commit(self) -> None:
        return None

    async def execute(self, stmt: Any) -> _RetResult:
        if getattr(stmt, "is_delete", False):
            tbl_name = stmt.table.name
            if tbl_name == "ai_interaction_logs":
                before = len(self.store.ai_logs)
                self.store.ai_logs = [
                    item
                    for item in self.store.ai_logs
                    if item.created_at >= datetime.now(UTC) - timedelta(days=90)
                ]
                return _RetResult([], rowcount=before - len(self.store.ai_logs))
            if tbl_name == "data_fields":
                self.store.data_fields.clear()
                return _RetResult([], rowcount=1)
            if tbl_name == "scan_jobs":
                self.store.scan_jobs.clear()
                return _RetResult([], rowcount=1)
            if tbl_name == "data_sources":
                self.store.data_sources.clear()
                return _RetResult([], rowcount=1)
            return _RetResult([])

        if getattr(stmt, "is_update", False):
            return _RetResult([], rowcount=0)

        entity = stmt.column_descriptions[0].get("entity")
        if entity is DataSource:
            return _RetResult(list(self.store.data_sources.values()))
        if entity is ConsentRecord:
            return _RetResult(list(self.store.consents))
        if entity is DataSubjectRequest:
            return _RetResult(list(self.store.requests.values()))
        return _RetResult([])


@pytest.mark.asyncio
async def test_retention_purge_and_data_principal_erasure_endpoints(tmp_path):
    company_id = uuid.uuid4()
    ds_old_id = uuid.uuid4()
    dsr_id = uuid.uuid4()
    storage = LocalStorageService(base_path=str(tmp_path))

    old_key = f"{company_id}/expired.csv"
    saved_path = await storage.save_file(old_key, b"email\na@b.in\n")
    old_ts = (datetime.now(UTC) - timedelta(days=45)).timestamp()
    os.utime(saved_path, (old_ts, old_ts))

    store = _RetentionMemDB()
    store.data_sources[ds_old_id] = DataSource(
        id=ds_old_id,
        company_id=company_id,
        name="Old CSV",
        type=DataSourceType.CSV_FILE,
        status=DataSourceStatus.COMPLETED,
        file_url=f"/api/data-sources/storage/{old_key}",
        created_at=datetime.now(UTC) - timedelta(days=45),
        updated_at=datetime.now(UTC) - timedelta(days=45),
    )
    store.ai_logs.append(
        AiInteractionLog(
            id=uuid.uuid4(),
            company_id=company_id,
            endpoint="explain-finding",
            model_name="gpt-4o-mini",
            system_prompt="sys",
            user_prompt="usr",
            response_text="resp",
            created_at=datetime.now(UTC) - timedelta(days=120),
        )
    )
    from app.services.privacy_masking import hash_identifier

    store.consents.append(
        ConsentRecord(
            id=uuid.uuid4(),
            company_id=company_id,
            data_subject_name="Priya Nair",
            data_subject_email="pr***@acme.in",
            data_subject_email_hash=hash_identifier("priya@acme.in"),
            consent_type=ConsentType.MARKETING,
            consent_status=ConsentStatus.GRANTED,
            consent_text_version="v1",
            source=ConsentSource.WEB_FORM,
        )
    )
    store.requests[dsr_id] = DataSubjectRequest(
        id=dsr_id,
        company_id=company_id,
        request_type=DataSubjectRequestType.ERASURE,
        requester_name="Priya Nair",
        requester_email="pr***@acme.in",
        requester_email_hash=hash_identifier("priya@acme.in"),
        status=DataSubjectRequestStatus.RECEIVED,
        due_date=datetime.now(UTC) + timedelta(days=15),
    )

    app.dependency_overrides[get_retention_service] = lambda: RetentionService(
        db=_RetentionFakeSession(store), storage=storage
    )

    try:
        transport = ASGITransport(app=app)
        api_key = get_settings().effective_scanner_api_key
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={
                "X-Scanner-Api-Key": api_key,
                "X-Company-Id": str(company_id),
                "X-User-Role": "OWNER",
            },
        ) as client:
            purge_res = await client.post(
                f"/api/v1/companies/{company_id}/retention/purge",
                json={"artifact_retention_days": 30, "ai_log_retention_days": 90},
            )
            assert purge_res.status_code == 200
            purge_data = purge_res.json()["data"]
            assert purge_data["purged_files"] == 1
            assert purge_data["purged_ai_logs"] == 1
            assert await storage.file_exists(old_key) is False

            erase_res = await client.post(
                f"/api/v1/companies/{company_id}/data-principals/erase",
                json={"dsr_id": str(dsr_id), "email": "priya@acme.in"},
            )
            assert erase_res.status_code == 200
            erase_data = erase_res.json()["data"]
            assert erase_data["erased_consents"] == 1
            assert erase_data["erased_requests"] == 1
            assert store.consents[0].data_subject_name == "[ERASED_DATA_PRINCIPAL]"
            assert store.consents[0].consent_status == ConsentStatus.WITHDRAWN
            assert store.requests[dsr_id].status == DataSubjectRequestStatus.COMPLETED
    finally:
        app.dependency_overrides.clear()


def test_json_logging_and_sentry_pii_scrubbing():
    import json
    import logging

    from app.core.logging_filters import JsonLogFormatter
    from app.core.telemetry import _before_send

    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="dpdp_scanner.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Scan error for PAN ABCDE1234F phone 9876543210",
        args=(),
        exc_info=None,
    )
    rendered = json.loads(formatter.format(record))
    assert rendered["service"] == "dpdp-ready-scanner"
    assert "ABCDE1234F" not in rendered["message"]
    assert "9876543210" not in rendered["message"]

    scrubbed = _before_send(
        {
            "message": "Aadhaar 3245 6789 0123 leaked",
            "user": {"email": "secret@acme.in"},
            "request": {"headers": {"X-Scanner-Api-Key": "super-secret"}},
        },
        {},
    )
    assert "3245 6789 0123" not in scrubbed["message"]
    assert "user" not in scrubbed
    assert "X-Scanner-Api-Key" not in scrubbed["request"]["headers"]

