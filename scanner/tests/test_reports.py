import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.reports import get_report_service
from app.core.config import get_settings
from app.main import app
from app.models.compliance_ops import (
    BreachIncident,
    ConsentRecord,
    DataSubjectRequest,
)
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import (
    BreachSeverity,
    BreachStatus,
    ConsentSource,
    ConsentStatus,
    ConsentType,
    DataSensitivity,
    DataSourceStatus,
    DataSourceType,
    DataSubjectRequestStatus,
    DataSubjectRequestType,
    FindingCategory,
    FindingSeverity,
    FindingStatus,
)
from app.models.finding import Finding
from app.models.shared_tables import (
    companies_table,
    compliance_tasks_table,
    documents_table,
)
from app.schemas.report import REPORT_DISCLAIMER
from app.services.report_service import ReportService, sanitize_brand_color


@dataclass
class _RowProxy:
    _mapping: dict[str, Any]


class _ResultProxy:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalars(self) -> "_ResultProxy":
        return self

    def all(self) -> list[Any]:
        return list(self._items)

    def fetchall(self) -> list[_RowProxy]:
        return [_RowProxy(item) for item in self._items]

    def fetchone(self) -> _RowProxy | None:
        return _RowProxy(self._items[0]) if self._items else None


@dataclass
class _ReportMemoryDB:
    companies: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    data_sources: dict[uuid.UUID, DataSource] = field(default_factory=dict)
    data_fields: list[DataField] = field(default_factory=list)
    documents: list[dict[str, Any]] = field(default_factory=list)
    findings: dict[uuid.UUID, Finding] = field(default_factory=dict)
    tasks: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    consents: list[ConsentRecord] = field(default_factory=list)
    requests: list[DataSubjectRequest] = field(default_factory=list)
    breaches: list[BreachIncident] = field(default_factory=list)


class _ReportFakeSession:
    def __init__(self, store: _ReportMemoryDB) -> None:
        self.store = store

    async def execute(self, stmt: Any) -> _ResultProxy:
        desc = stmt.column_descriptions[0]
        entity = desc.get("entity")
        table = desc.get("table") or getattr(desc.get("expr"), "table", None)

        if table is companies_table:
            comp_id = self._where_val(stmt, "id")
            comp = self.store.companies.get(comp_id)
            return _ResultProxy([comp] if comp else [])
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
        if table is documents_table:
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [d for d in self.store.documents if d["company_id"] == comp_id]
            )
        if entity is Finding:
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [f for f in self.store.findings.values() if f.company_id == comp_id]
            )
        if table is compliance_tasks_table:
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [t for t in self.store.tasks.values() if t["company_id"] == comp_id]
            )
        if entity is ConsentRecord:
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [c for c in self.store.consents if c.company_id == comp_id]
            )
        if entity is DataSubjectRequest:
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [r for r in self.store.requests if r.company_id == comp_id]
            )
        if entity is BreachIncident:
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [b for b in self.store.breaches if b.company_id == comp_id]
            )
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
                if isinstance(val, (list, tuple, set)):
                    return set(val)
        return set()


def _seed_store() -> tuple[_ReportMemoryDB, uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID]:
    now = datetime.now(UTC)
    earlier = now - timedelta(days=20)
    mid = now - timedelta(days=10)

    company_a = uuid.uuid4()
    company_b = uuid.uuid4()
    ds_1 = uuid.uuid4()
    ds_2 = uuid.uuid4()

    store = _ReportMemoryDB()
    store.companies[company_a] = {
        "id": company_a,
        "name": "Kaveri Payments Pvt Ltd",
        "industry": "FinTech",
        "website": "https://kaveripay.in",
        "country": "IN",
        "state": "Karnataka",
        "brand_color": "#1D4ED8",
        "dpdp_readiness_score": 55.0,
        "created_at": earlier,
        "updated_at": now,
    }
    store.companies[company_b] = {
        "id": company_b,
        "name": "Other Tenant Corp",
        "industry": "Retail",
        "website": None,
        "country": "IN",
        "state": "Delhi",
        "brand_color": None,
        "dpdp_readiness_score": 0.0,
        "created_at": earlier,
        "updated_at": now,
    }

    store.data_sources[ds_1] = DataSource(
        id=ds_1,
        company_id=company_a,
        name="Customer KYC Portal",
        type=DataSourceType.WEBSITE_FORM,
        status=DataSourceStatus.COMPLETED,
        created_at=earlier,
        updated_at=earlier,
    )
    store.data_sources[ds_2] = DataSource(
        id=ds_2,
        company_id=company_a,
        name="Payroll CSV",
        type=DataSourceType.CSV_FILE,
        status=DataSourceStatus.COMPLETED,
        created_at=mid,
        updated_at=mid,
    )

    store.data_fields.extend(
        [
            DataField(
                id=uuid.uuid4(),
                data_source_id=ds_1,
                field_name="aadhaar_number",
                detected_data_type="AADHAAR",
                category="SENSITIVE_PERSONAL_DATA",
                sensitivity=DataSensitivity.CRITICAL,
                is_encrypted=False,
                needs_review=False,
                created_at=earlier,
                updated_at=earlier,
            ),
            DataField(
                id=uuid.uuid4(),
                data_source_id=ds_1,
                field_name="customer_email",
                detected_data_type="EMAIL",
                category="DIRECT_IDENTIFIER",
                sensitivity=DataSensitivity.HIGH,
                is_encrypted=False,
                needs_review=True,
                created_at=earlier,
                updated_at=earlier,
            ),
            DataField(
                id=uuid.uuid4(),
                data_source_id=ds_2,
                field_name="salary_bank_acc",
                detected_data_type="BANK_ACCOUNT",
                category="FINANCIAL_DATA",
                sensitivity=DataSensitivity.CRITICAL,
                is_encrypted=True,
                needs_review=False,
                created_at=mid,
                updated_at=mid,
            ),
        ]
    )

    store.documents.append(
        {
            "id": uuid.uuid4(),
            "company_id": company_a,
            "type": "PRIVACY_NOTICE",
            "status": "APPROVED",
            "language": "EN",
            "content": "A" * 160,
            "created_at": earlier,
            "updated_at": mid,
            "reviewed_at": mid,
        }
    )

    f_crit = Finding(
        id=uuid.uuid4(),
        company_id=company_a,
        data_source_id=ds_1,
        rule_code="ACCESS_CONTROL_CRITICAL_PII",
        category=FindingCategory.ACCESS_CONTROL,
        severity=FindingSeverity.CRITICAL,
        title="Critical personal data detected without documented access controls",
        description="Aadhaar unencrypted",
        business_impact="Up to ₹250 Cr penalty",
        recommendation="Encrypt Aadhaar at rest",
        related_data_fields=[{"field_name": "aadhaar_number"}],
        status=FindingStatus.OPEN,
        created_at=earlier,
        updated_at=earlier,
    )
    f_high_resolved = Finding(
        id=uuid.uuid4(),
        company_id=company_a,
        data_source_id=ds_1,
        rule_code="PRIVACY_NOTICE_MISSING",
        category=FindingCategory.PRIVACY_NOTICE,
        severity=FindingSeverity.HIGH,
        title="Privacy notice missing or incomplete",
        description="Published",
        business_impact="Section 5",
        recommendation="Publish notice",
        related_data_fields=[],
        status=FindingStatus.RESOLVED,
        created_at=earlier,
        updated_at=mid,
    )
    f_high_open = Finding(
        id=uuid.uuid4(),
        company_id=company_a,
        data_source_id=ds_2,
        rule_code="RETENTION_MISSING_PERIOD",
        category=FindingCategory.RETENTION,
        severity=FindingSeverity.HIGH,
        title="No retention period defined for customer data",
        description="Missing retention",
        business_impact="Section 8(7)",
        recommendation="Approve retention policy",
        related_data_fields=[],
        status=FindingStatus.OPEN,
        created_at=mid,
        updated_at=mid,
    )
    store.findings[f_crit.id] = f_crit
    store.findings[f_high_resolved.id] = f_high_resolved
    store.findings[f_high_open.id] = f_high_open

    t1 = {
        "id": uuid.uuid4(),
        "company_id": company_a,
        "finding_id": f_crit.id,
        "title": "Encrypt Aadhaar fields",
        "status": "TODO",
        "priority": "CRITICAL",
        "due_date": now + timedelta(days=5),
        "created_at": earlier,
        "updated_at": earlier,
    }
    t2 = {
        "id": uuid.uuid4(),
        "company_id": company_a,
        "finding_id": f_high_resolved.id,
        "title": "Publish Privacy Notice",
        "status": "DONE",
        "priority": "HIGH",
        "due_date": now + timedelta(days=10),
        "created_at": earlier,
        "updated_at": mid,
    }
    store.tasks[t1["id"]] = t1
    store.tasks[t2["id"]] = t2

    store.consents.extend(
        [
            ConsentRecord(
                id=uuid.uuid4(),
                company_id=company_a,
                data_subject_name="A. Customer",
                consent_type=ConsentType.MARKETING,
                consent_status=ConsentStatus.GRANTED,
                consent_text_version="v1.0",
                source=ConsentSource.WEB_FORM,
                captured_at=mid,
            ),
            ConsentRecord(
                id=uuid.uuid4(),
                company_id=company_a,
                data_subject_name="B. Customer",
                consent_type=ConsentType.ANALYTICS,
                consent_status=ConsentStatus.WITHDRAWN,
                consent_text_version="v1.0",
                source=ConsentSource.APP,
                captured_at=earlier,
            ),
        ]
    )

    store.requests.append(
        DataSubjectRequest(
            id=uuid.uuid4(),
            company_id=company_a,
            request_type=DataSubjectRequestType.ERASURE,
            requester_name="C. User",
            requester_email="c***@example.com",
            status=DataSubjectRequestStatus.RECEIVED,
            received_at=earlier,
            due_date=now - timedelta(days=1),
        )
    )

    store.breaches.append(
        BreachIncident(
            id=uuid.uuid4(),
            company_id=company_a,
            title="Test API Misconfiguration",
            description="Restricted access",
            detected_at=now - timedelta(hours=80),
            reported_at=None,
            affected_data_categories=["EMAIL"],
            affected_data_subject_count=42,
            severity=BreachSeverity.HIGH,
            status=BreachStatus.INVESTIGATING,
        )
    )

    return store, company_a, company_b, ds_1, ds_2


def test_sanitize_brand_color():
    assert sanitize_brand_color("#1d4ed8") == ("#1D4ED8", True)
    assert sanitize_brand_color("invalid") == ("#059669", False)
    assert sanitize_brand_color(None) == ("#059669", False)


@pytest.mark.asyncio
async def test_readiness_report_endpoint_json_filters_and_pdf():
    store, company_a, company_b, ds_1, ds_2 = _seed_store()
    fake_db = _ReportFakeSession(store)
    app.dependency_overrides[get_report_service] = lambda: ReportService(db=fake_db)

    try:
        transport = ASGITransport(app=app)
        api_key = get_settings().effective_scanner_api_key
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={"X-Scanner-Api-Key": api_key},
        ) as client:
            # 1. Full executive report JSON
            res = await client.get(
                f"/api/v1/companies/{company_a}/reports/readiness",
                headers={"X-Company-Id": str(company_a)},
            )
            assert res.status_code == 200
            body = res.json()
            assert body["success"] is True
            report = body["data"]

            # All 11 sections present and accurate
            assert report["company_overview"]["company_name"] == "Kaveri Payments Pvt Ltd"
            assert report["company_overview"]["brand_color"] == "#1D4ED8"
            assert report["company_overview"]["brand_color_configured"] is True
            assert len(report["company_overview"]["available_data_sources"]) == 2

            assert report["overall_score"]["overall_score"] > 0
            assert len(report["overall_score"]["score_trend"]) >= 2
            assert len(report["score_breakdown"]) == 8

            assert report["data_inventory_summary"]["personal_data_fields_count"] == 3
            assert report["data_inventory_summary"]["critical_fields_count"] == 2
            assert len(report["data_inventory_summary"]["categories"]) == 3

            assert report["critical_risks_summary"]["open_count"] == 1
            assert len(report["critical_risks"]) == 1
            assert len(report["findings_by_severity"]) == 4
            assert len(report["high_priority_findings"]) == 2

            assert report["compliance_tasks"]["total_tasks"] == 2
            assert report["compliance_tasks"]["completed_tasks"] == 1
            assert report["compliance_tasks"]["completion_rate"] == 50.0

            assert report["consent_and_requests"]["consent"]["total_records"] == 2
            assert report["consent_and_requests"]["consent"]["active_rate"] == 50.0
            assert report["consent_and_requests"]["requests"]["overdue_requests"] == 1

            assert report["breach_readiness"]["total_incidents"] == 1
            assert report["breach_readiness"]["overdue_72h_count"] == 1
            assert report["breach_readiness"]["total_affected_subjects"] == 42

            assert len(report["recommended_action_plan"]) >= 2
            assert report["disclaimer"] == REPORT_DISCLAIMER
            assert report["is_legal_advice"] is False

            # 2. Data source filter scopes inventory & findings to ds_2
            res_ds = await client.get(
                f"/api/v1/companies/{company_a}/reports/readiness?data_source_id={ds_2}",
                headers={"X-Company-Id": str(company_a)},
            )
            assert res_ds.status_code == 200
            ds_report = res_ds.json()["data"]
            assert ds_report["company_overview"]["selected_data_source_id"] == str(ds_2)
            assert ds_report["data_inventory_summary"]["personal_data_fields_count"] == 1
            assert ds_report["critical_risks_summary"]["total_count"] == 0
            assert len(ds_report["high_priority_findings"]) == 1

            # 3. Date range filter narrows findings & consents
            recent_start = (datetime.now(UTC) - timedelta(days=12)).date().isoformat()
            recent_end = datetime.now(UTC).date().isoformat()
            res_date = await client.get(
                f"/api/v1/companies/{company_a}/reports/readiness?start_date={recent_start}&end_date={recent_end}",
                headers={"X-Company-Id": str(company_a)},
            )
            assert res_date.status_code == 200
            date_report = res_date.json()["data"]
            assert date_report["consent_and_requests"]["consent"]["total_records"] == 1
            assert date_report["consent_and_requests"]["requests"]["total_requests"] == 0

            # 4. Invalid date range returns 400
            res_bad_dates = await client.get(
                f"/api/v1/companies/{company_a}/reports/readiness?start_date=2026-12-10&end_date=2026-12-01",
                headers={"X-Company-Id": str(company_a)},
            )
            assert res_bad_dates.status_code == 400

            # 5. Tenant isolation check (mismatched header -> 403)
            res_forbidden = await client.get(
                f"/api/v1/companies/{company_a}/reports/readiness",
                headers={"X-Company-Id": str(company_b)},
            )
            assert res_forbidden.status_code == 403

            # 6. Cross-tenant data_source_id rejected (404)
            res_cross_ds = await client.get(
                f"/api/v1/companies/{company_b}/reports/readiness?data_source_id={ds_1}",
                headers={"X-Company-Id": str(company_b)},
            )
            assert res_cross_ds.status_code == 404

            # 7. PDF Export returns valid PDF bytes
            res_pdf = await client.get(
                f"/api/v1/companies/{company_a}/reports/readiness?format=pdf",
                headers={"X-Company-Id": str(company_a)},
            )
            assert res_pdf.status_code == 200
            assert res_pdf.headers["content-type"].startswith("application/pdf")
            assert "attachment;" in res_pdf.headers["content-disposition"]
            assert res_pdf.content.startswith(b"%PDF-")
            assert len(res_pdf.content) > 500
    finally:
        app.dependency_overrides.clear()
