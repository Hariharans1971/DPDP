import json
from typing import Any

from app.detectors.base import (
    BaseDetector,
    ExtractedField,
    ParseResult,
    ScanParseError,
    decode_bytes_safely,
)


class JsonFormDetector(BaseDetector):
    """Deterministic parser for JSON forms, JSON Schema, and sample JSON payloads."""

    def detect(self, content: bytes, source_name: str = "form.json") -> ParseResult:
        text = decode_bytes_safely(content)
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ScanParseError(f"Malformed JSON definition: {exc.msg} (line {exc.lineno}).") from exc

        fields: list[ExtractedField] = []
        warnings: list[str] = []

        if isinstance(payload, dict):
            if "properties" in payload and isinstance(payload["properties"], dict):
                required_set = set(payload.get("required") or [])
                self._extract_json_schema_properties(
                    payload["properties"],
                    prefix="json:properties",
                    required_set=required_set,
                    out=fields,
                    form_title=str(payload.get("title") or source_name),
                )
            elif any(k in payload for k in ("fields", "controls", "questions", "inputs")):
                for key in ("fields", "controls", "questions", "inputs"):
                    items = payload.get(key)
                    if isinstance(items, list):
                        self._extract_form_field_list(
                            items,
                            prefix=f"json:{key}",
                            out=fields,
                            form_title=str(payload.get("title") or payload.get("name") or source_name),
                        )
            else:
                self._extract_generic_object(payload, prefix="json", out=fields, form_title=source_name)
        elif isinstance(payload, list):
            if not payload:
                raise ScanParseError("JSON array definition is empty.")
            if all(isinstance(item, dict) and ("name" in item or "field_name" in item or "key" in item) for item in payload):
                self._extract_form_field_list(payload, prefix="json:fields", out=fields, form_title=source_name)
            elif all(isinstance(item, dict) for item in payload):
                self._extract_record_samples(payload, prefix="json", out=fields, source_name=source_name)
            else:
                raise ScanParseError("Unsupported JSON array structure for field extraction.")
        else:
            raise ScanParseError("JSON root must be an object or array of field definitions.")

        if not fields:
            raise ScanParseError("No fields could be extracted from JSON definition.")

        return ParseResult(
            fields=fields,
            total_items_scanned=len(fields),
            warnings=warnings,
        )

    def _extract_json_schema_properties(
        self,
        properties: dict[str, Any],
        prefix: str,
        required_set: set[str],
        out: list[ExtractedField],
        form_title: str,
    ) -> None:
        for prop_name, spec in properties.items():
            if not isinstance(spec, dict):
                continue
            loc = f"{prefix}.{prop_name}"
            nested_props = spec.get("properties")
            if isinstance(nested_props, dict):
                nested_req = set(spec.get("required") or [])
                self._extract_json_schema_properties(
                    nested_props,
                    prefix=loc,
                    required_set=nested_req,
                    out=out,
                    form_title=form_title,
                )
                continue

            items = spec.get("items")
            if isinstance(items, dict) and isinstance(items.get("properties"), dict):
                nested_req = set(items.get("required") or [])
                self._extract_json_schema_properties(
                    items["properties"],
                    prefix=f"{loc}[]",
                    required_set=nested_req,
                    out=out,
                    form_title=form_title,
                )
                continue

            declared_type = str(spec.get("format") or spec.get("type") or "string")
            desc_parts = [
                str(spec[k]).strip()
                for k in ("title", "label", "description")
                if spec.get(k)
            ]
            samples: list[str] = []
            for sample_key in ("example", "default"):
                val = spec.get(sample_key)
                if val is not None and not isinstance(val, (dict, list)):
                    samples.append(str(val))
            if isinstance(spec.get("examples"), list):
                for ex in spec["examples"][:10]:
                    if ex is not None and not isinstance(ex, (dict, list)):
                        samples.append(str(ex))

            out.append(
                ExtractedField(
                    field_name=str(prop_name),
                    location=loc,
                    declared_type=declared_type,
                    description=" | ".join(desc_parts) if desc_parts else None,
                    sample_values=tuple(s for s in samples if s.strip()),
                    is_required=prop_name in required_set,
                    is_encrypted=bool(spec.get("encrypted") or "encrypt" in str(prop_name).lower()),
                    context_hints=(form_title,),
                )
            )

    def _extract_form_field_list(
        self,
        items: list[Any],
        prefix: str,
        out: list[ExtractedField],
        form_title: str,
    ) -> None:
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            name = item.get("name") or item.get("field_name") or item.get("key") or item.get("id")
            if not name:
                continue
            name_str = str(name).strip()
            declared_type = str(item.get("type") or item.get("inputType") or item.get("data_type") or "string")
            desc_parts = [
                str(item[k]).strip()
                for k in ("label", "title", "description", "placeholder")
                if item.get(k)
            ]
            samples: list[str] = []
            for skey in ("sample", "sample_value", "example", "default", "value"):
                val = item.get(skey)
                if val is not None and not isinstance(val, (dict, list)):
                    samples.append(str(val))

            out.append(
                ExtractedField(
                    field_name=name_str,
                    location=f"{prefix}.{name_str or idx}",
                    declared_type=declared_type,
                    description=" | ".join(desc_parts) if desc_parts else None,
                    sample_values=tuple(s for s in samples if s.strip()),
                    is_required=bool(item.get("required", False)),
                    is_encrypted=bool(item.get("encrypted", False)),
                    context_hints=(form_title,),
                )
            )

    def _extract_generic_object(
        self,
        obj: dict[str, Any],
        prefix: str,
        out: list[ExtractedField],
        form_title: str,
    ) -> None:
        for key, value in obj.items():
            loc = f"{prefix}.{key}"
            if isinstance(value, dict):
                self._extract_generic_object(value, prefix=loc, out=out, form_title=form_title)
            elif isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
                self._extract_record_samples(value, prefix=loc, out=out, source_name=form_title)
            else:
                sample_tuple = (
                    (str(value),)
                    if value is not None and not isinstance(value, (dict, list)) and str(value).strip()
                    else ()
                )
                out.append(
                    ExtractedField(
                        field_name=str(key),
                        location=loc,
                        declared_type=type(value).__name__,
                        sample_values=sample_tuple,
                        context_hints=(form_title,),
                    )
                )

    def _extract_record_samples(
        self,
        records: list[dict[str, Any]],
        prefix: str,
        out: list[ExtractedField],
        source_name: str,
    ) -> None:
        key_samples: dict[str, list[str]] = {}
        for rec in records[:100]:
            for key, val in rec.items():
                if val is None or isinstance(val, (dict, list)):
                    key_samples.setdefault(str(key), [])
                else:
                    s = str(val).strip()
                    bucket = key_samples.setdefault(str(key), [])
                    if s:
                        bucket.append(s)

        for key, samples in key_samples.items():
            out.append(
                ExtractedField(
                    field_name=key,
                    location=f"{prefix}.{key}",
                    declared_type="string",
                    sample_values=tuple(samples[:50]),
                    context_hints=(source_name,),
                )
            )
