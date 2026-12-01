"""Enterprise Excel (.xlsx), OpenAPI schema, and special-category DPDP detectors."""

from __future__ import annotations

import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from typing import Any

from app.models.enums import DataSensitivity

SPECIAL_CATEGORY_PATTERNS: list[tuple[str, DataSensitivity, re.Pattern[str]]] = [
    (
        "HEALTH_DATA",
        DataSensitivity.CRITICAL,
        re.compile(r"(diagnosis|medical|blood_group|icd_code|prescription|patient_id|health)", re.I),
    ),
    (
        "BIOMETRIC_DATA",
        DataSensitivity.CRITICAL,
        re.compile(r"(biometric|fingerprint|iris|face_template|voiceprint|retina)", re.I),
    ),
    (
        "CHILDRENS_DATA",
        DataSensitivity.CRITICAL,
        re.compile(r"(child_age|guardian_consent|minor_dob|student_dob|pediatric)", re.I),
    ),
    (
        "FINANCIAL_DATA",
        DataSensitivity.HIGH,
        re.compile(r"(bank_account|card_number|cvv|salary|income|tax_id|upi_id)", re.I),
    ),
]


def extract_xlsx_headers(xlsx_bytes: bytes) -> list[str]:
    """Extract column headers from the first worksheet of an .xlsx archive safely."""
    headers: list[str] = []
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes), "r") as zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.iter():
                if si.tag.endswith("}t") or si.tag == "t":
                    shared_strings.append(si.text or "")

        sheet_name = next(
            (n for n in sorted(zf.namelist()) if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")),
            None,
        )
        if not sheet_name:
            return headers

        sheet_root = ET.fromstring(zf.read(sheet_name))
        for row in sheet_root.iter():
            if row.tag.endswith("}row") or row.tag == "row":
                for cell in row:
                    cell_type = cell.attrib.get("t", "")
                    val_text = ""
                    for child in cell:
                        if child.tag.endswith("}v") or child.tag == "v":
                            val_text = child.text or ""
                    if cell_type == "s" and val_text.isdigit():
                        idx = int(val_text)
                        if 0 <= idx < len(shared_strings):
                            headers.append(shared_strings[idx].strip())
                    elif val_text:
                        headers.append(val_text.strip())
                break
    return [h for h in headers if h]


def extract_openapi_fields(spec_json_or_dict: str | dict[str, Any]) -> list[dict[str, str]]:
    """Extract schema property names and types from an OpenAPI 3.x specification."""
    spec = json.loads(spec_json_or_dict) if isinstance(spec_json_or_dict, str) else spec_json_or_dict
    schemas = spec.get("components", {}).get("schemas", {})
    results: list[dict[str, str]] = []
    for schema_name, schema_def in schemas.items():
        props = schema_def.get("properties", {}) if isinstance(schema_def, dict) else {}
        for prop_name, prop_meta in props.items():
            prop_type = prop_meta.get("type", "string") if isinstance(prop_meta, dict) else "string"
            results.append(
                {
                    "schema": str(schema_name),
                    "field_name": str(prop_name),
                    "data_type": str(prop_type),
                }
            )
    return results


def detect_special_category(field_name: str) -> tuple[str, DataSensitivity] | None:
    """Detect DPDP special-category / sensitive personal data indicators by field name."""
    for category, sensitivity, pattern in SPECIAL_CATEGORY_PATTERNS:
        if pattern.search(field_name):
            return category, sensitivity
    return None
