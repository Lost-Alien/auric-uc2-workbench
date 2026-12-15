"""SEBI ICDR Schedule VI RHP Chapter Router (Zero-AGPL, Bookmark-Free Capable).

Locates key RHP chapters in < 1-3 seconds on 500+ page prospectuses even when
PDF outlines/bookmarks are completely absent by combining:
  1. Native PDF bookmarks (if present),
  2. Printed Table of Contents parsing (physical pages 1..15) with automatic
     printed-page-to-physical-PDF-page offset calibration, and
  3. Full-document uppercase chapter-heading regex fallback for unseen
     Mainboard or SME RHPs with missing or non-standard TOCs.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium

# Ordered canonical SEBI ICDR Schedule VI chapter matchers (handles Offer & Issue variants).
CHAPTER_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("risk_factors", re.compile(r"\bRISK\s+FACTORS\b", re.I)),
    ("the_offer", re.compile(r"^THE\s+(?:OFFER|ISSUE)$", re.I)),
    (
        "summary_financials",
        re.compile(r"\bSUMMARY\s+(?:OF\s+)?FINANCIAL\s+INFORMATION\b", re.I),
    ),
    (
        "contingent_liabilities",
        re.compile(r"\b(?:SUMMARY\s+OF\s+)?CONTINGENT\s+LIABILITIES\b", re.I),
    ),
    ("capital_structure", re.compile(r"^CAPITAL\s+STRUCTURE$", re.I)),
    ("objects_of_offer", re.compile(r"\bOBJECTS\s+OF\s+THE\s+(?:OFFER|ISSUE)\b", re.I)),
    (
        "basis_for_offer_price",
        re.compile(r"\bBASIS\s+FOR\s+(?:THE\s+)?(?:OFFER|ISSUE)\s+PRICE\b", re.I),
    ),
    ("industry_overview", re.compile(r"\bINDUSTRY\s+OVERVIEW\b", re.I)),
    ("our_business", re.compile(r"\bOUR\s+BUSINESS\b", re.I)),
    ("management", re.compile(r"^(?:OUR\s+)?MANAGEMENT(?:\s+AND\s+ORGANI[SZ]ATION.*)?$", re.I)),
    ("promoters", re.compile(r"\b(?:OUR\s+)?PROMOTERS(?:\s+AND\s+PROMOTER\s+GROUP)?\b", re.I)),
    (
        "restated_financials",
        re.compile(
            r"\bRESTATED\s+(?:CONSOLIDATED\s+|STANDALONE\s+)?FINANCIAL\s+(?:STATEMENTS|INFORMATION)|\bRESTATED\s+SUMMARY\s+STATEMENTS\b\b",
            re.I,
        ),
    ),
    (
        "mdna",
        re.compile(
            r"\bMANAGEMENT['’]?S?\s+DISCUSSION\s+AND\s+ANALYSIS\b",
            re.I,
        ),
    ),
    ("offer_structure", re.compile(r"^(?:OFFER|ISSUE)\s+STRUCTURE$", re.I)),
]

# Clean dot leaders / spacing between TOC title and trailing printed page number.
_TOC_LINE_RE = re.compile(
    r"^\s*(?P<title>[A-Za-z][A-Za-z0-9\s,&'’\-–—:/()]+?)\s*(?:\.{2,}|\s{2,})\s*(?P<page>\d{1,4})\s*$"
)
_TRAILING_PAGE_RE = re.compile(r"^(?P<title>.+?)\s*(?:\.{2,}\s*|\s+)(?P<page>\d{1,4})\s*$")
_SECTION_PREFIX_RE = re.compile(r"^SECTION\s+[IVXLC]+\s*[:\-–—]\s*", re.I)


def _extract_page_text(doc: pdfium.PdfDocument, physical_page: int) -> str:
    """Extract raw text from 1-based physical page using pypdfium2."""
    page = doc[physical_page - 1]
    textpage = page.get_textpage()
    try:
        return textpage.get_text_range() or ""
    finally:
        textpage.close()
        page.close()


def _normalize_title(raw: str) -> str:
    cleaned = re.sub(r"[\.\u2026]+$", "", raw).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def _match_canonical_key(title: str) -> str | None:
    norm = _normalize_title(title)
    stripped = _SECTION_PREFIX_RE.sub("", norm).strip()
    for candidate in (stripped, norm):
        for key, pattern in CHAPTER_PATTERNS:
            if pattern.search(candidate):
                return key
    return None


def _parse_bookmarks(doc: pdfium.PdfDocument, total_pages: int) -> dict[str, dict[str, Any]]:
    """Extract chapter map from native PDF bookmarks if populated."""
    raw_entries: list[tuple[str, int]] = []
    try:
        for item in doc.get_toc():
            if item.page_index is None or item.page_index < 0:
                continue
            title = _normalize_title(item.title or "")
            if title:
                raw_entries.append((title, int(item.page_index) + 1))
    except Exception:
        return {}

    if not raw_entries:
        return {}

    mapped: dict[str, tuple[str, int]] = {}
    for title, phys_page in raw_entries:
        key = _match_canonical_key(title)
        if key and key not in mapped:
            mapped[key] = (title, phys_page)

    if len(mapped) < 5:
        return {}

    sorted_phys = sorted({p for _, p in raw_entries})
    result: dict[str, dict[str, Any]] = {}
    for key, (title, start_p) in mapped.items():
        next_pages = [p for p in sorted_phys if p > start_p]
        end_p = (next_pages[0] - 1) if next_pages else total_pages
        result[key] = {
            "title": title,
            "printed_start": None,
            "physical_start": start_p,
            "physical_end": max(start_p, min(end_p, total_pages)),
            "offset": 0,
            "method": "pdf_bookmarks",
            "total_pages": total_pages,
        }
    return result


def _parse_printed_toc(doc: pdfium.PdfDocument, total_pages: int) -> tuple[list[tuple[str, int]], int | None]:
    """Scan physical pages 1..15 for a printed Table of Contents."""
    scan_limit = min(40, total_pages)
    toc_pages: list[int] = []
    entries: list[tuple[str, int]] = []

    for phys in range(1, scan_limit + 1):
        txt = _extract_page_text(doc, phys)
        if not txt:
            continue
        upper = txt.upper()
        is_toc_header = (
            "TABLE OF CONTENTS" in upper or re.search(r"^\s*CONTENTS\s*$", upper, re.M) is not None
        )
        dot_lines = len(re.findall(r"\.{4,}\s*\d{1,4}\s*$", txt, re.M))
        if is_toc_header or (toc_pages and dot_lines >= 4) or dot_lines >= 8:
            toc_pages.append(phys)
            raw_lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
            pending = ""
            for ln in raw_lines:
                if ln.upper() in {"TABLE OF CONTENTS", "CONTENTS"}:
                    pending = ""
                    continue
                if re.fullmatch(r"\d{1,3}|[ivxlc]+", ln, re.I):
                    continue
                candidate = f"{pending} {ln}".strip() if pending else ln
                m = _TOC_LINE_RE.match(candidate)
                if not m and "." in candidate:
                    m = _TRAILING_PAGE_RE.match(candidate)
                if m:
                    title = _normalize_title(m.group("title"))
                    page_num = int(m.group("page"))
                    if 1 <= page_num <= total_pages and len(title) >= 3:
                        entries.append((title, page_num))
                    pending = ""
                else:
                    # Handle wrapped multi-line TOC headings (e.g. MD&A spanning two lines).
                    if len(ln) <= 120 and not ln.endswith(".") and re.search(r"[A-Za-z]{3,}", ln):
                        pending = candidate
                    else:
                        pending = ""
        elif toc_pages:
            # Stop once TOC section finishes.
            break

    last_toc_page = toc_pages[-1] if toc_pages else None
    return entries, last_toc_page


def _calibrate_page_offset(
    doc: pdfium.PdfDocument,
    entries: list[tuple[str, int]],
    last_toc_page: int | None,
    total_pages: int,
) -> int:
    """Compute physical_page - printed_page offset and verify against sampled chapters."""
    initial_offset = 0
    search_start = (last_toc_page + 1) if last_toc_page else 1
    search_end = min(search_start + 12, total_pages)

    # Strategy 1: Find where printed page "1" (usually SECTION I / DEFINITIONS) begins.
    for phys in range(search_start, search_end + 1):
        txt = _extract_page_text(doc, phys)
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        if not lines:
            continue
        top_blob = "\n".join(lines[:6]).upper()
        if (lines[0] == "1" or lines[-1] == "1") and (
            "SECTION I" in top_blob or "DEFINITIONS" in top_blob or "ABBREVIATIONS" in top_blob
        ):
            initial_offset = phys - 1
            break
        if "SECTION I" in top_blob and "DEFINITIONS" in top_blob:
            initial_offset = phys - 1
            break

    # Strategy 2: Cross-verify offset against up to 4 mapped chapters inside the body.
    probe_chapters: list[tuple[str, int]] = []
    for title, printed_pg in entries:
        key = _match_canonical_key(title)
        if key in {"risk_factors", "capital_structure", "basis_for_offer_price", "our_business", "the_offer"}:
            probe_chapters.append((key, printed_pg))
        if len(probe_chapters) >= 4:
            break

    if not probe_chapters:
        return initial_offset

    # Check candidate offsets around initial_offset (0..20 covers cover + TOC + blank/Roman pages).
    candidate_offsets = [initial_offset] + [
        d
        for d in range(max(0, initial_offset - 5), min(total_pages, initial_offset + 40))
        if d != initial_offset
    ]
    best_offset = initial_offset
    best_hits = -1

    pattern_by_key = dict(CHAPTER_PATTERNS)
    for off in candidate_offsets:
        hits = 0
        for key, printed_pg in probe_chapters:
            phys = printed_pg + off
            if not (1 <= phys <= total_pages):
                continue
            txt = _extract_page_text(doc, phys)
            top_chunk = "\n".join(txt.splitlines()[:12])
            if any(pattern_by_key[key].search(line.strip()) for line in top_chunk.splitlines()):
                hits += 1
            elif str(printed_pg) in (txt.splitlines()[:2] + txt.splitlines()[-2:]):
                hits += 0.25  # Weak match via printed page number alone
        if hits > best_hits:
            best_hits = hits
            best_offset = off
        if hits >= len(probe_chapters):
            break

    return best_offset


def _fallback_header_scan(doc: pdfium.PdfDocument, total_pages: int) -> dict[str, dict[str, Any]]:
    """Full-document regex header fallback for unseen RHPs lacking a parseable TOC."""
    found: dict[str, tuple[str, int]] = {}
    strict_headers: list[tuple[str, re.Pattern[str]]] = [
        ("risk_factors", re.compile(r"^\s*(?:SECTION\s+II\s*[\-–—:]\s*)?RISK\s+FACTORS\s*$", re.M)),
        ("the_offer", re.compile(r"^\s*THE\s+(?:OFFER|ISSUE)\s*$", re.M)),
        (
            "summary_financials",
            re.compile(r"^\s*SUMMARY\s+(?:OF\s+)?FINANCIAL\s+INFORMATION\s*$", re.M),
        ),
        (
            "contingent_liabilities",
            re.compile(r"^\s*(?:SUMMARY\s+OF\s+)?CONTINGENT\s+LIABILITIES\s*$", re.M),
        ),
        ("capital_structure", re.compile(r"^\s*CAPITAL\s+STRUCTURE\s*$", re.M)),
        ("objects_of_offer", re.compile(r"^\s*OBJECTS\s+OF\s+THE\s+(?:OFFER|ISSUE)\s*$", re.M)),
        (
            "basis_for_offer_price",
            re.compile(r"^\s*BASIS\s+FOR\s+(?:THE\s+)?(?:OFFER|ISSUE)\s+PRICE\s*$", re.M),
        ),
        ("industry_overview", re.compile(r"^\s*INDUSTRY\s+OVERVIEW\s*$", re.M)),
        ("our_business", re.compile(r"^\s*OUR\s+BUSINESS\s*$", re.M)),
        ("management", re.compile(r"^\s*(?:OUR\s+)?MANAGEMENT\s*$", re.M)),
        ("promoters", re.compile(r"^\s*(?:OUR\s+)?PROMOTERS(?:\s+AND\s+PROMOTER\s+GROUP)?\s*$", re.M)),
        (
            "restated_financials",
            re.compile(
                r"^\s*RESTATED\s+(?:CONSOLIDATED\s+|STANDALONE\s+)?FINANCIAL\s+(?:STATEMENTS|INFORMATION)|\bRESTATED\s+SUMMARY\s+STATEMENTS\b\s*$",
                re.M,
            ),
        ),
        (
            "mdna",
            re.compile(r"^\s*MANAGEMENT['’]?S?\s+DISCUSSION\s+AND\s+ANALYSIS", re.M),
        ),
        ("offer_structure", re.compile(r"^\s*(?:OFFER|ISSUE)\s+STRUCTURE\s*$", re.M)),
    ]

    for phys in range(1, total_pages + 1):
        txt = _extract_page_text(doc, phys)
        top_block = "\n".join(txt.splitlines()[:10])
        if "TABLE OF CONTENTS" in top_block.upper():
            continue
        for key, pat in strict_headers:
            if key not in found and pat.search(top_block):
                m = pat.search(top_block)
                found[key] = (_normalize_title(m.group(0)) if m else key, phys)

    sorted_starts = sorted({p for _, p in found.values()})
    result: dict[str, dict[str, Any]] = {}
    for key, (title, start_p) in found.items():
        next_pages = [p for p in sorted_starts if p > start_p]
        end_p = (next_pages[0] - 1) if next_pages else total_pages
        result[key] = {
            "title": title,
            "printed_start": None,
            "physical_start": start_p,
            "physical_end": max(start_p, min(end_p, total_pages)),
            "offset": 0,
            "method": "header_regex_fallback",
            "total_pages": total_pages,
        }
    return result


def build_rhp_chapter_index(pdf_path: Path) -> dict[str, dict[str, Any]]:
    """Build a chapter-to-physical-page index for any Mainboard or SME RHP PDF.

    Returns a dictionary keyed by canonical SEBI ICDR Schedule VI chapter keys
    (e.g. ``cover``, ``risk_factors``, ``the_offer``, ``summary_financials``,
    ``contingent_liabilities``, ``capital_structure``, ``objects_of_offer``,
    ``basis_for_offer_price``, ``industry_overview``, ``our_business``,
    ``management``, ``promoters``, ``restated_financials``, ``mdna``,
    ``offer_structure``). Each value contains ``title``, ``printed_start``,
    ``physical_start``, ``physical_end``, ``offset``, ``method``, and
    ``total_pages``.
    """
    path = Path(pdf_path)
    doc = pdfium.PdfDocument(str(path))
    try:
        total_pages = len(doc)
        if total_pages == 0:
            return {}

        # 1) Try native bookmarks first.
        index = _parse_bookmarks(doc, total_pages)
        offset = 0

        # 2) Printed Table of Contents parser (pages 1..15) + offset calibration.
        if not index:
            toc_entries, last_toc_page = _parse_printed_toc(doc, total_pages)
            if toc_entries:
                offset = _calibrate_page_offset(doc, toc_entries, last_toc_page, total_pages)
                sorted_printed = sorted({pg for _, pg in toc_entries})

                for title, printed_pg in toc_entries:
                    key = _match_canonical_key(title)
                    if not key or key in index:
                        continue
                    phys_start = min(max(1, printed_pg + offset), total_pages)
                    next_printed = [pg for pg in sorted_printed if pg > printed_pg]
                    if next_printed:
                        phys_end = min(max(phys_start, next_printed[0] + offset - 1), total_pages)
                    else:
                        phys_end = total_pages
                    index[key] = {
                        "title": title,
                        "printed_start": printed_pg,
                        "physical_start": phys_start,
                        "physical_end": phys_end,
                        "offset": offset,
                        "method": "printed_toc",
                        "total_pages": total_pages,
                    }

        # 3) Full-document regex fallback if TOC had fewer than 4 chapters.
        if len(index) < 4:
            fallback = _fallback_header_scan(doc, total_pages)
            for key, info in fallback.items():
                if key not in index:
                    index[key] = info

        # Always register Cover Pages (physical pages 1..min(3, offset or 3)).
        cover_end = min(total_pages, max(1, min(offset, 4) if offset > 0 else 3))
        index["cover"] = {
            "title": "Cover Pages",
            "printed_start": None,
            "physical_start": 1,
            "physical_end": cover_end,
            "offset": offset,
            "method": "cover_default",
            "total_pages": total_pages,
        }
        return index
    finally:
        doc.close()
