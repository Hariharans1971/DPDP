import hashlib
import re
from dataclasses import dataclass
from re import Pattern

# Verhoeff tables for deterministic Aadhaar checksum validation
_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)


def is_valid_verhoeff(digits: str) -> bool:
    """Validate 12-digit Aadhaar checksum using the Verhoeff algorithm."""
    if not digits.isdigit() or len(digits) != 12:
        return False
    c = 0
    for idx, ch in enumerate(reversed(digits)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[idx % 8][int(ch)]]
    return c == 0


def is_valid_luhn(digits: str) -> bool:
    """Validate payment card number using the Luhn checksum."""
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        num = int(ch)
        if idx % 2 == 1:
            num *= 2
            if num > 9:
                num -= 9
        total += num
    return total % 10 == 0


def hash_sample_value(value: str | None) -> str | None:
    """Return SHA-256 hex digest of a non-empty sample value, never raw PII."""
    if value is None:
        return None
    normalized = str(value).strip()
    if not normalized or normalized.upper() in {"NULL", "NONE", "N/A", "NA", "-"}:
        return None
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ValuePatternMatch:
    """Result of matching a single sample value against deterministic regex rules."""

    data_type: str
    confidence: float
    validator_passed: bool | None = None


# Compiled deterministic regex patterns
EMAIL_PATTERN: Pattern[str] = re.compile(
    r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
)
AADHAAR_PATTERN: Pattern[str] = re.compile(
    r"^[2-9][0-9]{3}[\s-]?[0-9]{4}[\s-]?[0-9]{4}$"
)
PAN_PATTERN: Pattern[str] = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
_PAN_ENTITY_CODES = frozenset({"P", "C", "H", "A", "B", "G", "J", "L", "F", "T"})

PASSPORT_IN_PATTERN: Pattern[str] = re.compile(r"^[A-PR-WY][1-9]\d\s?\d{4}[1-9]$")
DRIVING_LICENCE_IN_PATTERN: Pattern[str] = re.compile(
    r"^[A-Z]{2}[-\s]?\d{2}[-\s]?(?:19|20)\d{2}\d{7}$"
)
IFSC_PATTERN: Pattern[str] = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
CARD_NUMBER_PATTERN: Pattern[str] = re.compile(
    r"^(?:\d[ -]?){13,19}$"
)
UPI_KNOWN_HANDLES = (
    "okicici",
    "okhdfcbank",
    "okaxis",
    "oksbi",
    "ybl",
    "ibl",
    "axl",
    "apl",
    "paytm",
    "upi",
    "icici",
    "hdfcbank",
    "sbi",
    "axisbank",
    "kotak",
    "indus",
    "federal",
    "airtel",
    "jio",
    "slice",
    "fbl",
    "waicici",
    "wahdfcbank",
    "wasbi",
    "waaxis",
)
UPI_PATTERN: Pattern[str] = re.compile(
    rf"^[a-zA-Z0-9._-]{{2,}}@(?:{'|'.join(UPI_KNOWN_HANDLES)})$",
    re.IGNORECASE,
)
PHONE_IN_PATTERN: Pattern[str] = re.compile(
    r"^(?:\+91[\s-]?|0)?[6-9]\d{9}$"
)
PHONE_E164_PATTERN: Pattern[str] = re.compile(r"^\+[1-9]\d{7,14}$")
IPV4_PATTERN: Pattern[str] = re.compile(
    r"^(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)$"
)
IPV6_PATTERN: Pattern[str] = re.compile(
    r"^(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}$|^::1$"
)
DATE_ISO_PATTERN: Pattern[str] = re.compile(
    r"^(?:19|20)\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])$"
)
DATE_DMY_PATTERN: Pattern[str] = re.compile(
    r"^(?:0[1-9]|[12]\d|3[01])[/-](?:0[1-9]|1[0-2])[/-](?:19|20)\d{2}$"
)
LAT_LONG_PATTERN: Pattern[str] = re.compile(
    r"^-?(?:[1-8]?\d(?:\.\d+)?|90(?:\.0+)?),\s*-?(?:180(?:\.0+)?|(?:1[0-7]\d|[1-9]?\d)(?:\.\d+)?)$"
)
USER_AGENT_PATTERN: Pattern[str] = re.compile(
    r"^(?:Mozilla/5\.0|Opera/|Dalvik/|okhttp/|curl/|PostmanRuntime/).+",
    re.IGNORECASE,
)
BANK_ACCOUNT_DIGITS_PATTERN: Pattern[str] = re.compile(r"^\d{9,18}$")
VOTER_ID_PATTERN: Pattern[str] = re.compile(r"^[A-Z]{3}[0-9]{7}$")
MAC_ADDRESS_PATTERN: Pattern[str] = re.compile(
    r"^(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$"
)
CURRENCY_AMOUNT_PATTERN: Pattern[str] = re.compile(
    r"^(?:INR|Rs\.?|₹|\$)?\s?\d{1,3}(?:,\d{2,3})*(?:\.\d{1,2})?$|^\d+(?:\.\d{1,2})?$"
)


def match_value_patterns(value: str) -> list[ValuePatternMatch]:
    """Match a single sample string against deterministic PII regex patterns."""
    text = value.strip()
    if not text or text.upper() in {"NULL", "NONE", "N/A", "NA"}:
        return []

    matches: list[ValuePatternMatch] = []

    if UPI_PATTERN.match(text):
        matches.append(ValuePatternMatch("UPI_ID", 0.96, True))
    elif EMAIL_PATTERN.match(text):
        matches.append(ValuePatternMatch("EMAIL", 0.96, True))

    if AADHAAR_PATTERN.match(text):
        digits = re.sub(r"[\s-]", "", text)
        valid_checksum = is_valid_verhoeff(digits)
        matches.append(
            ValuePatternMatch(
                "AADHAAR",
                0.97 if valid_checksum else 0.72,
                valid_checksum,
            )
        )

    if PAN_PATTERN.match(text.upper()):
        upper_text = text.upper()
        valid_entity = upper_text[3] in _PAN_ENTITY_CODES
        matches.append(
            ValuePatternMatch(
                "PAN",
                0.95 if valid_entity else 0.78,
                valid_entity,
            )
        )

    if IFSC_PATTERN.match(text.upper()):
        matches.append(ValuePatternMatch("IFSC_CODE", 0.92, True))

    if PASSPORT_IN_PATTERN.match(text.upper()):
        matches.append(ValuePatternMatch("PASSPORT", 0.85, True))

    if DRIVING_LICENCE_IN_PATTERN.match(text.upper()):
        matches.append(ValuePatternMatch("DRIVING_LICENCE", 0.90, True))

    if VOTER_ID_PATTERN.match(text.upper()):
        matches.append(ValuePatternMatch("GOVERNMENT_ID", 0.74, None))

    if CARD_NUMBER_PATTERN.match(text):
        digits = re.sub(r"[\s-]", "", text)
        if 13 <= len(digits) <= 19:
            luhn_ok = is_valid_luhn(digits)
            if luhn_ok:
                matches.append(ValuePatternMatch("CARD_NUMBER", 0.94, True))
            elif len(digits) == 16:
                matches.append(ValuePatternMatch("CARD_NUMBER", 0.62, False))

    if PHONE_IN_PATTERN.match(text) or (
        text.startswith("+") and PHONE_E164_PATTERN.match(re.sub(r"[\s-]", "", text))
    ):
        matches.append(ValuePatternMatch("PHONE_NUMBER", 0.88, True))

    if IPV4_PATTERN.match(text) or IPV6_PATTERN.match(text):
        matches.append(ValuePatternMatch("IP_ADDRESS", 0.93, True))

    if MAC_ADDRESS_PATTERN.match(text):
        matches.append(ValuePatternMatch("DEVICE_ID", 0.86, True))

    if LAT_LONG_PATTERN.match(text):
        matches.append(ValuePatternMatch("LOCATION_DATA", 0.88, True))

    if USER_AGENT_PATTERN.match(text):
        matches.append(ValuePatternMatch("USER_AGENT", 0.92, True))

    if DATE_ISO_PATTERN.match(text) or DATE_DMY_PATTERN.match(text):
        matches.append(ValuePatternMatch("DATE_OF_BIRTH", 0.55, None))

    if BANK_ACCOUNT_DIGITS_PATTERN.match(text) and not AADHAAR_PATTERN.match(text):
        # Plain 9-18 digit numbers could be order IDs, phone numbers, or bank accounts.
        matches.append(ValuePatternMatch("BANK_ACCOUNT_NUMBER", 0.45, None))

    return matches
