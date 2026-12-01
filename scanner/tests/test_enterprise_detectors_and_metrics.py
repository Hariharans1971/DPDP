import io
import json
import zipfile

import pytest

from app.detectors.excel_openapi_detector import (
    detect_special_category,
    extract_openapi_fields,
    extract_xlsx_headers,
)
from app.models.enums import DataSensitivity


def _build_minimal_xlsx(headers: list[str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        ss_items = "".join(f"<si><t>{h}</t></si>" for h in headers)
        zf.writestr("xl/sharedStrings.xml", f"<sst>{ss_items}</sst>")
        cells = "".join(
            f'<c r="{chr(65 + idx)}1" t="s"><v>{idx}</v></c>'
            for idx in range(len(headers))
        )
        zf.writestr(
            "xl/worksheets/sheet1.xml",
            f"<worksheet><sheetData><row r='1'>{cells}</row></sheetData></worksheet>",
        )
    return buf.getvalue()


def test_excel_and_openapi_and_special_category_detectors():
    xlsx_bytes = _build_minimal_xlsx(["full_name", "diagnosis_code", "fingerprint_hash"])
    headers = extract_xlsx_headers(xlsx_bytes)
    assert headers == ["full_name", "diagnosis_code", "fingerprint_hash"]

    openapi_spec = json.dumps(
        {
            "openapi": "3.0.3",
            "components": {
                "schemas": {
                    "PatientProfile": {
                        "properties": {
                            "patient_id": {"type": "string"},
                            "guardian_consent": {"type": "boolean"},
                        }
                    }
                }
            },
        }
    )
    fields = extract_openapi_fields(openapi_spec)
    assert len(fields) == 2
    assert fields[0]["field_name"] == "patient_id"

    assert detect_special_category("diagnosis_code") == ("HEALTH_DATA", DataSensitivity.CRITICAL)
    assert detect_special_category("fingerprint_hash") == ("BIOMETRIC_DATA", DataSensitivity.CRITICAL)
    assert detect_special_category("guardian_consent") == ("CHILDRENS_DATA", DataSensitivity.CRITICAL)
    assert detect_special_category("salary") == ("FINANCIAL_DATA", DataSensitivity.HIGH)


@pytest.mark.asyncio
async def test_prometheus_metrics_endpoint(async_client):
    res = await async_client.get("/metrics")
    assert res.status_code == 200
    assert "dpdp_scanner_up 1" in res.text
    assert "dpdp_scanner_http_requests_total" in res.text
