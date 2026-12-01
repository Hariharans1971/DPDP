import hashlib
import json
from pathlib import Path

import pytest

from app.classifiers import FieldClassifier
from app.detectors import (
    CsvDetector,
    JsonFormDetector,
    ManualEntryDetector,
    ScanParseError,
    SqlSchemaDetector,
)
from app.models.enums import DataSensitivity
from app.rules import is_valid_luhn, is_valid_verhoeff

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _classify_all(fields):
    classifier = FieldClassifier()
    return {res.field_name: res for res in (classifier.classify(f) for f in fields)}


def test_csv_fixture_detection_and_hashing():
    """Verify CSV fixture detects PII categories, hashes samples, and flags uncertain columns."""
    raw = (FIXTURES_DIR / "sample_customers.csv").read_bytes()
    parsed = CsvDetector().detect(raw, source_name="sample_customers.csv")
    results = _classify_all(parsed.fields)

    assert results["aadhaar_number"].detected_data_type == "AADHAAR"
    assert results["aadhaar_number"].sensitivity == DataSensitivity.CRITICAL
    assert results["aadhaar_number"].sample_value_hash == hashlib.sha256(b"3245 6789 0123").hexdigest()
    assert "3245 6789 0123" not in repr(results["aadhaar_number"])

    assert results["pan_number"].detected_data_type == "PAN"
    assert results["pan_number"].sensitivity == DataSensitivity.CRITICAL
    assert results["pan_number"].confidence_score >= 0.9

    assert results["email"].detected_data_type == "EMAIL"
    assert results["email"].sensitivity == DataSensitivity.HIGH

    assert results["phone_number"].detected_data_type == "PHONE_NUMBER"
    assert results["phone_number"].sensitivity == DataSensitivity.HIGH

    assert results["bank_account_no"].detected_data_type == "BANK_ACCOUNT_NUMBER"
    assert results["bank_account_no"].sensitivity == DataSensitivity.CRITICAL

    assert results["ifsc_code"].detected_data_type == "IFSC_CODE"
    assert results["ifsc_code"].sensitivity == DataSensitivity.HIGH

    assert results["upi_id"].detected_data_type == "UPI_ID"
    assert results["upi_id"].sensitivity == DataSensitivity.CRITICAL

    assert results["salary"].detected_data_type == "SALARY"
    assert results["salary"].sensitivity == DataSensitivity.HIGH

    assert results["ip_address"].detected_data_type == "IP_ADDRESS"
    assert results["ip_address"].sensitivity == DataSensitivity.MEDIUM

    # Generic 'notes' column containing emails must be detected via regex and flagged for review
    assert results["notes"].detected_data_type == "EMAIL"
    assert results["notes"].needs_review is True

    # Non-personal business fields must be LOW sensitivity
    assert results["order_id"].detected_data_type == "NON_PERSONAL_BUSINESS_DATA"
    assert results["order_id"].sensitivity == DataSensitivity.LOW
    assert results["product_name"].detected_data_type == "NON_PERSONAL_BUSINESS_DATA"
    assert results["product_name"].sensitivity == DataSensitivity.LOW

    for res in results.values():
        assert res.recommended_purpose
        assert res.recommended_lawful_basis
        assert res.recommended_retention_period
        assert isinstance(res.recommended_controls, list) and len(res.recommended_controls) > 0


def test_sql_fixture_detection_all_categories():
    """Verify SQL DDL fixture extracts columns across all 5 personal-data categories."""
    raw = (FIXTURES_DIR / "sample_schema.sql").read_bytes()
    parsed = SqlSchemaDetector().detect(raw, source_name="sample_schema.sql")
    assert parsed.total_items_scanned == 1
    results = _classify_all(parsed.fields)

    expected = {
        "employee_id": ("EMPLOYEE_ID", DataSensitivity.MEDIUM),
        "full_name": ("FULL_NAME", DataSensitivity.HIGH),
        "email": ("EMAIL", DataSensitivity.HIGH),
        "phone_number": ("PHONE_NUMBER", DataSensitivity.HIGH),
        "date_of_birth": ("DATE_OF_BIRTH", DataSensitivity.HIGH),
        "aadhaar_number": ("AADHAAR", DataSensitivity.CRITICAL),
        "pan_card": ("PAN", DataSensitivity.CRITICAL),
        "passport_no": ("PASSPORT", DataSensitivity.CRITICAL),
        "driving_licence_no": ("DRIVING_LICENCE", DataSensitivity.HIGH),
        "residential_address": ("ADDRESS", DataSensitivity.HIGH),
        "salary": ("SALARY", DataSensitivity.HIGH),
        "designation": ("DESIGNATION", DataSensitivity.MEDIUM),
        "performance_review": ("PERFORMANCE_REVIEW", DataSensitivity.HIGH),
        "resume_url": ("RESUME", DataSensitivity.HIGH),
        "health_information": ("HEALTH_INFORMATION", DataSensitivity.CRITICAL),
        "biometric_template": ("BIOMETRIC_DATA", DataSensitivity.CRITICAL),
        "religion": ("RELIGION", DataSensitivity.HIGH),
        "caste": ("CASTE", DataSensitivity.HIGH),
        "sexual_orientation": ("SEXUAL_ORIENTATION", DataSensitivity.CRITICAL),
        "criminal_history": ("CRIMINAL_HISTORY", DataSensitivity.CRITICAL),
        "voter_id": ("GOVERNMENT_ID", DataSensitivity.HIGH),
        "last_login_ip": ("IP_ADDRESS", DataSensitivity.MEDIUM),
        "device_id": ("DEVICE_ID", DataSensitivity.MEDIUM),
        "user_agent": ("USER_AGENT", DataSensitivity.MEDIUM),
        "department_code": ("NON_PERSONAL_BUSINESS_DATA", DataSensitivity.LOW),
    }

    for col, (dtype, sens) in expected.items():
        assert results[col].detected_data_type == dtype, f"Mismatch for {col}"
        assert results[col].sensitivity == sens, f"Sensitivity mismatch for {col}"
        assert results[col].location == f"sql:table:employees.{col}"


def test_json_form_definition_detection():
    """Verify JSON Schema and form-builder field definitions are parsed and classified."""
    form_def = {
        "title": "Merchant KYC & Checkout Form",
        "fields": [
            {"name": "credit_card_number", "type": "text", "required": True},
            {"name": "annual_income", "type": "number", "required": False},
            {"name": "cookie_id", "type": "string"},
            {"name": "gps_location", "type": "string", "example": "12.9716, 77.5946"},
            {"name": "support_chat", "type": "textarea"},
            {"name": "doc_no", "type": "string", "description": "Generic reference"},
        ],
    }
    parsed = JsonFormDetector().detect(json.dumps(form_def).encode("utf-8"), source_name="kyc.json")
    results = _classify_all(parsed.fields)

    assert results["credit_card_number"].detected_data_type == "CARD_NUMBER"
    assert results["credit_card_number"].sensitivity == DataSensitivity.CRITICAL
    assert results["credit_card_number"].is_required is True

    assert results["annual_income"].detected_data_type == "INCOME"
    assert results["annual_income"].sensitivity == DataSensitivity.HIGH

    assert results["cookie_id"].detected_data_type == "COOKIE_ID"
    assert results["cookie_id"].sensitivity == DataSensitivity.MEDIUM

    assert results["gps_location"].detected_data_type == "LOCATION_DATA"
    assert results["gps_location"].sensitivity == DataSensitivity.MEDIUM
    assert results["gps_location"].sample_value_hash == hashlib.sha256(b"12.9716, 77.5946").hexdigest()

    assert results["support_chat"].detected_data_type == "SUPPORT_CHAT"
    assert results["support_chat"].sensitivity == DataSensitivity.MEDIUM

    # Uncertain field hint flagged for review
    assert results["doc_no"].needs_review is True


def test_manual_entry_detection():
    """Verify manual field entry payloads (matching web storage JSON format) are classified."""
    payload = {
        "source": "HR Intake Register",
        "fields": [
            {"name": "aadhaar", "type": "string", "description": "Employee UIDAI number"},
            {"name": "personal_email", "type": "email", "description": "Backup contact"},
            {"name": "cost_center", "type": "string", "description": "Internal accounting code"},
        ],
    }
    parsed = ManualEntryDetector().detect(json.dumps(payload).encode("utf-8"), source_name="manual")
    results = _classify_all(parsed.fields)

    assert results["aadhaar"].detected_data_type == "AADHAAR"
    assert results["aadhaar"].sensitivity == DataSensitivity.CRITICAL
    assert results["personal_email"].detected_data_type == "EMAIL"
    assert results["cost_center"].detected_data_type == "NON_PERSONAL_BUSINESS_DATA"
    assert results["cost_center"].sensitivity == DataSensitivity.LOW


def test_checksum_validators_and_malformed_inputs():
    """Verify deterministic Luhn/Verhoeff validators and graceful parse failures."""
    assert is_valid_luhn("4532015112830366") is True
    assert is_valid_luhn("4532015112830367") is False
    # Verhoeff check: 234123412347? Let's verify invalid vs valid behavior deterministically
    assert is_valid_verhoeff("12345678901") is False  # wrong length

    with pytest.raises(ScanParseError):
        CsvDetector().detect(b"")

    with pytest.raises(ScanParseError):
        CsvDetector().detect(b"\x00\x01\x02binary")

    with pytest.raises(ScanParseError):
        SqlSchemaDetector().detect(b"SELECT * FROM users;")

    with pytest.raises(ScanParseError):
        SqlSchemaDetector().detect(b"CREATE TABLE broken (id INT;")

    with pytest.raises(ScanParseError):
        JsonFormDetector().detect(b"{not-valid-json")

    with pytest.raises(ScanParseError):
        ManualEntryDetector().detect(b'{"fields": []}')
