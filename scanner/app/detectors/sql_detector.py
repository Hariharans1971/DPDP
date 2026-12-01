import re

from app.detectors.base import (
    BaseDetector,
    ExtractedField,
    ParseResult,
    ScanParseError,
    decode_bytes_safely,
)

_CREATE_TABLE_RE = re.compile(
    r"CREATE\s+(?:TEMP(?:ORARY)?\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([^\s(]+)\s*\(",
    re.IGNORECASE,
)

_TABLE_CONSTRAINT_PREFIXES = (
    "PRIMARY KEY",
    "FOREIGN KEY",
    "CONSTRAINT",
    "UNIQUE",
    "CHECK",
    "INDEX",
    "KEY ",
    "FULLTEXT",
    "SPATIAL",
    "EXCLUDE",
)

_COMMENT_INLINE_RE = re.compile(r"\bCOMMENT\s+'([^']*)'", re.IGNORECASE)
_DEFAULT_LITERAL_RE = re.compile(r"\bDEFAULT\s+('[^']*'|\d+(?:\.\d+)?)", re.IGNORECASE)


def _strip_sql_comments(sql: str) -> str:
    """Remove -- line comments and /* ... */ block comments while preserving newlines."""
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    return re.sub(r"--[^\r\n]*", " ", no_block)


def _clean_identifier(raw: str) -> str:
    return raw.strip().strip('`"[]').split(".")[-1].strip('`"[]')


def _extract_balanced_parens(text: str, open_idx: int) -> tuple[str, int]:
    """Return substring inside balanced parentheses starting at open_idx."""
    depth = 0
    in_single = False
    in_double = False
    i = open_idx
    while i < len(text):
        ch = text[i]
        if ch == "'" and not in_double:
            if i + 1 < len(text) and text[i + 1] == "'":
                i += 2
                continue
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return text[open_idx + 1 : i], i
        i += 1
    raise ScanParseError("Malformed SQL DDL: unbalanced parentheses in CREATE TABLE statement.")


def _split_top_level_commas(body: str) -> list[str]:
    """Split CREATE TABLE body by top-level commas outside quotes and parentheses."""
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    in_single = False
    in_double = False
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "'" and not in_double:
            in_single = not in_single
            current.append(ch)
        elif ch == '"' and not in_single:
            in_double = not in_double
            current.append(ch)
        elif not in_single and not in_double:
            if ch == "(":
                depth += 1
                current.append(ch)
            elif ch == ")":
                depth = max(0, depth - 1)
                current.append(ch)
            elif ch == "," and depth == 0:
                item = "".join(current).strip()
                if item:
                    parts.append(item)
                current = []
                i += 1
                continue
            else:
                current.append(ch)
        else:
            current.append(ch)
        i += 1

    tail = "".join(current).strip()
    if tail:
        parts.append(tail)
    return parts


class SqlSchemaDetector(BaseDetector):
    """Deterministic SQL DDL (CREATE TABLE) parser and column extractor."""

    def detect(self, content: bytes, source_name: str = "schema.sql") -> ParseResult:
        raw_sql = decode_bytes_safely(content)
        cleaned_sql = _strip_sql_comments(raw_sql)
        if not cleaned_sql.strip():
            raise ScanParseError("SQL schema file is empty.")

        fields: list[ExtractedField] = []
        warnings: list[str] = []
        tables_scanned = 0

        pos = 0
        while True:
            match = _CREATE_TABLE_RE.search(cleaned_sql, pos)
            if not match:
                break

            table_name = _clean_identifier(match.group(1))
            open_paren_idx = match.end() - 1
            body, close_paren_idx = _extract_balanced_parens(cleaned_sql, open_paren_idx)
            pos = close_paren_idx + 1
            tables_scanned += 1

            definitions = _split_top_level_commas(body)
            if not definitions:
                warnings.append(f"Table '{table_name}' has no column definitions.")
                continue

            for col_def in definitions:
                upper_def = col_def.upper().lstrip()
                if upper_def.startswith(_TABLE_CONSTRAINT_PREFIXES):
                    continue

                parsed = self._parse_column_definition(col_def, table_name)
                if parsed is not None:
                    fields.append(parsed)

        if tables_scanned == 0:
            raise ScanParseError("No valid CREATE TABLE statements found in SQL schema.")
        if not fields:
            raise ScanParseError("SQL schema tables did not contain any valid column definitions.")

        return ParseResult(
            fields=fields,
            total_items_scanned=tables_scanned,
            warnings=warnings,
        )

    def _parse_column_definition(
        self, col_def: str, table_name: str
    ) -> ExtractedField | None:
        token_match = re.match(
            r'^\s*(?:"([^"]+)"|`([^`]+)`|\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_$]*))\s+(.+)$',
            col_def,
            flags=re.DOTALL,
        )
        if not token_match:
            return None

        col_name = next(g for g in token_match.groups()[:4] if g is not None)
        rest = token_match.group(5).strip()

        type_match = re.match(
            r"^([A-Za-z_][A-Za-z0-9_\s]*?(?:\([^)]+\))?)(?:\s+(?:NOT\s+NULL|NULL|PRIMARY|UNIQUE|DEFAULT|CHECK|REFERENCES|GENERATED|COLLATE|COMMENT|AUTO_INCREMENT|SERIAL).*)?$",
            rest,
            flags=re.IGNORECASE | re.DOTALL,
        )
        declared_type = (
            type_match.group(1).strip()
            if type_match
            else rest.split()[0]
        )

        upper_rest = rest.upper()
        is_required = "NOT NULL" in upper_rest or "PRIMARY KEY" in upper_rest

        comment_match = _COMMENT_INLINE_RE.search(rest)
        description = comment_match.group(1).strip() if comment_match else None

        samples: tuple[str, ...] = ()
        default_match = _DEFAULT_LITERAL_RE.search(rest)
        if default_match:
            lit = default_match.group(1).strip().strip("'")
            if lit and lit.upper() not in {"NULL", "CURRENT_TIMESTAMP", "NOW", "TRUE", "FALSE"}:
                samples = (lit,)

        hint_text = f"{col_name} {description or ''}".lower()
        is_encrypted = any(tok in hint_text for tok in ("encrypt", "cipher", "vault", "hashed", "_hash"))

        return ExtractedField(
            field_name=col_name,
            location=f"sql:table:{table_name}.{col_name}",
            declared_type=declared_type,
            description=description,
            sample_values=samples,
            is_required=is_required,
            is_encrypted=is_encrypted,
            context_hints=(table_name,),
        )
