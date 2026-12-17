"""Benchmark public IPO filings. Copyright (c) Dev Kumar Sharma (The Orchestrators).

Run from the checkout with the backend dependencies installed:
  python eval/run_multi_ipo_benchmark.py --corpus-dir public-rhps
  python eval/run_multi_ipo_benchmark.py --corpus-dir public-rhps --fetch-manifest
  python eval/run_multi_ipo_benchmark.py --print-manifest-summary

An optional corpus manifest.json is a list with filename (or file) per entry. The fetch
option uses the example manifest by default and accepts a path to another list
with direct HTTPS downloads in pdf_url (or source_url for direct PDF sources).
Rerun the same fetch command to reuse existing PDFs and keep the split labels.
For local-only runs, save the matching manifest as manifest.json in the corpus.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence
from contextlib import nullcontext
from datetime import datetime
from decimal import Decimal, InvalidOperation, localcontext
from http.client import HTTPException
from itertools import islice
from pathlib import Path
from shutil import copyfileobj
from statistics import median
from tempfile import TemporaryDirectory, TemporaryFile
from typing import TYPE_CHECKING, Any
from unittest.mock import patch
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

if TYPE_CHECKING:
    from app.contracts.schemas import DealBundle, ExtractedFieldRecord

EXAMPLE_MANIFEST = Path(__file__).with_name("sebi_rhp_manifest.example.json")
DEFAULT_GOLD = Path(__file__).with_name("public_rhp_holdout_gold.json")
FILING_TYPES = ("RHP", "PROSPECTUS", "DRHP", "UNKNOWN")
SPLITS = ("dev", "holdout", "unassigned")
SENTINELS = (
    "issuer_name",
    "cin",
    "registered_office",
    "promoters",
    "face_value",
    "offer_structure",
    "fresh_issue_cr",
    "ofs_shares",
    "issue_open_date",
    "issue_close_date",
    "pre_issue_shares",
    "objects_of_issue",
    "revenue_latest_fy",
    "pat_latest_fy",
    "net_worth_latest_fy",
    "total_debt_latest_fy",
    "cash_equivalents_latest_fy",
    "diluted_eps_latest_fy",
)
LATEST_FY = re.compile(
    r"^(revenue|pat|net_worth|total_debt|cash_equivalents|diluted_eps)_fy(\d{2}|\d{4})$"
)
COVER_TITLE = re.compile(
    r"^[ \t]*(?P<title>DRAFT\s+RED\s+HERRING\s+PROSPECTUS|RED\s+HERRING\s+PROSPECTUS|"
    r"(?:FINAL[ \t]+)?PROSPECTUS)"
    r"(?=[ \t]*(?:$|[,:;(-]?[ \t]*(?:DATED\b|PLEASE[ \t]+READ\b)))",
    re.IGNORECASE | re.MULTILINE,
)
NUMBER = r"(?:\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
SIGNED_NUMBER = rf"[+-]?[ \t]*{NUMBER}"
CURRENCY = r"(?:INR|Rs\.?|\N{INDIAN RUPEE SIGN})"
PAGE_NUMBER_TOKEN = re.compile(
    rf"(?<!\d)(?P<parenthesized>\([ \t]*{NUMBER}[ \t]*%?[ \t]*\))"
    rf"|(?<![\w.,+(-])(?:{CURRENCY}[ \t]*)?(?P<plain>{SIGNED_NUMBER})(?!\w|[.,]\d)",
    re.IGNORECASE,
)
RAW_NUMBER = re.compile(
    rf"{CURRENCY}?\s*(?P<number>\([ \t]*{NUMBER}[ \t]*%?[ \t]*\)|{SIGNED_NUMBER})"
    r"(?:\s*(?:\((?:INR(?:_[A-Z]+)?)\)|%))?",
    re.IGNORECASE,
)
NUMERIC_UNITS = {
    "INR",
    "INR_CR",
    "INR_LAKH",
    "INR_MILLION",
    "SHARES",
    "PCT",
    "X",
    "DAYS",
    "COUNT",
}
ANOMALY_CODES = (
    "FLAT_CONFIDENCE_COLLAPSE",
    "OFS_DISCLAIMER_IN_MIXED_OBJECTS",
    "REGISTER_OFFICE_CONTACT_LEAK",
    "EXCERPT_MISMATCH",
    "INVALID_CALENDAR_DATE",
)


def classify_cover_filing_type(page_texts: str | Iterable[str]) -> str:
    """Use the first cover title on physical pages 1 to 3."""
    pages = (page_texts,) if isinstance(page_texts, str) else page_texts
    for text in islice(pages, 3):
        match = COVER_TITLE.search(text.replace("\r\n", "\n").replace("\r", "\n"))
        if match:
            title = match["title"].upper().split()
            if title[0] == "DRAFT":
                return "DRHP"
            return "RHP" if title[0] == "RED" else "PROSPECTUS"
    return "UNKNOWN"


def summarize_confidence_distribution(confidences: Iterable[float]) -> dict[str, Any]:
    counts = Counter(confidences)
    count = counts.total()
    return {
        "min": min(counts, default=None),
        "median": median(counts.elements()) if count else None,
        "max": max(counts, default=None),
        "unique_confidence_values": len(counts),
        "flat_collapse": bool(count and 5 * max(counts.values()) >= 4 * count),
    }


def detect_field_anomalies(
    fields: Sequence[ExtractedFieldRecord],
    trace_failures: Iterable[dict[str, Any]] = (),
) -> list[dict[str, Any]]:
    present = [field for field in fields if field.value is not None]
    result = []
    if summarize_confidence_distribution(field.confidence for field in present)[
        "flat_collapse"
    ]:
        result.append({"code": "FLAT_CONFIDENCE_COLLAPSE"})
    mixed = any(
        field.field_key == "offer_structure" and field.value == "MIXED_FRESH_AND_OFS"
        for field in present
    )
    for field in present:
        value = " ".join(field.value.split()).casefold()
        if (
            mixed
            and field.field_key == "objects_of_issue"
            and value.startswith(
                "our company will not receive any proceeds from the offer for sale"
            )
        ):
            result.append(
                {
                    "code": "OFS_DISCLAIMER_IN_MIXED_OBJECTS",
                    "field_key": field.field_key,
                }
            )
        if field.field_key == "registered_office" and re.search(
            r"\bcontact person\b", value
        ):
            result.append(
                {"code": "REGISTER_OFFICE_CONTACT_LEAK", "field_key": field.field_key}
            )
        if field.unit == "DATE":
            try:
                datetime.fromisoformat(field.value)
            except ValueError:
                result.append(
                    {"code": "INVALID_CALENDAR_DATE", "field_key": field.field_key}
                )
    result.extend({"code": "EXCERPT_MISMATCH", **failure} for failure in trace_failures)
    return result


def sentinel_fields(fields: Sequence[ExtractedFieldRecord]) -> dict[str, str | None]:
    """Return the matched field key for each sentinel, excluding stub periods."""
    found = {
        field.field_key
        for field in fields
        if field.value is not None and field.value.strip()
    }
    coverage = {key: key if key in found else None for key in SENTINELS}
    annual = {
        field.field_key
        for field in fields
        if field.field_key in found
        and field.value
        and field.value.strip()
        and field.period_months in (None, 12)
    }
    latest = {}
    for key in sorted(annual):
        match = LATEST_FY.fullmatch(key)
        if match:
            family, year = match.groups()
            year = int(year) + (2000 if len(year) == 2 else 0)
            if year > latest.get(family, 0):
                latest[family] = year
                coverage[f"{family}_latest_fy"] = key
    return coverage


def _number_text(text: str) -> str:
    return unicodedata.normalize("NFKC", text).replace("\N{MINUS SIGN}", "-")


def _decimal_token(token: str) -> Decimal:
    token = "".join(token.replace(",", "").replace("%", "").split())
    if token.startswith("("):
        token = "-" + token[1:-1].strip()
    return Decimal(token)


_TABLE_NIL_DASH = re.compile(
    rf"(?:(?<=\d)[ \t]+-[ \t]+(?={NUMBER})|(?<=borrowings)[ \t]+-[ \t]+(?={NUMBER}[ \t]+{NUMBER}))",
    re.IGNORECASE,
)
_COMPONENT_FOOTNOTE = re.compile(r"(?:[*^#@]+|\[\d+\]|(?<=[\d)%])\(\d+\))+$")
_BORROWING_NIL = re.compile(
    rf"(?im)(?:\b(?:borrowings|debt securities)(?:[^\r\n\d]*?)|{NUMBER})"
    rf"[ \t]+(?:nil|[-–—])(?=[ \t]+{NUMBER}|[ \t]*$)"
)


def numeric_token_on_page(
    field: ExtractedFieldRecord,
    page_text: str,
    page_texts: dict[tuple[str, int], str] | None = None,
) -> bool:
    # The parser can convert crore, lakh and million values. Check the source token.
    raw_clean = _number_text(field.raw_value or "").strip()
    val_clean = _number_text(field.value or "").strip()
    norm_page = _number_text(page_text)
    caveat = getattr(field, "caveat", None) or ""
    if caveat.startswith("[CALCULATED] Sum of ") and field.field_key.startswith("total_debt_"):
        tokens = raw_clean.split(" + ")
        if len(tokens) != 2:
            return False
        caveat = _number_text(caveat)
        component_pages = re.search(
            rf"\({re.escape(tokens[0])}, p\.(\d+)\) \+ .+? \({re.escape(tokens[1])}, p\.(\d+)\)",
            caveat,
        )
        if component_pages is None:
            return False
        cite = field.citation
        if cite.page_number not in map(int, component_pages.groups()):
            return False
        counts: Counter[tuple[int, Decimal | None]] = Counter()
        for token, page in zip(tokens, map(int, component_pages.groups()), strict=True):
            source_text = page_text if page == cite.page_number else (page_texts or {}).get((cite.doc_id, page), "")
            source_text = _number_text(source_text)
            if token.casefold() in {"-", "–", "—", "nil"}:
                expected = None
                matches = _BORROWING_NIL.finditer(source_text)
            else:
                raw = RAW_NUMBER.fullmatch(_COMPONENT_FOOTNOTE.sub("", token).replace("–", "-"))
                if raw is None:
                    return False
                expected = _decimal_token(raw["number"])
                matches = _numeric_occurrences(expected, source_text.replace("–", "-"))
            counts[page, expected] += 1
            if sum(1 for _ in islice(matches, counts[page, expected])) < counts[page, expected]:
                return False
        return True
    if val_clean in {"0", "0.0", "0.00"} and raw_clean.casefold() in {"-", "nil", "not applicable"}:
        return raw_clean.casefold() in norm_page.casefold()
    return _matches_numeric_token(raw_clean if RAW_NUMBER.fullmatch(raw_clean) else val_clean, norm_page)


def _matches_numeric_token(raw: str, norm_page: str) -> bool:
    token = RAW_NUMBER.fullmatch(raw)
    return token is not None and next(_numeric_occurrences(_decimal_token(token["number"]), norm_page), None) is not None


def _numeric_occurrences(expected: Decimal, norm_page: str) -> Iterable[re.Match[str]]:
    search_page = _TABLE_NIL_DASH.sub(" ", norm_page) if expected >= 0 else norm_page
    for match in PAGE_NUMBER_TOKEN.finditer(search_page):
        if expected == _decimal_token(match["parenthesized"] or match["plain"]):
            yield match


def _pct(numerator: int | Decimal, denominator: int) -> Decimal | None:
    return Decimal(numerator) * 100 / denominator if denominator else None


def _unique_gold_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate semantic gold key: {key}")
        result[key] = value
    return result


def load_semantic_gold(path: Path) -> dict[str, Any]:
    """Reject ambiguous labels and binary numeric inputs before scoring."""
    gold = json.loads(path.read_text(encoding="utf-8-sig"), parse_float=Decimal,
                      object_pairs_hook=_unique_gold_object)
    if not isinstance(gold, dict) or gold.get("schema_version") != "1.0":
        raise ValueError("Semantic gold requires schema_version 1.0")
    filings = gold.get("filings")
    if not isinstance(filings, dict) or not filings:
        raise ValueError("Semantic gold requires a nonempty filings object")
    names = set()
    for name, filing in filings.items():
        if (
            not name.lower().endswith(".pdf")
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            or name.casefold() in names
        ):
            raise ValueError(f"Invalid or repeated gold filename: {name}")
        names.add(name.casefold())
        if not isinstance(filing, dict) or filing.get("split") != "holdout":
            raise ValueError(f"Gold filing must be holdout: {name}")
        if filing.get("segment") not in {"MAINBOARD", "SME"} or not filing.get("issuer"):
            raise ValueError(f"Gold filing requires issuer and segment: {name}")
        fields = filing.get("fields")
        if not isinstance(fields, dict) or not fields:
            raise ValueError(f"Gold filing requires fields: {name}")
        for key, label in fields.items():
            if not isinstance(label, dict):
                raise TypeError(f"Invalid gold label: {name}/{key}")
            expected, unit, page = (label.get(k) for k in ("expected", "unit", "page"))
            if (
                not isinstance(expected, str) or not expected.strip()
                or unit not in NUMERIC_UNITS | {"TEXT", "DATE"}
                or type(page) is not int or page < 1 or not label.get("source_note")
            ):
                raise ValueError(f"Invalid gold label: {name}/{key}")
            if unit in NUMERIC_UNITS:
                try:
                    number = _decimal_token(expected)
                except InvalidOperation as exc:
                    raise ValueError(f"Invalid gold number: {name}/{key}") from exc
                if not number.is_finite():
                    raise ValueError(f"Nonfinite gold number: {name}/{key}")
            if unit == "DATE":
                try:
                    if datetime.strptime(expected, "%Y-%m-%d").date().isoformat() != expected:
                        raise ValueError(expected)
                except ValueError as exc:
                    raise ValueError(f"Invalid gold date: {name}/{key}") from exc
    return gold


def _annual_key(key: str) -> tuple[str, int] | None:
    match = LATEST_FY.fullmatch(key)
    if not match:
        return None
    family, year = match.groups()
    return family, int(year) + (2000 if len(year) == 2 else 0)


def compare_semantic_field(key: str, label: dict[str, Any], fact: dict[str, Any]) -> str:
    """Compare one emitted fact; use source precision only for display rounding."""
    actual = fact.get("value")
    if actual is None or (isinstance(actual, str) and not actual.strip()):
        return "missing"
    annual = _annual_key(key)
    if annual:
        period = str(fact.get("period") or "").upper().strip()
        expected_periods = {f"FY{annual[1]}", f"FY{str(annual[1])[-2:]}"}
        if (
            (period and period not in expected_periods)
            or fact.get("period_months") not in (None, 12)
        ):
            return "wrong_period"
    unit = label["unit"]
    if unit not in NUMERIC_UNITS:
        normalized = lambda value: " ".join(str(value).split()).casefold()
        return "exact_match" if normalized(actual) == normalized(label["expected"]) else "value_mismatch"
    # Values are exact strings in the extraction contract. Never coerce a float.
    if isinstance(actual, (float, bool)):
        return "value_mismatch"
    try:
        actual_number = _decimal_token(_number_text(str(actual)))
        expected = _decimal_token(label["expected"])
    except (InvalidOperation, ValueError):
        return "value_mismatch"
    if not actual_number.is_finite():
        return "value_mismatch"
    with localcontext() as context:
        # Preserve all supplied digits during normalization, including large share counts.
        context.prec = max(28, sum(len(number.as_tuple().digits) + abs(number.as_tuple().exponent)
                                   for number in (actual_number, expected)) + 16)
        return _compare_numeric_value(key, label, fact.get("unit"), actual_number, expected)


def _compare_numeric_value(
    key: str, label: dict[str, Any], actual_unit: str | None,
    actual_number: Decimal, expected: Decimal,
) -> str:
    unit = label["unit"]
    money = {"INR": Decimal(1), "INR_CR": Decimal(10000000),
             "INR_LAKH": Decimal(100000), "INR_MILLION": Decimal(1000000)}
    if actual_unit != unit:
        if actual_unit in money and unit in money:
            actual_number = actual_number * money[actual_unit] / money[unit]
        else:
            return "value_mismatch"
    if expected != 0 and actual_number == -expected:
        return "sign_error"
    tolerance = Decimal("0.01")
    if key == "face_value" or unit in {"SHARES", "DAYS", "COUNT"}:
        tolerance = Decimal(0)
    elif unit == "INR_CR" and label.get("raw_pdf_unit") in {"INR_MILLION", "INR_LAKH"}:
        tolerance = Decimal("0.005")
    if abs(actual_number - expected) <= tolerance:
        return "exact_match"
    if expected:
        ratio = abs(actual_number / expected)
        if any(abs(ratio / scale - 1) <= Decimal("0.01")
               for scale in map(Decimal, ("10", "100", "0.1", "0.01"))):
            return "unit_scale_error"
    return "value_mismatch"


def _semantic_metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(result["status"] for result in results)
    emitted = sum(result["emitted"] for result in results)
    return {
        "gold_fields_evaluated": len(results),
        "emitted_gold_fields": emitted,
        "exact_matches": counts["exact_match"],
        "semantic_accuracy_pct": _pct(counts["exact_match"], len(results)),
        "precision_on_emitted_pct": _pct(counts["exact_match"], emitted),
        "sign_errors": counts["sign_error"],
        "unit_scale_errors": counts["unit_scale_error"],
        "value_mismatches": counts["value_mismatch"],
        "missing_fields": counts["missing"],
        "wrong_periods": counts["wrong_period"],
        "mismatches": [result for result in results if result["status"] != "exact_match"],
    }


def score_holdout_semantics(
    filings: list[dict[str, Any]], gold: dict[str, Any] | None
) -> dict[str, Any]:
    if gold is None:
        return {"status": "no_gold", "filings": [], **_semantic_metrics([])}
    labels = {name.casefold(): entry for name, entry in gold["filings"].items()}
    all_results, scored, without_gold = [], [], []
    for row in filings:
        filing = labels.get(row["filename"].casefold())
        if filing is None:
            if row.get("metadata", {}).get("split") == "holdout":
                without_gold.append(row["filename"])
            continue
        results = []
        for key, label in filing["fields"].items():
            annual = _annual_key(key)
            candidates = [fact for fact in row.get("facts", [])
                          if fact["field_key"] == key
                          or (annual and _annual_key(fact["field_key"]) == annual)]
            statuses = [compare_semantic_field(key, label, fact) for fact in candidates]
            if annual:
                for index, (fact, status) in enumerate(zip(candidates, statuses, strict=True)):
                    if status != "value_mismatch":
                        continue
                    other_periods = [
                        other_key for other_key, other_label in filing["fields"].items()
                        if (other_annual := _annual_key(other_key))
                        and other_annual[0] == annual[0] and other_annual[1] != annual[1]
                        and fact.get("citation", {}).get("page_number") == other_label["page"]
                        and compare_semantic_field(other_key, other_label,
                                                   {**fact, "period": None, "period_months": None}) == "exact_match"
                    ]
                    if len(other_periods) == 1:
                        statuses[index] = "wrong_period"
            if any(status != "missing" for status in statuses):
                statuses = [status for status in statuses if status != "missing"]
            # Duplicate conflicting extractions must never be cherry-picked as correct.
            priority = ("wrong_period", "sign_error", "unit_scale_error", "value_mismatch",
                        "missing", "exact_match")
            status = next((item for item in priority if item in statuses), "missing")
            if not candidates and annual:
                candidates = [fact for fact in row.get("facts", [])
                              if re.match(rf"^{annual[0]}_(?:.*fy\d+|stub)$", fact["field_key"])
                              and compare_semantic_field(key, label, {**fact, "period": None,
                                                                    "period_months": None}) == "exact_match"]
                if candidates:
                    status = "wrong_period"
            emitted = any(fact.get("value") is not None and str(fact["value"]).strip()
                          for fact in candidates)
            results.append({"filename": row["filename"], "field_key": key,
                            "status": status, "emitted": bool(emitted), "gold": label,
                            "actual": candidates})
        scored.append({"filename": row["filename"], "status": "scored",
                       **_semantic_metrics(results)})
        all_results.extend(results)
    observed = {row["filename"].casefold() for row in filings}
    return {"status": "scored", "filings": scored,
            "holdout_filings_without_gold": without_gold,
            "gold_filings_not_evaluated": [name for name in gold["filings"]
                                           if name.casefold() not in observed],
            **_semantic_metrics(all_results)}


def strict_traceability(
    bundle: DealBundle, page_texts: dict[tuple[str, int], str]
) -> dict[str, Any]:
    from app.ingestion.traceability import verify_bundle_traceability

    trace = verify_bundle_traceability(bundle, page_texts=page_texts, min_ratio=0.80)
    failures_by_id = {failure["field_id"]: failure for failure in trace["failures"]}
    file_names = {doc.doc_id: doc.file_name for doc in bundle.documents}
    failures = []
    for field in bundle.fields:
        if field.value is None:
            continue
        cite = field.citation
        page_text = page_texts.get((cite.doc_id, cite.page_number), "")
        excerpt_failure = failures_by_id.get(field.field_id, {})
        reasons = list(excerpt_failure.get("reasons", ()))
        if cite.file_name != file_names.get(cite.doc_id):
            reasons.append("CITATION_FILENAME_MISMATCH")
        if not cite.section.strip():
            reasons.append("MISSING_SECTION")
        if not page_text.strip():
            reasons.append("PAGE_TEXT_UNAVAILABLE")
        elif field.unit in NUMERIC_UNITS and not numeric_token_on_page(
            field, page_text, page_texts
        ):
            reasons.append("NUMERIC_TOKEN_MISSING")
        if reasons:
            failures.append(
                {
                    "field_key": field.field_key,
                    "citation": {
                        "document_id": cite.doc_id,
                        "file_name": cite.file_name,
                        "page_number": cite.page_number,
                        "section": cite.section,
                        "excerpt": cite.excerpt,
                    },
                    "match_ratio": excerpt_failure.get("match_ratio"),
                    "reasons": reasons,
                }
            )
    total = trace["total_material_fields"]
    passed = total - len(failures)
    return {
        "total_material_fields": total,
        "passed_count": passed,
        "coverage_pct": _pct(passed, total),
        "failures": failures,
    }


def _latency_summary(filings: list[dict[str, Any]], key: str) -> dict[str, Any]:
    values = sorted(row[key] for row in filings if row.get(key) is not None)
    # Nearest-rank p95, including for small strata.
    rank = (95 * len(values) + 99) // 100
    return {
        "samples": len(values),
        "median": median(values) if values else None,
        "p95": values[rank - 1] if values else None,
    }


def _summarize_filings(filings: list[dict[str, Any]]) -> dict[str, Any]:
    parsed = [row for row in filings if "sentinel_fields" in row]
    sentinel_counts = [
        sum(value is not None for value in row["sentinel_fields"].values())
        for row in parsed
    ]
    traces = [row["traceability"] for row in filings if "traceability" in row]
    unchecked = sum(
        row["non_null_fields"] for row in parsed if "traceability" not in row
    )
    total = sum(trace["total_material_fields"] for trace in traces) + unchecked
    passed = sum(trace["passed_count"] for trace in traces)
    confidence = summarize_confidence_distribution(
        score for row in parsed for score in row["confidence_scores"]
    )
    confidence.pop("flat_collapse")
    confidence["flat_collapse_filings"] = sum(
        row["confidence"]["flat_collapse"] for row in parsed
    )
    anomalies = Counter(
        flag["code"] for row in filings for flag in row.get("anomalies", ())
    )
    completed = sum(not row.get("errors") and "engine" in row for row in filings)
    return {
        "filings_evaluated": len(filings),
        "total_pages": sum(row.get("pages") or 0 for row in filings),
        "toc_seconds": _latency_summary(filings, "toc_seconds"),
        "parse_seconds": _latency_summary(filings, "parse_seconds"),
        "filings_parsed": len(parsed),
        "median_sentinel_coverage_pct": (
            _pct(median(map(Decimal, sentinel_counts)), len(SENTINELS))
            if parsed
            else None
        ),
        "strict_excerpt_traceability_pct": _pct(passed, total),
        "strict_excerpt_traceability_counts": {"passed": passed, "total": total},
        "strict_excerpt_unchecked_fields": unchecked,
        "confidence_spread": confidence,
        "anomalies": {code: anomalies[code] for code in ANOMALY_CODES},
        "total_anomalies": anomalies.total(),
        "zero_crash_filings": completed,
        "zero_crash_rate_pct": _pct(completed, len(filings)),
    }


def aggregate_corpus_results(
    filings: list[dict[str, Any]], gold: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {
        "holdout_semantic_accuracy": score_holdout_semantics(filings, gold),
        "overall": _summarize_filings(filings),
        "by_filing_type": {
            kind: _summarize_filings(
                [row for row in filings if row["filing_type"] == kind]
            )
            for kind in FILING_TYPES
        },
        "rhp_by_split": {
            split: _summarize_filings(
                [
                    row
                    for row in filings
                    if row["filing_type"] == "RHP"
                    and row.get("metadata", {}).get("split", "unassigned") == split
                ]
            )
            for split in SPLITS
        },
    }


def _format_number(value: Decimal | float | str | None, places: int = 2) -> str:
    return f"{Decimal(str(value)):.{places}f}" if value is not None else "N/A"


def _summary_table(summary: dict[str, Any]) -> list[str]:
    lines = [
        "| Group | PDFs | Pages | TOC p50/p95 (s) | Parse p50/p95 (s) | Sentinel p50 (%) | Strict trace (%) | Flags | Zero-crash rate (%) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, row in _report_groups(summary).items():
        toc, parse = row["toc_seconds"], row["parse_seconds"]
        lines.append(
            f"| {name} | {row['filings_evaluated']} | {row['total_pages']} | "
            f"{_format_number(toc['median'], 3)} / {_format_number(toc['p95'], 3)} | "
            f"{_format_number(parse['median'], 3)} / {_format_number(parse['p95'], 3)} | "
            f"{_format_number(row['median_sentinel_coverage_pct'])} | "
            f"{_format_number(row['strict_excerpt_traceability_pct'])} | {row['total_anomalies']} | "
            f"{_format_number(row['zero_crash_rate_pct'])} |"
        )
    return lines


def _report_groups(summary: dict[str, Any]) -> dict[str, Any]:
    return {
        "All": summary["overall"],
        **summary["by_filing_type"],
        **{f"RHP {split}": row for split, row in summary["rhp_by_split"].items()},
    }


def _markdown_cell(value: Any) -> str:
    return " ".join(str(value).split()).replace("|", r"\|")


def render_markdown_report(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# Multi-IPO benchmark",
        "",
        report["timing_scope"],
        "",
        *_summary_table(summary),
        "",
        (
            "Sentinel coverage counts populated fields. Revenue, PAT, net worth, total debt, "
            "cash equivalents and diluted EPS each use the latest extracted full fiscal year."
        ),
        (
            "Strict traceability checks excerpt similarity and signed numeric token presence on the cited page. "
            "Normalized values, source rows and reporting periods require separate verification. "
            "Semantic accuracy and confidence calibration require human-verified labels."
        ),
        (
            "Latency uses successful stage samples and nearest-rank p95. "
            "Zero-crash rate uses all PDFs attempted."
        ),
        "",
        "## Confidence spread and red flags",
        "",
        "| Group | Min | Median | Max | Unique values | Flat filings |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, row in _report_groups(summary).items():
        spread = row["confidence_spread"]
        scores = [
            "N/A" if spread[key] is None else str(spread[key])
            for key in ("min", "median", "max")
        ]
        lines.append(
            f"| {name} | {' | '.join(scores)} | {spread['unique_confidence_values']} | "
            f"{spread['flat_collapse_filings']} |"
        )
    lines.extend(["", "| Red flag | Count |", "| --- | ---: |"])
    lines.extend(
        f"| {code} | {count} |"
        for code, count in summary["overall"]["anomalies"].items()
    )
    lines.extend(
        [
            "",
            "## Filings",
            "",
            "| File | Cover | Expected | Split | Pages | TOC chapters | Fields | Sentinels | Strict trace | Flags | Errors |",
            "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for row in report["filings"]:
        sentinels = row.get("sentinel_fields")
        trace = row.get("traceability")
        toc = row.get("toc_chapters")
        expected = row.get("metadata", {}).get("filing_type", "N/A")
        trace_count = (
            f"{trace['passed_count']}/{trace['total_material_fields']}"
            if trace
            else "N/A"
        )
        cells = [
            row["filename"],
            row["filing_type"],
            expected,
            row.get("metadata", {}).get("split", "unassigned"),
            row.get("pages", "N/A"),
            f"{toc['routed']}/{toc['expected']}" if toc else "N/A",
            row.get("non_null_fields", "N/A"),
            f"{sum(key is not None for key in sentinels.values())}/{len(SENTINELS)}"
            if sentinels
            else "N/A",
            trace_count,
            len(row.get("anomalies", ())),
            ", ".join(
                f"{stage} ({error})" for stage, error in row.get("errors", {}).items()
            ),
        ]
        lines.append("| " + " | ".join(map(_markdown_cell, cells)) + " |")
    semantic = summary.get("holdout_semantic_accuracy", {"status": "no_gold"})
    lines.extend(["", "## Holdout semantic accuracy", ""])
    if semantic["status"] == "no_gold":
        lines.append("Not evaluated: no semantic gold loaded. Use --auto-gold or --gold-json [path].")
    else:
        lines.extend([
            "Only labeled fields in attempted gold filings are scored; unlabeled fields are excluded.",
            "[CALCULATED] Results compare [EXTRACTED] facts with cited primary-source gold labels.",
            "Percentages are weighted by gold field count. Conflicting duplicate facts fail the label.",
            "Numeric tolerance is 0.01, or 0.005 INR_CR from million/lakh sources; face value and counts are exact.",
            "Scale errors allow 1% relative distance from 10x, 100x, 0.1x or 0.01x. Wrong-period matches use conflicting period metadata, an equal value emitted under another period, or a unique matching other gold period on the cited page.",
            "", "| Filing | Gold fields | Emitted | Exact | Accuracy (%) | Precision (%) | Sign | Scale | Value | Missing | Wrong period |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for item in [*semantic["filings"], {"filename": "Aggregate", **semantic}]:
            values = [item["filename"], item["gold_fields_evaluated"], item["emitted_gold_fields"],
                      item["exact_matches"], _format_number(item["semantic_accuracy_pct"]),
                      _format_number(item["precision_on_emitted_pct"]), item["sign_errors"],
                      item["unit_scale_errors"], item["value_mismatches"], item["missing_fields"],
                      item["wrong_periods"]]
            lines.append("| " + " | ".join(map(_markdown_cell, values)) + " |")
        for label, key in (("Holdout filings without gold", "holdout_filings_without_gold"),
                           ("Gold filings not evaluated", "gold_filings_not_evaluated")):
            if semantic[key]:
                lines.extend(["", f"{label}: " + ", ".join(map(_markdown_cell, semantic[key]))])
        if semantic["mismatches"]:
            lines.extend(["", "| Filing | Field | Result | Expected | Actual candidates | Gold PDF page | Source note |",
                          "| --- | --- | --- | --- | --- | ---: | --- |"])
            for mismatch in semantic["mismatches"]:
                label = mismatch["gold"]
                actual = "; ".join(f"{fact['field_key']}={fact.get('value')} {fact.get('unit')} ({fact.get('period')})"
                                   for fact in mismatch["actual"]) or "absent"
                values = [mismatch["filename"], mismatch["field_key"], mismatch["status"],
                          f"{label['expected']} {label['unit']}", actual,
                          label["page"], label["source_note"]]
                lines.append("| " + " | ".join(map(_markdown_cell, values)) + " |")
    if report.get("download_errors"):
        lines.extend(["", "## Download errors", ""])
        lines.append(
            f"{len(report['download_errors'])} of {report['filings_selected']} selected files could not be downloaded."
        )
        lines.append("")
        lines.extend(
            f"- {_markdown_cell(name)} ({_markdown_cell(error)})"
            for name, error in report["download_errors"].items()
        )
    return "\n".join(lines).replace("\N{EM DASH}", "-") + "\n"


def benchmark_filing(
    path: Path, metadata: dict[str, Any], crops_dir: Path | None
) -> dict[str, Any]:
    import pypdfium2 as pdfium
    from app.contracts.schemas import DealBundle, DealSummary, DocumentRecord
    from app.engine import compute_metrics, reconcile_fields
    from app.ingestion import pack_parsers
    from app.ingestion.toc_router import CHAPTER_PATTERNS, build_rhp_chapter_index

    errors = {}
    row = {
        "filename": path.name,
        "filing_type": "UNKNOWN",
        "metadata": metadata,
        "errors": errors,
    }
    try:
        with path.open("rb") as source:
            row["sha256"] = hashlib.file_digest(source, "sha256").hexdigest()
        with pdfium.PdfDocument(path) as pdf:
            row["pages"] = len(pdf)
            row["filing_type"] = classify_cover_filing_type(
                pack_parsers._pdf_page_text(pdf, number)
                for number in range(1, min(len(pdf), 3) + 1)
            )
    except Exception as exc:  # noqa: BLE001
        errors["cover"] = f"{type(exc).__name__}: {exc}"
        if "pages" not in row:
            return row

    try:
        start = time.perf_counter()
        chapters = build_rhp_chapter_index(path)
        row["toc_seconds"] = time.perf_counter() - start
        row["toc_chapters"] = {
            "routed": sum(key in chapters for key, _ in CHAPTER_PATTERNS),
            "expected": len(CHAPTER_PATTERNS),
            "index": chapters,
        }
    except Exception as exc:  # noqa: BLE001
        errors["toc"] = f"{type(exc).__name__}: {exc}"

    doc = DocumentRecord(
        doc_id=path.name,
        deal_id="benchmark",
        file_name=path.name,
        stored_path=str(path),
        doc_type="RHP" if row["filing_type"] == "RHP" else "EXCHANGE_FILING",
        source_tier=1 if row["filing_type"] == "RHP" else 2,
        sha256=row["sha256"],
        page_count=row["pages"],
    )
    crop_patch = patch.object(pack_parsers, "render_page_crop", return_value=None)
    bbox_patch = patch.object(
        pack_parsers, "_find_line_bbox_pdfplumber", return_value=None
    )
    try:
        with (
            crop_patch if crops_dir is None else nullcontext(),
            bbox_patch if crops_dir is None else nullcontext(),
        ):
            start = time.perf_counter()
            fields, peers = pack_parsers.parse_rhp(doc, path, crops_dir or path.parent)
            row["parse_seconds"] = time.perf_counter() - start
    except Exception as exc:  # noqa: BLE001
        errors["parse"] = f"{type(exc).__name__}: {exc}"
        return row

    scores = [field.confidence for field in fields if field.value is not None]
    row.update(
        fields_extracted=len(fields),
        non_null_fields=len(scores),
        sentinel_fields=sentinel_fields(fields),
        confidence_scores=scores,
        confidence=summarize_confidence_distribution(scores),
        facts=[
            {
                "field_key": field.field_key,
                "value": field.value,
                "raw_value": field.raw_value,
                "unit": field.unit,
                "period": field.period,
                "period_months": field.period_months,
                "confidence": field.confidence,
                "evidence": "EXTRACTED",
                "citation": {
                    "document_id": field.citation.doc_id,
                    "file_name": field.citation.file_name,
                    "page_number": field.citation.page_number,
                    "section": field.citation.section,
                    "excerpt": field.citation.excerpt,
                },
            }
            for field in fields
        ],
    )
    issuer = next(
        (
            field.value
            for field in fields
            if field.field_key == "issuer_name" and field.value
        ),
        path.stem,
    )
    deal = DealSummary(
        deal_id=doc.deal_id,
        issuer_name=issuer,
        segment=metadata.get("segment", "MAINBOARD"),
        offer_structure="MIXED_FRESH_AND_OFS",
    )
    bundle = DealBundle(deal=deal, documents=[doc], fields=fields, peer_rows=peers)
    try:
        cited_pages = {
            field.citation.page_number
            for field in fields
            if field.value is not None
            and field.citation.doc_id == doc.doc_id
            and field.citation.page_number is not None
            and 1 <= field.citation.page_number <= doc.page_count
        }
        page_texts = {}
        if cited_pages:
            with pdfium.PdfDocument(path) as pdf:
                for page in sorted(cited_pages):
                    try:
                        # Keep the same PDF text order the parser uses for its excerpts.
                        page_texts[doc.doc_id, page] = pack_parsers._pdf_page_text(
                            pdf, page
                        )
                    except pdfium.PdfiumError:
                        continue
        row["traceability"] = strict_traceability(bundle, page_texts)
    except Exception as exc:  # noqa: BLE001
        errors["traceability"] = f"{type(exc).__name__}: {exc}"
    row["anomalies"] = detect_field_anomalies(
        fields, row.get("traceability", {}).get("failures", ())
    )

    try:
        active, conflicts = reconcile_fields(
            deal.deal_id, deal.active_revision, fields, [doc]
        )
        offer = active.get("offer_structure")
        if offer and offer.value in {"FRESH_ISSUE", "OFS_ONLY", "MIXED_FRESH_AND_OFS"}:
            deal.offer_structure = offer.value
        metrics, exceptions = compute_metrics(deal, active, [], peers)
        row["engine"] = {
            "metric_count": len(metrics),
            "reconciliation_exceptions": len(conflicts),
            "calculation_exceptions": len(exceptions),
            "smoke_test_offer_structure": deal.offer_structure,
        }
    except Exception as exc:  # noqa: BLE001
        errors["engine"] = f"{type(exc).__name__}: {exc}"
    return row


def load_manifest(path: Path) -> dict[str, dict[str, Any]]:
    entries = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(entries, list):
        raise TypeError(f"{path.name} must contain a JSON list")
    indexed = {}
    for entry in entries:
        name = (
            entry.get("filename", entry.get("file"))
            if isinstance(entry, dict)
            else None
        )
        if (
            not isinstance(name, str)
            or not name.lower().endswith(".pdf")
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
        ):
            raise ValueError(f"{path.name} contains an invalid PDF filename")
        if name.casefold() in indexed:
            raise ValueError(f"{path.name} repeats {name}")
        for key, choices in (
            ("filing_type", FILING_TYPES),
            ("split", SPLITS),
            ("segment", ("MAINBOARD", "SME")),
        ):
            if key in entry and entry[key] not in choices:
                raise ValueError(f"{name} has invalid {key}")
        indexed[name.casefold()] = {**entry, "filename": name}
    return indexed


def download_pdf(entry: dict[str, Any], destination: Path) -> None:
    url = entry.get("pdf_url", entry.get("source_url"))
    if (
        not isinstance(url, str)
        or urlsplit(url).scheme != "https"
        or not urlsplit(url).hostname
    ):
        raise ValueError("A direct HTTPS PDF URL is required")
    request = Request(url, headers={"User-Agent": "AURIC public filing benchmark/1.0"})
    with TemporaryFile() as staged:
        with urlopen(request, timeout=30) as response:
            prefix = response.read(1024)
            if not prefix.lstrip().startswith(b"%PDF-"):
                raise ValueError("The source returned a non-PDF response")
            staged.write(prefix)
            copyfileobj(response, staged)
        staged.seek(0)
        with destination.open("xb") as output:
            try:
                copyfileobj(staged, output)
                output.flush()
            except OSError:
                output.close()
                destination.unlink()
                raise


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--corpus-dir", type=Path, help="Directory of local public PDFs"
    )
    parser.add_argument(
        "--print-manifest-summary",
        action="store_true",
        help="Summarize the example manifest",
    )
    parser.add_argument(
        "--fetch-manifest",
        type=Path,
        nargs="?",
        const=EXAMPLE_MANIFEST,
        help="Download missing PDFs using the example manifest or a supplied manifest",
    )
    parser.add_argument(
        "--json-out", type=Path, help="Write the full scorecard and diagnostic details"
    )
    parser.add_argument("--md-out", type=Path, help="Write the Markdown scorecard")
    parser.add_argument(
        "--gold-json", type=Path, nargs="?", const=DEFAULT_GOLD,
        help="Load semantic gold; without a path use eval/public_rhp_holdout_gold.json",
    )
    parser.add_argument(
        "--auto-gold", action="store_true",
        help="Load the default semantic gold if present",
    )
    parser.add_argument(
        "--max-filings", type=int, help="Cap the number of PDFs in filename order"
    )
    parser.add_argument(
        "--enable-crops",
        action="store_true",
        help="Include bounding-box lookup and temporary PNGs",
    )
    args = parser.parse_args(argv)
    if args.print_manifest_summary:
        try:
            entries = load_manifest(args.fetch_manifest or EXAMPLE_MANIFEST).values()
        except (OSError, TypeError, ValueError) as exc:
            parser.error(str(exc))
        print(f"{len(entries)} filings")
        for split in ("dev", "holdout"):
            counts = Counter(
                row.get("segment") for row in entries if row.get("split") == split
            )
            print(f"{split}: {counts['MAINBOARD']} MAINBOARD, {counts['SME']} SME")
        return 0
    if args.corpus_dir is None:
        parser.error("--corpus-dir is required for a benchmark run")
    if args.max_filings is not None and args.max_filings < 1:
        parser.error("--max-filings must be positive")

    corpus = args.corpus_dir
    gold_path = args.gold_json or (DEFAULT_GOLD if args.auto_gold and DEFAULT_GOLD.exists() else None)
    try:
        gold = load_semantic_gold(gold_path) if gold_path else None
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    local_manifest = corpus / "manifest.json"
    manifest_path = args.fetch_manifest or local_manifest
    outputs = [
        output.resolve()
        for output in (args.json_out, args.md_out)
        if output is not None
    ]
    if len(outputs) != len(set(outputs)) or any(
        output.suffix.lower() == ".pdf"
        or output
        in {
            local_manifest.resolve(),
            manifest_path.resolve(),
            EXAMPLE_MANIFEST.resolve(),
            DEFAULT_GOLD.resolve(),
            gold_path.resolve() if gold_path else DEFAULT_GOLD.resolve(),
        }
        for output in outputs
    ):
        parser.error(
            "Report outputs must be distinct paths outside the benchmark inputs"
        )
    try:
        metadata = (
            load_manifest(manifest_path)
            if args.fetch_manifest or local_manifest.exists()
            else {}
        )
        if args.fetch_manifest:
            corpus.mkdir(parents=True, exist_ok=True)
        pdfs = sorted(
            (
                path
                for path in corpus.iterdir()
                if path.suffix.lower() == ".pdf" and path.is_file()
            ),
            key=lambda path: (path.name.casefold(), path.name),
        )
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))

    if args.fetch_manifest:
        existing = {path.name.casefold() for path in pdfs}
        pdfs += [
            corpus / entry["filename"]
            for name, entry in metadata.items()
            if name not in existing
        ]
        pdfs.sort(key=lambda path: (path.name.casefold(), path.name))
    if not pdfs:
        parser.error(f"No PDFs found in {corpus}")
    pdfs = pdfs[: args.max_filings]
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    rows, download_errors = [], {}
    with (
        TemporaryDirectory(prefix="auric-benchmark-")
        if args.enable_crops
        else nullcontext() as crop_root
    ):
        for position, path in enumerate(pdfs, start=1):
            print(f"[{position}/{len(pdfs)}] {path.name}", file=sys.stderr, flush=True)
            entry = metadata.get(path.name.casefold(), {})
            if args.fetch_manifest and not path.is_file():
                try:
                    download_pdf(entry, path)
                except (HTTPException, OSError, ValueError) as exc:
                    download_errors[path.name] = f"{type(exc).__name__}: {exc}"
                    continue
            crops = Path(crop_root) / path.stem if crop_root else None
            row = benchmark_filing(path, entry, crops)
            rows.append(row)
            for stage, error in row["errors"].items():
                print(f"{path.name} {stage}: {error}", file=sys.stderr)
    report = {
        "summary": aggregate_corpus_results(rows, gold),
        "semantic_gold_path": str(gold_path) if gold_path else None,
        "filings": rows,
        "filings_selected": len(pdfs),
        "download_errors": download_errors,
        "timing_scope": (
            "Parse time includes the parser's own TOC pass. Bounding boxes and temporary PNGs are enabled."
            if args.enable_crops
            else "Parse time includes the parser's own TOC pass. Bounding boxes and PNG rendering are disabled."
        ),
    }
    if args.json_out:
        args.json_out.write_text(
            json.dumps(report, indent=2, default=str) + "\n",
            encoding="utf-8",
        )
    if args.md_out:
        args.md_out.write_text(render_markdown_report(report), encoding="utf-8")
    print("\n".join(_summary_table(report["summary"])))
    overall = report["summary"]["overall"]
    spread = overall["confidence_spread"]
    print(
        f"Confidence min/median/max {spread['min']}/{spread['median']}/{spread['max']}, "
        f"{spread['unique_confidence_values']} unique scores, {spread['flat_collapse_filings']} flat filings"
    )
    print(
        "Red flags "
        + ", ".join(f"{code}={count}" for code, count in overall["anomalies"].items())
    )
    if download_errors:
        print(
            f"{len(download_errors)} download failures among {len(pdfs)} selected filings",
            file=sys.stderr,
        )
        for name, error in download_errors.items():
            print(f"{name}: {error}", file=sys.stderr)
    return int(bool(download_errors or any(row["errors"] for row in rows)))


if __name__ == "__main__":
    raise SystemExit(main())
