import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.compliance_ops import get_compliance_ops_service
from app.core.config import get_settings
from app.main import app
from app.models.compliance_ops import (
    BreachIncident,
    ComplianceAuditLog,
    ConsentRecord,
    DataSubjectRequest,
    NotificationRecord,
)
from app.services.compliance_ops_service import ComplianceOpsService
from app.services.privacy_masking import (
    hash_identifier,
    mask_email,
    mask_phone,
    safe_csv_cell,
    sanitize_free_text,
)

# ---------------------------------------------------------------------------
# Privacy Masking & Sanitization Unit Tests
# ---------------------------------------------------------------------------


def test_masking_and_redaction_helpers():
    assert mask_email("priya.nair@acmefintech.in") == "pr***@acmefintech.in"
    assert mask_phone("+919876543210") == "********3210"
    assert hash_identifier("PRIYA@ACME.IN") == hash_identifier("priya@acme.in")

    sanitized = sanitize_free_text(
        "User Aadhaar 1234 5678 9012 and PAN ABCDE1234F phone 9876543210"
    )
    assert "1234 5678 9012" not in sanitized
    assert "ABCDE1234F" not in sanitized
    assert "9876543210" not in sanitized
    assert "[REDACTED_AADHAAR]" in sanitized
    assert "[REDACTED_PAN]" in sanitized

    assert safe_csv_cell("=CMD()") == "'=CMD()"


# ---------------------------------------------------------------------------
# FastAPI Endpoint Integration Tests (In-Memory Fake AsyncSession)
# ---------------------------------------------------------------------------


class _ResultProxy:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> Any:
        return self._items[0] if self._items else None

    def scalars(self) -> "_ResultProxy":
        return self

    def all(self) -> list[Any]:
        return list(self._items)


@dataclass
class _OpsMemoryDB:
    consents: dict[uuid.UUID, ConsentRecord] = field(default_factory=dict)
    requests: dict[uuid.UUID, DataSubjectRequest] = field(default_factory=dict)
    breaches: dict[uuid.UUID, BreachIncident] = field(default_factory=dict)
    audit_logs: list[ComplianceAuditLog] = field(default_factory=list)
    notifications: dict[uuid.UUID, NotificationRecord] = field(default_factory=dict)


class _OpsFakeSession:
    def __init__(self, store: _OpsMemoryDB) -> None:
        self.store = store

    def add(self, obj: Any) -> None:
        now = datetime.now(UTC)
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
            obj.updated_at = now

        if isinstance(obj, ConsentRecord):
            self.store.consents[obj.id] = obj
        elif isinstance(obj, DataSubjectRequest):
            self.store.requests[obj.id] = obj
        elif isinstance(obj, BreachIncident):
            self.store.breaches[obj.id] = obj
        elif isinstance(obj, ComplianceAuditLog):
            self.store.audit_logs.append(obj)
        elif isinstance(obj, NotificationRecord):
            self.store.notifications[obj.id] = obj

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def execute(self, stmt: Any) -> _ResultProxy:
        entity = stmt.column_descriptions[0].get("entity")
        comp_id = self._where_val(stmt, "company_id")
        row_id = self._where_val(stmt, "id")

        if entity is ConsentRecord:
            ctype = self._where_val(stmt, "consent_type")
            cstatus = self._where_val(stmt, "consent_status")
            source = self._where_val(stmt, "source")
            return _ResultProxy(
                [
                    r
                    for r in self.store.consents.values()
                    if (row_id is None or r.id == row_id)
                    and (comp_id is None or r.company_id == comp_id)
                    and (ctype is None or r.consent_type == ctype)
                    and (cstatus is None or r.consent_status == cstatus)
                    and (source is None or r.source == source)
                ]
            )

        if entity is DataSubjectRequest:
            rtype = self._where_val(stmt, "request_type")
            rstatus = self._where_val(stmt, "status")
            return _ResultProxy(
                [
                    r
                    for r in self.store.requests.values()
                    if (row_id is None or r.id == row_id)
                    and (comp_id is None or r.company_id == comp_id)
                    and (rtype is None or r.request_type == rtype)
                    and (rstatus is None or r.status == rstatus)
                ]
            )

        if entity is BreachIncident:
            sev = self._where_val(stmt, "severity")
            bstatus = self._where_val(stmt, "status")
            return _ResultProxy(
                [
                    b
                    for b in self.store.breaches.values()
                    if (row_id is None or b.id == row_id)
                    and (comp_id is None or b.company_id == comp_id)
                    and (sev is None or b.severity == sev)
                    and (bstatus is None or b.status == bstatus)
                ]
            )

        if entity is ComplianceAuditLog:
            etype = self._where_val(stmt, "entity_type")
            eid = self._where_val(stmt, "entity_id")
            return _ResultProxy(
                [
                    a
                    for a in self.store.audit_logs
                    if (comp_id is None or a.company_id == comp_id)
                    and (etype is None or a.entity_type == etype)
                    and (eid is None or a.entity_id == eid)
                ]
            )

        if entity is NotificationRecord:
            etype = self._where_val(stmt, "entity_type")
            nstatus = self._where_val(stmt, "status")
            return _ResultProxy(
                [
                    n
                    for n in self.store.notifications.values()
                    if (row_id is None or n.id == row_id)
                    and (comp_id is None or n.company_id == comp_id)
                    and (etype is None or n.entity_type == etype)
                    and (nstatus is None or n.status == nstatus)
                ]
            )

        return _ResultProxy([])

    @staticmethod
    def _where_val(stmt: Any, col_name: str) -> Any:
        for crit in getattr(stmt, "_where_criteria", ()):
            left = getattr(crit, "left", None)
            right = getattr(crit, "right", None)
            if left is not None and getattr(left, "name", None) == col_name:
                return getattr(right, "value", None)
        return None


@pytest.mark.asyncio
async def test_consent_dsr_breach_audit_reminders_and_isolation():
    company_a = uuid.uuid4()
    company_b = uuid.uuid4()
    store = _OpsMemoryDB()
    fake_session = _OpsFakeSession(store)
    app.dependency_overrides[get_compliance_ops_service] = lambda: ComplianceOpsService(
        db=fake_session
    )

    try:
        transport = ASGITransport(app=app)
        api_key = get_settings().effective_scanner_api_key
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={"X-Scanner-Api-Key": api_key},
        ) as client:
            # 1. Consent Record creation, masking, search, withdrawal, CSV, audit
            c_res = await client.post(
                f"/api/v1/companies/{company_a}/consent",
                headers={"X-Company-Id": str(company_a)},
                json={
                    "data_subject_name": "Priya Nair",
                    "data_subject_email": "priya.nair@example.in",
                    "data_subject_phone": "+919876543210",
                    "consent_type": "MARKETING",
                    "consent_status": "GRANTED",
                    "consent_text_version": "v2.1",
                    "source": "WEB_FORM",
                    "evidence_url": "https://acme.in/consent/1",
                },
            )
            assert c_res.status_code == 201
            consent = c_res.json()["data"]
            assert consent["data_subject_email"] == "pr***@example.in"
            assert consent["data_subject_phone"] == "********3210"

            # Search by raw email matches SHA-256 hash
            c_search = await client.get(
                f"/api/v1/companies/{company_a}/consent?search=priya.nair@example.in",
                headers={"X-Company-Id": str(company_a)},
            )
            assert len(c_search.json()["data"]) == 1

            # Withdraw consent -> sets withdrawn_at and logs audit + notification
            c_upd = await client.patch(
                f"/api/v1/consent/{consent['id']}",
                headers={"X-Company-Id": str(company_a)},
                json={"consent_status": "WITHDRAWN", "reason": "User opted out"},
            )
            assert c_upd.status_code == 200
            assert c_upd.json()["data"]["consent_status"] == "WITHDRAWN"
            assert c_upd.json()["data"]["withdrawn_at"] is not None

            c_csv = await client.get(
                f"/api/v1/companies/{company_a}/consent/export",
                headers={"X-Company-Id": str(company_a)},
            )
            assert c_csv.status_code == 200
            assert "pr***@example.in" in c_csv.text
            assert "priya.nair@example.in" not in c_csv.text

            # 2. Data Subject Request + overdue reminder generation
            past_due = (datetime.now(UTC) - timedelta(days=2)).isoformat()
            d_res = await client.post(
                f"/api/v1/companies/{company_a}/requests",
                headers={"X-Company-Id": str(company_a)},
                json={
                    "request_type": "ERASURE",
                    "requester_name": "Arjun Menon",
                    "requester_email": "arjun@example.in",
                    "due_date": past_due,
                    "notes": "Erase account; PAN ABCDE1234F should be redacted",
                },
            )
            assert d_res.status_code == 201
            dsr = d_res.json()["data"]
            assert dsr["is_overdue"] is True
            assert dsr["reminder_level"] == "OVERDUE"
            assert "ABCDE1234F" not in dsr["notes"]

            rem_res = await client.post(
                f"/api/v1/companies/{company_a}/notifications/reminders",
                headers={"X-Company-Id": str(company_a)},
            )
            assert rem_res.status_code == 201
            reminders = rem_res.json()["data"]
            assert any(r["notification_type"] == "OVERDUE_ALERT" for r in reminders)

            d_upd = await client.patch(
                f"/api/v1/requests/{dsr['id']}",
                headers={"X-Company-Id": str(company_a)},
                json={
                    "status": "COMPLETED",
                    "resolution_summary": "All customer records anonymized.",
                },
            )
            assert d_upd.status_code == 200
            assert d_upd.json()["data"]["status"] == "COMPLETED"
            assert d_upd.json()["data"]["completed_at"] is not None

            d_csv = await client.get(
                f"/api/v1/companies/{company_a}/requests/export",
                headers={"X-Company-Id": str(company_a)},
            )
            assert d_csv.status_code == 200
            assert "Arjun Menon" in d_csv.text

            # 3. Breach Incident + DB notification + CSV
            b_res = await client.post(
                f"/api/v1/companies/{company_a}/breaches",
                headers={"X-Company-Id": str(company_a)},
                json={
                    "title": "Misconfigured S3 backup bucket",
                    "description": "Exposed customer phone 9876543210 in logs",
                    "affected_data_categories": ["PHONE", "EMAIL"],
                    "affected_data_subject_count": 42,
                    "severity": "HIGH",
                    "actions_taken": "Made bucket private immediately",
                },
            )
            assert b_res.status_code == 201
            breach = b_res.json()["data"]
            assert "9876543210" not in breach["description"]
            assert breach["notifications_sent"] == 1

            b_upd = await client.patch(
                f"/api/v1/breaches/{breach['id']}",
                headers={"X-Company-Id": str(company_a)},
                json={
                    "status": "CONTAINED",
                    "record_notification": True,
                    "notification_recipient_role": "DPBI",
                },
            )
            assert b_upd.status_code == 200
            assert b_upd.json()["data"]["status"] == "CONTAINED"
            assert b_upd.json()["data"]["notifications_sent"] == 2

            b_csv = await client.get(
                f"/api/v1/companies/{company_a}/breaches/export",
                headers={"X-Company-Id": str(company_a)},
            )
            assert b_csv.status_code == 200
            assert "Misconfigured S3 backup bucket" in b_csv.text

            # 4. Audit logs & Tenant isolation
            audit_res = await client.get(
                f"/api/v1/companies/{company_a}/audit-logs",
                headers={"X-Company-Id": str(company_a), "X-User-Role": "OWNER"},
            )
            assert audit_res.status_code == 200
            assert len(audit_res.json()["data"]) >= 6

            # Cross-tenant isolation
            assert (
                await client.get(
                    f"/api/v1/companies/{company_b}/consent",
                    headers={"X-Company-Id": str(company_b)},
                )
            ).json()["data"] == []
            assert (
                await client.patch(
                    f"/api/v1/requests/{dsr['id']}",
                    headers={"X-Company-Id": str(company_b)},
                    json={"status": "REJECTED"},
                )
            ).status_code == 404
            assert (
                await client.get(
                    f"/api/v1/companies/{company_a}/breaches",
                    headers={"X-Company-Id": str(company_b)},
                )
            ).status_code == 403
    finally:
        app.dependency_overrides.clear()
