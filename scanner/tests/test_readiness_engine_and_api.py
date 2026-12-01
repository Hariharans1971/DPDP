import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.readiness import get_readiness_service
from app.core.config import get_settings
from app.main import app
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import (
    DataSensitivity,
    DataSourceStatus,
    DataSourceType,
    FindingStatus,
)
from app.models.finding import Finding
from app.models.shared_tables import (
    companies_table,
    compliance_tasks_table,
    documents_table,
)
from app.services.readiness_engine import (
    ComplianceContext,
    DataSourceSignal,
    DocumentSignal,
    ExistingFindingSignal,
    FieldSignal,
    evaluate_company_readiness,
    get_color_band,
)
from app.services.readiness_service import ReadinessService

# ---------------------------------------------------------------------------
# Pure Scoring & Findings Engine Unit Tests
# ---------------------------------------------------------------------------


def test_zero_score_when_no_data_inventory():
    """Business rule: if no data inventory exists, readiness score must be 0."""
    company_id = uuid.uuid4()
    out = evaluate_company_readiness(ComplianceContext(company_id=company_id))
    assert out.overall_score == 0.0
    assert out.has_data_inventory is False
    assert out.color_band == "RED"
    assert sum(c.max_score for c in out.categories) == 100
    assert all(c.score == 0.0 for c in out.categories)


def test_category_max_weights_sum_to_100():
    """Verify the 8 scoring categories sum to exactly 100 points."""
    out = evaluate_company_readiness(ComplianceContext(company_id=uuid.uuid4()))
    weights = {c.category_key: c.max_score for c in out.categories}
    assert weights == {
        "data_inventory": 20,
        "consent_management": 15,
        "privacy_notice": 15,
        "data_retention": 10,
        "access_control": 15,
        "breach_response": 10,
        "data_subject_requests": 10,
        "third_party_processing": 5,
    }
    assert sum(weights.values()) == 100


def test_color_bands():
    """Verify color band thresholds: 80-100 Green, 50-79 Yellow, 30-49 Orange, 0-29 Red."""
    assert get_color_band(100)[0] == "GREEN"
    assert get_color_band(80)[0] == "GREEN"
    assert get_color_band(79.9)[0] == "YELLOW"
    assert get_color_band(50)[0] == "YELLOW"
    assert get_color_band(49.9)[0] == "ORANGE"
    assert get_color_band(30)[0] == "ORANGE"
    assert get_color_band(29.9)[0] == "RED"
    assert get_color_band(0)[0] == "RED"


def test_findings_generated_for_gaps_and_full_score_when_remediated():
    """Verify all 7 finding rules trigger on gaps and score rises to 100 when remediated."""
    company_id = uuid.uuid4()
    ds_id = uuid.uuid4()

    ctx_with_gaps = ComplianceContext(
        company_id=company_id,
        data_sources=[
            DataSourceSignal(
                id=ds_id,
                type=DataSourceType.WEBSITE_FORM,
                status=DataSourceStatus.COMPLETED,
            )
        ],
        fields=[
            FieldSignal(
                field_name="aadhaar_number",
                detected_data_type="AADHAAR",
                sensitivity=DataSensitivity.CRITICAL,
                location="json:form.aadhaar",
                data_source_id=ds_id,
                retention_period=None,
                is_encrypted=False,
            ),
            FieldSignal(
                field_name="customer_email",
                detected_data_type="EMAIL",
                sensitivity=DataSensitivity.HIGH,
                location="json:form.email",
                data_source_id=ds_id,
                retention_period=None,
                is_encrypted=False,
            ),
            FieldSignal(
                field_name="mobile_no",
                detected_data_type="PHONE_NUMBER",
                sensitivity=DataSensitivity.HIGH,
                location="json:form.mobile",
                data_source_id=ds_id,
                retention_period="3_YEARS",
                is_encrypted=False,
            ),
        ],
    )

    out_gaps = evaluate_company_readiness(ctx_with_gaps)
    assert out_gaps.has_data_inventory is True
    assert out_gaps.overall_score == 20.0
    assert out_gaps.color_band == "RED"

    titles = {f.title for f in out_gaps.finding_specs}
    assert titles == {
        "Critical personal data detected without documented access controls",
        "Marketing consent not captured for email/phone fields",
        "No retention period defined for customer data",
        "Privacy notice missing or incomplete",
        "No breach-response workflow configured",
        "No data deletion request workflow configured",
        "Third-party processor not documented",
    }

    for spec in out_gaps.finding_specs:
        assert spec.business_impact
        assert spec.recommendation
        assert spec.dpdp_control_category
        assert spec.suggested_task is not None
        assert spec.severity is not None

    # Now simulate full remediation via approved documents + encrypted critical field + resolved controls
    ctx_remediated = ComplianceContext(
        company_id=company_id,
        data_sources=ctx_with_gaps.data_sources,
        fields=[
            FieldSignal(
                field_name="aadhaar_number",
                detected_data_type="AADHAAR",
                sensitivity=DataSensitivity.CRITICAL,
                location="json:form.aadhaar",
                data_source_id=ds_id,
                retention_period="7_YEARS",
                is_encrypted=True,
            ),
            FieldSignal(
                field_name="customer_email",
                detected_data_type="EMAIL",
                sensitivity=DataSensitivity.HIGH,
                location="json:form.email",
                data_source_id=ds_id,
                retention_period="3_YEARS",
                is_encrypted=True,
            ),
        ],
        documents=[
            DocumentSignal("PRIVACY_NOTICE", "APPROVED", "EN", 250),
            DocumentSignal("CONSENT_TEXT", "APPROVED", "EN", 150),
            DocumentSignal("RETENTION_POLICY", "APPROVED", "EN", 150),
            DocumentSignal("BREACH_RESPONSE_CHECKLIST", "APPROVED", "EN", 150),
            DocumentSignal("DATA_PROCESSING_REGISTER", "APPROVED", "EN", 150),
        ],
        existing_findings={
            "ACCESS_CONTROL_CRITICAL_PII": ExistingFindingSignal(
                id=uuid.uuid4(),
                rule_code="ACCESS_CONTROL_CRITICAL_PII",
                status=FindingStatus.RESOLVED,
            ),
            "DSR_DELETION_WORKFLOW": ExistingFindingSignal(
                id=uuid.uuid4(),
                rule_code="DSR_DELETION_WORKFLOW",
                status=FindingStatus.RESOLVED,
            ),
        },
    )

    out_ok = evaluate_company_readiness(ctx_remediated)
    assert out_ok.overall_score == 100.0
    assert out_ok.color_band == "GREEN"
    assert out_ok.finding_specs == []


# ---------------------------------------------------------------------------
# FastAPI Endpoint Integration Tests (In-Memory Fake AsyncSession)
# ---------------------------------------------------------------------------


@dataclass
class _RowProxy:
    _mapping: dict[str, Any]


class _ResultProxy:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> Any:
        return self._items[0] if self._items else None

    def scalars(self) -> "_ResultProxy":
        return self

    def all(self) -> list[Any]:
        return list(self._items)

    def fetchall(self) -> list[_RowProxy]:
        return [_RowProxy(item) for item in self._items]

    def fetchone(self) -> _RowProxy | None:
        return _RowProxy(self._items[0]) if self._items else None


@dataclass
class _ReadinessMemoryDB:
    companies: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    data_sources: dict[uuid.UUID, DataSource] = field(default_factory=dict)
    data_fields: list[DataField] = field(default_factory=list)
    documents: list[dict[str, Any]] = field(default_factory=list)
    findings: dict[uuid.UUID, Finding] = field(default_factory=dict)
    tasks: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)


class _ReadinessFakeSession:
    """In-memory SQLAlchemy AsyncSession supporting readiness, findings, and tasks."""

    def __init__(self, store: _ReadinessMemoryDB) -> None:
        self.store = store

    def add(self, obj: Any) -> None:
        now = datetime.now(UTC)
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = now
        if isinstance(obj, Finding):
            self.store.findings[obj.id] = obj

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def execute(self, stmt: Any) -> _ResultProxy:
        # Handle INSERT (compliance_tasks_table)
        if getattr(stmt, "is_insert", False):
            params = stmt.compile().params
            if stmt.table is compliance_tasks_table:
                task_id = params.get("id") or uuid.uuid4()
                row = dict(params)
                row["id"] = task_id
                self.store.tasks[task_id] = row
            return _ResultProxy([])

        # Handle UPDATE (companies_table, compliance_tasks_table)
        if getattr(stmt, "is_update", False):
            params = stmt.compile().params
            if stmt.table is companies_table:
                comp_id = self._where_val(stmt, "id")
                if comp_id in self.store.companies and "dpdp_readiness_score" in params:
                    self.store.companies[comp_id]["dpdp_readiness_score"] = params[
                        "dpdp_readiness_score"
                    ]
            elif stmt.table is compliance_tasks_table:
                task_id = self._where_val(stmt, "id")
                finding_id = self._where_val(stmt, "finding_id")
                company_id = self._where_val(stmt, "company_id")
                for t in self.store.tasks.values():
                    if task_id is not None and t["id"] != task_id:
                        continue
                    if finding_id is not None and t.get("finding_id") != finding_id:
                        continue
                    if company_id is not None and t["company_id"] != company_id:
                        continue
                    for k in ("status", "priority", "owner_id", "due_date", "updated_at"):
                        if k in params:
                            t[k] = params[k]
            return _ResultProxy([])

        # Handle SELECT
        desc = stmt.column_descriptions[0]
        entity = desc.get("entity")
        table = desc.get("table") or getattr(desc.get("expr"), "table", None)

        if entity is DataSource:
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [ds for ds in self.store.data_sources.values() if ds.company_id == comp_id]
            )
        if entity is DataField:
            ds_ids = self._where_in_vals(stmt, "data_source_id")
            return _ResultProxy(
                [df for df in self.store.data_fields if df.data_source_id in ds_ids]
            )
        if entity is Finding:
            fid = self._where_val(stmt, "id")
            comp_id = self._where_val(stmt, "company_id")
            status_val = self._where_val(stmt, "status")
            sev_val = self._where_val(stmt, "severity")
            cat_val = self._where_val(stmt, "category")
            matches = [
                f
                for f in self.store.findings.values()
                if (fid is None or f.id == fid)
                and (comp_id is None or f.company_id == comp_id)
                and (status_val is None or f.status == status_val)
                and (sev_val is None or f.severity == sev_val)
                and (cat_val is None or f.category == cat_val)
            ]
            return _ResultProxy(matches)
        if table is documents_table:
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [d for d in self.store.documents if d["company_id"] == comp_id]
            )
        if table is compliance_tasks_table:
            tid = self._where_val(stmt, "id")
            comp_id = self._where_val(stmt, "company_id")
            status_val = self._where_val(stmt, "status")
            prio_val = self._where_val(stmt, "priority")
            matches = [
                t
                for t in self.store.tasks.values()
                if (tid is None or t["id"] == tid)
                and (comp_id is None or t["company_id"] == comp_id)
                and (status_val is None or t["status"] == status_val)
                and (prio_val is None or t["priority"] == prio_val)
            ]
            return _ResultProxy(matches)
        return _ResultProxy([])

    @staticmethod
    def _where_val(stmt: Any, col_name: str) -> Any:
        for criterion in getattr(stmt, "_where_criteria", ()):
            left = getattr(criterion, "left", None)
            right = getattr(criterion, "right", None)
            if getattr(left, "key", None) == col_name and hasattr(right, "value"):
                return right.value
        return None

    @staticmethod
    def _where_in_vals(stmt: Any, col_name: str) -> set[Any]:
        for criterion in getattr(stmt, "_where_criteria", ()):
            left = getattr(criterion, "left", None)
            right = getattr(criterion, "right", None)
            if getattr(left, "key", None) == col_name and hasattr(right, "value"):
                val = right.value
                return set(val) if isinstance(val, (list, tuple, set)) else {val}
        return set()


@pytest.fixture
def readiness_test_env():
    """Provide isolated in-memory store for readiness, findings, and tasks endpoints."""
    store = _ReadinessMemoryDB()

    def _override():
        return ReadinessService(db=_ReadinessFakeSession(store))

    app.dependency_overrides[get_readiness_service] = _override
    yield store
    app.dependency_overrides.pop(get_readiness_service, None)


@pytest.mark.asyncio
async def test_readiness_findings_tasks_end_to_end(readiness_test_env):
    """Test GET readiness, GET/PATCH findings, GET/PATCH tasks, and score updates."""
    store = readiness_test_env
    company_id = uuid.uuid4()
    other_company_id = uuid.uuid4()
    ds_id = uuid.uuid4()

    store.companies[company_id] = {"id": company_id, "dpdp_readiness_score": 0.0}
    store.data_sources[ds_id] = DataSource(
        id=ds_id,
        company_id=company_id,
        name="Customer Signup API",
        type=DataSourceType.API,
        status=DataSourceStatus.COMPLETED,
    )
    store.data_fields.extend(
        [
            DataField(
                id=uuid.uuid4(),
                data_source_id=ds_id,
                field_name="aadhaar_no",
                detected_data_type="AADHAAR",
                sensitivity=DataSensitivity.CRITICAL,
                location="json:aadhaar_no",
                retention_period=None,
                is_encrypted=False,
            ),
            DataField(
                id=uuid.uuid4(),
                data_source_id=ds_id,
                field_name="email",
                detected_data_type="EMAIL",
                sensitivity=DataSensitivity.HIGH,
                location="json:email",
                retention_period="3_YEARS",
                is_encrypted=False,
            ),
        ]
    )

    transport = ASGITransport(app=app)
    api_key = get_settings().effective_scanner_api_key
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-Scanner-Api-Key": api_key},
    ) as client:
        # 1. Cross-tenant header rejected
        forbidden = await client.get(
            f"/api/v1/companies/{company_id}/readiness",
            headers={"X-Company-Id": str(other_company_id)},
        )
        assert forbidden.status_code == 403

        # 2. Initial readiness score evaluates gaps & syncs findings + tasks
        resp_r1 = await client.get(
            f"/api/v1/companies/{company_id}/readiness",
            headers={"X-Company-Id": str(company_id)},
        )
        assert resp_r1.status_code == 200
        r1 = resp_r1.json()["data"]
        assert r1["overall_score"] == 20.0
        assert r1["color_band"] == "RED"
        assert r1["open_findings_count"] == 7
        assert r1["critical_findings_count"] == 1
        assert r1["open_tasks_count"] == 7

        # 3. GET findings returns rich details (impact, related fields, suggested task)
        resp_f = await client.get(
            f"/api/v1/companies/{company_id}/findings",
            headers={"X-Company-Id": str(company_id)},
        )
        assert resp_f.status_code == 200
        findings = resp_f.json()["data"]
        assert len(findings) == 7
        critical_finding = next(f for f in findings if f["severity"] == "CRITICAL")
        assert critical_finding["title"] == "Critical personal data detected without documented access controls"
        assert critical_finding["related_data_fields"][0]["field_name"] == "aadhaar_no"
        assert critical_finding["suggested_task"] is not None

        # 4. PATCH finding to RESOLVED increases readiness score
        resp_patch_f = await client.patch(
            f"/api/v1/findings/{critical_finding['id']}",
            json={"status": "RESOLVED"},
            headers={"X-Company-Id": str(company_id)},
        )
        assert resp_patch_f.status_code == 200
        assert resp_patch_f.json()["data"]["status"] == "RESOLVED"

        resp_r2 = await client.get(
            f"/api/v1/companies/{company_id}/readiness",
            headers={"X-Company-Id": str(company_id)},
        )
        assert resp_r2.json()["data"]["overall_score"] == 32.0
        assert resp_r2.json()["data"]["color_band"] == "ORANGE"

        # 5. GET tasks and PATCH remaining tasks to DONE -> reaches higher score
        resp_t = await client.get(
            f"/api/v1/companies/{company_id}/tasks",
            headers={"X-Company-Id": str(company_id)},
        )
        assert resp_t.status_code == 200
        tasks = resp_t.json()["data"]
        assert len(tasks) == 7

        for task in tasks:
            if task["status"] != "DONE":
                patch_t = await client.patch(
                    f"/api/v1/tasks/{task['id']}",
                    json={"status": "DONE"},
                    headers={"X-Company-Id": str(company_id)},
                )
                assert patch_t.status_code == 200

        resp_r3 = await client.get(
            f"/api/v1/companies/{company_id}/readiness",
            headers={"X-Company-Id": str(company_id)},
        )
        r3 = resp_r3.json()["data"]
        assert r3["overall_score"] >= 80.0
        assert r3["color_band"] == "GREEN"
        assert r3["open_tasks_count"] == 0
        assert r3["open_findings_count"] == 0
