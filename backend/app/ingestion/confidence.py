"""Deterministic evidence quality for parser candidates.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

import re
import unicodedata
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher


def _clamp(value: Decimal | float | str) -> Decimal:
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return Decimal(0)
    return max(Decimal(0), min(Decimal(1), number)) if number.is_finite() else Decimal(0)


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _contains_token(text: str, needle: str) -> bool:
    if re.match(r"^\d", needle) and re.fullmatch(r"[\d.,]+%?", needle):
        return any(
            not re.search(r"(?:\(|[−+–-]\s*)\s*$", text[:match.start()])
            and not re.match(r"\s*\)", text[match.end():])
            for match in re.finditer(rf"(?<![\w.,]){re.escape(needle)}(?!\w|[.,]\d)", text)
        )
    return bool(needle and re.search(rf"(?<!\w){re.escape(needle)}(?!\w|[.,]\d)", text))


def measure_text_match(excerpt: str, page_text: str, token: str | None) -> tuple[Decimal, bool]:
    """Compare the cited row or passage and verify a token within it."""
    excerpt, page = _normalize(excerpt), _normalize(page_text)
    needle = _normalize(token or "")
    exact = bool(excerpt and excerpt in page and _contains_token(excerpt, needle))
    ratio = Decimal(0)
    if excerpt and page:
        if excerpt in page:
            ratio = Decimal(1)
        else:
            spans = (_normalize(line) for line in page_text.splitlines() if line.strip())
            ratio = max(
                (Decimal(str(SequenceMatcher(None, excerpt, span, autojunk=False).ratio())) for span in spans),
                default=Decimal(0),
            ) * Decimal("0.85")
    return (max(ratio, Decimal("0.95")) if exact else ratio), exact


def score_evidence(
    method: str,
    text_match: Decimal | float | str,
    binding: Decimal | float | str,
    unit_certainty: Decimal | float | str,
    numeric_sanity: Decimal | float | str,
    corroboration: Decimal | float | str = Decimal("0.50"),
    *,
    exact_token: bool = True,
    monetary: bool = False,
    ocr_score: Decimal | float | str = Decimal(0),
) -> tuple[float, str]:
    methods = {
        "table_cell": "1.00",
        "labelled_row": "0.85",
        "anchored_prose": "0.78",
        "regex_scoped": "0.62",
        "fallback_heuristic": "0.45",
    }
    m = Decimal("0.75") * _clamp(ocr_score) if method == "ocr_line" else Decimal(methods[method])
    t, b, u, n, c = map(_clamp, (text_match, binding, unit_certainty, numeric_sanity, corroboration))
    quality = Decimal("0.30") + Decimal("0.69") * (
        Decimal("0.15") * m + Decimal("0.20") * t + Decimal("0.25") * b
        + Decimal("0.10") * u + Decimal("0.15") * n + Decimal("0.15") * c
    )
    checks = [
        method,
        "exact token" if exact_token and t >= Decimal("0.95") else "token unverified",
        "aligned" if b >= Decimal("0.85") else "inferred binding" if b > Decimal("0.40") else "ambiguous binding",
        "explicit unit" if u == 1 else "inherited unit" if u >= Decimal("0.80") else "uncertain unit",
        "independent source" if c == 1 else "corroborated" if c >= Decimal("0.75") else "single source" if c else "conflict",
    ]
    if n < 1:
        checks.append("partial text" if n else "invalid or missing value")
    if not exact_token or t < Decimal("0.95") or b <= Decimal("0.40") or (monetary and u <= Decimal("0.40")) or not n or not c:
        quality = min(quality, Decimal("0.49"))
    if method == "ocr_line":
        quality = min(quality, Decimal("0.74"))
        checks.append("OCR recognition only")
    rounded = quality.quantize(Decimal("0.0001"))
    return float(rounded), f"Evidence quality {rounded:.0%} | " + ", ".join(checks)
