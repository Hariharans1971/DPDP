from __future__ import annotations

import hashlib
import re
from typing import Any

_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.IGNORECASE)
_IN_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
_SECRET_RE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|Bearer\s+[A-Za-z0-9._-]{12,})\b", re.IGNORECASE)


def hash_identifier(value: str | None) -> str | None:
    """Return SHA-256 hex digest of a normalized identifier for privacy-safe lookup."""
    if not value or not value.strip():
        return None
    normalized = value.strip().lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def mask_email(email: str | None) -> str | None:
    """Mask email address local-part while preserving domain for display and filtering."""
    if not email or not email.strip():
        return None
    cleaned = email.strip()
    if "@" not in cleaned:
        return "***"
    local, domain = cleaned.split("@", 1)
    if len(local) <= 1:
        masked_local = "*"
    elif len(local) == 2:
        masked_local = f"{local[0]}*"
    else:
        masked_local = f"{local[:2]}***"
    return f"{masked_local}@{domain.lower()}"


def mask_phone(phone: str | None) -> str | None:
    """Mask phone number, retaining only the last 4 digits."""
    if not phone or not phone.strip():
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) <= 4:
        return "****"
    return ("*" * max(6, len(digits) - 4)) + digits[-4:]


def sanitize_free_text(text: str | None) -> str | None:
    """Redact accidental Aadhaar, PAN, or mobile numbers from free-text fields."""
    if text is None:
        return None
    redacted = _AADHAAR_RE.sub("[REDACTED_AADHAAR]", text)
    redacted = _PAN_RE.sub("[REDACTED_PAN]", redacted)
    redacted = _IN_PHONE_RE.sub(lambda m: mask_phone(m.group(0)) or "******", redacted)
    return redacted


def sanitize_for_llm(text: str | None) -> str:
    """Strictly mask/redact emails, phones, Aadhaar, PAN, cards, and secrets before LLM or logging."""
    if not text:
        return ""
    redacted = _SECRET_RE.sub("[REDACTED_SECRET]", text)
    redacted = _AADHAAR_RE.sub("[REDACTED_AADHAAR]", redacted)
    redacted = _PAN_RE.sub("[REDACTED_PAN]", redacted)
    redacted = _CARD_RE.sub("[REDACTED_CARD]", redacted)
    redacted = _EMAIL_RE.sub(lambda m: mask_email(m.group(0)) or "***@***", redacted)
    redacted = _IN_PHONE_RE.sub(lambda m: mask_phone(m.group(0)) or "******", redacted)
    return redacted


def safe_csv_cell(value: Any) -> str:
    """Prevent CSV formula injection and normalize cell values."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in {"=", "+", "-", "@"}:
        return f"'{text}"
    return text
