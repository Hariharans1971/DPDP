import re
from collections.abc import Sequence

from app.rules.patterns import (
    DATE_DMY_PATTERN,
    DATE_ISO_PATTERN,
    EMAIL_PATTERN,
    IPV4_PATTERN,
    IPV6_PATTERN,
    PHONE_E164_PATTERN,
    PHONE_IN_PATTERN,
)

_BOOL_VALUES = frozenset({"true", "false", "yes", "no", "0", "1", "t", "f", "y", "n"})
_UUID_PATTERN = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_INT_PATTERN = re.compile(r"^-?\d+$")
_DEC_PATTERN = re.compile(r"^-?\d[\d,]*\.\d+$")
_ALNUM_CODE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{4,24}$")


def infer_column_data_type(values: Sequence[str]) -> str:
    """Infer deterministic column data type from non-empty sample values."""
    cleaned = [
        v.strip()
        for v in values
        if v is not None and v.strip() and v.strip().upper() not in {"NULL", "NONE", "N/A", "NA", "-"}
    ]
    if not cleaned:
        return "empty"

    total = len(cleaned)
    threshold = max(1, int(total * 0.75))

    if sum(1 for v in cleaned if EMAIL_PATTERN.match(v)) >= threshold:
        return "email"
    if sum(1 for v in cleaned if IPV4_PATTERN.match(v) or IPV6_PATTERN.match(v)) >= threshold:
        return "ip_address"
    if sum(1 for v in cleaned if _UUID_PATTERN.match(v)) >= threshold:
        return "uuid"
    if sum(1 for v in cleaned if DATE_ISO_PATTERN.match(v) or DATE_DMY_PATTERN.match(v)) >= threshold:
        return "date"
    if sum(1 for v in cleaned if v.lower() in _BOOL_VALUES) >= threshold:
        return "boolean"
    if sum(1 for v in cleaned if _INT_PATTERN.match(v)) >= threshold:
        # Check whether integers resemble phone numbers
        if sum(1 for v in cleaned if PHONE_IN_PATTERN.match(v)) >= threshold:
            return "phone"
        avg_len = sum(len(v.lstrip("-")) for v in cleaned) / total
        if avg_len >= 9:
            return "numeric_identifier"
        return "integer"
    if sum(1 for v in cleaned if PHONE_IN_PATTERN.match(v) or (v.startswith("+") and PHONE_E164_PATTERN.match(re.sub(r"[\s-]", "", v)))) >= threshold:
        return "phone"
    if sum(1 for v in cleaned if _DEC_PATTERN.match(v)) >= threshold:
        return "decimal"
    if sum(1 for v in cleaned if _ALNUM_CODE_PATTERN.match(v) and any(c.isdigit() for c in v) and any(c.isalpha() for c in v)) >= threshold:
        return "alphanumeric_code"
    if any(len(v) > 40 or " " in v for v in cleaned):
        return "free_text"
    return "string"
