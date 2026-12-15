"""Deterministic 6-Tier Source Conflict Gate for AURIC (AUreka 2026 Track UC2).

Enforces the non-negotiable UC2 conflict governance rules:
1. Strict 6-tier source precedence guidance (1=RHP > 2=Exchange/PriceBand >
   3=Anchor > 4=Policy > 5=PublicSnapshot > 6=PreviousNote).
2. Tier 6 (Previous Note / Template) is NEVER used as primary factual evidence.
3. Material disagreements between sources are NEVER silently auto-resolved
   unless a human reviewer has already created an OVERRIDDEN record.
4. Missing mandatory fields stay None (never fabricated as 0) and emit
   MISSING_FIELD exceptions.
5. Low-confidence extractions (< 0.75) emit LOW_CONFIDENCE exceptions.
6. Stale PUBLIC_SNAPSHOT documents (> 24h old or is_stale=True) emit
   STALE_MARKET_DATA exceptions.

Zero LLM or network imports permitted in this module.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from app.contracts.schemas import (
    DocumentRecord,
    ExceptionRecord,
    ExtractedFieldRecord,
    utc_now,
)

SOURCE_HIERARCHY: dict[int, str] = {
    1: "RHP",
    2: "EXCHANGE_OR_PRICE_BAND_AD",
    3: "ANCHOR_FILING",
    4: "INVESTMENT_POLICY_OR_CME",
    5: "PUBLIC_SNAPSHOT",
    6: "PREVIOUS_NOTE_FORMAT_ONLY",
}

DOC_TYPE_DEFAULT_TIER: dict[str, int] = {
    "RHP": 1,
    "EXCHANGE_FILING": 2,
    "PRICE_BAND_AD": 2,
    "RATING_RATIONALE": 2,
    "ANCHOR_FILING": 3,
    "INVESTMENT_POLICY": 4,
    "CME_EXPOSURE": 4,
    "PUBLIC_SNAPSHOT": 5,
    "PREVIOUS_NOTE": 6,
    "TEMPLATE": 6,
}

NUMERIC_ABS_TOLERANCE = Decimal("0.01")
NUMERIC_REL_TOLERANCE = Decimal("0.0001")  # 0.01% relative tolerance
LOW_CONFIDENCE_THRESHOLD = 0.75
STALE_SNAPSHOT_MAX_AGE = timedelta(hours=24)

_MONETARY_TO_INR: dict[str, Decimal] = {
    "INR": Decimal("1"),
    "INR_LAKH": Decimal("100000"),
    "INR_MILLION": Decimal("1000000"),
    "INR_CR": Decimal("10000000"),
}

_EXACT_INTEGER_UNITS = frozenset({"SHARES", "COUNT", "DAYS"})
_NUMERIC_UNITS = frozenset(
    {"INR", "INR_CR", "INR_LAKH", "INR_MILLION", "SHARES", "PCT", "X", "DAYS", "COUNT"}
)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_decimal(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    cleaned = raw.strip().replace(",", "")
    if not cleaned:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _normalized_numeric(field: ExtractedFieldRecord) -> tuple[Decimal | None, str]:
    """Return numeric value normalized to a common comparable unit where applicable."""
    val = _parse_decimal(field.value)
    if val is None:
        return None, field.unit
    if field.unit in _MONETARY_TO_INR:
        return val * _MONETARY_TO_INR[field.unit], "INR"
    return val, field.unit


def _values_agree(a: ExtractedFieldRecord, b: ExtractedFieldRecord) -> bool:
    """Compare two non-None candidate field records using exact Decimal tolerance."""
    if a.value is None or b.value is None:
        return a.value is None and b.value is None

    if a.unit in _NUMERIC_UNITS and b.unit in _NUMERIC_UNITS:
        val_a, unit_a = _normalized_numeric(a)
        val_b, unit_b = _normalized_numeric(b)
        if val_a is not None and val_b is not None and unit_a == unit_b:
            if a.unit in _EXACT_INTEGER_UNITS or b.unit in _EXACT_INTEGER_UNITS:
                return val_a == val_b
            # Compare tolerances in the field's native scale when both share the same unit,
            # or in INR_CR when mixed monetary units were normalized to INR.
            if a.unit == b.unit:
                raw_a = _parse_decimal(a.value)
                raw_b = _parse_decimal(b.value)
                assert raw_a is not None and raw_b is not None
                abs_diff = abs(raw_a - raw_b)
                max_abs = max(abs(raw_a), abs(raw_b))
            else:
                cr_a = val_a / Decimal("10000000")
                cr_b = val_b / Decimal("10000000")
                abs_diff = abs(cr_a - cr_b)
                max_abs = max(abs(cr_a), abs(cr_b))
            if abs_diff <= NUMERIC_ABS_TOLERANCE:
                return True
            if max_abs > 0 and (abs_diff / max_abs) <= NUMERIC_REL_TOLERANCE:
                return True
            return False

    norm_a = " ".join(a.value.strip().lower().split())
    norm_b = " ".join(b.value.strip().lower().split())
    return norm_a == norm_b


def _effective_tier(field: ExtractedFieldRecord, doc_map: dict[str, DocumentRecord]) -> int:
    doc = doc_map.get(field.citation.doc_id)
    if doc is not None and doc.doc_type in ("PREVIOUS_NOTE", "TEMPLATE"):
        return 6
    return int(field.source_tier)


def _candidate_summary(field: ExtractedFieldRecord, tier: int) -> dict[str, object]:
    return {
        "field_id": field.field_id,
        "source_tier": tier,
        "source_tier_label": SOURCE_HIERARCHY.get(tier, "UNKNOWN"),
        "file_name": field.citation.file_name,
        "doc_id": field.citation.doc_id,
        "page_number": field.citation.page_number,
        "section": field.citation.section,
        "value": field.value,
        "raw_value": field.raw_value,
        "unit": field.unit,
        "confidence": field.confidence,
        "validation_status": field.validation_status,
    }


def reconcile_fields(
    deal_id: str,
    revision_id: int,
    fields: list[ExtractedFieldRecord],
    documents: list[DocumentRecord],
    mandatory_keys: list[str] | None = None,
    reference_time: datetime | None = None,
) -> tuple[dict[str, ExtractedFieldRecord], list[ExceptionRecord]]:
    """Reconcile extracted field candidates across sources without silent conflict resolution.

    Args:
        deal_id: Parent IPO deal identifier.
        revision_id: Current revision number.
        fields: Candidate extracted field records across ingested documents.
        documents: Registered source documents for tier & staleness checks.
        mandatory_keys: Optional explicit list of mandatory field_keys that must
            be present with non-None values.
        reference_time: Optional UTC timestamp for deterministic staleness checks.

    Returns:
        Tuple of ``(active_fields, exceptions)``. Conflicting fields are NEVER
        silently marked resolved; they emit an OPEN ``CONFLICTING_VALUE``
        exception and carry ``validation_status="CONFLICT"`` with
        ``is_active=False`` until resolved by a human override.
    """
    ref_time = _ensure_utc(reference_time or utc_now())
    doc_map: dict[str, DocumentRecord] = {doc.doc_id: doc for doc in documents}
    exceptions: list[ExceptionRecord] = []
    active_fields: dict[str, ExtractedFieldRecord] = {}

    # 1. Stale market data check for PUBLIC_SNAPSHOT documents
    for doc in documents:
        if doc.doc_type == "PUBLIC_SNAPSHOT" or doc.source_tier == 5:
            stale_reason: str | None = None
            if doc.is_stale:
                ts_label = doc.retrieved_at.isoformat() if doc.retrieved_at else "UNKNOWN"
                stale_reason = (
                    f"Public snapshot '{doc.file_name}' is flagged stale "
                    f"(retrieved_at={ts_label})."
                )
            elif doc.retrieved_at is None:
                stale_reason = (
                    f"Public snapshot '{doc.file_name}' is missing mandatory "
                    "retrieved_at timestamp."
                )
            else:
                age = ref_time - _ensure_utc(doc.retrieved_at)
                if age > STALE_SNAPSHOT_MAX_AGE:
                    age_hours = Decimal(str(age.total_seconds())) / Decimal("3600")
                    stale_reason = (
                        f"Public snapshot '{doc.file_name}' is {age_hours:.1f}h old "
                        f"(retrieved_at={_ensure_utc(doc.retrieved_at).isoformat()}, "
                        "limit=24h)."
                    )
            if stale_reason is not None:
                exceptions.append(
                    ExceptionRecord(
                        deal_id=deal_id,
                        revision_id=revision_id,
                        category="STALE_MARKET_DATA",
                        severity="MEDIUM",
                        target_key=doc.doc_id,
                        summary=stale_reason,
                        candidates=[
                            {
                                "doc_id": doc.doc_id,
                                "file_name": doc.file_name,
                                "doc_type": doc.doc_type,
                                "retrieved_at": (
                                    _ensure_utc(doc.retrieved_at).isoformat()
                                    if doc.retrieved_at
                                    else None
                                ),
                                "is_stale": doc.is_stale,
                            }
                        ],
                        status="OPEN",
                    )
                )

    # 2. Group field candidates by field_key
    grouped: dict[str, list[ExtractedFieldRecord]] = defaultdict(list)
    for field in fields:
        grouped[field.field_key].append(field)

    mandatory_set: set[str] = set(mandatory_keys or [])

    for field_key, candidates in grouped.items():
        # Filter out Tier 6 (PREVIOUS_NOTE / TEMPLATE) as primary factual evidence
        eligible: list[tuple[int, ExtractedFieldRecord]] = []
        tier6_only: list[ExtractedFieldRecord] = []
        for cand in candidates:
            if cand.validation_status == "OVERRIDDEN":
                eligible.append((int(cand.source_tier), cand))
                continue
            tier = _effective_tier(cand, doc_map)
            if tier == 6:
                tier6_only.append(cand)
            else:
                eligible.append((tier, cand))

        # 3. Human override takes explicit precedence when active
        overridden = [
            cand
            for _, cand in eligible
            if cand.validation_status == "OVERRIDDEN" and cand.is_active
        ]
        if overridden:
            chosen = max(overridden, key=lambda c: (c.revision_id, c.field_id))
            active_fields[field_key] = chosen.model_copy(deep=True)
            continue

        # 4. Check for low-confidence extractions across non-Tier-6 candidates
        for tier, cand in eligible:
            if (
                cand.value is not None
                and cand.confidence < LOW_CONFIDENCE_THRESHOLD
                and cand.validation_status not in ("VERIFIED", "OVERRIDDEN")
            ):
                exceptions.append(
                    ExceptionRecord(
                        deal_id=deal_id,
                        revision_id=revision_id,
                        category="LOW_CONFIDENCE",
                        severity="MEDIUM",
                        target_key=field_key,
                        summary=(
                            f"Low extraction confidence ({cand.confidence:.2f} < "
                            f"{LOW_CONFIDENCE_THRESHOLD:.2f}) for '{field_key}' "
                            f"from {cand.citation.file_name} (p.{cand.citation.page_number})."
                        ),
                        candidates=[_candidate_summary(cand, tier)],
                        status="OPEN",
                    )
                )

        # Exclude explicitly deactivated historical records (e.g. replaced pre-override)
        # while still evaluating active/extracted candidates.
        non_null = [(tier, c) for tier, c in eligible if c.value is not None and c.value.strip() != ""]

        if not non_null:
            # No factual Tier 1-5 value exists (either missing or only Tier 6 note)
            null_records = [c for _, c in eligible if c.value is None or c.value.strip() == ""]
            ref_rec = null_records[0] if null_records else None
            if ref_rec is not None and ref_rec.validation_status == "NOT_APPLICABLE":
                active_fields[field_key] = ref_rec.model_copy(
                    update={"value": None, "is_active": True}
                )
                continue

            is_mand = (
                field_key in mandatory_set
                or (ref_rec is not None and ref_rec.is_mandatory)
                or (bool(tier6_only) and any(c.is_mandatory for c in tier6_only))
            )
            crit = (
                ref_rec.criticality
                if ref_rec is not None
                else ("CRITICAL" if field_key in mandatory_set else "NON_CRITICAL")
            )
            if ref_rec is not None:
                miss_status = "MISSING_CRITICAL" if crit == "CRITICAL" else "MISSING_NON_CRITICAL"
                active_fields[field_key] = ref_rec.model_copy(
                    update={"value": None, "validation_status": miss_status, "is_active": True}
                )
            if is_mand:
                tier6_note = (
                    " (only Tier 6 PREVIOUS_NOTE reference found, which is excluded as factual evidence)"
                    if tier6_only and not eligible
                    else ""
                )
                exceptions.append(
                    ExceptionRecord(
                        deal_id=deal_id,
                        revision_id=revision_id,
                        category="MISSING_FIELD",
                        severity="CRITICAL" if crit == "CRITICAL" else "MEDIUM",
                        target_key=field_key,
                        summary=f"Mandatory field '{field_key}' is missing (stored as null, never fabricated){tier6_note}.",
                        candidates=[_candidate_summary(c, 6) for c in tier6_only],
                        status="OPEN",
                    )
                )
            continue

        # Sort candidates by source_tier ascending (1 highest), then confidence descending
        non_null_sorted = sorted(non_null, key=lambda item: (item[0], -item[1].confidence, item[1].field_id))

        # 5. Detect pairwise disagreements across all Tier 1-5 non-null candidates
        has_conflict = False
        for i in range(len(non_null_sorted)):
            for j in range(i + 1, len(non_null_sorted)):
                if not _values_agree(non_null_sorted[i][1], non_null_sorted[j][1]):
                    has_conflict = True
                    break
            if has_conflict:
                break

        top_tier, top_candidate = non_null_sorted[0]

        if has_conflict:
            cand_dicts = [_candidate_summary(c, t) for t, c in non_null_sorted]
            val_desc = "; ".join(
                f"T{t} {c.citation.file_name} p.{c.citation.page_number}: {c.value} ({c.unit})"
                for t, c in non_null_sorted
            )
            exceptions.append(
                ExceptionRecord(
                    deal_id=deal_id,
                    revision_id=revision_id,
                    category="CONFLICTING_VALUE",
                    severity="HIGH",
                    target_key=field_key,
                    summary=(
                        f"Conflicting values detected for '{field_key}' across sources "
                        f"({val_desc}). Human resolution required; never auto-resolved."
                    ),
                    candidates=cand_dicts,
                    suggested_tier1_id=top_candidate.field_id,
                    status="OPEN",
                )
            )
            # Store display-only CONFLICT marker (is_active=False; never silently resolved)
            active_fields[field_key] = top_candidate.model_copy(
                update={
                    "validation_status": "CONFLICT",
                    "is_active": False,
                    "caveat": (
                        f"UNRESOLVED_CONFLICT: {len(non_null_sorted)} disagreeing sources; "
                        f"Tier {top_tier} ({top_candidate.citation.file_name}) shown as display hint only."
                    ),
                }
            )
        else:
            new_status = top_candidate.validation_status
            if (
                top_candidate.confidence < LOW_CONFIDENCE_THRESHOLD
                and new_status == "EXTRACTED"
            ):
                new_status = "NEEDS_REVIEW"
            active_fields[field_key] = top_candidate.model_copy(
                update={"validation_status": new_status, "is_active": True}
            )

    # 6. Check mandatory_keys completely absent from fields
    for req_key in sorted(mandatory_set):
        if req_key not in grouped:
            exceptions.append(
                ExceptionRecord(
                    deal_id=deal_id,
                    revision_id=revision_id,
                    category="MISSING_FIELD",
                    severity="CRITICAL",
                    target_key=req_key,
                    summary=f"Mandatory field '{req_key}' was not extracted from any source document (stored as null).",
                    status="OPEN",
                )
            )

    return active_fields, exceptions
