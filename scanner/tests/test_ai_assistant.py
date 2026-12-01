import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.ai import get_ai_service
from app.core.config import Settings, get_settings
from app.main import app
from app.models.ai_log import AiInteractionLog
from app.models.data_field import DataField
from app.models.data_source import DataSource
from app.models.enums import (
    DataSensitivity,
    DataSourceStatus,
    DataSourceType,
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
from app.schemas.ai import AI_DISCLAIMER
from app.services.ai_client import OpenAICompatibleClient
from app.services.ai_service import AiAssistantService
from app.services.privacy_masking import sanitize_for_llm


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

    def fetchone(self) -> _RowProxy | None:
        return _RowProxy(self._items[0]) if self._items else None


@dataclass
class _AiMemoryDB:
    companies: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    data_sources: dict[uuid.UUID, DataSource] = field(default_factory=dict)
    data_fields: list[DataField] = field(default_factory=list)
    documents: list[dict[str, Any]] = field(default_factory=list)
    findings: dict[uuid.UUID, Finding] = field(default_factory=dict)
    tasks: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    ai_logs: list[AiInteractionLog] = field(default_factory=list)


class _AiFakeSession:
    def __init__(self, store: _AiMemoryDB) -> None:
        self.store = store

    def add(self, obj: Any) -> None:
        if isinstance(obj, AiInteractionLog):
            if obj.created_at is None:
                obj.created_at = datetime.now(UTC)
            self.store.ai_logs.append(obj)

    async def commit(self) -> None:
        return None

    async def execute(self, stmt: Any) -> _ResultProxy:
        desc = stmt.column_descriptions[0]
        entity = desc.get("entity")
        table = desc.get("table") or getattr(desc.get("expr"), "table", None)

        if table is companies_table:
            comp_id = self._where_val(stmt, "id")
            comp = self.store.companies.get(comp_id)
            return _ResultProxy([comp] if comp else [])
        if entity is AiInteractionLog:
            comp_id = self._where_val(stmt, "company_id")
            status_val = self._where_val(stmt, "status")
            matches = [
                log_item
                for log_item in self.store.ai_logs
                if (comp_id is None or log_item.company_id == comp_id)
                and (status_val is None or log_item.status == status_val)
            ]
            return _ResultProxy(matches)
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
            return _ResultProxy(
                [
                    f
                    for f in self.store.findings.values()
                    if (fid is None or f.id == fid)
                    and (comp_id is None or f.company_id == comp_id)
                ]
            )
        if table is documents_table:
            did = self._where_val(stmt, "id")
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [
                    d
                    for d in self.store.documents
                    if (did is None or d["id"] == did)
                    and (comp_id is None or d["company_id"] == comp_id)
                ]
            )
        if table is compliance_tasks_table:
            tid = self._where_val(stmt, "id")
            comp_id = self._where_val(stmt, "company_id")
            return _ResultProxy(
                [
                    t
                    for t in self.store.tasks.values()
                    if (tid is None or t["id"] == tid)
                    and (comp_id is None or t["company_id"] == comp_id)
                ]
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


class _FakeLlmClient(OpenAICompatibleClient):
    """Deterministic test double capturing every system/user prompt sent to the LLM."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings=settings)
        self.calls: list[dict[str, str]] = []

    async def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        expect_json: bool = True,
    ):
        self.calls.append({"system_prompt": system_prompt, "user_prompt": user_prompt})
        from app.services.ai_client import LlmCompletionResult

        if '"practical_next_steps"' in user_prompt:
            payload = {
                "explanation": "Aadhaar numbers are sensitive customer IDs stored without encryption.",
                "business_impact_summary": "Exposure creates significant compliance risk.",
                "practical_next_steps": [
                    "Encrypt aadhaar_number at rest.",
                    "Consult a qualified legal professional.",
                ],
                "referenced_fields": ["aadhaar_number"],
            }
        elif '"improved_content"' in user_prompt:
            payload = {
                "improved_title": "DPDP Privacy Notice (Plain Language)",
                "improved_content": "# Privacy Notice\nWe collect email and aadhaar_number for KYC.",
                "improvement_notes": [
                    "Simplified wording for customers.",
                    "Recommended legal review before publication.",
                ],
            }
        else:
            payload = {
                "summary": "Enable field-level encryption and role-based access control.",
                "implementation_steps": [
                    "Add AES-256 encryption for aadhaar_number.",
                    "Restrict DB read roles.",
                ],
                "verification_checklist": [
                    "Verify encrypted storage in staging.",
                ],
                "estimated_effort": "1-2 days",
            }

        return LlmCompletionResult(
            content=json.dumps(payload),
            model_name=self.settings.AI_MODEL,
            prompt_tokens=150,
            completion_tokens=80,
            total_tokens=230,
            estimated_cost_usd=0.00012,
            latency_ms=32,
        )


def _seed_ai_store():
    now = datetime.now(UTC)
    comp_a = uuid.uuid4()
    comp_b = uuid.uuid4()
    ds_id = uuid.uuid4()
    finding_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    task_id = uuid.uuid4()

    store = _AiMemoryDB()
    store.companies[comp_a] = {
        "id": comp_a,
        "name": "Kaveri FinTech",
        "industry": "FinTech",
        "country": "IN",
        "state": "Tamil Nadu",
        "ai_enabled": True,
        "dpdp_readiness_score": 45.0,
    }
    store.companies[comp_b] = {
        "id": comp_b,
        "name": "Disabled AI Corp",
        "industry": "Retail",
        "country": "IN",
        "state": "Delhi",
        "ai_enabled": False,
        "dpdp_readiness_score": 50.0,
    }
    store.data_sources[ds_id] = DataSource(
        id=ds_id,
        company_id=comp_a,
        name="Customer KYC",
        type=DataSourceType.CSV_FILE,
        status=DataSourceStatus.COMPLETED,
        created_at=now,
        updated_at=now,
    )
    store.data_fields.append(
        DataField(
            id=uuid.uuid4(),
            data_source_id=ds_id,
            field_name="aadhaar_number",
            detected_data_type="AADHAAR",
            category="SENSITIVE_PERSONAL_DATA",
            sensitivity=DataSensitivity.CRITICAL,
            purpose="Statutory KYC",
            lawful_basis="CONSENT",
            retention_period="7_YEARS",
            sample_value_hash="SECRET_HASH_999988887777",
            is_encrypted=False,
            needs_review=False,
            created_at=now,
            updated_at=now,
        )
    )
    store.findings[finding_id] = Finding(
        id=finding_id,
        company_id=comp_a,
        data_source_id=ds_id,
        rule_code="ACCESS_CONTROL_CRITICAL_PII",
        category=FindingCategory.ACCESS_CONTROL,
        severity=FindingSeverity.CRITICAL,
        title="Critical personal data detected without documented access controls",
        description="Unencrypted aadhaar_number detected.",
        business_impact="High compliance risk.",
        recommendation="Encrypt aadhaar_number at rest.",
        related_data_fields=[
            {
                "field_name": "aadhaar_number",
                "detected_data_type": "AADHAAR",
                "sensitivity": "CRITICAL",
            }
        ],
        status=FindingStatus.OPEN,
        created_at=now,
        updated_at=now,
    )
    store.documents.append(
        {
            "id": doc_id,
            "company_id": comp_a,
            "type": "PRIVACY_NOTICE",
            "language": "EN",
            "title": "Privacy Notice Draft",
            "content": "Contact priya.sharma@kaverifin.in or +91 9876543210, Aadhaar 1234 5678 9012.",
            "status": "DRAFT",
            "created_at": now,
            "updated_at": now,
        }
    )
    store.tasks[task_id] = {
        "id": task_id,
        "company_id": comp_a,
        "finding_id": finding_id,
        "title": "Encrypt Aadhaar fields",
        "description": "Enable encryption at rest for KYC records.",
        "status": "TODO",
        "priority": "CRITICAL",
        "created_at": now,
        "updated_at": now,
    }
    return store, comp_a, comp_b, finding_id, doc_id, task_id


def test_sanitize_for_llm_masks_all_sensitive_patterns():
    fake_key = "sk-" + "a1b2c3d4" + "e5f6g7h8"
    raw = (
        "Email rajesh.kumar@example.com phone +91 9876543210 "
        f"Aadhaar 1234 5678 9012 PAN ABCDE1234F key {fake_key}"
    )
    masked = sanitize_for_llm(raw)
    assert "rajesh.kumar@example.com" not in masked
    assert "9876543210" not in masked
    assert "1234 5678 9012" not in masked
    assert "ABCDE1234F" not in masked
    assert fake_key not in masked
    assert "[REDACTED_AADHAAR]" in masked
    assert "[REDACTED_PAN]" in masked
    assert "[REDACTED_SECRET]" in masked


@pytest.mark.asyncio
async def test_openai_compatible_client_retries_and_handles_timeouts():
    settings = Settings(
        AI_API_KEY="test-key",
        AI_API_BASE_URL="https://llm.example.test/v1",
        AI_MODEL="test-model",
        AI_MAX_RETRIES=1,
        AI_TIMEOUT_SECONDS=2.0,
    )
    client = OpenAICompatibleClient(settings=settings)

    ok_response = httpx.Response(
        200,
        json={
            "model": "test-model",
            "choices": [{"message": {"content": '{"ok": true}'}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        },
        request=httpx.Request("POST", "https://llm.example.test/v1/chat/completions"),
    )
    retry_response = httpx.Response(
        503,
        json={"error": "overloaded"},
        request=httpx.Request("POST", "https://llm.example.test/v1/chat/completions"),
    )

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.side_effect = [retry_response, ok_response]
        result = await client.complete(
            system_prompt="sys", user_prompt="usr", expect_json=True
        )
        assert result.total_tokens == 15
        assert mock_post.await_count == 2


@pytest.mark.asyncio
async def test_ai_endpoints_masking_logging_controls_and_disable_toggle():
    store, comp_a, comp_b, finding_id, doc_id, task_id = _seed_ai_store()
    fake_db = _AiFakeSession(store)
    test_settings = Settings(
        AI_ENABLED=True,
        AI_API_KEY="test-key",
        AI_MODEL="gpt-4o-mini",
        AI_DAILY_REQUEST_LIMIT=5,
        AI_DAILY_COST_LIMIT_USD=1.0,
    )
    fake_llm = _FakeLlmClient(settings=test_settings)
    app.dependency_overrides[get_ai_service] = lambda: AiAssistantService(
        db=fake_db, llm_client=fake_llm, settings=test_settings
    )

    try:
        transport = ASGITransport(app=app)
        api_key = get_settings().effective_scanner_api_key
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={"X-Scanner-Api-Key": api_key},
        ) as client:
            # 1. Explain Finding (including accidental PII in question -> must be masked!)
            res1 = await client.post(
                "/api/v1/ai/explain-finding",
                headers={"X-Company-Id": str(comp_a)},
                json={
                    "company_id": str(comp_a),
                    "finding_id": str(finding_id),
                    "question": "Does this affect PAN ABCDE1234F or user@acme.in?",
                },
            )
            assert res1.status_code == 200
            d1 = res1.json()["data"]
            assert d1["is_legal_advice"] is False
            assert d1["disclaimer"] == AI_DISCLAIMER
            assert d1["token_usage"]["total_tokens"] == 230
            assert "aadhaar_number" in d1["referenced_fields"]

            # Verify system prompt rules & zero raw PII sent to LLM
            sent_sys = fake_llm.calls[-1]["system_prompt"]
            sent_usr = fake_llm.calls[-1]["user_prompt"]
            assert "Do NOT provide definitive legal advice" in sent_sys
            assert "qualified legal professional" in sent_sys
            assert "Do NOT invent regulations" in sent_sys
            assert "ABCDE1234F" not in sent_usr
            assert "user@acme.in" not in sent_usr
            assert "SECRET_HASH_999988887777" not in sent_usr

            # 2. Generate / Improve Document (masks email/phone/Aadhaar in draft!)
            res2 = await client.post(
                "/api/v1/ai/generate-document",
                headers={"X-Company-Id": str(comp_a)},
                json={"company_id": str(comp_a), "document_id": str(doc_id)},
            )
            assert res2.status_code == 200
            d2 = res2.json()["data"]
            assert d2["disclaimer"] == AI_DISCLAIMER
            sent_doc_usr = fake_llm.calls[-1]["user_prompt"]
            assert "priya.sharma@kaverifin.in" not in sent_doc_usr
            assert "9876543210" not in sent_doc_usr
            assert "1234 5678 9012" not in sent_doc_usr

            # 3. Suggest Remediation
            res3 = await client.post(
                "/api/v1/ai/suggest-remediation",
                headers={"X-Company-Id": str(comp_a)},
                json={"company_id": str(comp_a), "task_id": str(task_id)},
            )
            assert res3.status_code == 200
            d3 = res3.json()["data"]
            assert len(d3["implementation_steps"]) >= 1
            assert d3["is_legal_advice"] is False

            # Verify 3 audit logs saved with masked content and telemetry
            success_logs = [item for item in store.ai_logs if item.status == "SUCCESS"]
            assert len(success_logs) == 3
            assert all(item.total_tokens == 230 and item.latency_ms == 32 for item in success_logs)
            assert all("ABCDE1234F" not in item.user_prompt for item in success_logs)

            # 4. Per-company AI disable toggle blocks with 403
            res_disabled = await client.post(
                "/api/v1/ai/explain-finding",
                headers={"X-Company-Id": str(comp_b)},
                json={"company_id": str(comp_b), "finding_id": str(finding_id)},
            )
            assert res_disabled.status_code == 403

            # 5. Tenant mismatch header blocked with 403
            res_mismatch = await client.post(
                "/api/v1/ai/explain-finding",
                headers={"X-Company-Id": str(comp_b)},
                json={"company_id": str(comp_a), "finding_id": str(finding_id)},
            )
            assert res_mismatch.status_code == 403

            # 6. Daily request budget exceeded -> 429
            test_settings.AI_DAILY_REQUEST_LIMIT = 3
            res_budget = await client.post(
                "/api/v1/ai/explain-finding",
                headers={"X-Company-Id": str(comp_a)},
                json={"company_id": str(comp_a), "finding_id": str(finding_id)},
            )
            assert res_budget.status_code == 429
    finally:
        app.dependency_overrides.clear()
