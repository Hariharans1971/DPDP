import csv
import io

from app.detectors.base import (
    BaseDetector,
    ExtractedField,
    ParseResult,
    ScanParseError,
    decode_bytes_safely,
)
from app.detectors.type_inference import infer_column_data_type


class CsvDetector(BaseDetector):
    """Deterministic CSV header + column sample extractor."""

    MAX_SAMPLE_ROWS = 200

    def detect(self, content: bytes, source_name: str = "data.csv") -> ParseResult:
        text = decode_bytes_safely(content)
        stripped = text.strip()
        if not stripped:
            raise ScanParseError("CSV file is empty.")

        stream = io.StringIO(stripped, newline="")
        try:
            reader = csv.reader(stream)
            rows = list(reader)
        except csv.Error as exc:
            raise ScanParseError(f"Malformed CSV syntax: {exc}") from exc

        if not rows:
            raise ScanParseError("CSV file contains no rows.")

        raw_headers = [col.strip() for col in rows[0]]
        if not any(raw_headers):
            raise ScanParseError("CSV header row is empty.")

        if len(raw_headers) == 1 and (";" in raw_headers[0] or "\t" in raw_headers[0]):
            # Retry with sniffed delimiter if comma split produced a single delimited header
            delimiter = "\t" if "\t" in raw_headers[0] else ";"
            try:
                rows = list(csv.reader(io.StringIO(stripped, newline=""), delimiter=delimiter))
                raw_headers = [col.strip() for col in rows[0]]
            except csv.Error as exc:
                raise ScanParseError(f"Malformed CSV syntax: {exc}") from exc

        col_samples: dict[int, list[str]] = {idx: [] for idx in range(len(raw_headers))}
        warnings: list[str] = []
        malformed_rows = 0

        data_rows = rows[1 : 1 + self.MAX_SAMPLE_ROWS]
        for row in data_rows:
            if not any(cell.strip() for cell in row):
                continue
            if len(row) != len(raw_headers):
                malformed_rows += 1
                if len(row) < len(raw_headers):
                    row = row + [""] * (len(raw_headers) - len(row))
                else:
                    row = row[: len(raw_headers)]
            for idx, value in enumerate(row):
                col_samples[idx].append(value.strip())

        if malformed_rows > 0:
            warnings.append(
                f"{malformed_rows} CSV row(s) had inconsistent column counts and were normalized."
            )

        fields: list[ExtractedField] = []
        seen_names: dict[str, int] = {}
        for idx, header in enumerate(raw_headers):
            field_name = header or f"column_{idx + 1}"
            seen_names[field_name] = seen_names.get(field_name, 0) + 1
            if seen_names[field_name] > 1:
                warnings.append(f"Duplicate CSV header '{field_name}' detected at column {idx + 1}.")
                continue

            samples = tuple(s for s in col_samples[idx] if s)
            inferred = infer_column_data_type(samples)
            fields.append(
                ExtractedField(
                    field_name=field_name,
                    location=f"csv:column:{field_name}",
                    declared_type=inferred if inferred != "empty" else "string",
                    sample_values=samples[:50],
                    is_required=bool(samples) and len(samples) == len(data_rows),
                    is_encrypted="encrypt" in field_name.lower() or "hash" in field_name.lower(),
                    context_hints=(source_name,),
                )
            )

        if not fields:
            raise ScanParseError("CSV file did not yield any valid columns.")

        return ParseResult(
            fields=fields,
            total_items_scanned=len(data_rows),
            warnings=warnings,
        )
