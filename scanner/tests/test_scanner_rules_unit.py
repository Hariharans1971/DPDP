"""Unit tests for deterministic scanner rules, pattern matchers, and field classifier."""

from __future__ import annotations

import hashlib

import pytest

from app.classifiers.field_classifier import FieldClassifier, normalize_field_name
from app.detectors.base import ExtractedField
from app.models.enums import DataSensitivity
from app.rules.catalog import (
    DEFAULT_BUSINESS_RULE,
    PERSONAL_DATA_RULES,
    get_rule_for_type,
)
from app.rules.patterns import (
    hash_sample_value,
    is_valid_luhn,
    is_valid_verhoeff,
    match_value_patterns,
)


def test_rule_catalog_integrity():
    """Every catalog rule defines required DPDP metadata and valid sensitivity."""
    assert len(PERSONAL_DATA_RULES) >= 20
    for key, rule in PERSONAL_DATA_RULES.items():
        assert rule.data_type == key
        assert isinstance(rule.sensitivity, DataSensitivity)
        assert rule.recommended_purpose
        assert rule.recommended_lawful_basis
        assert rule.recommended_retention_period
        assert len(rule.recommended_controls) >= 1

    assert get_rule_for_type("NON_EXISTENT_TYPE") == DEFAULT_BUSINESS_RULE


def test_normalize_field_name():
    assert normalize_field_name("aadhaarNumber") == "aadhaar_number"
    assert normalize_field_name("Customer-Email.Addr") == "customer_email_addr"
    assert normalize_field_name("  PAN_Card  ") == "pan_card"


def test_hash_sample_value_normalizes_and_excludes_nulls():
    assert hash_sample_value(None) is None
    assert hash_sample_value("") is None
    assert hash_sample_value("NULL") is None
    assert hash_sample_value("N/A") is None
    assert hash_sample_value("-") is None
    expected = hashlib.sha256(b"ABCDE1234F").hexdigest()
    assert hash_sample_value("  ABCDE1234F ") == expected


@pytest.mark.parametrize(
    "digits,expected",
    [
        ("4532015112830366", True),
        ("4532015112830367", False),
        ("12345", False),
        ("453201511283036a", False),
    ],
)
def test_luhn_validator(digits: str, expected: bool):
    assert is_valid_luhn(digits) is expected


def test_verhoeff_checksum_validator():
    assert is_valid_verhoeff("12345678901") is False
    assert is_valid_verhoeff("abcdefghijkl") is False
    assert isinstance(is_valid_verhoeff("234123412347"), bool)


@pytest.mark.parametrize(
    "sample,expected_type",
    [
        ("priya.nair@example.in", "EMAIL"),
        ("priya@okicici", "UPI_ID"),
        ("ABCDE1234F", "PAN"),
        ("HDFC0001234", "IFSC_CODE"),
        ("A1234567", "PASSPORT"),
        ("MH12 20191234567", "DRIVING_LICENCE"),
        ("+91 9876543210", "PHONE_NUMBER"),
        ("192.168.1.42", "IP_ADDRESS"),
        ("00:1A:2B:3C:4D:5E", "DEVICE_ID"),
        ("12.9716, 77.5946", "LOCATION_DATA"),
        ("Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "USER_AGENT"),
    ],
)
def test_value_pattern_matchers(sample: str, expected_type: str):
    matches = match_value_patterns(sample)
    matched_types = {m.data_type for m in matches}
    assert expected_type in matched_types


def test_classifier_name_value_corroboration_and_mismatch():
    classifier = FieldClassifier()

    # Exact name + matching value -> high confidence, no review
    corroborated = classifier.classify(
        ExtractedField(
            field_name="email",
            location="csv:column:email",
            sample_values=("alice@acme.in", "bob@acme.in"),
        )
    )
    assert corroborated.detected_data_type == "EMAIL"
    assert corroborated.confidence_score >= 0.90
    assert corroborated.needs_review is False

    # Generic column containing PANs -> detected via regex & flagged for review
    unrecognized_col = classifier.classify(
        ExtractedField(
            field_name="misc_reference",
            location="csv:column:misc_reference",
            sample_values=("ABCDE1234F", "FGHIJ5678K"),
        )
    )
    assert unrecognized_col.detected_data_type == "PAN"
    assert unrecognized_col.needs_review is True

    # Non-person "name" inside product table context -> non-personal business data
    product_name = classifier.classify(
        ExtractedField(
            field_name="name",
            location="sql:table:products.name",
            context_hints=("products",),
        )
    )
    assert product_name.detected_data_type == "NON_PERSONAL_BUSINESS_DATA"
    assert product_name.sensitivity == DataSensitivity.LOW


def test_classifier_excludes_non_personal_identifiers():
    classifier = FieldClassifier()
    res = classifier.classify(
        ExtractedField(
            field_name="order_id",
            location="csv:column:order_id",
            sample_values=("1000000001", "1000000002"),
        )
    )
    assert res.detected_data_type == "NON_PERSONAL_BUSINESS_DATA"
    assert res.sensitivity == DataSensitivity.LOW
