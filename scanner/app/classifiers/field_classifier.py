import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from app.detectors.base import ExtractedField
from app.detectors.type_inference import infer_column_data_type
from app.models.enums import DataSensitivity
from app.rules.catalog import (
    DEFAULT_BUSINESS_RULE,
    PERSONAL_DATA_RULES,
    UNCERTAIN_FIELD_HINTS,
    PersonalDataRule,
    get_rule_for_type,
)
from app.rules.patterns import hash_sample_value, match_value_patterns

_NON_PERSON_CONTEXT_HINTS = frozenset(
    {"products", "product", "orders", "order", "items", "departments", "companies", "categories", "inventory"}
)


def normalize_field_name(name: str) -> str:
    """Normalize camelCase, hyphens, dots, and spaces into lowercase snake_case."""
    step1 = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name.strip())
    step2 = re.sub(r"[^A-Za-z0-9]+", "_", step1).strip("_").lower()
    return re.sub(r"_+", "_", step2)


@dataclass
class ClassificationResult:
    """Deterministic personal-data classification and compliance recommendation."""

    field_name: str
    detected_data_type: str
    category: str
    confidence_score: float
    needs_review: bool
    sensitivity: DataSensitivity
    location: str
    sample_value_hash: str | None
    recommended_purpose: str
    recommended_lawful_basis: str
    recommended_retention_period: str
    recommended_controls: list[str] = field(default_factory=list)
    inferred_data_type: str | None = None
    is_encrypted: bool = False
    is_required: bool = False
    detection_signals: list[str] = field(default_factory=list)


class FieldClassifier:
    """Rule-based deterministic personal-data classifier (no LLM)."""

    REVIEW_CONFIDENCE_THRESHOLD = 0.75

    def classify(self, extracted: ExtractedField) -> ClassificationResult:
        """Classify a single extracted field using name, regex, and type inference."""
        norm_name = normalize_field_name(extracted.field_name)
        norm_desc = normalize_field_name(extracted.description or "")
        norm_declared = normalize_field_name(extracted.declared_type or "")

        # 1. Field-name matching first
        name_match = self._match_by_field_name(
            norm_name=norm_name,
            norm_desc=norm_desc,
            norm_declared=norm_declared,
            context_hints=extracted.context_hints,
        )

        # 2. Data-type inference for sample values
        inferred_type = (
            infer_column_data_type(extracted.sample_values)
            if extracted.sample_values
            else (extracted.declared_type or "unknown")
        )

        # 3. Value regex matching across sample values
        value_match = self._match_by_values(extracted.sample_values)

        # 4. Combine signals deterministically
        chosen_type, confidence, needs_review, signals = self._resolve_signals(
            norm_name=norm_name,
            name_match=name_match,
            value_match=value_match,
            inferred_type=inferred_type,
            declared_type=norm_declared,
            has_samples=bool(extracted.sample_values),
        )

        rule = get_rule_for_type(chosen_type)
        first_sample = next((s for s in extracted.sample_values if s and s.strip()), None)
        sample_hash = hash_sample_value(first_sample)

        return ClassificationResult(
            field_name=extracted.field_name,
            detected_data_type=rule.data_type,
            category=rule.category.value,
            confidence_score=round(min(0.99, max(0.0, confidence)), 2),
            needs_review=needs_review,
            sensitivity=rule.sensitivity,
            location=extracted.location,
            sample_value_hash=sample_hash,
            recommended_purpose=rule.recommended_purpose,
            recommended_lawful_basis=rule.recommended_lawful_basis,
            recommended_retention_period=rule.recommended_retention_period,
            recommended_controls=list(rule.recommended_controls),
            inferred_data_type=inferred_type,
            is_encrypted=extracted.is_encrypted,
            is_required=extracted.is_required,
            detection_signals=signals,
        )

    def _match_by_field_name(
        self,
        norm_name: str,
        norm_desc: str,
        norm_declared: str,
        context_hints: Sequence[str],
    ) -> tuple[PersonalDataRule, float, str] | None:
        # Handle bare "name" carefully based on table/form context
        if norm_name == "name":
            hint_tokens = {normalize_field_name(h) for h in context_hints}
            if hint_tokens & _NON_PERSON_CONTEXT_HINTS:
                return None
            return (PERSONAL_DATA_RULES["FULL_NAME"], 0.62, "ambiguous_name_match")

        # 1. Exact match pass
        for rule in PERSONAL_DATA_RULES.values():
            if self._is_excluded(norm_name, rule):
                continue
            if norm_name in rule.field_name_exact:
                return (rule, 0.86, "field_name_exact")

        # 2. Token/substring match on field name
        best_token_match: tuple[PersonalDataRule, float, str] | None = None
        for rule in PERSONAL_DATA_RULES.values():
            if self._is_excluded(norm_name, rule):
                continue
            for token in rule.field_name_tokens:
                if token in norm_name:
                    score = 0.78 if len(token) >= 5 else 0.70
                    if best_token_match is None or score > best_token_match[1]:
                        best_token_match = (rule, score, "field_name_token")

        if best_token_match is not None:
            return best_token_match

        # 3. Declared type / description hint (lower confidence -> likely needs review unless corroborated)
        if norm_declared in {"email"}:
            return (PERSONAL_DATA_RULES["EMAIL"], 0.72, "declared_type_hint")
        if norm_declared in {"tel", "phone"}:
            return (PERSONAL_DATA_RULES["PHONE_NUMBER"], 0.72, "declared_type_hint")

        if norm_desc:
            for rule in PERSONAL_DATA_RULES.values():
                if any(tok in norm_desc for tok in rule.field_name_tokens):
                    return (rule, 0.65, "description_hint")

        return None

    @staticmethod
    def _is_excluded(norm_name: str, rule: PersonalDataRule) -> bool:
        return any(excl in norm_name for excl in rule.field_name_exclusions)

    def _match_by_values(
        self, sample_values: Sequence[str]
    ) -> tuple[str, float, bool, int] | None:
        non_empty = [
            v.strip()
            for v in sample_values
            if v is not None and v.strip() and v.strip().upper() not in {"NULL", "NONE", "N/A", "NA"}
        ]
        if not non_empty:
            return None

        counts: dict[str, list[float]] = {}
        for val in non_empty:
            matches = match_value_patterns(val)
            seen_for_val = set()
            for m in matches:
                if m.data_type in seen_for_val:
                    continue
                seen_for_val.add(m.data_type)
                counts.setdefault(m.data_type, []).append(m.confidence)

        if not counts:
            return None

        total = len(non_empty)
        ranked: list[tuple[str, float, float]] = []
        for dtype, confs in counts.items():
            ratio = len(confs) / total
            avg_conf = sum(confs) / len(confs)
            # Penalize weak generic digits (like BANK_ACCOUNT_NUMBER 0.45) unless very consistent
            combined = ratio * avg_conf
            ranked.append((dtype, combined, ratio))

        ranked.sort(key=lambda item: item[1], reverse=True)
        top_type, top_score, top_ratio = ranked[0]

        ambiguous_competition = (
            len(ranked) > 1
            and ranked[1][1] >= top_score * 0.85
            and ranked[1][2] >= 0.4
        )
        return (top_type, top_score, ambiguous_competition or top_ratio < 0.6, len(non_empty))

    def _resolve_signals(
        self,
        norm_name: str,
        name_match: tuple[PersonalDataRule, float, str] | None,
        value_match: tuple[str, float, bool, int] | None,
        inferred_type: str,
        declared_type: str,
        has_samples: bool,
    ) -> tuple[str, float, bool, list[str]]:
        signals: list[str] = []
        is_uncertain_hint = any(hint in norm_name for hint in UNCERTAIN_FIELD_HINTS)

        if name_match and value_match:
            rule, name_conf, name_signal = name_match
            val_type, val_score, val_uncertain, sample_count = value_match
            signals.append(name_signal)

            if rule.data_type == val_type:
                signals.append("value_regex_corroborated")
                boosted = min(0.99, max(name_conf, val_score) + 0.12)
                needs_review = boosted < self.REVIEW_CONFIDENCE_THRESHOLD or val_uncertain
                if is_uncertain_hint:
                    needs_review = True
                return rule.data_type, boosted, needs_review, signals

            # Special case: BANK_ACCOUNT_NUMBER name + generic digits value match
            if rule.data_type == "BANK_ACCOUNT_NUMBER" and val_type == "BANK_ACCOUNT_NUMBER":
                signals.append("value_regex_corroborated")
                return rule.data_type, 0.92, False, signals

            # Name and value conflict (e.g., column named 'notes' has emails, or 'phone' has emails)
            signals.append("name_value_mismatch")
            if val_score >= 0.78 and rule.data_type in {"FULL_NAME", "ADDRESS"}:
                return val_type, round(val_score * 0.85, 2), True, signals
            # Conflicting sample values lower confidence and flag review
            adjusted = max(0.45, name_conf - 0.20)
            return rule.data_type, adjusted, True, signals

        if name_match:
            rule, name_conf, name_signal = name_match
            signals.append(name_signal)

            if has_samples and rule.expected_value_kinds:
                if inferred_type in rule.expected_value_kinds:
                    signals.append("type_inference_corroborated")
                    name_conf = min(0.94, name_conf + 0.06)
                elif inferred_type not in {"empty", "string", "unknown"}:
                    signals.append("type_inference_mismatch")
                    name_conf = max(0.50, name_conf - 0.22)

            if declared_type and "date" in declared_type and rule.data_type == "DATE_OF_BIRTH":
                signals.append("sql_type_corroborated")
                name_conf = min(0.93, name_conf + 0.05)

            needs_review = (
                name_conf < self.REVIEW_CONFIDENCE_THRESHOLD
                or name_signal in {"ambiguous_name_match", "description_hint"}
                or is_uncertain_hint
            )
            return rule.data_type, name_conf, needs_review, signals

        if value_match:
            val_type, val_score, val_uncertain, sample_count = value_match
            # Do not classify purely random 9-18 digit business IDs (e.g. order_id) as bank accounts
            if val_type == "BANK_ACCOUNT_NUMBER":
                signals.append("numeric_identifier_uncorroborated")
                return DEFAULT_BUSINESS_RULE.data_type, 0.55, is_uncertain_hint, signals

            # Do not classify generic dates (e.g. created_at / order_date) as DOB without field name match
            if val_type == "DATE_OF_BIRTH":
                signals.append("date_without_dob_name")
                return DEFAULT_BUSINESS_RULE.data_type, 0.70, False, signals

            signals.append("value_regex_only")
            # Value detected PII in an unrecognized/generic column -> always flag for review!
            confidence = min(0.74, max(0.55, val_score * 0.8))
            return val_type, confidence, True, signals

        # No PII match -> non-personal business data
        signals.append("no_pii_pattern_matched")
        if is_uncertain_hint:
            signals.append("ambiguous_field_name")
            return DEFAULT_BUSINESS_RULE.data_type, 0.55, True, signals

        return DEFAULT_BUSINESS_RULE.data_type, 0.90, False, signals
