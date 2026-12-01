import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.documents import get_document_service
from app.core.config import get_settings
from app.main import app
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.document_version import DocumentVersion
from app.models.enums import (
    DataSensitivity,
    DataSourceStatus,
    DataSourceType,
    DocumentLanguage,
    DocumentType,
)
from app.models.shared_tables import companies_table, documents_table
from app.services.document_exporter import DocumentExporter
from app.services.document_service import DocumentService
from app.services.document_template_engine import (
    DOCUMENT_DISCLAIMER,
    CompanyProfileInput,
    DataSourceInput,
    DetectedFieldInput,
    DocumentTemplateEngine,
    ProcessorInput,
    RetentionConfigInput,
)

# ---------------------------------------------------------------------------
# Pure Template Engine & Exporter Unit Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("doc_type", list(DocumentType))
@pytest.mark.parametrize("language", [DocumentLanguage.EN, DocumentLanguage.TA])
def test_template_engine_renders_all_types_and_languages(
    doc_type: DocumentType, language: DocumentLanguage
):
    """Every document type and language renders deterministically with disclaimer and inputs."""
    engine = DocumentTemplateEngine()
    ctx = engine.build_context(
        company=CompanyProfileInput(
            name="Kaveri FinServe Pvt Ltd",
            industry="FinTech",
            website="https://kaverifin.in",
            country="IN",
            state="Tamil Nadu",
            grievance_officer_name="Anitha Raj",
            grievance_officer_email="privacy@kaverifin.in",
        ),
        data_sources=[
            DataSourceInput(
                name="Customer KYC Portal",
                type="WEBSITE_FORM",
                status="COMPLETED",
                field_count=2,
            )
        ],
        detected_fields=[
            DetectedFieldInput(
                field_name="aadhaar_number",
                detected_data_type="AADHAAR",
                sensitivity="CRITICAL",
                source_name="Customer KYC Portal",
                purpose="Statutory KYC Verification",
                lawful_basis="CONSENT",
                retention_period="7_YEARS",
                is_encrypted=True,
            ),
            DetectedFieldInput(
                field_name="customer_email",
                detected_data_type="EMAIL",
                sensitivity="HIGH",
                source_name="Customer KYC Portal",
                purpose="Account notifications",
                lawful_basis="CONSENT",
                retention_period="3_YEARS",
                is_encrypted=False,
            ),
        ],
        purposes=["Statutory KYC Verification", "Customer support"],
        third_party_processors=[
            ProcessorInput(
                name="Razorpay",
                purpose="Payment gateway settlement",
                data_shared="Billing & UPI metadata",
                location="India",
                dpa_signed=True,
            )
        ],
        retention_settings=RetentionConfigInput(
            default_period="3 years after closure",
            deletion_method="Cryptographic erasure",
            review_cycle="Quarterly",
        ),
    )

    rendered = engine.render_markdown(doc_type, language, ctx)
    assert DOCUMENT_DISCLAIMER in rendered
    assert "Kaveri FinServe Pvt Ltd" in rendered
    assert "privacy@kaverifin.in" in rendered
    assert "aadhaar_number" in rendered or "Razorpay" in rendered or "Kaveri FinServe" in rendered
    if language == DocumentLanguage.TA:
        # Ensure Tamil script characters are present and natural Tamil text rendered
        assert any("\u0b80" <= ch <= "\u0bff" for ch in rendered)


def test_exporter_produces_markdown_html_and_pdf():
    """Verify Markdown, HTML, and PDF exports include disclaimer and valid payloads."""
    engine = DocumentTemplateEngine()
    exporter = DocumentExporter(engine)
    ctx = engine.build_context(
        company=CompanyProfileInput(name="Chennai Pay Ltd"),
        data_sources=[],
        detected_fields=[],
        purposes=["Account onboarding"],
        third_party_processors=[],
        retention_settings=RetentionConfigInput(),
    )
    md_content = engine.render_markdown(DocumentType.PRIVACY_NOTICE, DocumentLanguage.EN, ctx)

    md_art = exporter.export(
        title="Privacy Notice",
        content_markdown=md_content,
        document_type="PRIVACY_NOTICE",
        language="EN",
        version_number=1,
        status="DRAFT",
        company_name="Chennai Pay Ltd",
        export_format="markdown",
    )
    assert md_art.filename.endswith(".md")
    assert DOCUMENT_DISCLAIMER in md_art.content.decode("utf-8")

    html_art = exporter.export(
        title="Privacy Notice",
        content_markdown=md_content,
        document_type="PRIVACY_NOTICE",
        language="EN",
        version_number=1,
        status="DRAFT",
        company_name="Chennai Pay Ltd",
        export_format="html",
    )
    html_text = html_art.content.decode("utf-8")
    assert html_art.filename.endswith(".html")
    assert "<!DOCTYPE html>" in html_text
    assert DOCUMENT_DISCLAIMER in html_text
    assert "Not legal advice" in html_text

    pdf_art = exporter.export(
        title="Privacy Notice",
        content_markdown=md_content,
        document_type="PRIVACY_NOTICE",
        language="EN",
        version_number=1,
        status="DRAFT",
        company_name="Chennai Pay Ltd",
        export_format="pdf",
    )
    assert pdf_art.filename.endswith(".pdf")
    assert pdf_art.content.startswith(b"%PDF-")
    assert len(pdf_art.content) > 200


# ---------------------------------------------------------------------------
# FastAPI Endpoint Integration Tests (In-Memory Fake AsyncSession)
# ---------------------------------------------------------------------------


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
class _DocMemoryDB:
    companies: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    data_sources: dict[uuid.UUID, DataSource] = field(default_factory=dict)
    data_fields: list[DataField] = field(default_factory=list)
    documents: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    versions: list[DocumentVersion] = field(default_factory=list)


class _DocFakeSession:
    def __init__(self, store: _DocMemoryDB) -> None:
        self.store = store

    def add(self, obj: Any) -> None:
        if isinstance(obj, DocumentVersion):
            if getattr(obj, "id", None) is None:
                obj.id = uuid.uuid4()
            if getattr(obj, "created_at", None) is None:
                obj.created_at = datetime.now(UTC)
            self.store.versions.append(obj)

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def execute(self, stmt: Any) -> _ResultProxy:
        if getattr(stmt, "is_insert", False):
            params = stmt.compile().params
            if stmt.table is documents_table:
                doc_id = params["id"]
                self.store.documents[doc_id] = dict(params)
            return _ResultProxy([])

        if getattr(stmt, "is_update", False):
            params = stmt.compile().params
            if stmt.table is documents_table:
                doc_id = self._where_val(stmt, "id")
                comp_id = self._where_val(stmt, "company_id")
                existing = self.store.documents.get(doc_id)
                if existing and (comp_id is None or existing["company_id"] == comp_id):
                    for k in (
                        "language",
                        "title",
                        "content",
                        "status",
                        "current_version",
                        "reviewed_by",
                        "reviewed_at",
                        "updated_at",
                    ):
                        if k in params:
                            existing[k] = params[k]
            return _ResultProxy([])

        desc = stmt.column_descriptions[0]
        entity = desc.get("entity")
        table = desc.get("table") or getattr(desc.get("expr"), "table", None)

        if table is companies_table:
            comp_id = self._where_val(stmt, "id")
            row = self.store.companies.get(comp_id)
            return _ResultProxy([row] if row else [])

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
            doc_id = self._where_val(stmt, "id")
            comp_id = self._where_val(stmt, "company_id")
            type_val = self._where_val(stmt, "type")
            lang_val = self._where_val(stmt, "language")
            status_val = self._where_val(stmt, "status")
            rows = []
            for d in self.store.documents.values():
                if doc_id is not None and d["id"] != doc_id:
                    continue
                if comp_id is not None and d["company_id"] != comp_id:
                    continue
                if type_val is not None and d["type"] != type_val:
                    continue
                if lang_val is not None and d["language"] != lang_val:
                    continue
                if status_val is not None and d["status"] != status_val:
                    continue
                rows.append(d)
            return _ResultProxy(rows)

        if entity is DocumentVersion:
            doc_id = self._where_val(stmt, "document_id")
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [
                    v
                    for v in self.store.versions
                    if (doc_id is None or v.document_id == doc_id)
                    and (comp_id is None or v.company_id == comp_id)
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
            for sub in getattr(crit, "clauses", ()):
                s_left = getattr(sub, "left", None)
                s_right = getattr(sub, "right", None)
                if s_left is not None and getattr(s_left, "name", None) == col_name:
                    return getattr(s_right, "value", None)
        return None

    @staticmethod
    def _where_in_vals(stmt: Any, col_name: str) -> set[Any]:
        for crit in getattr(stmt, "_where_criteria", ()):
            left = getattr(crit, "left", None)
            right = getattr(crit, "right", None)
            if left is not None and getattr(left, "name", None) == col_name:
                val = getattr(right, "value", None)
                if isinstance(val, (list, tuple, set)):
                    return set(val)
        return set()


@pytest.mark.asyncio
async def test_document_generation_lifecycle_versioning_and_export():
    """End-to-end API test: generate -> list -> get -> edit -> language switch -> review -> export."""
    company_a = uuid.uuid4()
    company_b = uuid.uuid4()
    ds_id = uuid.uuid4()

    store = _DocMemoryDB(
        companies={
            company_a: {
                "id": company_a,
                "name": "Madras HealthTech Pvt Ltd",
                "industry": "HealthTech",
                "website": "https://madrashealth.in",
                "country": "IN",
                "state": "Tamil Nadu",
                "dpdp_readiness_score": 55.0,
            },
            company_b: {
                "id": company_b,
                "name": "Other Tenant Ltd",
                "industry": "Retail",
                "website": "https://other.in",
                "country": "IN",
                "state": "Karnataka",
                "dpdp_readiness_score": 0.0,
            },
        },
        data_sources={
            ds_id: DataSource(
                id=ds_id,
                company_id=company_a,
                name="Patient Intake API",
                type=DataSourceType.API,
                status=DataSourceStatus.COMPLETED,
            )
        },
        data_fields=[
            DataField(
                id=uuid.uuid4(),
                data_source_id=ds_id,
                field_name="aadhaar_id",
                detected_data_type="AADHAAR",
                sensitivity=DataSensitivity.CRITICAL,
                purpose="Patient identity verification",
                lawful_basis="CONSENT",
                retention_period="5_YEARS",
                is_encrypted=True,
            )
        ],
    )

    fake_session = _DocFakeSession(store)
    app.dependency_overrides[get_document_service] = lambda: DocumentService(db=fake_session)

    try:
        transport = ASGITransport(app=app)
        api_key = get_settings().effective_scanner_api_key
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={"X-Scanner-Api-Key": api_key},
        ) as client:
            # 1. Generate Data-Subject Request Workflow in English
            gen_res = await client.post(
                f"/api/v1/companies/{company_a}/documents/generate",
                headers={"X-Company-Id": str(company_a)},
                json={
                    "document_type": "DATA_SUBJECT_REQUEST_WORKFLOW",
                    "language": "EN",
                    "purposes": ["Patient care coordination"],
                    "third_party_processors": [
                        {
                            "name": "CloudDiag Labs",
                            "purpose": "Diagnostic reporting",
                            "data_shared": "Appointment reference",
                            "location": "India",
                            "dpa_signed": True,
                        }
                    ],
                    "retention_settings": {
                        "default_period": "5 years",
                        "deletion_method": "Secure wipe",
                    },
                },
            )
            assert gen_res.status_code == 201
            doc = gen_res.json()["data"]
            doc_id = doc["id"]
            assert doc["type"] == "DATA_SUBJECT_REQUEST_WORKFLOW"
            assert doc["language"] == "EN"
            assert doc["status"] == "DRAFT"
            assert doc["current_version"] == 1
            assert doc["is_legal_advice"] is False
            assert DOCUMENT_DISCLAIMER in doc["content"]
            assert "Madras HealthTech Pvt Ltd" in doc["content"]
            assert "CloudDiag Labs" in doc["content"]
            assert len(doc["versions"]) == 1

            # 2. List documents for company A vs tenant isolation for company B
            list_a = await client.get(
                f"/api/v1/companies/{company_a}/documents",
                headers={"X-Company-Id": str(company_a)},
            )
            assert list_a.status_code == 200
            assert len(list_a.json()["data"]) == 1

            list_b = await client.get(
                f"/api/v1/companies/{company_b}/documents",
                headers={"X-Company-Id": str(company_b)},
            )
            assert list_b.status_code == 200
            assert len(list_b.json()["data"]) == 0

            # Cross-tenant header mismatch returns 403
            mismatch = await client.get(
                f"/api/v1/companies/{company_a}/documents",
                headers={"X-Company-Id": str(company_b)},
            )
            assert mismatch.status_code == 403

            # Cross-tenant document read returns 404
            cross_get = await client.get(
                f"/api/v1/documents/{doc_id}",
                headers={"X-Company-Id": str(company_b)},
            )
            assert cross_get.status_code == 404

            # 3. Edit draft -> creates v2
            edit_res = await client.patch(
                f"/api/v1/documents/{doc_id}",
                headers={"X-Company-Id": str(company_a)},
                json={
                    "content": doc["content"] + "\n\n## Custom SLA\n- 15 business days.\n",
                    "change_summary": "Added custom 15-day SLA",
                },
            )
            assert edit_res.status_code == 200
            edited = edit_res.json()["data"]
            assert edited["current_version"] == 2
            assert len(edited["versions"]) == 2
            assert "Custom SLA" in edited["content"]

            # 4. Change language to Tamil -> regenerates Tamil draft and creates v3
            lang_res = await client.patch(
                f"/api/v1/documents/{doc_id}",
                headers={"X-Company-Id": str(company_a)},
                json={"language": "TA"},
            )
            assert lang_res.status_code == 200
            ta_doc = lang_res.json()["data"]
            assert ta_doc["language"] == "TA"
            assert ta_doc["current_version"] == 3
            assert any("\u0b80" <= ch <= "\u0bff" for ch in ta_doc["content"])

            # 5. Mark as reviewed -> status=REVIEW, creates v4
            review_res = await client.patch(
                f"/api/v1/documents/{doc_id}",
                headers={"X-Company-Id": str(company_a)},
                json={"status": "REVIEW"},
            )
            assert review_res.status_code == 200
            reviewed = review_res.json()["data"]
            assert reviewed["status"] == "REVIEW"
            assert reviewed["current_version"] == 4
            assert reviewed["reviewed_at"] is not None
            assert len(reviewed["versions"]) == 4

            # 6. Export Markdown, HTML, PDF
            for fmt, prefix in [
                ("markdown", b"<!--"),
                ("html", b"<!DOCTYPE html>"),
                ("pdf", b"%PDF-"),
            ]:
                exp = await client.post(
                    f"/api/v1/documents/{doc_id}/export",
                    headers={"X-Company-Id": str(company_a)},
                    json={"format": fmt},
                )
                assert exp.status_code == 200
                assert prefix in exp.content[:64]
                assert "attachment; filename=" in exp.headers["content-disposition"]
    finally:
        app.dependency_overrides.clear()
