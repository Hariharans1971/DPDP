import json
from collections.abc import Sequence
from typing import Any

from app.detectors.base import (
    BaseDetector,
    ExtractedField,
    ParseResult,
    ScanParseError,
    decode_bytes_safely,
)


class ManualEntryDetector(BaseDetector):
    """Deterministic extractor for manual field entry payloads."""

    def detect(self, content: bytes, source_name: str = "manual") -> ParseResult:
        text = decode_bytes_safely(content)
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ScanParseError(f"Malformed manual fields JSON: {exc.msg}.") from exc

        if isinstance(payload, dict):
            raw_fields = payload.get("fields")
            resolved_source = str(payload.get("source") or source_name)
        elif isinstance(payload, list):
            raw_fields = payload
            resolved_source = source_name
        else:
            raise ScanParseError("Manual field entries payload must be a JSON object or array.")

        if not isinstance(raw_fields, list) or not raw_fields:
            raise ScanParseError("Manual field entries contain no field definitions.")

        return self.detect_from_entries(raw_fields, source_name=resolved_source)

    def detect_from_entries(
        self, entries: Sequence[dict[str, Any]], source_name: str = "manual"
    ) -> ParseResult:
        """Extract normalized fields directly from validated manual field dicts."""
        if not entries:
            raise ScanParseError("Manual field entries list is empty.")

        fields: list[ExtractedField] = []
        warnings: list[str] = []

        for idx, entry in enumerate(entries):
            if not isinstance(entry, dict):
                warnings.append(f"Skipped invalid manual field entry at index {idx}.")
                continue
            raw_name = entry.get("name") or entry.get("field_name")
            if not raw_name or not str(raw_name).strip():
                warnings.append(f"Skipped manual field entry without a name at index {idx}.")
                continue

            field_name = str(raw_name).strip()
            declared_type = str(entry.get("type") or entry.get("data_type") or "string").strip()
            description = str(entry["description"]).strip() if entry.get("description") else None
            sample = entry.get("sample_value") or entry.get("sample")
            samples = (str(sample).strip(),) if sample is not None and str(sample).strip() else ()

            fields.append(
                ExtractedField(
                    field_name=field_name,
                    location=f"manual:{source_name}:{field_name}",
                    declared_type=declared_type,
                    description=description,
                    sample_values=samples,
                    is_required=bool(entry.get("is_required", entry.get("required", False))),
                    is_encrypted=bool(entry.get("is_encrypted", entry.get("encrypted", False))),
                    context_hints=(source_name,),
                )
            )

        if not fields:
            raise ScanParseError("No valid manual field entries found.")

        return ParseResult(
            fields=fields,
            total_items_scanned=len(entries),
            warnings=warnings,
        )
