"""Strict citation checks against supplied extracted pages.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from contextlib import closing
from difflib import SequenceMatcher
from pathlib import Path
from threading import Lock
from typing import Any

import pypdfium2 as pdfium

from app.contracts.schemas import DealBundle

# PDFium calls from traceability and live ingestion share one process-wide lock.
PDFIUM_LOCK = Lock()


def extract_cited_pdf_page_texts(bundle: DealBundle) -> dict[tuple[str, int], str]:
    """Read each physical PDF page cited by a non-null field at most once."""
    cited_pages: dict[str, set[int]] = defaultdict(set)
    for field in bundle.fields:
        cite = field.citation
        if field.value is not None and cite.page_number is not None and cite.page_number >= 1:
            cited_pages[cite.doc_id].add(cite.page_number)

    texts: dict[tuple[str, int], str] = {}
    for doc in bundle.documents:
        pages = {page for page in cited_pages.get(doc.doc_id, ()) if page <= doc.page_count}
        path = Path(doc.stored_path)
        if not pages or path.suffix.lower() != ".pdf":
            continue
        try:
            if not path.is_file():
                continue
            with PDFIUM_LOCK, pdfium.PdfDocument(path) as pdf:
                for page_number in sorted(pages):
                    if page_number > len(pdf):
                        continue
                    try:
                        with closing(pdf[page_number - 1]) as page, closing(page.get_textpage()) as textpage:
                            texts[doc.doc_id, page_number] = textpage.get_text_bounded()
                    except pdfium.PdfiumError:
                        continue
        except (OSError, pdfium.PdfiumError):
            continue
    return texts


def normalize_trace_text(text: str) -> str:
    """Normalize typography without discarding decimal points or numeric signs."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.translate(
        str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "−": "-"})
    )
    text = re.sub(r"(?:₹|₨|\brs\b\.?|\binr\b|\?(?=\s*\d))\s*", "rs ", text)
    return " ".join(text.split())


def excerpt_matches_page(
    excerpt: str,
    page_text: str,
    min_ratio: float = 0.80,
) -> tuple[bool, float]:
    """Compare an excerpt to contiguous page windows; empty evidence never passes."""
    if not 0 <= min_ratio <= 1:
        raise ValueError("min_ratio must be between zero and one")
    excerpt = normalize_trace_text(excerpt)
    page = normalize_trace_text(page_text)
    if not excerpt or not page:
        return False, 0.0
    if excerpt in page:
        return True, 1.0
    # Token equality ignores separators only at word boundaries, never skipped words.
    tokens = excerpt.split()
    page_tokens = page.split()
    if len(excerpt) >= 8 and any(page_tokens[i : i + len(tokens)] == tokens for i in range(len(page_tokens))):
        return True, 1.0
    width = len(excerpt)
    # Include all starts (including whitespace boundaries) and the shorter-page case.
    starts = range(max(1, len(page) - width + 1))
    best = 0.0
    for i in starts:
        window = SequenceMatcher(None, excerpt, page[i : i + width], autojunk=False)
        # quick_ratio is an upper bound, so skipping this window preserves the best exact score.
        if window.quick_ratio() > best:
            best = max(best, window.ratio())
    return best >= min_ratio, round(best, 4)


def verify_bundle_traceability(
    bundle: DealBundle,
    page_texts: dict[tuple[str, int], str] | None = None,
    min_ratio: float = 0.80,
    *,
    redacted_field_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Check every non-null record, including inactive and conflicting candidates.

    Missing page texts and redacted excerpts get metadata checks only.
    """
    if not 0 <= min_ratio <= 1:
        raise ValueError("min_ratio must be between zero and one")
    documents = {doc.doc_id: doc for doc in bundle.documents}
    text_matches: dict[tuple[str, int | None, str], tuple[bool, float]] = {}
    failures: list[dict[str, Any]] = []
    total = passed = page_text_checked = 0
    for field in bundle.fields:
        if field.value is None:
            continue
        total += 1
        cite = field.citation
        doc = documents.get(cite.doc_id)
        reasons: list[str] = []
        ratio: float | None = None
        if doc is None:
            reasons.append("UNKNOWN_DOCUMENT")
        if (
            cite.page_number is None
            or cite.page_number < 1
            or (doc is not None and doc.page_count > 0 and cite.page_number > doc.page_count)
        ):
            reasons.append("INVALID_PAGE_NUMBER")
        if not cite.excerpt.strip():
            reasons.append("EMPTY_EXCERPT")
        key = (cite.doc_id, cite.page_number)
        if page_texts is not None and key in page_texts and field.field_id not in (redacted_field_ids or ()):
            page_text_checked += 1
            match_key = (*key, cite.excerpt)
            if match_key not in text_matches:
                text_matches[match_key] = excerpt_matches_page(cite.excerpt, page_texts[key], min_ratio)
            matches, ratio = text_matches[match_key]
            if not matches:
                reasons.append("EXCERPT_MISMATCH")
        if reasons:
            failures.append(
                {
                    "field_id": field.field_id,
                    "field_key": field.field_key,
                    "doc_id": cite.doc_id,
                    "page_number": cite.page_number,
                    "reasons": reasons,
                    "match_ratio": ratio,
                }
            )
        else:
            passed += 1
    return {
        "total_material_fields": total,
        "passed_count": passed,
        "coverage_pct": passed / total * 100 if total else 100.0,
        "all_passed": not failures,
        "page_text_checked_count": page_text_checked,
        "failures": failures,
    }
