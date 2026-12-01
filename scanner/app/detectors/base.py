from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class ScanParseError(Exception):
    """Raised when an input source cannot be parsed safely."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class ExtractedField:
    """Normalized field extracted from CSV, SQL, JSON, or manual entries.

    Note: sample_values are transient in-memory values used strictly for
    deterministic regex/type inference and SHA-256 hashing. Never log or
    persist raw sample_values.
    """

    field_name: str
    location: str
    declared_type: str | None = None
    description: str | None = None
    sample_values: tuple[str, ...] = ()
    is_required: bool = False
    is_encrypted: bool = False
    context_hints: tuple[str, ...] = ()


@dataclass
class ParseResult:
    """Container returned by format detectors."""

    fields: list[ExtractedField] = field(default_factory=list)
    total_items_scanned: int = 0
    warnings: list[str] = field(default_factory=list)


def decode_bytes_safely(raw_bytes: bytes) -> str:
    """Decode uploaded bytes using UTF-8 (with BOM) or Latin-1 fallback."""
    if not raw_bytes:
        raise ScanParseError("Input file is empty.")
    if b"\x00" in raw_bytes[:4096]:
        raise ScanParseError("Binary or null-byte corrupted file cannot be scanned as text.")
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("latin-1")


class BaseDetector(ABC):
    """Abstract interface for format-specific schema/data detectors."""

    @abstractmethod
    def detect(self, content: bytes, source_name: str = "source") -> ParseResult:
        """Extract structured field descriptors from raw content bytes."""
        raise NotImplementedError
