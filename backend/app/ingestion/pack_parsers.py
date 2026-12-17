"""File-Driven Document Parsers for AURIC (AUreka 2026 Track UC2).

Every parser genuinely reads the input file (PDF / PPTX / DOCX / JSON / HTML / XLSX),
converts all monetary values to exact ``decimal.Decimal`` strings (never binary float),
never fabricates missing fields (``value=None``), and attaches 1-based physical page
numbers, verbatim excerpts, bounding boxes, and rendered PNG evidence crops.

Zero AGPL: uses only pypdfium2, pdfplumber, python-pptx, python-docx, openpyxl,
RapidOCR (via ocr_cropper), and optional confidentiality-gated LLMProvider.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import json
import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Literal

import docx
import openpyxl
import pdfplumber
import pypdfium2 as pdfium
from pptx import Presentation

from app.contracts.schemas import (
    AnchorInvestorRow,
    ConfidentialityTier,
    DocType,
    DocumentRecord,
    ExtractedFieldRecord,
    PeerCompanyRow,
    SourceCitation,
    SourceTier,
    utc_now,
)
from app.ingestion.confidence import measure_text_match, score_evidence
from app.ingestion.ocr_cropper import compute_sha256, ocr_pdf_pages, render_page_crop
from app.ingestion.toc_router import build_rhp_chapter_index
from app.llm.provider import LLMProvider
from app.storage.db import AuricStore

# ---------------------------------------------------------------------------
# Exact Decimal & Date Normalization Utilities
# ---------------------------------------------------------------------------

_NA_TOKENS = {"", "-", "–", "—", "na", "n.a.", "n.a", "n/a", "nil", "none", "negligible", "not applicable"}
_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_SOURCE_OWNERS: dict[str, str] = {
    "RHP": "SEBI / BRLM / Issuer",
    "EXCHANGE_FILING": "NSE / BSE Exchange",
    "PRICE_BAND_AD": "Issuer / BRLM Statutory Newspaper Ad",
    "ANCHOR_FILING": "Issuer / BRLM Anchor Filing",
    "RATING_RATIONALE": "Credit Rating Agency",
    "INVESTMENT_POLICY": "AU Bank Investment Policy",
    "CME_EXPOSURE": "AU Bank Treasury & Risk",
    "PUBLIC_SNAPSHOT": "Approved Public Portal Snapshot",
    "PREVIOUS_NOTE": "AU Bank DCM Prior Working (Format Ref Only)",
    "TEMPLATE": "AU Bank DCM Template",
}

_RATING_GRADES = (
    "AAA",
    "AA+",
    "AA-",
    "AA",
    "A+",
    "A-",
    "A",
    "BBB+",
    "BBB-",
    "BBB",
    "BB+",
    "BB-",
    "BB",
    "B+",
    "B-",
    "B",
    "C",
    "D",
)


def fmt_decimal(value: Decimal) -> str:
    """Serialize Decimal as clean fixed-point string without scientific notation or noise zeros."""
    if value == 0:
        return "0"
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


_CURRENCY = r"(?:₹|Rs\.?|Re\.?|INR|(?:Indian\s+)?Rupees?)"
_GROUPED_NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3}|\d+)(?:\.\d+)?"
_TABLE_NUMBER = r"\d[\d,]*(?:\.\d+)?"
_CELL = re.compile(
    rf"(?:{_CURRENCY}\s*)?(?:\(\s*{_TABLE_NUMBER}%?\s*\)|[+−–-]?{_TABLE_NUMBER}%?)"
    r"(?:[*^#]+|\[\d+\]|\(\d{1,2}\))?|\[(?:●|•|\*)\][*^#]*|N\.?/?A\.?|Not\s+applicable|Nil|[-–—]",
    re.I,
)


def parse_indian_number(text: str | None, *, dash_is_zero: bool = False) -> Decimal | None:
    """Parse signed Western or Indian-grouped Decimal tokens."""
    if text is None:
        return None
    cleaned = re.sub(r"(?:[*^#@]+|\[\d+\]|(?<=[\d)%])\(\d+\))+$", "", str(text).strip()).strip()
    if cleaned.lower() in {"-", "–", "—", "nil"}:
        return Decimal(0) if dash_is_zero else None
    cleaned = re.sub(r"(?:/-|%)$", "", cleaned).strip()
    cleaned = re.sub(rf"^{_CURRENCY}\s*", "", cleaned, flags=re.I)
    negative = cleaned.startswith(("(", "−", "–", "-"))
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = cleaned[1:-1].strip()
    elif cleaned.startswith(("+", "−", "–", "-")):
        cleaned = cleaned[1:].strip()
    cleaned = re.sub(rf"^{_CURRENCY}\s*", "", cleaned, flags=re.I).rstrip("%")
    cleaned = re.sub(r"(?<=\d)\(\d+\)$", "", cleaned)
    if not re.fullmatch(_GROUPED_NUMBER, cleaned):
        return None
    value = Decimal(cleaned.replace(",", ""))
    return value.copy_negate() if negative else value


def normalize_to_crores(value: Decimal, source_unit: str) -> Decimal:
    """Convert monetary Decimal exactly to INR Crores (1 Cr = 10 million = 100 lakh = 1e7 INR)."""
    unit_key = source_unit.upper().strip()
    if unit_key in {"INR_CR", "CR", "CRORE", "CRORES"}:
        return value
    if unit_key in {"INR_MILLION", "MILLION", "MILLIONS", "MN"}:
        return value / Decimal("10")
    if unit_key in {"INR_LAKH", "LAKH", "LAKHS", "LAC", "LACS"}:
        return value / Decimal("100")
    if unit_key in {"INR", "RS", "RUPEES"}:
        return value / Decimal("10000000")
    raise ValueError(f"Unsupported monetary unit for Crore normalization: {source_unit}")


_MONTH = r"(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")"
_MONTH_FIRST = rf"{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?[,]?\s+\d{{4}}"
_DAY_FIRST = rf"\d{{1,2}}(?:st|nd|rd|th)?[\s/-]+{_MONTH}[\s,/–-]+\d{{4}}"
_DATE_TOKEN = rf"(?:{_MONTH_FIRST}|{_DAY_FIRST}|\d{{1,2}}[./-]\d{{1,2}}[./-]\d{{4}}|\d{{4}}-\d{{2}}-\d{{2}})"


def parse_date_iso(text: str | None) -> str | None:
    """Parse a full, calendar-valid date with day precision."""
    if not text:
        return None
    match = re.search(rf"\b{_DATE_TOKEN}\b", re.sub(r"\s+", " ", text), re.I)
    if not match:
        return None
    parts = re.findall(r"\d+|[A-Za-z]+", match[0].lower())
    numbers = [int(p) for p in parts if p.isdigit()]
    month = next((_MONTHS[p] for p in parts if p in _MONTHS), None)
    if month:
        day, year = numbers
    elif len(parts[0]) == 4:
        year, month, day = numbers
    else:
        day, month, year = numbers
    try:
        return datetime(year, month, day).date().isoformat()
    except ValueError:
        return None


def _exposure_as_of(text: str) -> str | None:
    date = parse_date_iso(text)
    if date or re.search(rf"\b{_DATE_TOKEN}\b", " ".join(text.split()), re.I):
        return date
    match = re.search(rf"\b({_MONTH})['’]?\s*(\d{{4}})\b", text, re.I)
    if match:
        month, year = _MONTHS[match[1].lower()], int(match[2])
        if year:
            return datetime(year, month, monthrange(year, month)[1]).date().isoformat()
    return None


def _clean_excerpt(text: str, max_len: int = 360) -> str:
    compact = re.sub(r"\s+", " ", text or "").strip()
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3].rstrip() + "..."


def _pdf_page_text(doc: pdfium.PdfDocument, page_number: int) -> str:
    page = doc[page_number - 1]
    tp = page.get_textpage()
    try:
        return tp.get_text_range() or ""
    finally:
        tp.close()
        page.close()


_MONEY_SCALE = r"(?:millions?|mn|lakhs?|lacs?|crores?|cr)\b"
_UNIT_EXPRESSION = rf"(?:{_CURRENCY}\s*(?:in\s+)?{_MONEY_SCALE}|in\s+(?:{_CURRENCY}\s*)?{_MONEY_SCALE})"


def _detect_unit_from_header(text: str) -> str | None:
    """Resolve only a stated scale, including a standalone rupee unit."""
    scale_names = {"m": "INR_MILLION", "l": "INR_LAKH", "c": "INR_CR"}
    scales = {
        scale_names[re.search(_MONEY_SCALE, match[0], re.I)[0][0].lower()]
        for match in re.finditer(_UNIT_EXPRESSION, text, re.I)
    }
    if scales:
        return next(iter(scales)) if len(scales) == 1 else None
    if re.search(rf"(?:\(\s*(?:in\s+)?{_CURRENCY}\s*(?:[,)]|$)|^\s*(?:in\s+)?{_CURRENCY}\s*$)", text, re.I | re.M):
        return "INR"
    return None


def _find_line_bbox_pdfplumber(
    plumber_pdf: pdfplumber.PDF,
    page_number: int,
    needle: str,
    value_token: str | None = None,
) -> list[float] | None:
    """Locate a line or a unique selected cell on the cited digital page."""
    try:
        page = plumber_pdf.pages[page_number - 1]
        pw, ph = float(page.width), float(page.height)
        if pw <= 0 or ph <= 0:
            return None
        words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
        if not words:
            return None

        tokens = [t.lower() for t in re.findall(r"[A-Za-z0-9.,/-]+", needle) if len(t) >= 2][:6]
        if not tokens:
            return None

        # Cluster words into visual lines by top coordinate (~4pt tolerance).
        lines: list[list[dict[str, Any]]] = []
        for w in sorted(words, key=lambda item: (round(item["top"] / 4.0), item["x0"])):
            if lines and abs(w["top"] - lines[-1][0]["top"]) <= 5.0:
                lines[-1].append(w)
            else:
                lines.append([w])

        best_line: list[dict[str, Any]] | None = None
        best_score = 0
        for grp in lines:
            joined = " ".join(w["text"].lower() for w in grp)
            score = sum(1 for tok in tokens if tok in joined)
            if score > best_score:
                best_score = score
                best_line = grp
            if score == len(tokens):
                break

        if value_token and best_line and best_score >= 2:
            # Keep the label and selected token together where possible. If a
            # repeated token or wrapped layout prevents localization, use the full page.
            row_top = best_line[0]["top"]
            nearby = [group for group in lines if row_top <= group[0]["top"] <= row_top + 36]
            cells = [
                word for group in nearby for word in group
                if measure_text_match(word["text"], word["text"], value_token)[1]
            ]
            if len(cells) != 1:
                return None
            cell = cells[0]
            cell_x = float(cell["x1"])
            label = [word for word in best_line if float(word["x0"]) < cell_x]
            best_line = [*label, cell]

        if best_line and best_score >= max(1, min(2, len(tokens))):
            x0 = min(float(w["x0"]) for w in best_line) / pw
            y0 = min(float(w["top"]) for w in best_line) / ph
            x1 = max(float(w["x1"]) for w in best_line) / pw
            y1 = max(float(w["bottom"]) for w in best_line) / ph
            return [
                round(max(0.0, min(1.0, x0)), 4),
                round(max(0.0, min(1.0, y0)), 4),
                round(max(0.0, min(1.0, x1)), 4),
                round(max(0.0, min(1.0, y1)), 4),
            ]
    except Exception:
        return None
    return None


def _make_field(
    doc: DocumentRecord,
    field_key: str,
    field_name: str,
    category: Any,
    value: str | None,
    raw_value: str | None,
    unit: Any,
    page_number: int | None,
    section: str,
    excerpt: str,
    *,
    period: str = "ISSUE",
    period_months: int | None = None,
    bbox: list[float] | None = None,
    crop_image_path: str | None = None,
    ocr_engine: str = "pypdfium2",
    method: str = "regex_scoped",
    page_text: str | None = None,
    evidence_token: str | None = None,
    binding: str = "0.65",
    unit_certainty: str = "1",
    corroboration: str = "0.50",
    numeric_sanity: str | None = None,
    ocr_score: float = 0.0,
    validation_status: Any = "EXTRACTED",
    is_mandatory: bool = True,
    criticality: Any = "CRITICAL",
    caveat: str | None = None,
    evidence: Literal["EXTRACTED", "CALCULATED"] = "EXTRACTED",
) -> ExtractedFieldRecord:
    token = evidence_token if evidence_token is not None else raw_value
    match, exact = measure_text_match(excerpt, page_text or "", token)
    if numeric_sanity is None:
        if value is None:
            numeric_sanity = "0"
        elif unit == "DATE":
            numeric_sanity = "1" if parse_date_iso(value) == value else "0"
        elif unit in {"TEXT", "RATING"}:
            numeric_sanity = "0.50" if value.endswith("...") else "1"
        else:
            numeric_sanity = "1" if parse_indian_number(value) is not None else "0"
    score, reason = score_evidence(
        method, match, binding, unit_certainty, numeric_sanity, corroboration,
        exact_token=exact, monetary=unit in {"INR", "INR_CR", "INR_MILLION", "INR_LAKH"}, ocr_score=ocr_score,
    )
    # The frozen contract requires a numeric confidence even on null records.
    if value is None:
        score = 0.0
        reason = "No evidence score | value pending or missing"
    if (score <= 0.49 or method == "ocr_line") and validation_status == "EXTRACTED":
        validation_status = "NEEDS_REVIEW"
    if caveat is None:
        caveat = reason
    elif not caveat.startswith(GMP_NON_RELIANCE_CAVEAT):
        caveat = f"{caveat} | {reason}"
    if evidence == "CALCULATED":
        caveat = f"[CALCULATED] {caveat}"
    return ExtractedFieldRecord(
        deal_id=doc.deal_id,
        field_key=field_key,
        field_name=field_name,
        category=category,
        raw_value=raw_value,
        value=value,
        unit=unit,
        period=period,
        period_months=period_months,
        source_tier=doc.source_tier,
        citation=SourceCitation(
            doc_id=doc.doc_id,
            file_name=doc.file_name,
            page_number=page_number,
            section=section,
            excerpt=_clean_excerpt(excerpt or raw_value or field_name),
            bbox=bbox,
            crop_image_path=crop_image_path,
            ocr_engine=ocr_engine,
            retrieved_at=doc.retrieved_at,
        ),
        confidence=score,
        validation_status=validation_status,
        is_mandatory=is_mandatory,
        criticality=criticality,
        caveat=caveat,
    )


# ---------------------------------------------------------------------------
# 1. Document Registry & Ingestion Helper
# ---------------------------------------------------------------------------


def ingest_document(
    deal_id: str,
    file_path: Path | str,
    doc_type: DocType,
    source_tier: SourceTier,
    confidentiality: ConfidentialityTier,
    store: AuricStore | None,
    crops_dir: Path | str,
    retrieved_at: datetime | None = None,
    language: Any = "en",
) -> DocumentRecord:
    """Register a source document with SHA-256 checksum, scan detection, and staleness checks."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Source file not found: {path}")
    if path.stat().st_size == 0:
        raise ValueError(f"Source file is empty (0 bytes): {path.name}")

    Path(crops_dir).mkdir(parents=True, exist_ok=True)
    sha = compute_sha256(path)
    suffix = path.suffix.lower()

    page_count = 1
    is_scanned = False
    version_or_date = parse_date_iso(path.stem) or "UNKNOWN"

    if suffix == ".pdf":
        pdf = pdfium.PdfDocument(str(path))
        try:
            page_count = len(pdf)
            sample_n = min(3, page_count)
            text_lens: list[int] = []
            first_text = ""
            for pno in range(1, sample_n + 1):
                txt = _pdf_page_text(pdf, pno)
                if pno == 1:
                    first_text = txt
                text_lens.append(len(txt.strip()))
            if text_lens and (sum(text_lens) / len(text_lens)) < 100.0:
                is_scanned = True
            filing_date = None
            if doc_type == "RHP":
                for pno in range(1, sample_n + 1):
                    cover = first_text if pno == 1 else _pdf_page_text(pdf, pno)
                    title = re.search(r"(?im)^\s*(?:DRAFT\s+)?(?:RED\s+HERRING\s+)?PROSPECTUS\b", cover)
                    if title:
                        nearby = re.sub(r"\s+", " ", cover[max(0, title.start() - 80):title.end() + 150])
                        label = re.search(rf"\bDated\s*:?\s*({_DATE_TOKEN})\b", nearby, re.I)
                        filing_date = parse_date_iso(label[1]) if label else None
                    if filing_date:
                        break
            if filing_date:
                version_or_date = filing_date
            elif version_or_date == "UNKNOWN" and doc_type != "RHP":
                version_or_date = parse_date_iso(first_text[:600]) or "UNKNOWN"
        finally:
            pdf.close()
    elif suffix == ".pptx":
        prs = Presentation(str(path))
        page_count = len(prs.slides)
        if version_or_date == "UNKNOWN":
            for slide in prs.slides:
                for sh in slide.shapes:
                    if sh.has_text_frame:
                        dt = parse_date_iso(sh.text_frame.text)
                        if dt:
                            version_or_date = dt
                            break
                if version_or_date != "UNKNOWN":
                    break
    elif suffix == ".docx":
        d = docx.Document(str(path))
        page_count = max(1, (len(d.paragraphs) + 34) // 35)
    elif suffix == ".xlsx":
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        try:
            page_count = len(wb.sheetnames)
        finally:
            wb.close()

    norm_retrieved = retrieved_at
    if norm_retrieved is not None and norm_retrieved.tzinfo is None:
        norm_retrieved = norm_retrieved.replace(tzinfo=timezone.utc)

    is_stale = False
    if doc_type == "PUBLIC_SNAPSHOT":
        if norm_retrieved is None:
            is_stale = True
        else:
            age_hours = (utc_now() - norm_retrieved).total_seconds() / 3600.0
            is_stale = age_hours > 24.0

    record = DocumentRecord(
        deal_id=deal_id,
        file_name=path.name,
        stored_path=str(path.resolve()),
        doc_type=doc_type,
        source_tier=source_tier,
        language=language,
        version_or_date=version_or_date,
        retrieved_at=norm_retrieved,
        source_owner=_SOURCE_OWNERS.get(doc_type, "Unknown"),
        confidentiality=confidentiality,
        sha256=sha,
        page_count=page_count,
        is_scanned=is_scanned,
        is_stale=is_stale,
    )

    if store is not None:
        store.insert_document(record)
    return record


# ---------------------------------------------------------------------------
# 2. RHP Parser (Cover, Capital Structure, Objects, Basis/Peers, Financials, Risks)
# ---------------------------------------------------------------------------


_PERIOD_DAY = re.compile(
    rf"\b(?:(?P<month>{_MONTH})\s+(?P<day>\d{{1,2}})|(?P<day_first>\d{{1,2}})\s+(?P<month_last>{_MONTH}))\b[,]?",
    re.I,
)
_YEAR = re.compile(r"(?:19|20)\d{2}")
_DURATION = re.compile(r"\b(three|six|nine|3|6|9)[-\s]+months?\b|\bquarter\b", re.I)
_DURATION_MONTHS = {"three": 3, "six": 6, "nine": 9, "3": 3, "6": 6, "9": 9}
_ROW_PREFIX = re.compile(r"^\s*(?:(?:\([a-z0-9]+\)|(?:[ivxlcdm]+|\d+)[.)]|[-•➢])\s*)+", re.I)
_NOTE_REF = r"(?:\d{1,3}(?:\.\d{1,2})?[a-z]?|\d{1,3}\([a-z]+\))"
_ROW_ANNOTATION = re.compile(
    rf"^(?:\s*(?:[*^#]+|\[\d+\]|\[\s*(?:in\s+)?{_CURRENCY}\s*\]"
    rf"|\((?:{_UNIT_EXPRESSION}|(?:in\s+)?{_CURRENCY}|%|[A-Z]|[A-Z]\s*=[^)]*|face value[^)]*)\)))+",
    re.I,
)
_ROW_WRAP = re.compile(
    r"^(?:(?:the\s+)?(?:period|year)(?:\s*/\s*(?:period|year))?|"
    r"attributable\s+to\s+(?:the\s+)?owners\s+of\s+the\s+holding(?:\s+company)?|"
    r"company(?=\s+\[in\b)|"
    r"(?:in\s+)?(?:₹\s*(?:in\s*)?)?(?:million|mn|lakh|lac|crore|cr)s?\b)\s*",
    re.I,
)


def _period_column(month: int, day: int, year: int) -> tuple[str, int] | None:
    periods = {(3, 31): ("FY", 12), (6, 30): ("Q1FY", 3), (9, 30): ("H1FY", 6), (12, 31): ("9MFY", 9)}
    if (month, day) not in periods:
        return None
    prefix, months = periods[month, day]
    suffix = (year + (months < 12)) % 100
    return f"{prefix}{suffix:02d}", months


def _parse_financial_columns(header_text: str) -> list[tuple[str, int]]:
    """Keep the physical header order and retain repeated entity periods."""
    compact = " ".join(header_text.split())
    dates = list(_PERIOD_DAY.finditer(compact))
    columns = []
    shared = []
    previous_month = None
    previous_end = 0
    duration = None
    for i, date in enumerate(dates):
        month = _MONTHS[(date["month"] or date["month_last"]).lower()]
        day = int(date["day"] or date["day_first"])
        cue = compact[previous_end:date.start()]
        stated = _DURATION.search(cue)
        if stated:
            duration = _DURATION_MONTHS.get((stated[1] or "three").lower())
        elif month != previous_month:
            duration = None
        nominal = _period_column(month, day, 2000)
        if nominal is None or (duration and duration != nominal[1]):
            return []
        previous_month, previous_end = month, date.end()
        end = dates[i + 1].start() if i + 1 < len(dates) else len(compact)
        tail = re.sub(r"\(\s*(?:Consolidated|Standalone)\s*\)", " ", compact[date.end():end], flags=re.I)
        years = re.match(r"\s*((?:(?:19|20)\d{2}[*^#]?(?:[,;]?\s+|[,;]?$))+)", tail)
        if years:
            year_list = [int(y) for y in _YEAR.findall(years[1])]
            if shared:
                # A shared date line can label two groups followed by a single year row.
                # There must be one unambiguous reset per known date group.
                groups: list[list[int]] = [[]]
                for year in year_list:
                    if groups[-1] and year >= groups[-1][-1]:
                        groups.append([])
                    groups[-1].append(year)
                if len(groups) != len(shared) + 1:
                    return []
                for (group_month, group_day), group in zip([*shared, (month, day)], groups):
                    columns.extend(_period_column(group_month, group_day, y) for y in group)
                shared.clear()
            else:
                columns.extend(_period_column(month, day, y) for y in year_list)
        else:
            shared.append((month, day))
    if shared:
        return []
    if not dates:
        for match in re.finditer(
            r"\b(?:Fiscal\s*(?:(?:19|20)\d{2}\s*[-–/]\s*(\d{2,4})|((?:19|20)\d{2}))|"
            r"FY\s*(?:(?:19|20)\d{2}\s*[-–/]\s*(\d{2,4})|(\d{4}|\d{2})))\b",
            compact,
            re.I,
        ):
            year_token = next(g for g in match.groups() if g is not None)
            columns.append(_period_column(3, 31, int(year_token)))
    return [col for col in columns if col] if all(columns) else []


def _cell_tokens(tail: str) -> list[str] | None:
    """Parse whole cells. Keep missing placeholders in their original positions."""
    cells = []
    tail = tail.strip()
    while tail:
        match = _CELL.match(tail)
        if not match or (match.end() < len(tail) and not tail[match.end()].isspace()):
            return None
        cells.append(match[0])
        tail = tail[match.end():].lstrip()
    return cells


def _row_tail(text: str) -> str:
    text = re.sub(r"^\((?:not\s+annualised|in\s+INR)\)\s*", "", text.strip(), flags=re.I)
    text = _ROW_ANNOTATION.sub("", text)
    text = re.sub(r"^\(\d+\)(?=\s+\(?(?:" + _UNIT_EXPRESSION + r"|%))\s*", "", text, flags=re.I)
    return re.sub(r"^(?:" + _UNIT_EXPRESSION + r"|%)\s+", "", text, flags=re.I)


def _bind_row(
    lines: list[str], index: int, label_end: int, expected: int, note_column: bool,
    *, kpi_serial: bool = False,
) -> tuple[list[str], str] | None:
    label = _ROW_PREFIX.sub("", lines[index])
    if kpi_serial:
        label = re.sub(r"^\d{1,2}\s+(?=[A-Z])", "", label)
    tail = _row_tail(label[label_end:])
    for end in range(index, min(index + 5, len(lines))):
        if end > index:
            continuation = _ROW_WRAP.sub("", lines[end], count=1)
            if not tail and re.fullmatch(r"\([1-9]\d?\)", continuation) and end + 1 < len(lines):
                if len(_cell_tokens(lines[end + 1]) or []) == expected:
                    continue
            tail = _row_tail(f"{tail} {continuation}")
        cells = _cell_tokens(tail)
        # A note column is a known slot, not permission to drop an arbitrary number.
        if note_column:
            noted = re.match(rf"^{_NOTE_REF}\s+(.+)$", tail, re.I)
            if noted:
                with_note = _cell_tokens(noted[1])
                if with_note and len(with_note) == expected:
                    cells = with_note
                elif cells and end == index and len(cells) == expected:
                    return None
            elif re.fullmatch(_NOTE_REF, tail, re.I) and expected > 1:
                continue
        if cells and len(cells) == expected:
            return cells, " ".join(lines[index:end + 1])
        if cells is None or (cells and len(cells) > expected):
            return None
        if end > index and continuation == lines[end] and not cells and continuation:
            return None
    return None


def _extract_numeric_row_values(
    text: str, row_regex: re.Pattern[str], expected_cols: int,
) -> tuple[list[str], str] | None:
    """Find an exact-cardinality row, with explicit handling of labelled note columns."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    note_column = any(re.match(r"^Particulars\s+Notes?\b", line, re.I) for line in lines)
    for idx, line in enumerate(lines):
        match = row_regex.search(_ROW_PREFIX.sub("", line))
        if match:
            bound = _bind_row(lines, idx, match.end(), expected_cols, note_column)
            if bound:
                return bound
    return None


_FINANCIAL_ROWS = {
    "revenue": r"(?:Total\s+)?Revenue\s+from\s+Operations\b",
    "total_income": r"Total\s+Income\b",
    "pat": r"(?:Restated\s+)?Profit(?:\s*/\s*\(?loss\)?)?(?:\s+after\s+tax)?"
           r"\s+for\b(?:\s+the\b)?(?:\s+(?:year|period)(?:\s*/\s*(?:year|period))?)?"
           r"(?:,\s*net\s+of\s+tax\b)?",
    "pat_label": r"(?:Restated\s+)?Profit\s+after\s+tax\b",
    "net_worth": r"Net\s+Worth\b",
    "total_equity": r"Total\s+Equity(?!\s+and\s+Liabilities)\b",
    "total_debt": r"Total\s+(?:Borrowings|Debt)\b",
    "long_borrowings": r"(?:Non[-\s]+Current|Long[-\s]+Term)\s+Borrowings\b",
    "short_borrowings": r"(?:Current|Short[-\s]+Term)\s+Borrowings\b",
    "debt_securities": r"Debt\s+Securities\b",
    "other_borrowings": r"Borrowings\s+\(other\s+than\s+debt\s+securities\)",
    "cash_equivalents": r"Cash\s+and\s+Cash\s+Equivalents\b",
    "closing_cash": r"Cash\s+and\s+Cash\s+Equivalents\s+at\s+(?:the\s+)?end\s+of"
                    r"(?:\s+the)?(?:\s+(?:year|period)(?:\s*/\s*(?:year|period))?)?\b",
    "diluted_eps": r"Diluted(?:\s+(?:earnings|profit\s*/\s*\(?loss\)?)(?:\s+per\s+(?:equity\s+)?share)?|\s+EPS)?\b",
    "ebitda": r"EBITDA\b",
    "ronw": r"Return\s+on\s+(?:Average\s+)?Net\s+Worth\b",
    "nav_per_share": r"Net\s+Asset\s+Value\s+per\s+(?:Equity\s+)?Share\b",
    "contingent_legal_claim": r"Legal\s+claims?\s+contingenc(?:y|ies)\b",
    "contingent_indirect_tax": r"Indirect\s+tax\s+contingenc(?:y|ies)\b",
    "contingent_liabilities": r"Total(?:\s+Contingent\s+Liabilities)?\b",
}
_FINANCIAL_ROWS = {key: re.compile(r"^" + pattern, re.I) for key, pattern in _FINANCIAL_ROWS.items()}
_STATEMENT = re.compile(
    r"\b(?P<pl>profits?\s+(?:and|&)\s+loss)|"
    r"\b(?P<bs>assets\s+and\s+liabilities|balance\s+sheet)|"
    r"\b(?P<cf>cash\s+flows?)",
    re.I,
)
_HEADER = re.compile(r"^(?:Particulars|Key\s+Performance\s+Indicators)\b", re.I)
_HEADER_LINE = re.compile(
    rf"^(?:(?:on\s+)?{_MONTH}\b|\d{{1,2}}\s+{_MONTH}\b|as\s+(?:at|of)\b|for\s+the\b|"
    r"ended\b|period\s+ended\b|months?(?:\s+period)?(?:\s+ended)?$|financial\s+year\b|"
    r"year\s+ended\b|(?:standalone|consolidated)\b|\((?:standalone|consolidated)\)|"
    r"(?:fiscal|FY)\s*\d|(?:19|20)\d{2}\b|\d{1,2},\s*\d{4}|(?:notes?|units?|annexure\s+[ivxlcdm]+)\b)",
    re.I,
)
_NOTE_HEADING = re.compile(r"^(?:Notes?\s*[:.]|Notes?\s+to\s+(?:the\s+)?(?:restated|summary))", re.I)
_DEBT_GROUP = re.compile(r"^(Non\s*[-–]?\s*current|Current)\s+liabilities\s*$", re.I)
_BASIS = re.compile(r"\b(standalone|consolidated)\b", re.I)
_PEER = re.compile(r"\b(?:listed\s+(?:industry\s+)?peers?|peer\s+(?:group|comparison|companies))\b", re.I)


@dataclass
class _FinancialTable:
    header: str
    rows: list[str]
    columns: list[tuple[str, int]]
    issuer_columns: list[int]
    unit: str | None
    unit_inherited: bool
    note_column: bool
    kind: str
    basis: str
    scope: tuple[int, int] = (0, 0)


@dataclass
class _FinancialFact:
    value: Decimal
    token: str
    excerpt: str
    page: int
    section: str
    unit: str
    basis: str
    priority: int = 0
    inherited: bool = False
    caveat: str | None = None
    binding: str = "0.85"
    method: str = "labelled_row"
    scope: tuple[int, int] = (0, 0)
    evidence: Literal["EXTRACTED", "CALCULATED"] = "EXTRACTED"
    evidence_token: str | None = None


def _issuer_columns(columns: list[tuple[str, int]], header: str, title: str) -> list[int]:
    periods = {period for period, _ in columns}
    entity_row = next((line for line in header.splitlines() if re.search(r"\bOur Company\b", line, re.I)), "")
    comparable = bool(_PEER.search(title) or re.search(r"\b(?:peer|Limited|Ltd\.?)\b", entity_row, re.I))
    if len(periods) == len(columns) and not comparable:
        return list(range(len(columns)))
    # A peer grid is usable only if an explicit entity row and complete equal
    # period blocks establish the position of the issuer among the peers.
    entity_starts = list(re.finditer(r"\bOur Company\b|(?:\bLimited\b|\bLtd\.?)", entity_row, re.I))
    issuer = [i for i, entity in enumerate(entity_starts) if entity[0].lower() == "our company"]
    size = len(periods)
    if size == 0 or len(issuer) != 1 or len(entity_starts) < 2 or len(entity_starts) * size != len(columns):
        return []
    if any(columns[i:i + size] != columns[:size] for i in range(0, len(columns), size)):
        return []
    return list(range(issuer[0] * size, (issuer[0] + 1) * size))


def _financial_tables(text: str, family: str, previous: _FinancialTable | None, page: int = 0) -> list[_FinancialTable]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return []
    starts = [i for i, line in enumerate(lines) if _HEADER.match(line)]
    if not starts:
        starts = [next((i for i, line in enumerate(lines[:22]) if _HEADER_LINE.match(line)), 0)]
    tables = []
    for pos, start in enumerate(starts):
        end = starts[pos + 1] if pos + 1 < len(starts) else len(lines)
        prefix = lines[starts[pos - 1] if pos else 0:start]
        title = " ".join(prefix[-4:])
        block = lines[start:end]
        header_end = int(bool(block and _HEADER.match(block[0])))
        for line in block[header_end:header_end + 32]:
            if not (
                _HEADER_LINE.match(line) or re.match(rf"^\(?(?:All amounts are\s+)?{_UNIT_EXPRESSION}", line, re.I)
                or re.search(r"\bOur Company\b.*\b(?:Limited|Ltd\.?)\b", line, re.I)
            ):
                # Month/day-first dates can wrap with only the day and month on separate lines.
                if not (re.fullmatch(r"\d{1,2},?", line) and header_end > 0
                        and _HEADER_LINE.match(block[header_end - 1])):
                    break
            header_end += 1
        header = "\n".join(block[:header_end])
        # An explicit grid of repeated full dates takes precedence over the
        # prose date range that sometimes introduces the entity groups.
        header_rows = header.splitlines()
        peer_grid = next((line for line in reversed(header_rows) if len(list(_PERIOD_DAY.finditer(line))) >= 2
                          and len(set(_parse_financial_columns(line))) < len(_parse_financial_columns(line))), None)
        cols = _parse_financial_columns(peer_grid or header)
        kind_match = next((_STATEMENT.search(line) for line in reversed(prefix[-12:])
                           if re.search(r"^(?:summary|restated|consolidated|standalone|statement|annexure|balance sheet|cash flow)", line, re.I)
                           and _STATEMENT.search(line)), None)
        kind = kind_match.lastgroup if kind_match else ""
        basis_match = _BASIS.search(title)
        basis = basis_match[1].lower() if basis_match else ""
        if family == "contingent":
            kind = "contingent"
        if not kind and re.search(r"\b(?:other financial information|key performance indicators|reconciliation of EBITDA)\b", title, re.I):
            kind = "kpi"
        rows = block[header_end:]
        head_rows = "\n".join(rows[:18])
        if not kind and re.search(r"(?im)^(?:\(?[a-z]\)?[.)]?\s+)?(?:Total\s+)?Revenue\s+from\s+Operations\b", head_rows):
            kind = "pl" if family == "statements" else "kpi"
        if not kind and re.search(r"(?im)^(?:assets|financial assets|equity and liabilities)\s*$", head_rows):
            kind = "bs"
        if not kind and re.search(r"(?im)^Cash and cash equivalents at the (?:end|beginning)\b", head_rows):
            kind = "cf"
        if not kind and family == "valuation":
            kind = "kpi"
        unit_header = "\n".join([*prefix[-5:], header])
        explicit = _detect_unit_from_header(unit_header)
        conflicting_unit = explicit is None and bool(re.search(_UNIT_EXPRESSION, unit_header, re.I))
        continuation = (
            previous is not None and previous.kind in {"pl", "bs", "cf"} and not conflicting_unit
            and (not kind or previous.kind == kind) and (not basis or basis == previous.basis)
            and (not explicit or not previous.unit or explicit == previous.unit)
            and (cols == previous.columns or (
                not cols and not header.strip()
                and re.search(r"\b(?:continued|diluted|current liabilities)\b", "\n".join(lines[:14]), re.I)
            ))
            and not re.search(r"(?im)^(?:Annexure|Notes? to|(?:Restated )?(?:(?:Consolidated|Standalone) )?(?:Balance Sheet|Statements? of))\b", "\n".join(prefix[-8:]))
        )
        if continuation and previous:
            cols = cols or previous.columns
            kind, basis = previous.kind, previous.basis
        if not cols:
            continue
        selected = _issuer_columns(cols, header, title)
        inherited = bool(continuation and previous and not explicit and previous.unit)
        scope = previous.scope if continuation and previous else (page, pos)
        tables.append(_FinancialTable(
            header, rows, cols, selected, explicit or (previous.unit if inherited and previous else None),
            inherited, bool(re.search(r"(?im)^(?:Particulars[ \t]+Notes?\b|Note(?:s|\s+No\.?)?\s*$)", header)), kind, basis, scope,
        ))
    return tables


_MONEY_METRICS = {
    "revenue", "total_income", "pat", "pat_label", "net_worth", "total_equity",
    "total_debt", "long_borrowings", "short_borrowings", "debt_securities", "other_borrowings",
    "cash_equivalents", "closing_cash", "ebitda", "contingent_liabilities",
    "contingent_legal_claim", "contingent_indirect_tax",
}
_PER_SHARE_METRICS = {"diluted_eps", "nav_per_share"}
_STATEMENT_METRICS = {
    "bs": ("net_worth", "total_equity", "total_debt", "long_borrowings", "short_borrowings",
           "debt_securities", "other_borrowings", "cash_equivalents"),
    "pl": ("revenue", "total_income", "pat", "pat_label", "diluted_eps"),
    "cf": ("closing_cash",),
    "kpi": ("net_worth", "ebitda", "ronw", "nav_per_share", "diluted_eps"),
    "contingent": ("contingent_liabilities", "contingent_legal_claim", "contingent_indirect_tax"),
}


def _statement_observations(table: _FinancialTable, page: int, section: str, debt_group: str):
    if not table.issuer_columns:
        return
    metrics = _STATEMENT_METRICS.get(table.kind, ())
    if not metrics:
        return
    contingent_comparison = table.kind == "contingent" and len(table.columns) == 1 and bool(re.match(
        r"(?is)^Net Worth as of\b.*?As a % of Net Worth\b", "\n".join(table.rows[:4])
    ))
    for i, line in enumerate(table.rows):
        if _NOTE_HEADING.match(line):
            break
        label = _ROW_PREFIX.sub("", line)
        if table.kind == "kpi":
            label = re.sub(r"^\d{1,2}\s+(?=[A-Z])", "", label)
        group = _DEBT_GROUP.fullmatch(label)
        if table.kind == "bs" and group:
            debt_group = "long_borrowings" if group[1].lower().startswith("non") else "short_borrowings"
        for metric in metrics:
            match = _FINANCIAL_ROWS[metric].match(label)
            if not match and metric == debt_group:
                match = re.match(r"^Borrowings\b(?!\s*\(other\s+than)", label, re.I)
            if not match:
                continue
            row = _bind_row(table.rows, i, match.end(), len(table.columns), table.note_column, kpi_serial=(table.kind == "kpi"))
            # A KPI footnote before a row's explicit percent or currency unit
            # is metadata. For a bare parenthesized integer require a matching note.
            if not row and table.kind == "kpi" and not table.note_column:
                marker = re.match(r"^\s*\(([1-9]\d?)\)\s+", label[match.end():])
                if marker and any(re.match(rf"^\({marker[1]}\)\s+{re.escape(match[0])}\b", note, re.I)
                                  for note in table.rows[i + 1:]):
                    row = _bind_row(table.rows, i, match.end() + marker.end(), len(table.columns), False, kpi_serial=True)
            if not row and contingent_comparison:
                cells = _cell_tokens(label[match.end():])
                if cells and len(cells) in {2, 3} and "%" in cells[-1] and "%" not in cells[0]:
                    row = (cells[:1], line)
            if not row:
                continue
            tokens, excerpt = row
            unit = _detect_unit_from_header(excerpt) or table.unit if metric in _MONEY_METRICS else None
            if metric in _MONEY_METRICS and unit is None:
                continue
            row_unit = _detect_unit_from_header(excerpt) if metric in _MONEY_METRICS else None
            for col in table.issuer_columns:
                token = tokens[col]
                value = parse_indian_number(token, dash_is_zero=metric in {
                    "long_borrowings", "short_borrowings", "debt_securities", "other_borrowings",
                })
                if value is None or (unit and "%" in token):
                    continue
                period, months = table.columns[col]
                priority = 1 if metric == "pat" and re.search(r"\bafter\s+tax\b", excerpt, re.I) else 0
                caveat = "Return on average net worth as defined by the issuer" if metric == "ronw" and "average" in label.lower() else None
                yield (metric, period, months), _FinancialFact(
                    normalize_to_crores(value, unit) if unit else value,
                    token, excerpt, page, section,
                    "INR_CR" if unit else "INR" if metric in _PER_SHARE_METRICS else "PCT",
                    table.basis, priority, bool(table.unit_inherited and not row_unit),
                    caveat=caveat,
                    binding="1" if len(table.issuer_columns) < len(table.columns) else "0.85", scope=table.scope,
                )


def _valuation_observations(text: str, page: int):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    metric = ""
    weighted_years: set[str] = set()
    average_definition = False
    pro_forma = False
    for i, line in enumerate(lines):
        if re.match(r"^(?:[A-Z]\.|\([a-z]\))\s+", line):
            pro_forma = bool(re.search(r"\bpro\s+forma\b", " ".join(lines[i:i + 2]), re.I))
        if re.search(r"\bBasic\s+EPS\b.*\bDiluted\s+EPS\b", line, re.I):
            metric = "diluted_eps"
        elif re.search(r"^(?:(?:[A-Z]|\d+)\.\s*|\([a-z0-9]+\)\s*)?Return\s+on\s+(?:Average\s+)?Net\s+Worth\b", line, re.I):
            metric = "ronw"
            average_definition = "average" in line.lower()
            weighted_years.clear()
        elif re.search(r"^(?:(?:[A-Z]|\d+)\.\s*|\([a-z0-9]+\)\s*)?Net\s+Asset\s+Value\b.*\b(?:Per\s+(?:Equity\s+)?Share|NAV)\b", line, re.I):
            metric = "nav_per_share"
        elif _NOTE_HEADING.match(line) or re.match(r"^(?:[A-Z]\.|\([a-z]\))\s+", line):
            metric = ""
        if not metric or pro_forma:
            continue
        date = re.match(rf"(?:(?:As\s+(?:at|of|on)|(?:For the )?(?:three|six|nine)[-\s]+months?(?:\s+period)?\s+ended)\s+)?({_DATE_TOKEN})[*^#]?", line, re.I)
        if date:
            cols = _parse_financial_columns(date[1])
            tokens = _cell_tokens(line[date.end():])
            if not cols or not tokens:
                continue
            period, months = cols[0]
            if metric == "diluted_eps":
                token = tokens[1] if len(tokens) in {2, 3} else None
            else:
                token = tokens[0] if len(tokens) in ({1, 2} if metric == "ronw" else {1}) else None
            if metric == "ronw" and months == 12:
                weighted_years.add(period)
        elif metric == "ronw" and re.match(r"^Weighted\s+Average\b", line, re.I):
            value_line = i + 1
            if value_line < len(lines) and re.match(r"^(?:three\s+)?Financial\s+Years\b", lines[value_line], re.I):
                line += " " + lines[value_line]
                value_line += 1
            full = re.match(r"^Weighted\s+Average(?:\s+for\s+the\s+above\s+three\s+Financial\s+Years)?[*#^]*\s*(.*)$", line, re.I)
            if not full or (len(weighted_years) != 3 and "three" not in full[0].lower()):
                continue
            tokens = _cell_tokens(full[1] or (lines[value_line] if value_line < len(lines) else ""))
            token = tokens[0] if tokens and len(tokens) == 1 else None
            period, months = "3YR_WEIGHTED", 36
            if not full[1] and token:
                line += " " + token
        else:
            continue
        value = parse_indian_number(token)
        if value is not None:
            key = "weighted_avg_ronw_3yr" if period == "3YR_WEIGHTED" else metric
            yield (key, period, months), _FinancialFact(
                value, token, line, page, "Basis for Offer Price",
                "INR" if metric in _PER_SHARE_METRICS else "PCT", "",
                caveat="Return on average net worth as defined by the issuer" if metric == "ronw" and average_definition else None,
            )


def _collect_rhp_financials(index: dict[str, dict[str, Any]], total_pages: int, page_text):
    observations: dict[tuple[str, str, int], list[_FinancialFact]] = {}
    covered = set()
    stub_columns: dict[str, set[tuple[str, int]]] = {"revenue": set(), "pat": set(), "ebitda": set()}
    for key, family, section in (
        ("summary_financials", "statements", "Summary Financial Information"),
        ("restated_financials", "statements", "Restated Financial Statements"),
        ("profit_and_loss", "statements", "Statement of Profit and Loss"),
        ("basis_for_offer_price", "valuation", "Basis for Offer Price"),
        ("contingent_liabilities", "contingent", "Summary of Contingent Liabilities"),
    ):
        route = index.get(key)
        if not route:
            continue
        previous = None
        debt_group = ""
        for page in range(route["physical_start"], route["physical_end"] + 1):
            if page in covered and family != "contingent":
                continue
            covered.add(page)
            text = page_text(page)
            tables = _financial_tables(text, family, previous, page)
            if family == "valuation":
                for fact_key, fact in _valuation_observations(text, page):
                    observations.setdefault(fact_key, []).append(fact)
            for table in tables:
                eligible = ("revenue", "pat") if table.kind == "pl" else ("ebitda",) if table.kind == "kpi" else ()
                for metric in eligible:
                    if any(_FINANCIAL_ROWS[metric].match(_ROW_PREFIX.sub("", line)) for line in table.rows):
                        stub_columns[metric].update(table.columns[col] for col in table.issuer_columns)
                carried = debt_group if previous and previous.scope == table.scope and table.kind == "bs" else ""
                for fact_key, fact in _statement_observations(table, page, section, carried):
                    observations.setdefault(fact_key, []).append(fact)
                groups = [_DEBT_GROUP.fullmatch(_ROW_PREFIX.sub("", line)) for line in table.rows]
                groups = [g for g in groups if g]
                if groups:
                    debt_group = "long_borrowings" if groups[-1][1].lower().startswith("non") else "short_borrowings"
                elif not carried:
                    debt_group = ""
            previous = tables[-1] if tables else None

    # Schedule VI financial ratios can sit immediately after the financial
    # chapter or in a dedicated reconciliation after MD&A.
    standalone_heading = re.compile(r"(?im)^\s*(?:Other Financial Information|Reconciliation of EBITDA)\s*$")
    for page in range(1, total_pages + 1):
        if page in covered:
            continue
        text = page_text(page)
        if not standalone_heading.search(text):
            continue
        for table in _financial_tables(text, "valuation", None, page):
            for key, fact in _statement_observations(table, page, "Other Financial Information", ""):
                observations.setdefault(key, []).append(fact)
    return observations, stub_columns


def _rhp_financial_fields(observations, stub_columns):
    periods = {(period, months) for _, period, months in observations}
    aliases = {
        "net_worth": ("total_equity",),
        "cash_equivalents": ("closing_cash",),
        "revenue": ("total_income",),
        "pat": ("pat_label",),
    }
    for metric, alternatives in aliases.items():
        for period, months in periods:
            key = (metric, period, months)
            if key in observations:
                continue
            for alternate in alternatives:
                candidates = observations.get((alternate, period, months), [])
                if not candidates:
                    continue
                if alternate == "total_equity":
                    for fact in candidates:
                        fact.caveat = "Derived from Balance Sheet Total Equity; verify against disclosed Net Worth definition"
                        fact.binding = "0.65"
                if alternate == "total_income":
                    for fact in candidates:
                        fact.caveat = "Total Income proxy; operating revenue was unavailable. Review the measure before use."
                        fact.binding = "0.40"
                if alternate == "closing_cash":
                    for fact in candidates:
                        fact.caveat = "Cash flow closing balance; the definition may include bank overdrafts"
                observations[key] = candidates
                break

    for period, months in periods:
        debt_key = ("total_debt", period, months)
        if debt_key in observations:
            continue
        for left, right, left_label, right_label in (
            ("long_borrowings", "short_borrowings", "Non-Current Borrowings", "Current Borrowings"),
            ("debt_securities", "other_borrowings", "Debt Securities", "Other Borrowings"),
        ):
            for first in observations.get((left, period, months), []):
                for second in observations.get((right, period, months), []):
                    if first.scope != second.scope or abs(first.page - second.page) > 1:
                        continue
                    same_page = first.page == second.page
                    caveat = (
                        f"Sum of {left_label} ({first.token}, p.{first.page}) "
                        f"+ {right_label} ({second.token}, p.{second.page})"
                    )
                    anchor = second if first.token == "-" and second.token != "-" else first
                    observations.setdefault(debt_key, []).append(_FinancialFact(
                        first.value + second.value, f"{first.token} + {second.token}",
                        anchor.excerpt,
                        anchor.page, anchor.section, anchor.unit, anchor.basis,
                        inherited=first.inherited or second.inherited, caveat=caveat,
                        binding="0.85" if same_page else "0.65",
                        evidence="CALCULATED", evidence_token=anchor.token,
                    ))

    hidden = {"total_income", "pat_label", "total_equity", "closing_cash"}
    titles = {
        "revenue": "Revenue from Operations", "pat": "Profit After Tax",
        "net_worth": "Net Worth", "total_debt": "Total Borrowings", "cash_equivalents": "Cash and Cash Equivalents",
        "diluted_eps": "Diluted EPS", "ebitda": "EBITDA", "ronw": "Return on Net Worth",
        "nav_per_share": "Net Asset Value per Share", "contingent_liabilities": "Contingent Liabilities",
        "weighted_avg_ronw_3yr": "Weighted Average RoNW (3 Years)",
    }
    latest_stubs = {}
    for metric, columns in stub_columns.items():
        periods_for_metric = columns | {(period, months) for key, period, months in observations if key == metric}
        latest_stubs[metric] = max(
            ((period, months) for period, months in periods_for_metric if months in {3, 6, 9}),
            key=lambda column: (int(column[0][-2:]), column[1]), default=None,
        )
    for (metric, period, months), facts in sorted(observations.items()):
        if metric in hidden:
            continue
        # Prefer consolidated for legacy keys that cannot distinguish accounting basis.
        # Unknown basis stays eligible for conflict review.
        basis = "consolidated" if any(f.basis == "consolidated" for f in facts) else "standalone"
        facts = [f for f in facts if f.basis in {basis, ""}]
        priority = max((f.priority for f in facts), default=0)
        facts = [f for f in facts if f.priority == priority]
        if not facts:
            continue
        by_value = {f.value: f for f in reversed(facts)}
        conflict = len(by_value) > 1
        stub = metric in {"revenue", "pat", "ebitda"} and latest_stubs.get(metric) == (period, months)
        key = metric if metric == "weighted_avg_ronw_3yr" else f"{metric}_{'stub' if stub else period.lower()}"
        category = "risk" if metric.startswith("contingent_") else (
            "valuation" if metric in {"nav_per_share", "ronw", "weighted_avg_ronw_3yr"} else "financial"
        )
        for fact in by_value.values():
            # Statement summary and detail may corroborate. Repeats on one page may not.
            sections = {f.section for f in facts if f.value == fact.value}
            corroboration = "0" if conflict else "0.75" if len(sections) > 1 else "0.50"
            name = titles.get(metric, metric.replace("_", " ").title())
            yield key, name, category, fact, period, months, corroboration


def _parse_peer_rows_without_basis(text: str, page: int) -> list[PeerCompanyRow]:
    marker = re.search(r"(?im)^\s*Listed\s+(?:Industry\s+)?Peers\s*$", text)
    if not marker:
        return []
    header = " ".join(text[:marker.start()].split())
    issuer = re.search(r"\bOur Company\b(?=\s+[\d(])", header, re.I)
    if not issuer:
        return []
    labels = list(re.finditer(
        r"(?P<income>\bTotal\s+Income\b|\bRevenue\s+from\s+Operations\b)|(?P<face_value>\bFace\s+Value\b)|"
        r"(?P<price>\bClosing\s+Price\b)|(?P<mcap>\bMarket\s+Capital(?:i[sz]ation|isation)\b)|"
        r"(?P<pe_ratio>\bP/E\b)|(?P<pb>\bP/B\b)|(?P<basic>\bEPS\s*\(Basic\))|"
        r"(?P<eps_diluted>\bEPS\s*\(Diluted\))|(?P<ronw_pct>\bRoNW\b)|(?P<nav_per_share>\bNAV\s+per\b)",
        header[:issuer.start()], re.I,
    ))
    columns = [label.lastgroup for label in labels]
    if len(columns) != len(set(columns)) or not {"face_value", "eps_diluted", "pe_ratio"}.issubset(columns):
        return []
    if len(_cell_tokens(header[issuer.end():]) or []) != len(columns):
        return []
    peers = []
    company: list[str] = []
    for line in text[marker.end():].splitlines():
        line = line.strip()
        if not line:
            continue
        if _NOTE_HEADING.match(line):
            break
        for start in re.finditer(r"(?<!\S)(?=[\d(])", line):
            tokens = _cell_tokens(line[start.start():])
            if len(tokens or []) == len(columns):
                name = " ".join([*company, line[:start.start()].strip()]).strip()
                if name and tokens:
                    values = {}
                    for key, token in zip(columns, tokens):
                        if key in {"face_value", "eps_diluted", "pe_ratio", "ronw_pct", "nav_per_share"}:
                            number = parse_indian_number(token)
                            values[key] = fmt_decimal(number) if number is not None else None
                    peers.append(PeerCompanyRow(company_name=name, page_number=page, **values))
                company.clear()
                break
        else:
            if re.search(r"\d", line) and _cell_tokens(line):
                return []
            company.append(line)
    return peers


def _parse_peer_table_from_basis(
    plumber_pdf: pdfplumber.PDF,
    start_phys: int,
    end_phys: int,
) -> tuple[list[PeerCompanyRow], dict[str, Any]]:
    """Extract listed industry peers from RHP Basis for Offer Price using x-coordinate header binding.

    Binds every cell strictly by column x-center so ``RoNW (%)`` and ``EPS (Diluted)``
    are NEVER confused even when peer RoNW cells are ``NA``.
    """
    peers: list[PeerCompanyRow] = []
    issuer_row_meta: dict[str, Any] = {}

    for phys in range(start_phys, min(end_phys, len(plumber_pdf.pages)) + 1):
        page = plumber_pdf.pages[phys - 1]
        text = page.extract_text() or ""
        if not (
            "comparison of accounting ratios" in text.lower()
            or ("p/e" in text.lower() and "ronw" in text.lower() and "nav" in text.lower())
        ):
            continue

        words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
        if not words:
            continue

        # Locate column header region (first occurrence of "P/E" and "RoNW" / "NAV" near top of table).
        pe_words = [w for w in words if w["text"].strip().upper() == "P/E"]
        if not pe_words:
            continue
        header_y = pe_words[0]["top"]
        header_band = [w for w in words if (header_y - 45.0) <= w["top"] <= (header_y + 45.0)]

        # Build column x-centers dynamically from header words.
        col_centers: dict[str, float] = {}
        for w in header_band:
            t = w["text"].strip().lower()
            cx = (float(w["x0"]) + float(w["x1"])) / 2.0
            if t == "face" and "face_value" not in col_centers:
                col_centers["face_value"] = cx
            elif t == "p/e":
                col_centers["pe_ratio"] = cx
            elif "ronw" in t:
                col_centers["ronw_pct"] = cx
            elif t == "nav":
                col_centers["nav_per_share"] = cx
            elif "(basic)" in t or t == "basic":
                col_centers["eps_basic"] = cx
            elif "(diluted)" in t or t == "diluted":
                col_centers["eps_diluted"] = cx
            elif t == "standalone" or t == "consolidated":
                col_centers["basis"] = cx
            elif t == "revenue":
                col_centers["revenue"] = cx
            elif t == "closing":
                col_centers["closing_price"] = cx

        if "pe_ratio" not in col_centers or "nav_per_share" not in col_centers:
            continue

        # Identify row anchors ("Standalone" / "Consolidated" below header band, before "Source:" / "Notes:").
        stop_y = float(page.height)
        for w in words:
            if w["top"] > header_y + 30.0 and w["text"].strip().lower().startswith(("source:", "notes:")):
                stop_y = min(stop_y, float(w["top"]))

        basis_x = col_centers.get("basis", 140.0)
        anchors = [
            w
            for w in words
            if (header_y + 20.0) < float(w["top"]) < stop_y
            and w["text"].strip().lower() in {"standalone", "consolidated"}
            and abs(((float(w["x0"]) + float(w["x1"])) / 2.0) - basis_x) < 60.0
        ]
        anchors.sort(key=lambda w: float(w["top"]))
        if not anchors:
            continue

        value_col_keys = [
            k
            for k in (
                "revenue",
                "face_value",
                "closing_price",
                "pe_ratio",
                "eps_basic",
                "eps_diluted",
                "ronw_pct",
                "nav_per_share",
            )
            if k in col_centers
        ]

        for idx, anchor in enumerate(anchors):
            row_top = float(anchor["top"]) - 6.0
            row_bottom = (float(anchors[idx + 1]["top"]) - 6.0) if idx + 1 < len(anchors) else (stop_y - 2.0)
            row_words = [w for w in words if row_top <= float(w["top"]) < row_bottom]

            # Company name sits to the left of the basis column.
            name_words = [w for w in row_words if float(w["x1"]) < float(anchor["x0"]) - 2.0]
            name_words.sort(key=lambda w: (round(float(w["top"]) / 4.0), float(w["x0"])))
            company_name = re.sub(r"\s+", " ", " ".join(w["text"] for w in name_words)).strip()
            if not company_name:
                continue

            # Assign each numeric/NA word to the closest value column header x-center!
            data_words = [w for w in row_words if float(w["x0"]) > float(anchor["x1"]) + 2.0]
            assigned: dict[str, str] = {}
            for w in data_words:
                tok = w["text"].strip()
                if not _CELL.fullmatch(tok):
                    continue
                wcx = (float(w["x0"]) + float(w["x1"])) / 2.0
                nearest_key = min(value_col_keys, key=lambda k: abs(col_centers[k] - wcx))
                if nearest_key not in assigned:
                    assigned[nearest_key] = tok

            def _norm_opt(raw_tok: str | None) -> str | None:
                d = parse_indian_number(raw_tok)
                return fmt_decimal(d) if d is not None else None

            if re.search(r"our\s+company", company_name, re.I):
                issuer_row_meta = {
                    "page_number": phys,
                    "eps_diluted": _norm_opt(assigned.get("eps_diluted")),
                    "ronw_pct": _norm_opt(assigned.get("ronw_pct")),
                    "nav_per_share": _norm_opt(assigned.get("nav_per_share")),
                    "excerpt": f"{company_name} | Diluted EPS={assigned.get('eps_diluted')} | RoNW={assigned.get('ronw_pct')} | NAV={assigned.get('nav_per_share')}",
                }
                continue

            peers.append(
                PeerCompanyRow(
                    company_name=company_name,
                    face_value=_norm_opt(assigned.get("face_value")),
                    eps_diluted=_norm_opt(assigned.get("eps_diluted")),
                    pe_ratio=_norm_opt(assigned.get("pe_ratio")),
                    ronw_pct=_norm_opt(assigned.get("ronw_pct")),
                    nav_per_share=_norm_opt(assigned.get("nav_per_share")),
                    page_number=phys,
                )
            )
        if peers:
            break

    return peers, issuer_row_meta


def _extract_brlm_and_registrar(cover_text: str) -> tuple[str | None, str | None]:
    """Extract BRLM names and Registrar name from RHP cover using SEBI INM / INR registration blocks."""
    section_m = re.search(
        r"BOOK\s+RUNNING\s+LEAD\s+MANAGERS?.*?(?=BID/OFFER\s+PROGRAMME|$)",
        cover_text,
        re.I | re.S,
    )
    block = section_m.group(0) if section_m else cover_text
    lines = [ln.strip() for ln in block.splitlines() if ln.strip()]

    brlms: list[str] = []
    registrar: str | None = None

    entity_line_re = re.compile(r"^([A-Z][A-Za-z0-9&.,\-\s]{2,70}?(?:Limited|Ltd\.?))(?:\s*\([^)]*\))?\s*$")
    reg_inm_re = re.compile(r"SEBI\s+registration\s+no\.?[:\s]*INM\d+", re.I)
    reg_inr_re = re.compile(r"SEBI\s+registration\s+no\.?[:\s]*INR\d+", re.I)

    candidate_indices: list[tuple[int, str]] = []
    for idx, ln in enumerate(lines):
        # Handle wrapped parentheticals like "IIFL Capital Services Limited (formerly known as IIFL Securities"
        clean_ln = re.sub(r"\s*\(formerly\b.*$", "", ln, flags=re.I).strip()
        m = entity_line_re.match(clean_ln)
        if not m:
            continue
        name = re.sub(r"\s+", " ", m.group(1)).strip(" -:,.")
        if any(
            bad in name.lower()
            for bad in ("book running", "registrar to", "company", "stock exchange", "sebi registration")
        ):
            continue
        candidate_indices.append((idx, name))

    for pos, (line_idx, name) in enumerate(candidate_indices):
        next_idx = candidate_indices[pos + 1][0] if pos + 1 < len(candidate_indices) else len(lines)
        window = "\n".join(lines[line_idx + 1 : next_idx])
        if reg_inm_re.search(window):
            if name not in brlms:
                brlms.append(name)
        elif reg_inr_re.search(window):
            registrar = name

    if not brlms or "REGISTRAR TO THE OFFER" in cover_text.upper():
        brlm_block = re.search(
            r"BOOK\s+RUNNING\s+LEAD\s+MANAGERS?(.*?)(?=REGISTRAR\s+TO\s+THE\s+OFFER)", cover_text, re.I | re.S
        )
        reg_block = re.search(
            r"REGISTRAR\s+TO\s+THE\s+OFFER(.*?)(?=BID\s*/\s*OFFER|$)", cover_text, re.I | re.S
        )
        entity = re.compile(r"^([A-Z][A-Za-z&. ]{1,65}?(?:Limited|Ltd\.?))\b", re.M)
        if brlm_block:
            names = entity.findall(brlm_block.group(1).replace("\r", ""))
            if names:
                brlms = list(dict.fromkeys(n.strip() for n in names))
        if reg_block:
            names = entity.findall(reg_block.group(1).replace("\r", ""))
            if names:
                registrar = names[0].strip()
    return (", ".join(brlms) if brlms else None), registrar


def _complete_sentences(text: str, limit: int) -> str:
    compact = " ".join(text.split())
    endings = r"(?<!\b[A-Z])(?<!\bRs)(?<!\bMr)(?<!\bMs)(?<!\bDr)[.!?](?=\s+[A-Z]|\s*$)"
    matches = list(re.finditer(endings, compact))
    return compact[:matches[min(limit, len(matches)) - 1].end()] if matches else ""


def _fresh_objects(pages: range, page_text) -> list[tuple[int, str]]:
    heading = re.compile(
        r"^\s*(?:Requirement\s+of\s+Funds\s+and\s+)?Utili[sz]ation\s+of\s+(?:the\s+)?Net\s+Proceeds\b"
        r"|Net\s+Proceeds.{0,120}(?:utili[sz]ed|used)\s+in\s+(?:the\s+)?(?:following|manner)",
        re.I,
    )
    objective = re.compile(
        r"^(?:repay(?:ment|ing)|prepay(?:ment|ing)|investment\b|investing\b|augment(?:ing|ation)|"
        r"fund(?:ing)?\b|financing\b|capital expenditure\b|working capital\b|"
        r"brand awareness\b|marketing\b|research and development\b|"
        r"general corporate purposes\b|acquisition\b|purchase\b|setting up\b|expansion\b)",
        re.I,
    )
    stop = re.compile(
        r"^(?:Details\s+of\s+the\s+Objects|Offer\s+related\s+expenses|The fund requirements|"
        r"Proposed schedule|In addition|\(?referred to|Total\b|Net Proceeds\s+(?:\[|[0-9]))",
        re.I,
    )
    active = False
    items = []
    seen = set()
    for page in pages:
        lines = [line.strip() for line in page_text(page).splitlines() if line.strip()]
        starts: list[int] = []
        table = False
        for i, line in enumerate(lines):
            joined = " ".join(lines[max(0, i - 1):i + 1])
            if heading.search(line) or (i > 0 and not heading.search(lines[i - 1]) and heading.search(joined)):
                active = True
                if re.match(r"^(?:Requirement.+?)?Utili[sz]ation\b", line, re.I):
                    starts.clear()
            elif active and re.match(r"^Particulars\s+Amount\b", line, re.I):
                table = True
                header = i
                starts.clear()
            elif active and stop.match(line):
                active = False
                if starts and table:
                    break
            elif active and objective.match(_ROW_PREFIX.sub("", line)):
                starts.append(i)
        if not starts:
            continue
        start = starts[0]
        end = starts[-1] + 1
        while end < min(starts[-1] + 4, len(lines)):
            if (
                re.search(r"[.;]$|\b(?:and)$|[\d]\.\d{2}$|\[●\](?:\(\d+\))*$", lines[end - 1])
                or stop.match(lines[end]) or re.match(r"^(?:\(\d+\)|Notes?:)", lines[end], re.I)
            ):
                break
            end += 1
        excerpt = " ".join(lines[start:end])
        if table and start > header and len(starts) > 1:
            return [(page, " ".join(lines[header:end]))]
        description = re.sub(r"\[●\]|\s+", " ", _ROW_PREFIX.sub("", excerpt)).strip()
        if description not in seen:
            items.append((page, excerpt))
            seen.add(description)
    return items


def parse_rhp(
    doc: DocumentRecord,
    pdf_path: Path | str,
    crops_dir: Path | str,
    llm_provider: LLMProvider | None = None,
) -> tuple[list[ExtractedFieldRecord], list[PeerCompanyRow]]:
    """Extract structured issuer, offer, shareholding, financial, risk, and peer data from any RHP PDF."""
    del llm_provider  # Deterministic digital RHP extraction requires zero LLM inference.
    path = Path(pdf_path)
    crops = Path(crops_dir)
    chapter_index = build_rhp_chapter_index(path)

    fields: list[ExtractedFieldRecord] = []
    peers: list[PeerCompanyRow] = []
    page_crop_cache: dict[tuple[int, str], str] = {}

    pdf = pdfium.PdfDocument(str(path))
    plumber = pdfplumber.open(str(path))
    try:
        total_pages = min(len(pdf), doc.page_count or len(pdf))
        page_cache: dict[int, str] = {}

        def page_text(page: int) -> str:
            if page not in page_cache:
                page_cache[page] = _pdf_page_text(pdf, page)
            return page_cache[page]

        def cite_crop(pno: int, needle: str, value_token: str | None) -> tuple[list[float] | None, str | None]:
            bbox = _find_line_bbox_pdfplumber(plumber, pno, needle, value_token)
            cache_key = (pno, str(bbox or "full"))
            if cache_key not in page_crop_cache:
                page_crop_cache[cache_key] = render_page_crop(path, pno, bbox, crops, scale=1.8)
            return bbox, page_crop_cache[cache_key]

        def add_rhp_field(
            field_key: str,
            field_name: str,
            category: Any,
            value: str | None,
            raw_value: str | None,
            unit: Any,
            pno: int,
            section: str,
            excerpt: str,
            needle: str | None = None,
            *,
            period: str = "ISSUE",
            period_months: int | None = None,
            is_mandatory: bool = True,
            criticality: Any = "CRITICAL",
            method: str = "anchored_prose",
            binding: str = "0.85",
            unit_certainty: str = "1",
            corroboration: str = "0.50",
            caveat: str | None = None,
            evidence_token: str | None = None,
            evidence: Literal["EXTRACTED", "CALCULATED"] = "EXTRACTED",
        ) -> None:
            token = evidence_token if evidence_token is not None else raw_value
            bbox, crop_path = cite_crop(pno, needle or excerpt[:60], token if method == "labelled_row" else None)
            fields.append(
                _make_field(
                    doc=doc,
                    field_key=field_key,
                    field_name=field_name,
                    category=category,
                    value=value,
                    raw_value=raw_value,
                    unit=unit,
                    page_number=pno,
                    section=section,
                    excerpt=excerpt,
                    period=period,
                    period_months=period_months,
                    bbox=bbox,
                    crop_image_path=crop_path,
                    ocr_engine="pypdfium2",
                    page_text=page_text(pno),
                    method=method,
                    binding=binding,
                    unit_certainty=unit_certainty,
                    corroboration=corroboration,
                    caveat=caveat,
                    evidence_token=token,
                    evidence=evidence,
                    is_mandatory=is_mandatory,
                    criticality=criticality,
                )
            )

            fields[-1].citation.excerpt = re.sub(r"\s+", " ", excerpt).strip()

        # ---- A. Cover Pages (physical 1..3) ----
        cover_end = min(chapter_index.get("cover", {}).get("physical_end", 3), total_pages)
        cover_texts = {pno: page_text(pno) for pno in range(1, cover_end + 1)}
        p1_text = cover_texts.get(1, "")
        primary_cover_pg = max(
            list(cover_texts)[:3], key=lambda page: (bool(re.search(r"\bINITIAL\s+PUBLIC\s+OFFER", cover_texts[page], re.I)), page)
        )
        p3_text = cover_texts[primary_cover_pg]

        # Issuer name
        issuer_m = re.search(
            r"(?:100%\s*Book\s*Built\s*(?:Offer|Issue)|Fixed\s*Price\s*(?:Offer|Issue)|RED\s*HERRING\s*PROSPECTUS)[^\n]*\n\s*([A-Z][A-Z0-9\s&.,()\'’\-]+?(?:LIMITED|LTD\.?))\s*\n",
            p1_text,
            re.I,
        )
        if not issuer_m:
            issuer_m = re.search(
                r"OF\s+([A-Z][A-Z0-9\s&.,()\'’\-]+?LIMITED)\s*\([“\"]?OUR\s+COMPANY",
                p3_text,
                re.I,
            )
        if issuer_m:
            raw_issuer = re.sub(r"\s+", " ", issuer_m.group(1)).strip()
            raw_issuer = re.sub(
                r"^(?:\(?\s*Page\s+\d+\s+of\s+\d+\s*\)?\s*)?"
                r"(?:\(?\s*Please\s+scan\s+this\s+QR\s+code[^.\n]*?(?:Prospectus\.?|Code\)?)\s*)+",
                "",
                raw_issuer,
                flags=re.I,
            ).strip()
            if raw_issuer:
                norm_issuer = raw_issuer.title() if raw_issuer.isupper() else raw_issuer
                add_rhp_field(
                    "issuer_name",
                    "Issuer Legal Name",
                    "issuer",
                    norm_issuer,
                    raw_issuer,
                    "TEXT",
                    1 if raw_issuer in p1_text else primary_cover_pg,
                    "Cover Page",
                    raw_issuer,
                    needle=raw_issuer,
                )

        # CIN
        cin_m = re.search(
            r"CORPORATE\s+IDENTITY\s+NUMBER[:\s]+([UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})",
            p1_text + "\n" + p3_text,
            re.I,
        )
        if cin_m:
            add_rhp_field(
                "cin",
                "Corporate Identity Number (CIN)",
                "issuer",
                cin_m.group(1).upper(),
                cin_m.group(0),
                "TEXT",
                1 if cin_m.group(1) in p1_text else primary_cover_pg,
                "Cover Page",
                cin_m.group(0),
                needle=cin_m.group(1),
            )

        # First label-bound office address on a cover page.
        for pno in dict.fromkeys((primary_cover_pg, *cover_texts)):
            reg_m = re.search(
                r"Registered\s+(?:and\s+Corporate\s+)?Office:\s*(.+?)"
                r"(?=\s+(?:Contact\s+Person|Tel(?:ephone)?\.?|Website|E-?mail|Corporate\s+Office)\s*[:.]"
                r"|\r?\n\s*(?:Telephone|Website|E-?mail)\b|$)",
                cover_texts[pno], re.I | re.S,
            )
            if reg_m:
                reg_addr = " ".join(reg_m[1].split())
                add_rhp_field(
                    "registered_office", "Registered Office Address", "issuer", reg_addr, reg_addr,
                    "TEXT", pno, "Cover Page", reg_m[0], needle="Registered Office", criticality="NON_CRITICAL",
                )
                break

        promoter_pages = list(cover_texts)
        promoter_route = chapter_index.get("promoters")
        if promoter_route:
            start = promoter_route["physical_start"]
            promoter_pages.extend(range(start, min(promoter_route["physical_end"], start + 2) + 1))
        for pno in promoter_pages:
            text = page_text(pno)
            none = re.search(
                r"\b(?:does not have (?:an? (?:identifiable )?|any )promoters?|has no identifiable promoter)\b",
                text, re.I,
            )
            named = re.search(
                r"(?:^|\n)\s*(?:(?:Our\s+Promoters?|(?:The\s+)?Promoters?\s+of\s+our\s+Company)"
                r"\s*(?::\s*|(?:are|is)\s+))([^\n]+(?:\n[^\n]+)?)",
                text, re.I,
            )
            named_value = named[1].splitlines()[0].strip() if named else ""
            if named_value.endswith((",", " and", " AND")) and len(named[1].splitlines()) > 1:
                named_value = " ".join(named[1].split())
            if re.match(r"(?i)(?:interested|also|entitled|responsible|identified|not)\b", named_value):
                named = None
            if none or named:
                token = none[0] if none else named_value.rstrip(".")
                value = "NO_IDENTIFIABLE_PROMOTER" if none else (
                    token.title().replace(" And ", " and ") if token.isupper() else token
                )
                add_rhp_field(
                    "promoters", "Promoter Disclosure", "governance", value, token,
                    "TEXT", pno, "Cover Page" if pno in cover_texts else "Our Promoters",
                    (none or named)[0], needle=token,
                )
                break

        # Incorporation year
        inc_m = re.search(
            r"(?:originally|was)\s+incorporated.*?certificate\s+of\s+incorporation\s+dated\s+([A-Za-z]+\s+\d{1,2},?\s+(\d{4})|\d{1,2}\s+[A-Za-z]+\s+(\d{4}))",
            p3_text,
            re.I | re.S,
        )
        if inc_m:
            inc_yr = inc_m.group(2) or inc_m.group(3)
            add_rhp_field(
                "incorporation_year",
                "Year of Incorporation",
                "issuer",
                inc_yr,
                inc_m.group(1),
                "TEXT",
                primary_cover_pg,
                "Cover Page",
                inc_m.group(0),
                needle="originally incorporated",
            )

        # Face value
        fv_m = re.search(r"face\s+value\s+of\s*(?:₹|Rs\.?)\s*([\d.]+)\s*each", p1_text + "\n" + p3_text, re.I)
        if fv_m:
            fv_dec = parse_indian_number(fv_m.group(1))
            if fv_dec is not None:
                add_rhp_field(
                    "face_value",
                    "Face Value per Equity Share",
                    "issue",
                    fmt_decimal(fv_dec),
                    fv_m.group(1),
                    "INR",
                    1 if " ".join(fv_m.group(0).split()) in " ".join(p1_text.split()) else primary_cover_pg,
                    "Cover Page",
                    fv_m.group(0),
                    needle="face value of",
                )

        # Offer structure, Fresh Issue, OFS, Total Offer Shares, Employee Reservation
        p3_flat = re.sub(r"\s+", " ", p3_text)
        total_m = re.search(
            r"INITIAL\s+PUBLIC\s+(?:OFFER(?:ING)?|ISSUE)\s+OF\s+(?:UP\s+TO\s+)?([\d,]+)[*^#]*\s+EQUITY\s+SHARES",
            p3_flat,
            re.I,
        )
        fresh_m = re.search(
            r"FRESH\s+ISSUE\s+OF\s+(?:UP\s+TO\s+)?([\d,]+)[*^#]*\s+EQUITY\s+SHARES",
            p3_flat,
            re.I,
        )
        ofs_m = re.search(
            r"(?:THROUGH\s+AN\s+|COMPRISING\s+AN?\s+)?OFFER\s+FOR\s+SALE\s*(?:\([^)]*\))?\s*OF\s+(?:UP\s+TO\s+)?([\d,]+)[*^#]*\s+EQUITY\s+SHARES",
            p3_flat,
            re.I,
        )
        p1_flat = re.sub(r"\s+", " ", p1_text)
        p1_ofs_only = bool(
            re.search(
                r"Offer\s+for\s+Sale\s+Not\s+applicable\s+Up\s+to\s+([\d,]+)\s+Equity\s+Shares", p1_flat, re.I
            )
        )

        total_shares_dec = parse_indian_number(total_m.group(1)) if total_m else None
        fresh_shares_dec = parse_indian_number(fresh_m.group(1)) if fresh_m else None
        ofs_shares_dec = parse_indian_number(ofs_m.group(1)) if ofs_m else None

        fresh_amount_m = re.search(
            r"FRESH\s+ISSUE\s+OF\s+(?:UP\s+TO\s+)?(?:\[\u25cf\]|[\d,]+)[*^#]*\s+EQUITY\s+SHARES(?:(?!OFFER\s+FOR\s+SALE).){0,300}?AGGREGATING\s+(?:UP\s+)?TO\s*(?:\u20b9|Rs\.?)\s*([\d,.]+)[*^#]*\s*(MILLION|CRORE|LAKH)S?",
            p3_flat,
            re.I,
        )
        has_fresh = bool(
            re.search(
                r"COMPRISING\s+A\s+FRESH\s+ISSUE|Fresh\s+Issue\s+and\s+Offer\s+for\s+Sale",
                p3_flat + " " + p1_flat,
                re.I,
            )
        )
        offer_ofs = re.search(r"Offer\s+for\s+Sale(?:\s*\([^)]*\))?\s+of\s+(?:up\s+to\s+)?(?:[\d,]+|\[●\])", p3_flat, re.I)
        has_fresh = has_fresh or bool(fresh_m or fresh_amount_m or re.search(r"\bFresh\s+Issue\s+of\s+up\s+to\b", p3_flat, re.I))
        if has_fresh and (offer_ofs or re.search(r"\bFresh\s+Issue\s+and\s+Offer\s+for\s+Sale\b", p1_flat, re.I)):
            offer_struct = "MIXED_FRESH_AND_OFS"
        elif p1_ofs_only or (
            total_shares_dec
            and not fresh_shares_dec
            and re.search(r"THROUGH\s+AN\s+OFFER\s+FOR\s+SALE", p3_flat, re.I)
        ):
            offer_struct = "OFS_ONLY"
            fresh_shares_dec = Decimal("0")
            ofs_shares_dec = total_shares_dec if total_shares_dec is not None else ofs_shares_dec
        elif fresh_shares_dec and ofs_shares_dec and fresh_shares_dec > 0 and ofs_shares_dec > 0:
            offer_struct = "MIXED_FRESH_AND_OFS"
        elif has_fresh or (
            re.search(r"(?im)^\s*Fresh Issue\s*$", p1_text) and not offer_ofs and total_m
        ):
            offer_struct = "FRESH_ISSUE"
        else:
            offer_struct = "OFS_ONLY" if ofs_shares_dec else None

        cover_offer = re.search(
            r"(?:\bCOMPRISING\s+A\s+FRESH\s+ISSUE\b|\bTHROUGH\s+AN\s+OFFER\s+FOR\s+SALE\b|"
            r"\bFRESH\s+ISSUE(?:\s+OF|\s+AND)|\bOFFER\s+FOR\s+SALE\b)",
            p3_flat, re.I,
        )
        offer_excerpt = p3_flat[cover_offer.start():cover_offer.start() + 700] if cover_offer else p3_flat[:350]
        add_rhp_field(
            "offer_structure", "Offer Structure", "issue", offer_struct,
            cover_offer[0] if cover_offer else None, "TEXT", primary_cover_pg,
            "Cover Page - Details of Offer", offer_excerpt, needle=cover_offer[0] if cover_offer else None,
        )
        if fresh_amount_m:
            amount = parse_indian_number(fresh_amount_m.group(1))
            if amount is not None:
                add_rhp_field(
                    "fresh_issue_cr",
                    "Fresh Issue Amount (Disclosed Maximum)" if "UP TO" in fresh_amount_m[0].upper() else "Fresh Issue Amount",
                    "issue",
                    fmt_decimal(normalize_to_crores(amount, fresh_amount_m.group(2))),
                    fresh_amount_m.group(1),
                    "INR_CR",
                    primary_cover_pg,
                    "Cover Page - Fresh Issue",
                    fresh_amount_m.group(0),
                )
        if fresh_shares_dec is not None:
            add_rhp_field(
                "fresh_issue_shares",
                "Fresh Issue Equity Shares",
                "issue",
                fmt_decimal(fresh_shares_dec),
                "Not applicable" if fresh_shares_dec == 0 else (fresh_m[1] if fresh_m else None),
                "SHARES",
                1 if offer_struct == "OFS_ONLY" else primary_cover_pg,
                "Cover Page - Details of Offer",
                p1_flat[p1_flat.lower().find("offer for sale") :][:240]
                if fresh_shares_dec == 0
                else (fresh_m.group(0) if fresh_m else ""),
                needle="FRESH ISSUE" if fresh_shares_dec == 0 else fmt_decimal(fresh_shares_dec),
            )
        if ofs_shares_dec is not None:
            add_rhp_field(
                "ofs_shares",
                "OFS Equity Shares (Disclosed Maximum)" if ofs_m and "UP TO" in ofs_m[0].upper() else "OFS Equity Shares",
                "issue",
                fmt_decimal(ofs_shares_dec),
                ofs_m.group(1) if ofs_m else (total_m[1] if total_m else fmt_decimal(ofs_shares_dec)),
                "SHARES",
                primary_cover_pg,
                "Cover Page - Details of Offer",
                ofs_m.group(0) if ofs_m else (total_m[0] if total_m else offer_excerpt),
                needle=total_m.group(1) if total_m else "Offer for Sale",
            )
        if total_shares_dec is not None:
            add_rhp_field(
                "total_offer_shares",
                "Total Offer Equity Shares",
                "issue",
                fmt_decimal(total_shares_dec),
                total_m.group(1) if total_m else fmt_decimal(total_shares_dec),
                "SHARES",
                primary_cover_pg,
                "Cover Page - Offer Summary",
                total_m.group(0) if total_m else f"Total Offer {fmt_decimal(total_shares_dec)} Equity Shares",
                needle=total_m.group(1) if total_m else "INITIAL PUBLIC OFFER",
            )

        emp_m = re.search(
            r"RESERVATION\s+OF\s+(?:UP\s+TO\s+)?([\d,]+)[*^#]*\s+EQUITY\s+SHARES.*?ELIGIBLE\s+EMPLOYEES",
            p3_flat,
            re.I,
        )
        if emp_m:
            emp_dec = parse_indian_number(emp_m.group(1))
            if emp_dec is not None:
                add_rhp_field(
                    "employee_reservation_shares",
                    "Employee Reservation Portion (Shares)",
                    "issue",
                    fmt_decimal(emp_dec),
                    emp_m.group(1),
                    "SHARES",
                    primary_cover_pg,
                    "Cover Page - Employee Reservation",
                    emp_m.group(0)[:220],
                    needle=emp_m.group(1),
                    is_mandatory=False,
                    criticality="NON_CRITICAL",
                )

        # Listing terms may first appear in either the cover summary or full cover.
        for key, name, pattern in (
            ("listing_exchanges", "Proposed Listing Exchanges",
             r"""[“"‘']?in[-–]principle[”"’']?\s+approvals?\s+(?:from|of)\s+"""
             r"((?:BSE|NSE)(?:\s+(?:Limited|Emerge|SME))?(?:\s+(?:and|&)\s+(?:BSE|NSE)(?:\s+Limited)?)?)"),
            ("designated_exchange", "Designated Stock Exchange",
             r"((?:NSE|BSE|National\s+Stock\s+Exchange)(?:\s+Limited)?)\s+(?:shall\s+be|is)\s+the\s+Designated\s+Stock\s+Exchange"),
            ("designated_exchange", "Designated Stock Exchange",
             r"Designated\s+Stock\s+Exchange\s+(?:shall\s+be|will\s+be|is)\s+((?:NSE|BSE|National\s+Stock\s+Exchange(?:\s+of\s+India)?)(?:\s+Limited)?)"),
        ):
            if any(field.field_key == key for field in fields):
                continue
            for pno in dict.fromkeys((primary_cover_pg, *cover_texts)):
                match = re.search(pattern, " ".join(cover_texts[pno].split()), re.I)
                if match:
                    raw = match[1]
                    listed = [ex for ex in ("BSE", "NSE") if re.search(rf"\b{ex}\b", raw, re.I)]
                    value = ", ".join(listed) if listed else "NSE"
                    add_rhp_field(key, name, "issue", value, raw, "TEXT", pno, "Cover Page - Listing", match[0])
                    break

        # BRLMs & Registrar
        intermediary_page = (
            2 if "REGISTRAR TO THE OFFER" in cover_texts.get(2, "").upper() else primary_cover_pg
        )
        intermediary_text = cover_texts.get(intermediary_page, p3_text)
        brlms, registrar = _extract_brlm_and_registrar(intermediary_text)
        if brlms:
            add_rhp_field(
                "brlm_names",
                "Book Running Lead Managers (BRLMs)",
                "issue",
                brlms,
                brlms,
                "TEXT",
                intermediary_page,
                "Cover Page - Intermediaries",
                re.split(r"REGISTRAR\s+TO\s+THE\s+(?:OFFER|ISSUE)", intermediary_text, maxsplit=1, flags=re.I)[0],
                evidence_token=brlms.split(",")[0].strip(),
                needle=brlms.split(",")[0].strip(),
            )
        if registrar:
            add_rhp_field(
                "registrar_name",
                "Registrar to the Offer",
                "issue",
                registrar,
                registrar,
                "TEXT",
                intermediary_page,
                "Cover Page - Intermediaries",
                registrar,
                needle=registrar,
            )

        # Bid/Offer Programme Dates
        weekdays = r"(?:(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),?\s+)?"
        timetable_pages = list(dict.fromkeys((primary_cover_pg, *cover_texts)))
        offer_route = chapter_index.get("the_offer")
        if offer_route:
            timetable_pages.extend(range(offer_route["physical_start"], offer_route["physical_end"] + 1))
        for key, label, date_label in (
            ("anchor_date", "Anchor Investor Bidding Date",
             r"Anchor\s+Investor\s+(?:Bidding\s+Date|Bid\s*/\s*Offer\s+Period)"),
            ("issue_open_date", "Bid / Offer Opening Date",
             r"(?:Bid\s*/\s*Offer|Issue)\s+(?:(?:opens?|opened)\s+on|opening\s+date)"),
            ("issue_close_date", "Bid / Offer Closing Date",
             r"(?:Bid\s*/\s*Offer|Issue)\s+(?:(?:closes?|closed)\s+on|closing\s+date)"),
        ):
            for pno in timetable_pages:
                text = " ".join(page_text(pno).split())
                dm = re.search(
                    rf"\b{date_label}(?:\(\d+\)|[*^#])?\s*[:\-]?\s*{weekdays}({_DATE_TOKEN})\b[*^#]?",
                    text, re.I,
                )
                iso = parse_date_iso(dm[1]) if dm else None
                if iso:
                    add_rhp_field(
                        key, label, "issue", iso, dm[1], "DATE", pno,
                        "Bid/Offer Programme", dm[0], needle=dm[1],
                    )
                    break

        # ---- B. Capital Structure & Shareholding ----
        cap_info = chapter_index.get("capital_structure")
        offer_info = chapter_index.get("the_offer")
        share_pages = []
        for info, section in ((cap_info, "Capital Structure"), (offer_info, "The Offer")):
            if info:
                share_pages.extend((page, section) for page in range(info["physical_start"], info["physical_end"] + 1))
        share_token = r"(\[●\]|[\d,]+)"
        share_timing = {
            "pre": r"(?:before|prior\s+to(?:\s+and\s+after)?)",
            "post": r"(?:after|prior\s+to\s+and\s+after)",
        }
        share_counts: dict[str, Decimal | None] = {}
        for timing, qualifier in share_timing.items():
            for pno, section in share_pages:
                lines = page_text(pno)
                match = re.search(
                    rf"(?:Paid[-\s]+Up\s+(?:Equity\s+)?Share\s+Capital|Equity\s+Shares\s+Outstanding)"
                    rf"\s*\(?{qualifier}\s+the\s+(?:Offer|Issue)\)?[^\S\n]*(?:[*^#]|\([^)]{{1,100}}\))*\s*"
                    rf"{share_token}\s+Equity\s+Shares\b",
                    lines, re.I,
                )
                if match:
                    value = parse_indian_number(match[1])
                    share_counts[timing] = value
                    add_rhp_field(
                        f"{timing}_issue_shares", f"{timing.title()}-Issue Paid-Up Equity Shares", "issue",
                        fmt_decimal(value) if value is not None else None,
                        match[1], "SHARES", pno, section, match[0], needle=match[1],
                    )
                    break

        pre_shares_dec = share_counts.get("pre")
        post_shares_dec = share_counts.get("post")
        p3_flat_cover = " ".join(p3_text.split())

        for pno, section in share_pages:
            if section != "Capital Structure":
                break
            text = page_text(pno)
            if not re.search(r"\b(?:Pre[-\s]Offer|shareholding\s+pattern)\b", text, re.I):
                continue
            flat = " ".join(text.split())
            categories = re.search(
                r"(?im)^\s*Promoters\s*$[\s\S]*?^\s*Total\s+\([A-Z]\)\s+([\d,]+)[^\n]*"
                r"\n\s*Promoter\s+Group\s*$[\s\S]*?^\s*Total\s+\([A-Z]\)\s+([\d,]+)[^\n]*",
                text,
            )
            promoter = re.search(r"\(A\)\s*Promoters?\s+and\s+Promoter\s+Group\s+\d+\s+([\d,]+)", flat, re.I)
            public = re.search(r"\(B\)\s*Public\s+\d+\s+([\d,]+)", flat, re.I)
            if categories:
                left, right = (parse_indian_number(categories[i]) for i in (1, 2))
                if left is not None and right is not None:
                    add_rhp_field(
                        "promoter_shares_pre", "Promoter & Promoter Group Pre-Issue Shares", "governance",
                        fmt_decimal(left + right), categories[1], "SHARES", pno, section, categories[0],
                        caveat="[CALCULATED] Sum of the disclosed Promoters and Promoter Group subtotals",
                    )
                    public_subtotals = re.search(
                        r"(?im)^\s*Additional\s+top\s+\d+\s+Shareholders\s*$[\s\S]*?"
                        r"^\s*Total\s+\([A-Z]\)\s+([\d,]+)[^\n]*\n\s*Other\s+public\s+Shareholders\s*$"
                        r"[\s\S]*?^\s*Total\s+\([A-Z]\)\s+([\d,]+)[^\n]*", text,
                    )
                    if public_subtotals:
                        components = [parse_indian_number(public_subtotals[i]) for i in (1, 2)]
                        if all(component is not None for component in components):
                            total = sum(components, Decimal(0))
                            add_rhp_field(
                                "public_shares_pre", "Public Pre-Issue Shares", "governance",
                                fmt_decimal(total), public_subtotals[1], "SHARES", pno, section,
                                public_subtotals[0], caveat="[CALCULATED] Sum of the two disclosed public shareholding subtotals",
                            )
                        break
                    if re.search(r"(?im)^\s*Additional\s+top\s+\d+\s+Shareholders", text):
                        break
                    # Prefer a schedule that also provides the public categories.
                    fields.pop()
            if promoter:
                prom_pre = parse_indian_number(promoter[1])
                pub_b = parse_indian_number(public[1]) if public else None
                emp_trust_m = re.search(
                    r"\(C2\)\s*Shares\s+held\s+by\s+Employee\s+Trusts?\s+\d+\s+([\d,]+)", flat, re.I
                )
                emp_c2 = parse_indian_number(emp_trust_m[1]) if emp_trust_m else Decimal("0")
                if prom_pre is not None:
                    add_rhp_field(
                        "promoter_shares_pre", "Promoter & Promoter Group Pre-Issue Shares", "governance",
                        fmt_decimal(prom_pre), promoter[1], "SHARES", pno, section, promoter[0],
                    )
                    if public and pub_b is not None:
                        if emp_c2 and emp_c2 > 0:
                            pub_pre = pub_b + emp_c2
                            add_rhp_field(
                                "public_shares_pre", "Public & Non-Promoter Pre-Issue Shares", "governance",
                                fmt_decimal(pub_pre), public[1], "SHARES", pno, section, public[0],
                                caveat="[CALCULATED] Sum of disclosed (B) Public and (C2) Employee Trust pre-offer shares",
                            )
                        elif pre_shares_dec is not None and pre_shares_dec > prom_pre + pub_b:
                            pub_pre = pre_shares_dec - prom_pre
                            add_rhp_field(
                                "public_shares_pre", "Public & Non-Promoter Pre-Issue Shares", "governance",
                                fmt_decimal(pub_pre), public[1], "SHARES", pno, section, public[0],
                                caveat="[CALCULATED] Pre-offer paid-up shares less disclosed (A) Promoter & Group shares",
                            )
                        else:
                            add_rhp_field(
                                "public_shares_pre", "Public Pre-Issue Shares", "governance",
                                fmt_decimal(pub_b), public[1], "SHARES", pno, section, public[0],
                            )
                    if post_shares_dec is not None:
                        prom_ofs_total = Decimal("0")
                        ofs_found = False
                        for blk_pat in (
                            r"OFFER\s+FOR\s+SALE.*?PROMOTER\s+SELLING\s+SHAREHOLDERS?[”\"]?\)",
                            r"PROMOTER\s+SELLING\s+SHAREHOLDERS?[”\"]?\).*?PROMOTER\s+GROUP\s+SELLING\s+SHAREHOLDERS?[”\"]?\)",
                        ):
                            blk = re.search(blk_pat, p3_flat_cover, re.I)
                            if blk:
                                for sm in re.finditer(r"UP\s+TO\s+([\d,]+)\s+EQUITY\s+SHARES", blk[0], re.I):
                                    d = parse_indian_number(sm[1])
                                    if d is not None:
                                        prom_ofs_total += d
                                        ofs_found = True
                        if ofs_found and prom_ofs_total <= prom_pre:
                            prom_post = prom_pre - prom_ofs_total
                            add_rhp_field(
                                "promoter_shares_post", "Promoter & Promoter Group Post-Issue Shares", "governance",
                                fmt_decimal(prom_post), promoter[1], "SHARES", pno, section, promoter[0],
                                caveat=f"[CALCULATED] Pre-offer promoter shares less cover-page Promoter/Group OFS ({fmt_decimal(prom_ofs_total)} shares)",
                            )
                            if public and post_shares_dec >= prom_post:
                                pub_post = post_shares_dec - prom_post
                                add_rhp_field(
                                    "public_shares_post", "Public & Non-Promoter Post-Issue Shares", "governance",
                                    fmt_decimal(pub_post), public[1], "SHARES", pno, section, public[0],
                                    caveat="[CALCULATED] Post-offer paid-up shares less post-offer promoter shares",
                                )
                break

        # An employee amount and allocation bounds are different fields from share counts.
        for pno, section in share_pages:
            if section != "The Offer":
                continue
            text = " ".join(page_text(pno).split())
            amount = re.search(
                rf"Employee\s+Reservation\s+Portion(?:\(\d+\)|[*^#])*"
                rf"[^.;]{{0,125}}?\baggregating\s+up\s+to\s*{_CURRENCY}\s*({_TABLE_NUMBER})\s*({_MONEY_SCALE})",
                text, re.I,
            )
            if amount:
                value = parse_indian_number(amount[1])
                if value is not None:
                    add_rhp_field(
                        "employee_reservation_cr", "Employee Reservation (Disclosed Maximum)", "issue",
                        fmt_decimal(normalize_to_crores(value, amount[2])), amount[1], "INR_CR",
                        pno, section, amount[0], is_mandatory=False, criticality="NON_CRITICAL",
                    )
                break
        allocation_page = " ".join(page_text(primary_cover_pg).split())
        for match in re.finditer(
            r"(?P<bound>not\s+(?:less|more)\s+than|at\s+least|up\s+to)\s+"
            r"(?P<pct>\d+(?:\.\d+)?)\s*%\s+of\s+the\s+Net\s+(?:Offer|Issue)\s+"
            r"(?:shall|will)\s+be\s+available\s+for\s+(?:allocation|Allotment)\s+"
            r"(?:(?:on\s+a\s+proportionate\s+basis|on\s+a\s+proportionate\s+basis\s+only)\s+)?to\s+"
            r"(?P<category>Qualified\s+Institutional\s+Buyers|QIBs|Non[-\s]Institutional\s+(?:Investors|Bidders)|"
            r"Retail\s+Individual\s+(?:Investors|Bidders))",
            allocation_page, re.I,
        ):
            token = match["pct"]
            category = match["category"].lower()
            category = "qib" if category.startswith(("qualified", "qib")) else "nib" if category.startswith("non") else "retail"
            bound = "min" if re.search(r"less|least", match["bound"], re.I) else "max"
            add_rhp_field(
                f"{category}_allocation_{bound}_pct", f"{category.upper()} Net Offer Allocation ({bound})",
                "issue", token, token, "PCT", primary_cover_pg, "Cover Page - Offer Allocation", match[0],
                is_mandatory=False, criticality="NON_CRITICAL",
            )

        # ---- C. Objects of the Offer ----
        obj_info = chapter_index.get("objects_of_offer")
        if obj_info and offer_struct:
            object_pages = range(obj_info["physical_start"], obj_info["physical_end"] + 1)
            if offer_struct == "OFS_ONLY":
                for pno in object_pages:
                    text = " ".join(page_text(pno).split())
                    disclaimer = re.search(
                        r"\bOur Company will not receive any proceeds from the Offer for Sale\b[^.]*\.",
                        text, re.I,
                    )
                    if disclaimer:
                        add_rhp_field(
                            "objects_of_issue", "Objects of the Offer / Utilisation of Proceeds", "objects",
                            disclaimer[0], disclaimer[0], "TEXT", pno, "Objects of the Offer", disclaimer[0],
                        )
                        break
            else:
                for part, (pno, excerpt) in enumerate(_fresh_objects(object_pages, page_text), 1):
                    key = "objects_of_issue" if part == 1 else f"objects_of_issue_part_{part}"
                    add_rhp_field(
                        key, "Fresh Issue Net Proceeds Utilisation", "objects", excerpt, excerpt,
                        "TEXT", pno, "Objects of the Offer - Utilisation of Net Proceeds", excerpt,
                    )

        # ---- D. Restated Statements and Basis for Offer Price ----
        observations, stub_columns = _collect_rhp_financials(chapter_index, total_pages, page_text)
        for key, name, category, fact, period, months, corroboration in _rhp_financial_fields(observations, stub_columns):
            add_rhp_field(
                key, f"{name} ({period})", category, fmt_decimal(fact.value), fact.token,
                fact.unit, fact.page, fact.section, fact.excerpt, needle=fact.excerpt,
                period=period, period_months=months, binding=fact.binding, method=fact.method,
                unit_certainty="0.80" if fact.inherited else "1",
                corroboration=corroboration, caveat=fact.caveat,
                evidence=fact.evidence, evidence_token=fact.evidence_token,
                is_mandatory=category != "risk",
                criticality="NON_CRITICAL" if category == "risk" else "CRITICAL",
            )

        basis_info = chapter_index.get("basis_for_offer_price")
        if basis_info:
            peers, _ = _parse_peer_table_from_basis(
                plumber, basis_info["physical_start"], basis_info["physical_end"]
            )
            if not peers:
                for page in range(basis_info["physical_start"], basis_info["physical_end"] + 1):
                    peers = _parse_peer_rows_without_basis(page_text(page), page)
                    if peers:
                        break

        # ---- G. Business Overview ----
        biz_info = chapter_index.get("our_business")
        if biz_info:
            for phys in range(biz_info["physical_start"], min(biz_info["physical_end"], biz_info["physical_start"] + 3) + 1):
                text = page_text(phys)
                overview = re.search(r"(?im)^\s*Overview\s*$\n(?:\s*Who we are\s*$\n)?", text)
                if not overview:
                    continue
                text_body = text[overview.end():]
                body = re.split(r"(?m)^\s*(?:\d{1,2}|\(\d+\)|[*†])\s+(?=[A-Z])|\n\s*\n", text_body, maxsplit=1)[0]
                source = _complete_sentences(body, 3)
                if not source and body != text_body and "," in body:
                    # A page-foot note can interrupt the opening paragraph. Keep
                    # the complete clauses before its trailing subordinate phrase.
                    source = " ".join(body.rsplit(",", 1)[0].split())
                if source:
                    markers = set(re.findall(r"(?m)^\s*(\d{1,2})\s+(?=[A-Z])", text_body[len(body):]))
                    cleaned = re.sub(
                        r"(?<=[A-Za-z”’])\s*(\d{1,2})(?=\s|[),.;])",
                        lambda m: "" if m[1] in markers else m[0], source,
                    ).strip()
                    cleaned = re.sub(r"\s+([,;.)])", r"\1", cleaned)
                    if source[-1] not in ".!?":
                        cleaned += "."
                    add_rhp_field(
                        "business_overview", "Business Overview", "issuer", cleaned, source,
                        "TEXT", phys, "Our Business - Overview", source,
                        needle=source[:75], criticality="NON_CRITICAL",
                    )
                    break

        # ---- H. Top Risk Factors ----
        rf_info = chapter_index.get("risk_factors")
        if rf_info:
            expected = 1
            for phys in range(rf_info["physical_start"], min(rf_info["physical_end"], rf_info["physical_start"] + 10) + 1):
                text = page_text(phys)
                matches = list(re.finditer(r"(?m)^\s*([1-9]\d?)\.\s+(?=[A-Z])", text))
                for pos, match in enumerate(matches):
                    if int(match[1]) != expected:
                        continue
                    end = matches[pos + 1].start() if pos + 1 < len(matches) else len(text)
                    body = _complete_sentences(text[match.end():end], 1)
                    if not body or len(body) < 26:
                        continue
                    key = "top_risks" if expected == 1 else f"top_risk_{expected}"
                    excerpt = f"{expected}. {body}"
                    add_rhp_field(
                        key, f"Disclosed Risk Factor {expected}", "risk", excerpt, excerpt,
                        "TEXT", phys, "Risk Factors", excerpt,
                        needle=excerpt[:75], criticality="NON_CRITICAL",
                    )
                    expected += 1
                    if expected > 5:
                        break
                if expected > 5:
                    break

        return fields, peers
    finally:
        plumber.close()
        pdf.close()


# ---------------------------------------------------------------------------
# 3. Scanned Price-Band Newspaper Ad Parser (FE EN / Jansatta HI via Cached RapidOCR)
# ---------------------------------------------------------------------------


def parse_price_band_ad(
    doc: DocumentRecord,
    pdf_path: Path | str,
    crops_dir: Path | str,
    store: AuricStore | None = None,
    llm_provider: LLMProvider | None = None,
    full_doc: bool = False,
) -> list[ExtractedFieldRecord]:
    """Extract Price Band, Bid Lot, Employee Discount, P/E, RoNW, Offer Size & MCap from scanned ad."""
    path = Path(pdf_path)
    crops = Path(crops_dir)
    target_pages = None if full_doc else [1]
    ocr_lines = ocr_pdf_pages(
        path,
        pages=target_pages,
        store=store,
        llm_provider=llm_provider,
        confidentiality=doc.confidentiality,
    )
    if not ocr_lines:
        return []

    ocr_engine = "rapidocr_hi" if doc.language == "hi" else "rapidocr_en"
    fields: list[ExtractedFieldRecord] = []
    crop_cache: dict[tuple[int, str], str] = {}

    def emit_ad_field(
        field_key: str,
        field_name: str,
        category: Any,
        value: str | None,
        raw_value: str | None,
        unit: Any,
        line: dict[str, Any],
        section: str,
        *,
        is_mandatory: bool = True,
        criticality: Any = "CRITICAL",
    ) -> None:
        pno = int(line["page_number"])
        bb = line.get("bbox_norm")
        ck = (pno, str(bb))
        if ck not in crop_cache:
            crop_cache[ck] = render_page_crop(path, pno, bb, crops, scale=1.5)
        is_low = bool(line.get("low_confidence", False))
        fields.append(
            _make_field(
                doc=doc,
                field_key=field_key,
                field_name=field_name,
                category=category,
                value=value,
                raw_value=raw_value,
                unit=unit,
                page_number=pno,
                section=section,
                excerpt=line["text"],
                bbox=bb,
                crop_image_path=crop_cache[ck],
                ocr_engine=ocr_engine,
                method="ocr_line",
                page_text=line["text"],
                ocr_score=float(line["confidence"]),
                validation_status="NEEDS_REVIEW" if is_low else "EXTRACTED",
                is_mandatory=is_mandatory,
                criticality=criticality,
            )
        )

    # Helper to find matching line.
    def find_line(pattern: re.Pattern[str]) -> tuple[dict[str, Any], re.Match[str]] | None:
        for ln in ocr_lines:
            m = pattern.search(ln["text"])
            if m:
                return ln, m
        return None

    # 1) Offer Price Lower & Upper (primary: "At Floor Price of ..." & "At Cap Price of ..." — immune to ₹->3 OCR drift!)
    floor_dec: Decimal | None = None
    cap_dec: Decimal | None = None
    floor_line: dict[str, Any] | None = None
    cap_line: dict[str, Any] | None = None

    m_floor = find_line(re.compile(r"At\s*Floor\s*Price\s*of\s*[^\d]{0,3}(\d[\d,]*(?:\.\d+)?)", re.I))
    m_cap = find_line(re.compile(r"At\s*Cap\s*Price\s*of\s*[^\d]{0,3}(\d[\d,]*(?:\.\d+)?)", re.I))
    if m_floor:
        floor_line = m_floor[0]
        floor_dec = parse_indian_number(m_floor[1].group(1))
    if m_cap:
        cap_line = m_cap[0]
        cap_dec = parse_indian_number(m_cap[1].group(1))

    # Cross-check / fallback via statutory "THE FLOOR PRICE IS X TIMES OF FACE VALUE ... CAP PRICE IS Y TIMES"
    mult_hit = find_line(
        re.compile(r"FLOOR\s*PRICE\s*IS\s*([\d.]+)\s*TIMES.*?CAP\s*PRICE\s*IS\s*([\d.]+)\s*TIMES", re.I)
    )
    fv_hit = find_line(re.compile(r"FACE\s*VALUE\s*OF\s*[^\d]{0,3}(\d+(?:\.\d+)?)\s*EACH", re.I))
    fv_dec = parse_indian_number(fv_hit[1].group(1)) if fv_hit else None
    if mult_hit and fv_dec:
        f_mult = parse_indian_number(mult_hit[1].group(1))
        c_mult = parse_indian_number(mult_hit[1].group(2))
        if floor_dec is None and f_mult is not None:
            floor_dec = f_mult * fv_dec
            floor_line = mult_hit[0]
        if cap_dec is None and c_mult is not None:
            cap_dec = c_mult * fv_dec
            cap_line = mult_hit[0]

    # Secondary fallback: "PRICE BAND: ... TO ..."
    if floor_dec is None or cap_dec is None:
        pb_hit = find_line(
            re.compile(
                r"PRICE\s*BAND\s*[:\-]?\s*[^\d]{0,3}(\d[\d,]*(?:\.\d+)?)\s*TO\s*[^\d]{0,3}(\d[\d,]*(?:\.\d+)?)",
                re.I,
            )
        )
        if pb_hit:
            lo = parse_indian_number(pb_hit[1].group(1))
            hi = parse_indian_number(pb_hit[1].group(2))
            # Guard against ₹ misread as leading '3' (e.g. ₹700.00 -> 3700.00 when floor is 665.00).
            if lo is not None and hi is not None and hi > lo * Decimal("2.5") and str(hi).startswith("3"):
                stripped_hi = parse_indian_number(str(hi)[1:])
                if stripped_hi is not None and lo <= stripped_hi <= lo * Decimal("2"):
                    hi = stripped_hi
            if floor_dec is None and lo is not None:
                floor_dec, floor_line = lo, pb_hit[0]
            if cap_dec is None and hi is not None:
                cap_dec, cap_line = hi, pb_hit[0]

    if floor_dec is not None and floor_line is not None:
        emit_ad_field(
            "offer_price_lower",
            "Price Band Floor Price",
            "issue",
            fmt_decimal(floor_dec),
            fmt_decimal(floor_dec),
            "INR",
            floor_line,
            "Price Band Banner",
        )
    if cap_dec is not None and cap_line is not None:
        emit_ad_field(
            "offer_price_upper",
            "Price Band Cap Price",
            "issue",
            fmt_decimal(cap_dec),
            fmt_decimal(cap_dec),
            "INR",
            cap_line,
            "Price Band Banner",
        )

    # 2) Minimum Bid Lot Shares
    lot_hit = find_line(re.compile(r"(?:MINIMUM\s*OF|MULTIPLES\s*OF)\s*(\d+)\s*EQUITY\s*SHARES", re.I))
    if lot_hit:
        lot_dec = parse_indian_number(lot_hit[1].group(1))
        if lot_dec is not None:
            emit_ad_field(
                "min_bid_lot_shares",
                "Minimum Bid Lot Size",
                "issue",
                fmt_decimal(lot_dec),
                lot_hit[1].group(1),
                "SHARES",
                lot_hit[0],
                "Price Band Banner",
            )

    # 3) Employee Discount (INR)
    disc_hit = find_line(
        re.compile(r"employee\s*discount\s*of\s*[^\d]{0,3}(\d+(?:\.\d+)?)\s*per\s*Equity", re.I)
    )
    if not disc_hit:
        disc_hit = find_line(
            re.compile(r"discount\s*of\s*[^\d]{0,3}(\d+(?:\.\d+)?)\s*per\s*Equity\s*Share", re.I)
        )
    if disc_hit:
        disc_dec = parse_indian_number(disc_hit[1].group(1))
        if disc_dec is not None:
            emit_ad_field(
                "employee_discount_inr",
                "Employee Discount per Equity Share",
                "issue",
                fmt_decimal(disc_dec),
                disc_hit[1].group(1),
                "INR",
                disc_hit[0],
                "Price Band Footnote",
                is_mandatory=False,
                criticality="NON_CRITICAL",
            )

    # 4) P/E Ratio (Upper, Lower, Industry Peer Avg) — may span 1 or 2 adjacent lines in the banner!
    joined_banner = " ".join(ln["text"] for ln in ocr_lines)
    pe_up_hit = find_line(re.compile(r"UPPER\s*END.*?PRICE\s*BAND\s*IS\s*([\d.]+)", re.I))
    if pe_up_hit:
        d = parse_indian_number(pe_up_hit[1].group(1))
        if d is not None:
            emit_ad_field(
                "pe_upper_ad",
                "P/E Ratio at Cap Price (Price Band Ad)",
                "valuation",
                fmt_decimal(d),
                pe_up_hit[1].group(1),
                "X",
                pe_up_hit[0],
                "Price Band Banner",
                is_mandatory=False,
                criticality="NON_CRITICAL",
            )

    pe_lo_hit = find_line(re.compile(r"LOWER\s*END.*?PRICE\s*BAND\s*IS\s*([\d.]+)", re.I))
    if pe_lo_hit:
        d = parse_indian_number(pe_lo_hit[1].group(1))
        if d is not None:
            emit_ad_field(
                "pe_lower_ad",
                "P/E Ratio at Floor Price (Price Band Ad)",
                "valuation",
                fmt_decimal(d),
                pe_lo_hit[1].group(1),
                "X",
                pe_lo_hit[0],
                "Price Band Banner",
                is_mandatory=False,
                criticality="NON_CRITICAL",
            )

    peer_pe_hit = find_line(
        re.compile(r"AVERAGE\s*INDUSTRY\s*PEER\s*GROUP\s*P/E\s*RATIO\s*OF\s*([\d.]+)", re.I)
    )
    if peer_pe_hit:
        d = parse_indian_number(peer_pe_hit[1].group(1))
        if d is not None:
            emit_ad_field(
                "industry_peer_pe_avg",
                "Industry Peer Group Average P/E",
                "valuation",
                fmt_decimal(d),
                peer_pe_hit[1].group(1),
                "X",
                peer_pe_hit[0],
                "Price Band Banner",
                is_mandatory=False,
                criticality="NON_CRITICAL",
            )

    # 5) Weighted Average RoNW
    ronw_hit = find_line(
        re.compile(r"WEIGHTED\s*AVERAGE\s*RETURN\s*ON\s*NET\s*WORTH.*?IS\s*([\d.]+)\s*%", re.I)
    )
    if ronw_hit:
        d = parse_indian_number(ronw_hit[1].group(1))
        if d is not None:
            emit_ad_field(
                "weighted_avg_ronw_ad",
                "Weighted Average RoNW (Price Band Ad)",
                "valuation",
                fmt_decimal(d),
                f"{ronw_hit[1].group(1)}%",
                "PCT",
                ronw_hit[0],
                "Price Band Banner",
                is_mandatory=False,
                criticality="NON_CRITICAL",
            )

    # 6) Offer Size & Post-Offer Market Cap at Floor & Cap Price from the statutory 2-row table!
    table_unit = (
        "INR_MILLION"
        if "million" in joined_banner.lower()
        else ("INR_LAKH" if "lakh" in joined_banner.lower() else "INR_CR")
    )

    def extract_row_amounts_by_y(
        label_re: re.Pattern[str],
    ) -> tuple[dict[str, Any], list[dict[str, Any]]] | None:
        anchor = find_line(label_re)
        if not anchor:
            return None
        al = anchor[0]
        ay = (al["bbox_norm"][1] + al["bbox_norm"][3]) / 2.0
        row_h = max(0.004, al["bbox_norm"][3] - al["bbox_norm"][1])
        tol = min(0.006, row_h * 0.85)
        row_cells = [
            ln
            for ln in ocr_lines
            if ln["page_number"] == al["page_number"]
            and ln is not al
            and abs(((ln["bbox_norm"][1] + ln["bbox_norm"][3]) / 2.0) - ay) <= tol
            and ln["bbox_norm"][0] > al["bbox_norm"][0]
        ]
        row_cells.sort(key=lambda ln: ln["bbox_norm"][0])
        return al, row_cells

    # Offer for Sale / Total Offer row: cells ordered [shares_lo, amt_lo, shares_hi, amt_hi]
    offer_row = extract_row_amounts_by_y(
        re.compile(r"^(?:Offer\s*for\s*Sale|Total\s*Offer|Fresh\s*Issue)$", re.I)
    )
    if offer_row:
        _, cells = offer_row
        # Monetary amounts contain a decimal point (e.g. 8,094.83*, 8,520.92*); share counts are integers!
        decimal_cells = [c for c in cells if "." in c["text"] and parse_indian_number(c["text"]) is not None]
        if len(decimal_cells) >= 2:
            lo_val = parse_indian_number(decimal_cells[0]["text"])
            hi_val = parse_indian_number(decimal_cells[-1]["text"])
            if lo_val is not None:
                emit_ad_field(
                    "offer_size_lower_cr",
                    "Offer Size at Floor Price",
                    "issue",
                    fmt_decimal(normalize_to_crores(lo_val, table_unit)),
                    f"{decimal_cells[0]['text']} ({table_unit})",
                    "INR_CR",
                    decimal_cells[0],
                    "Price Band Summary Table",
                )
            if hi_val is not None:
                emit_ad_field(
                    "offer_size_upper_cr",
                    "Offer Size at Cap Price",
                    "issue",
                    fmt_decimal(normalize_to_crores(hi_val, table_unit)),
                    f"{decimal_cells[-1]['text']} ({table_unit})",
                    "INR_CR",
                    decimal_cells[-1],
                    "Price Band Summary Table",
                )

    mcap_row = extract_row_amounts_by_y(re.compile(r"^Post-?\s*Offer\s*market\s*cap", re.I))
    if mcap_row:
        _, cells = mcap_row
        decimal_cells = [c for c in cells if "." in c["text"] and parse_indian_number(c["text"]) is not None]
        if len(decimal_cells) >= 2:
            lo_val = parse_indian_number(decimal_cells[0]["text"])
            hi_val = parse_indian_number(decimal_cells[-1]["text"])
            if lo_val is not None:
                emit_ad_field(
                    "mcap_lower_cr",
                    "Post-Offer Market Cap at Floor Price",
                    "valuation",
                    fmt_decimal(normalize_to_crores(lo_val, table_unit)),
                    f"{decimal_cells[0]['text']} ({table_unit})",
                    "INR_CR",
                    decimal_cells[0],
                    "Price Band Summary Table",
                )
            if hi_val is not None:
                emit_ad_field(
                    "mcap_upper_cr",
                    "Post-Offer Market Cap at Cap Price",
                    "valuation",
                    fmt_decimal(normalize_to_crores(hi_val, table_unit)),
                    f"{decimal_cells[-1]['text']} ({table_unit})",
                    "INR_CR",
                    decimal_cells[-1],
                    "Price Band Summary Table",
                )

    return fields


# ---------------------------------------------------------------------------
# 4. Anchor Intimation Letter Parser (All Rows + MF/Insurance Sub-Tables)
# ---------------------------------------------------------------------------


def _norm_entity_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def _classify_anchor_category(name: str, mf_keys: set[str], ins_keys: set[str]) -> Any:
    k = _norm_entity_key(name)
    if k in mf_keys:
        return "MUTUAL_FUND"
    if k in ins_keys:
        return "INSURANCE"
    up = name.upper()
    if any(tok in up for tok in ("INSURANCE", "ASSURANCE", "LIFE ", "PENSION FUND")):
        return "INSURANCE"
    if any(tok in up for tok in ("MUTUAL FUND", "TRUSTEE CO", "TRUSTEE LTD")):
        return "MUTUAL_FUND"
    if any(
        tok in up
        for tok in (
            "PTE.",
            "PLC",
            "GLOBAL FUNDS",
            "GOLDMAN SACHS",
            "BLACKROCK",
            "ALLIANZ",
            "INVESTMENT BOARD",
            "MORGAN STANLEY",
            "FIDELITY",
            "NOMURA",
            "SOCIETE GENERALE",
        )
    ):
        return "FPI"
    if any(
        tok in up for tok in ("AIF", "ALTERNATIVE INVESTMENT", "LONG-SHORT", "EQUITY TRUST", "CAPITAL TRUST")
    ):
        return "AIF"
    return "OTHER"


def parse_anchor_letter(
    doc: DocumentRecord,
    pdf_path: Path | str,
    crops_dir: Path | str,
) -> tuple[list[ExtractedFieldRecord], list[AnchorInvestorRow]]:
    """Parse Anchor Intimation Letter summary fields AND every row of the main anchor book table."""
    path = Path(pdf_path)
    crops = Path(crops_dir)
    fields: list[ExtractedFieldRecord] = []
    main_raw_rows: list[dict[str, Any]] = []
    mf_names: set[str] = set()
    ins_names: set[str] = set()

    section_mode = "MAIN_ANCHOR"
    main_total_shares: Decimal | None = None
    main_total_inr: Decimal | None = None
    main_total_page = 1
    main_total_excerpt = ""
    total_shares_token = total_inr_token = None
    main_total_text = ""

    with pdfplumber.open(str(path)) as pdf:
        # Step 1: Parse Page 1 preamble for anchor shares & anchor price.
        p1_text = pdf.pages[0].extract_text() or ""
        p1_flat = re.sub(r"\s+", " ", p1_text)
        p1_crop = render_page_crop(path, 1, [0.05, 0.18, 0.95, 0.45], crops, scale=1.8)

        alloc_m = re.search(
            r"allocation\s+of\s+([\d,]+)\s+Equity\s+Shares.*?Allocation\s+Price\s+of\s*(?:₹|Rs\.?)\s*([\d,.]+)",
            p1_flat,
            re.I,
        )
        if alloc_m:
            sh_dec = parse_indian_number(alloc_m.group(1))
            pr_dec = parse_indian_number(alloc_m.group(2))
            if sh_dec is not None:
                fields.append(
                    _make_field(
                        doc,
                        "anchor_shares",
                        "Anchor Investor Portion (Shares)",
                        "anchor",
                        fmt_decimal(sh_dec),
                        alloc_m.group(1),
                        "SHARES",
                        1,
                        "Anchor Allocation Summary",
                        alloc_m.group(0),
                        crop_image_path=p1_crop,
                        page_text=p1_text,
                        ocr_engine="pdfplumber",
                    )
                )
            if pr_dec is not None:
                fields.append(
                    _make_field(
                        doc,
                        "anchor_price",
                        "Anchor Investor Allocation Price",
                        "anchor",
                        fmt_decimal(pr_dec),
                        alloc_m.group(2),
                        "INR",
                        1,
                        "Anchor Allocation Summary",
                        alloc_m.group(0),
                        crop_image_path=p1_crop,
                        page_text=p1_text,
                        ocr_engine="pdfplumber",
                    )
                )

        # Step 2: Walk every page's tables with section-aware state machine (Main -> MF -> Insurance).
        mf_summary_captured = False
        for pno, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            page_flat = re.sub(r"\s+", " ", page_text)

            # Capture Domestic Mutual Fund aggregate disclosure sentence (anywhere in the letter).
            if not mf_summary_captured:
                mf_m = re.search(
                    r"([\d,]+)\s+Equity\s+Shares\s*\(i\.e\.?\s*([\d.]+)%\s*of\s*the\s*total.*?\)\s*were\s+allocated\s+to\s*(\d+)\s+domestic\s+Mutual\s+Funds?.*?(?:total\s+of\s+)?(\d+)\s+schemes",
                    page_flat,
                    re.I,
                )
                if mf_m:
                    mf_sh = parse_indian_number(mf_m.group(1))
                    mf_pct = parse_indian_number(mf_m.group(2))
                    mf_cnt = parse_indian_number(mf_m.group(3))
                    mf_sch = parse_indian_number(mf_m.group(4))
                    bb_mf = _find_line_bbox_pdfplumber(pdf, pno, "domestic Mutual Funds")
                    mf_crop = render_page_crop(path, pno, bb_mf, crops, scale=1.8)
                    if mf_sh is not None:
                        fields.append(
                            _make_field(
                                doc,
                                "anchor_domestic_mf_shares",
                                "Anchor Domestic Mutual Fund Shares",
                                "anchor",
                                fmt_decimal(mf_sh),
                                mf_m.group(1),
                                "SHARES",
                                pno,
                                "Anchor MF Allocation",
                                mf_m.group(0),
                                bbox=bb_mf,
                                crop_image_path=mf_crop,
                                page_text=page_text,
                                ocr_engine="pdfplumber",
                            )
                        )
                    if mf_pct is not None:
                        fields.append(
                            _make_field(
                                doc,
                                "anchor_domestic_mf_pct",
                                "Anchor Domestic MF Share (%)",
                                "anchor",
                                fmt_decimal(mf_pct),
                                f"{mf_m.group(2)}%",
                                "PCT",
                                pno,
                                "Anchor MF Allocation",
                                mf_m.group(0),
                                bbox=bb_mf,
                                crop_image_path=mf_crop,
                                page_text=page_text,
                                ocr_engine="pdfplumber",
                            )
                        )
                    if mf_cnt is not None:
                        fields.append(
                            _make_field(
                                doc,
                                "anchor_mf_count",
                                "Domestic Mutual Funds Participating",
                                "anchor",
                                fmt_decimal(mf_cnt),
                                mf_m.group(3),
                                "COUNT",
                                pno,
                                "Anchor MF Allocation",
                                mf_m.group(0),
                                bbox=bb_mf,
                                crop_image_path=mf_crop,
                                page_text=page_text,
                                ocr_engine="pdfplumber",
                                is_mandatory=False,
                                criticality="NON_CRITICAL",
                            )
                        )
                    if mf_sch is not None:
                        fields.append(
                            _make_field(
                                doc,
                                "anchor_mf_scheme_count",
                                "Domestic Mutual Fund Schemes Count",
                                "anchor",
                                fmt_decimal(mf_sch),
                                mf_m.group(4),
                                "COUNT",
                                pno,
                                "Anchor MF Allocation",
                                mf_m.group(0),
                                bbox=bb_mf,
                                crop_image_path=mf_crop,
                                page_text=page_text,
                                ocr_engine="pdfplumber",
                                is_mandatory=False,
                                criticality="NON_CRITICAL",
                            )
                        )
                    mf_summary_captured = True

            tables = page.extract_tables() or []
            for tbl in tables:
                if not tbl or len(tbl[0]) < 5:
                    continue
                header_blob = " ".join(str(c or "") for r in tbl[:4] for c in r).lower()
                if "name of the mutual fund" in header_blob:
                    section_mode = "MUTUAL_FUND_SUBTABLE"
                elif "life insurance" in header_blob or "pension fund" in header_blob:
                    section_mode = "INSURANCE_SUBTABLE"
                elif "name of the anchor investor" in header_blob and section_mode == "MAIN_ANCHOR":
                    section_mode = "MAIN_ANCHOR"

                for row in tbl:
                    cells = [re.sub(r"\s+", " ", str(c or "")).strip() for c in row]
                    if len(cells) < 6:
                        continue
                    c0, c1, c2, c3, c4, c5 = cells[:6]

                    if c0.upper().startswith("TOTAL") or c1.upper().startswith("TOTAL"):
                        if section_mode == "MAIN_ANCHOR":
                            main_total_shares = parse_indian_number(c2)
                            main_total_inr = parse_indian_number(c5)
                            main_total_page = pno
                            main_total_excerpt = " ".join(cell for cell in cells if cell)
                            main_total_text = page_text
                            total_shares_token, total_inr_token = c2, c5
                            section_mode = "POST_MAIN"
                        continue

                    sr_m = re.fullmatch(r"(\d+)\.?", c0)
                    if not sr_m or not c1:
                        continue
                    sr_no = int(sr_m.group(1))
                    sh = parse_indian_number(c2)
                    pct = parse_indian_number(c3)
                    price = parse_indian_number(c4)
                    amt = parse_indian_number(c5)
                    if sh is None or pct is None or price is None or amt is None:
                        continue

                    if section_mode == "MAIN_ANCHOR":
                        main_raw_rows.append(
                            {
                                "sr_no": sr_no,
                                "investor_name": c1,
                                "shares_allocated": int(sh),
                                "pct_of_anchor": fmt_decimal(pct),
                                "allocation_price": fmt_decimal(price),
                                "amount_inr": fmt_decimal(amt),
                                "page_number": pno,
                            }
                        )
                    elif section_mode == "MUTUAL_FUND_SUBTABLE":
                        mf_names.add(_norm_entity_key(c1))
                    elif section_mode == "INSURANCE_SUBTABLE":
                        ins_names.add(_norm_entity_key(c1))

        # Emit anchor_total_inr from TOTAL row (or exact sum if TOTAL row omitted).
        if main_total_inr is None and main_raw_rows:
            main_total_inr = sum((Decimal(r["amount_inr"]) for r in main_raw_rows), Decimal("0"))
            main_total_excerpt = f"Sum of {len(main_raw_rows)} Anchor rows = ₹{fmt_decimal(main_total_inr)}"
        if main_total_inr is not None:
            bb_tot = _find_line_bbox_pdfplumber(pdf, main_total_page, "TOTAL")
            tot_crop = render_page_crop(path, main_total_page, bb_tot, crops, scale=1.8)
            fields.append(
                _make_field(
                    doc,
                    "anchor_total_inr",
                    "Total Anchor Book Amount (INR)",
                    "anchor",
                    fmt_decimal(main_total_inr),
                    total_inr_token,
                    "INR",
                    main_total_page,
                    "Anchor Allocation Table - Total",
                    main_total_excerpt,
                    page_text=main_total_text,
                    bbox=bb_tot,
                    crop_image_path=tot_crop,
                    ocr_engine="pdfplumber",
                )
            )
        if main_total_shares is not None and not any(f.field_key == "anchor_shares" for f in fields):
            fields.append(
                _make_field(
                    doc,
                    "anchor_shares",
                    "Anchor Investor Portion (Shares)",
                    "anchor",
                    fmt_decimal(main_total_shares),
                    total_shares_token,
                    "SHARES",
                    main_total_page,
                    "Anchor Allocation Table - Total",
                    main_total_excerpt,
                    page_text=main_total_text,
                    ocr_engine="pdfplumber",
                )
            )

    anchor_rows = [
        AnchorInvestorRow(
            sr_no=r["sr_no"],
            investor_name=r["investor_name"],
            category=_classify_anchor_category(r["investor_name"], mf_names, ins_names),
            shares_allocated=r["shares_allocated"],
            pct_of_anchor=r["pct_of_anchor"],
            allocation_price=r["allocation_price"],
            amount_inr=r["amount_inr"],
            page_number=r["page_number"],
        )
        for r in main_raw_rows
    ]
    return fields, anchor_rows


# ---------------------------------------------------------------------------
# 5. NSE Post-Anchor Parameters / Issue Information Parser
# ---------------------------------------------------------------------------


def parse_nse_post_anchor(
    doc: DocumentRecord,
    pdf_path: Path | str,
    crops_dir: Path | str,
) -> list[ExtractedFieldRecord]:
    """Parse NSE Post-Anchor Security Parameters PDF (or NSE Issue Information PDF)."""
    path = Path(pdf_path)
    crops = Path(crops_dir)
    fields: list[ExtractedFieldRecord] = []
    seen_keys: set[str] = set()
    crop_cache: dict[tuple[int, str], str] = {}

    with pdfplumber.open(str(path)) as pdf:

        def emit(
            field_key: str,
            field_name: str,
            category: Any,
            value: str | None,
            raw_value: str | None,
            unit: Any,
            pno: int,
            section: str,
            excerpt: str,
            needle: str,
            *,
            is_mandatory: bool = True,
            criticality: Any = "CRITICAL",
        ) -> None:
            if field_key in seen_keys or value is None:
                return
            seen_keys.add(field_key)
            bb = _find_line_bbox_pdfplumber(pdf, pno, needle)
            ck = (pno, str(bb))
            if ck not in crop_cache:
                crop_cache[ck] = render_page_crop(path, pno, bb, crops, scale=1.8)
            fields.append(
                _make_field(
                    doc,
                    field_key,
                    field_name,
                    category,
                    value,
                    raw_value,
                    unit,
                    pno,
                    section,
                    excerpt,
                    page_text=text,
                    bbox=bb,
                    crop_image_path=crop_cache[ck],
                    ocr_engine="pdfplumber",
                    is_mandatory=is_mandatory,
                    criticality=criticality,
                )
            )

        for pno, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            tables = page.extract_tables() or []

            # Parse key-value parameter table on page 1 (or pages 1..2 of Issue Information).
            for tbl in tables:
                for row in tbl:
                    clean_cells = [
                        re.sub(r"\s+", " ", str(c or "")).strip()
                        for c in row
                        if c is not None and str(c).strip()
                    ]
                    if len(clean_cells) < 2:
                        continue
                    k_low = clean_cells[0].lower()
                    val_str = clean_cells[1]

                    if k_low in {"security symbol", "symbol"}:
                        emit(
                            "symbol",
                            "Exchange Trading Symbol",
                            "issuer",
                            val_str.upper(),
                            val_str,
                            "TEXT",
                            pno,
                            "NSE Security Parameters",
                            f"{clean_cells[0]}: {val_str}",
                            val_str,
                        )
                    elif k_low == "price range":
                        pm = re.search(
                            r"(?:Rs\.?|₹)\s*([\d,.]+)\s*to\s*(?:Rs\.?|₹)\s*([\d,.]+)", val_str, re.I
                        )
                        if pm:
                            lo = parse_indian_number(pm.group(1))
                            hi = parse_indian_number(pm.group(2))
                            if lo is not None:
                                emit(
                                    "offer_price_lower",
                                    "Price Band Floor Price",
                                    "issue",
                                    fmt_decimal(lo),
                                    pm.group(1),
                                    "INR",
                                    pno,
                                    "NSE Security Parameters",
                                    val_str,
                                    "Price Range",
                                )
                            if hi is not None:
                                emit(
                                    "offer_price_upper",
                                    "Price Band Cap Price",
                                    "issue",
                                    fmt_decimal(hi),
                                    pm.group(2),
                                    "INR",
                                    pno,
                                    "NSE Security Parameters",
                                    val_str,
                                    "Price Range",
                                )
                    elif k_low in {"lot size", "bid lot", "minimum order size"}:
                        lm = re.search(r"(\d+)\s*Equity", val_str, re.I)
                        if lm:
                            emit(
                                "min_bid_lot_shares",
                                "Minimum Bid Lot Size",
                                "issue",
                                fmt_decimal(Decimal(lm.group(1))),
                                val_str,
                                "SHARES",
                                pno,
                                "NSE Security Parameters",
                                val_str,
                                "Lot size",
                            )
                    elif k_low == "discount":
                        dm = re.search(r"(?:Rs\.?|₹)\s*([\d,.]+)", val_str, re.I)
                        if dm:
                            d = parse_indian_number(dm.group(1))
                            if d is not None:
                                emit(
                                    "employee_discount_inr",
                                    "Employee Discount per Equity Share",
                                    "issue",
                                    fmt_decimal(d),
                                    val_str,
                                    "INR",
                                    pno,
                                    "NSE Security Parameters",
                                    val_str,
                                    "Discount",
                                    is_mandatory=False,
                                    criticality="NON_CRITICAL",
                                )
                    elif k_low == "face value":
                        fm = re.search(r"(?:Rs\.?|₹)\s*([\d,.]+)", val_str, re.I)
                        if fm:
                            d = parse_indian_number(fm.group(1))
                            if d is not None:
                                emit(
                                    "face_value",
                                    "Face Value per Equity Share",
                                    "issue",
                                    fmt_decimal(d),
                                    val_str,
                                    "INR",
                                    pno,
                                    "NSE Security Parameters",
                                    val_str,
                                    "Face Value",
                                )
                    elif k_low == "issue size":
                        tot_m = re.search(r"up\s+to\s+([\d,]+)\s+Equity\s+Shares", val_str, re.I)
                        if tot_m and parse_indian_number(tot_m.group(1)) is not None:
                            emit(
                                "total_offer_shares",
                                "Total Offer Equity Shares",
                                "issue",
                                fmt_decimal(parse_indian_number(tot_m.group(1)) or Decimal("0")),
                                tot_m.group(1),
                                "SHARES",
                                pno,
                                "NSE Security Parameters",
                                val_str,
                                tot_m.group(1),
                            )
                        anc_m = re.search(
                            r"Anchor\s+reservation\s+portion\s+of\s+([\d,]+)\s+Equity\s+Shares", val_str, re.I
                        )
                        if anc_m and parse_indian_number(anc_m.group(1)) is not None:
                            emit(
                                "anchor_shares",
                                "Anchor Investor Portion (Shares)",
                                "anchor",
                                fmt_decimal(parse_indian_number(anc_m.group(1)) or Decimal("0")),
                                anc_m.group(1),
                                "SHARES",
                                pno,
                                "NSE Security Parameters",
                                val_str,
                                anc_m.group(1),
                            )
                        emp_m = re.search(
                            r"Employee\s+Reservation\s+Portion\s+of\s+up\s+to\s+([\d,]+)\s+Equity\s+Shares",
                            val_str,
                            re.I,
                        )
                        if emp_m and parse_indian_number(emp_m.group(1)) is not None:
                            emit(
                                "employee_reservation_shares",
                                "Employee Reservation Portion (Shares)",
                                "issue",
                                fmt_decimal(parse_indian_number(emp_m.group(1)) or Decimal("0")),
                                emp_m.group(1),
                                "SHARES",
                                pno,
                                "NSE Security Parameters",
                                val_str,
                                emp_m.group(1),
                                is_mandatory=False,
                                criticality="NON_CRITICAL",
                            )

                    # Category allocation table rows (Page 2: [Sr. No., Main Category, Shares Reserved, ...])
                    if len(clean_cells) >= 3:
                        cat_col = clean_cells[1].lower()
                        qty_col = clean_cells[2]
                        if cat_col == "qib":
                            qm = re.search(r"Not\s+more\s+than\s+([\d,]+)\s+Equity", qty_col, re.I)
                            if qm and parse_indian_number(qm.group(1)) is not None:
                                emit(
                                    "qib_shares_ex_anchor",
                                    "QIB Portion Excluding Anchor (Shares)",
                                    "issue",
                                    fmt_decimal(parse_indian_number(qm.group(1)) or Decimal("0")),
                                    qm.group(1),
                                    "SHARES",
                                    pno,
                                    "NSE Category Allocation",
                                    qty_col,
                                    qm.group(1),
                                )
                            am = re.search(r"Anchor\s+portion\s+of\s+([\d,]+)\s+Equity", qty_col, re.I)
                            if am and parse_indian_number(am.group(1)) is not None:
                                emit(
                                    "anchor_shares",
                                    "Anchor Investor Portion (Shares)",
                                    "anchor",
                                    fmt_decimal(parse_indian_number(am.group(1)) or Decimal("0")),
                                    am.group(1),
                                    "SHARES",
                                    pno,
                                    "NSE Category Allocation",
                                    qty_col,
                                    am.group(1),
                                )
                        elif "nib" in cat_col and "total" in cat_col:
                            nm = re.search(r"([\d,]+)\s+Equity", qty_col, re.I)
                            if nm and parse_indian_number(nm.group(1)) is not None:
                                emit(
                                    "nib_shares",
                                    "NIB / NII Portion (Shares)",
                                    "issue",
                                    fmt_decimal(parse_indian_number(nm.group(1)) or Decimal("0")),
                                    nm.group(1),
                                    "SHARES",
                                    pno,
                                    "NSE Category Allocation",
                                    qty_col,
                                    nm.group(1),
                                )
                        elif cat_col == "retail":
                            rm = re.search(r"([\d,]+)\s+Equity", qty_col, re.I)
                            if rm and parse_indian_number(rm.group(1)) is not None:
                                emit(
                                    "retail_shares",
                                    "Retail Individual Portion (Shares)",
                                    "issue",
                                    fmt_decimal(parse_indian_number(rm.group(1)) or Decimal("0")),
                                    rm.group(1),
                                    "SHARES",
                                    pno,
                                    "NSE Category Allocation",
                                    qty_col,
                                    rm.group(1),
                                )
                        elif "employee" in cat_col:
                            em = re.search(r"([\d,]+)\s+Equity", qty_col, re.I)
                            if em and parse_indian_number(em.group(1)) is not None:
                                emit(
                                    "employee_reservation_shares",
                                    "Employee Reservation Portion (Shares)",
                                    "issue",
                                    fmt_decimal(parse_indian_number(em.group(1)) or Decimal("0")),
                                    em.group(1),
                                    "SHARES",
                                    pno,
                                    "NSE Category Allocation",
                                    qty_col,
                                    em.group(1),
                                    is_mandatory=False,
                                    criticality="NON_CRITICAL",
                                )

                    # Max Bid Quantity (Post-Anchor) table: ['QIB', '85,12,014 Equity shares', 'Rs. 5,95,84,09,800']
                    if clean_cells[0].upper() == "QIB" and len(clean_cells) >= 3:
                        q_sh_m = re.search(r"([\d,]+)\s*Equity", clean_cells[1], re.I)
                        q_val_m = re.search(r"(?:Rs\.?|₹)\s*([\d,]+(?:\.\d+)?)", clean_cells[2], re.I)
                        if q_sh_m and parse_indian_number(q_sh_m.group(1)) is not None:
                            emit(
                                "max_qib_bid_shares",
                                "Maximum QIB Bid Quantity (Post-Anchor)",
                                "issue",
                                fmt_decimal(parse_indian_number(q_sh_m.group(1)) or Decimal("0")),
                                clean_cells[1],
                                "SHARES",
                                pno,
                                "NSE Max Bid Quantity (Post-Anchor)",
                                f"QIB Max: {clean_cells[1]} ({clean_cells[2]})",
                                q_sh_m.group(1),
                            )
                        if q_val_m and parse_indian_number(q_val_m.group(1)) is not None:
                            emit(
                                "max_qib_bid_inr",
                                "Maximum QIB Bid Value (Post-Anchor INR)",
                                "issue",
                                fmt_decimal(parse_indian_number(q_val_m.group(1)) or Decimal("0")),
                                clean_cells[2],
                                "INR",
                                pno,
                                "NSE Max Bid Quantity (Post-Anchor)",
                                f"QIB Max: {clean_cells[1]} ({clean_cells[2]})",
                                q_val_m.group(1),
                            )

            # Text fallback for non-tabular NSE Issue Information web-print PDFs.
            sym_m = re.search(r"^\s*Symbol\s+([A-Z0-9&-]{2,20})\s*$", text, re.M)
            if sym_m:
                emit(
                    "symbol",
                    "Exchange Trading Symbol",
                    "issuer",
                    sym_m.group(1),
                    sym_m.group(1),
                    "TEXT",
                    pno,
                    "NSE Issue Information",
                    sym_m.group(0),
                    sym_m.group(1),
                )
            pr_m = re.search(
                r"Price\s+Range\s+(?:Rs\.?|₹)\s*([\d,.]+)\s*to\s*(?:Rs\.?|₹)\s*([\d,.]+)", text, re.I
            )
            if pr_m:
                lo, hi = parse_indian_number(pr_m.group(1)), parse_indian_number(pr_m.group(2))
                if lo is not None:
                    emit(
                        "offer_price_lower",
                        "Price Band Floor Price",
                        "issue",
                        fmt_decimal(lo),
                        pr_m.group(1),
                        "INR",
                        pno,
                        "NSE Issue Information",
                        pr_m.group(0),
                        "Price Range",
                    )
                if hi is not None:
                    emit(
                        "offer_price_upper",
                        "Price Band Cap Price",
                        "issue",
                        fmt_decimal(hi),
                        pr_m.group(2),
                        "INR",
                        pno,
                        "NSE Issue Information",
                        pr_m.group(0),
                        "Price Range",
                    )
            lot_m = re.search(r"(?:Bid\s+Lot|Lot\s+size)\s+(\d+)\s+Equity\s+Shares", text, re.I)
            if lot_m:
                emit(
                    "min_bid_lot_shares",
                    "Minimum Bid Lot Size",
                    "issue",
                    lot_m.group(1),
                    lot_m.group(0),
                    "SHARES",
                    pno,
                    "NSE Issue Information",
                    lot_m.group(0),
                    "Bid Lot",
                )
            disc_m = re.search(r"Discount\s+(?:Rs\.?|₹)\s*([\d,.]+)\s*per\s*equity\s*share", text, re.I)
            if disc_m and parse_indian_number(disc_m.group(1)) is not None:
                emit(
                    "employee_discount_inr",
                    "Employee Discount per Equity Share",
                    "issue",
                    fmt_decimal(parse_indian_number(disc_m.group(1)) or Decimal("0")),
                    disc_m.group(0),
                    "INR",
                    pno,
                    "NSE Issue Information",
                    disc_m.group(0),
                    "Discount",
                    is_mandatory=False,
                    criticality="NON_CRITICAL",
                )
            mq_m = re.search(
                r"Maximum\s+Bid\s+Quantity\s+for\s+QIB\s+Investors\s*[\"']?([\d,]+)\s+Equity",
                re.sub(r"\s+", " ", text),
                re.I,
            )
            if mq_m and parse_indian_number(mq_m.group(1)) is not None:
                emit(
                    "max_qib_bid_shares",
                    "Maximum QIB Bid Quantity (Post-Anchor)",
                    "issue",
                    fmt_decimal(parse_indian_number(mq_m.group(1)) or Decimal("0")),
                    mq_m.group(1),
                    "SHARES",
                    pno,
                    "NSE Issue Information",
                    mq_m.group(0),
                    mq_m.group(1),
                )

    return fields


# ---------------------------------------------------------------------------
# 6. Credit Rating Rationale Parser (CRISIL / ICRA / CARE / India Ratings / Acuite)
# ---------------------------------------------------------------------------


def parse_rating_rationale(
    doc: DocumentRecord,
    pdf_path: Path | str,
    crops_dir: Path | str,
) -> list[ExtractedFieldRecord]:
    """Parse Long-Term Rating, Grade, Outlook, Short-Term Rating, Facilities, Date & Drivers."""
    path = Path(pdf_path)
    crops = Path(crops_dir)
    fields: list[ExtractedFieldRecord] = []

    with pdfplumber.open(str(path)) as pdf:
        p1_text = pdf.pages[0].extract_text() or ""
        p2_text = (pdf.pages[1].extract_text() or "") if len(pdf.pages) > 1 else ""
        p1_crop = render_page_crop(path, 1, [0.04, 0.04, 0.96, 0.42], crops, scale=1.8)

        # Agency detection
        agency_m = re.search(
            r"\b(Crisil\s+Ratings?|CRISIL|ICRA|CARE\s+Ratings?|CARE|India\s+Ratings?|IND|Acuite|Brickwork|Infomerics)\b",
            p1_text,
            re.I,
        )
        agency = agency_m.group(1).strip() if agency_m else None
        if agency:
            fields.append(
                _make_field(
                    doc,
                    "credit_rating_agency",
                    "Credit Rating Agency",
                    "risk",
                    agency,
                    agency,
                    "TEXT",
                    1,
                    "Rating Action",
                    agency,
                    crop_image_path=p1_crop,
                    page_text=p1_text,
                    ocr_engine="pdfplumber",
                )
            )

        # Rating Date (near top of Page 1)
        top_lines = "\n".join(p1_text.splitlines()[:8])
        rdate = parse_date_iso(top_lines)
        if rdate:
            fields.append(
                _make_field(
                    doc,
                    "rating_date",
                    "Credit Rating Rationale Date",
                    "risk",
                    rdate,
                    top_lines[:120],
                    "DATE",
                    1,
                    "Rating Header",
                    top_lines[:120],
                    crop_image_path=p1_crop,
                    page_text=p1_text,
                    ocr_engine="pdfplumber",
                )
            )

        # Rated Facilities Amount (Crore)
        fac_m = re.search(
            r"Total\s+Bank\s+Loan\s+Facilities\s+Rated\s*(?:Rs\.?|₹)\s*([\d,.]+)\s*(Crore|Cr\.?|Million|Lakh)",
            p1_text,
            re.I,
        )
        if fac_m:
            amt = parse_indian_number(fac_m.group(1))
            if amt is not None:
                unit_raw = fac_m.group(2)
                cr_amt = normalize_to_crores(
                    amt,
                    "INR_CR"
                    if unit_raw.lower().startswith("cr")
                    else ("INR_MILLION" if "mil" in unit_raw.lower() else "INR_LAKH"),
                )
                fields.append(
                    _make_field(
                        doc,
                        "rated_facilities_cr",
                        "Total Rated Bank Facilities",
                        "risk",
                        fmt_decimal(cr_amt),
                        fac_m.group(0),
                        "INR_CR",
                        1,
                        "Rating Action",
                        fac_m.group(0),
                        crop_image_path=p1_crop,
                        page_text=p1_text,
                        ocr_engine="pdfplumber",
                        is_mandatory=False,
                        criticality="NON_CRITICAL",
                    )
                )

        # Long-Term Rating, Grade, Outlook
        grades_pat = "|".join(re.escape(g) for g in _RATING_GRADES)
        lt_m = re.search(
            rf"Long\s+Term\s+Rating\s+((?:Crisil|CRISIL|ICRA|CARE|IND|Acuite|BWR)?\s*(?:\[?[A-Z]+\]?\s*)?(?:{grades_pat})\s*/\s*(?:Stable|Positive|Negative|Watch[^\s(]*))",
            p1_text,
            re.I,
        )
        if not lt_m:
            lt_m = re.search(
                rf"((?:Crisil|CRISIL|ICRA|CARE|IND)\s+(?:{grades_pat})\s*/\s*(?:Stable|Positive|Negative))",
                p1_text,
                re.I,
            )
        if lt_m:
            full_lt = re.sub(r"\s*/\s*", "/", re.sub(r"\s+", " ", lt_m.group(1)).strip())
            bb_lt = _find_line_bbox_pdfplumber(pdf, 1, "Long Term Rating")
            lt_crop = render_page_crop(path, 1, bb_lt, crops, scale=1.8) if bb_lt else p1_crop
            fields.append(
                _make_field(
                    doc,
                    "credit_rating",
                    "Long-Term Credit Rating",
                    "risk",
                    full_lt,
                    lt_m.group(0),
                    "RATING",
                    1,
                    "Rating Action",
                    lt_m.group(0),
                    bbox=bb_lt,
                    crop_image_path=lt_crop,
                    page_text=p1_text,
                    ocr_engine="pdfplumber",
                )
            )

            grade_m = re.search(rf"\b({grades_pat})(?=/|\s|$)", full_lt)
            if grade_m:
                fields.append(
                    _make_field(
                        doc,
                        "credit_rating_grade",
                        "Credit Rating Grade",
                        "risk",
                        grade_m.group(1),
                        full_lt,
                        "RATING",
                        1,
                        "Rating Action",
                        lt_m.group(0),
                        bbox=bb_lt,
                        crop_image_path=lt_crop,
                        page_text=p1_text,
                        ocr_engine="pdfplumber",
                    )
                )

            out_m = re.search(
                r"/\s*(Stable|Positive|Negative|Watch\s+Developing|Watch\s+Negative|Watch\s+Positive)",
                full_lt,
                re.I,
            )
            if out_m:
                outlook = out_m.group(1).strip().title()
                fields.append(
                    _make_field(
                        doc,
                        "credit_rating_outlook",
                        "Credit Rating Outlook",
                        "risk",
                        outlook,
                        full_lt,
                        "TEXT",
                        1,
                        "Rating Action",
                        lt_m.group(0),
                        bbox=bb_lt,
                        crop_image_path=lt_crop,
                        page_text=p1_text,
                        ocr_engine="pdfplumber",
                    )
                )

        # Short-Term Rating
        st_m = re.search(
            r"Short\s+Term\s+Rating\s+((?:Crisil|CRISIL|ICRA|CARE|IND|Acuite|BWR)?\s*A[1-4]\+?)",
            p1_text,
            re.I,
        )
        if st_m:
            st_val = re.sub(r"\s+", " ", st_m.group(1)).strip()
            fields.append(
                _make_field(
                    doc,
                    "short_term_rating",
                    "Short-Term Credit Rating",
                    "risk",
                    st_val,
                    st_m.group(0),
                    "RATING",
                    1,
                    "Rating Action",
                    st_m.group(0),
                    crop_image_path=p1_crop,
                    page_text=p1_text,
                    ocr_engine="pdfplumber",
                    is_mandatory=False,
                    criticality="NON_CRITICAL",
                )
            )

        # Rating Drivers Summary
        drv_m = re.search(
            r"Detailed\s+Rationale\s*\r?\n(.+?)(?:\r?\nAnalytical\s+Approach|\r?\nKey\s+Rating\s+Drivers)",
            p1_text,
            re.I | re.S,
        )
        if drv_m:
            summary = re.sub(r"\s+", " ", drv_m.group(1)).strip()
            fields.append(
                _make_field(
                    doc,
                    "rating_drivers_summary",
                    "Key Rating Drivers Summary",
                    "risk",
                    _clean_excerpt(summary, 500),
                    summary,
                    "TEXT",
                    1,
                    "Detailed Rationale",
                    summary,
                    crop_image_path=p1_crop,
                    page_text=p1_text,
                    ocr_engine="pdfplumber",
                    is_mandatory=False,
                    criticality="NON_CRITICAL",
                )
            )
        elif p2_text and "outlook" in p2_text.lower():
            om = re.search(r"Outlook\s+(?:Stable|Positive|Negative)\s*\r?\n(.+)", p2_text, re.I)
            if om:
                fields.append(
                    _make_field(
                        doc,
                        "rating_drivers_summary",
                        "Key Rating Drivers Summary",
                        "risk",
                        _clean_excerpt(om.group(1), 500),
                        om.group(1),
                        "TEXT",
                        2,
                        "Outlook",
                        om.group(1),
                        page_text=p2_text,
                        ocr_engine="pdfplumber",
                        is_mandatory=False,
                        criticality="NON_CRITICAL",
                    )
                )

    return fields


# ---------------------------------------------------------------------------
# 7. AU Bank Internal CME Exposure PPTX Parser
# ---------------------------------------------------------------------------


def parse_cme_pptx(doc: DocumentRecord, pptx_path: Path | str) -> list[ExtractedFieldRecord]:
    """Parse AU Bank Capital Market Exposure (.pptx) tables & text boxes via python-pptx."""
    prs = Presentation(str(pptx_path))
    fields: list[ExtractedFieldRecord] = []
    seen: set[str] = set()

    for slide_idx, slide in enumerate(prs.slides, start=1):
        sec = f"Slide {slide_idx}"
        slide_texts: list[str] = []

        for shape in slide.shapes:
            if shape.has_text_frame:
                txt = re.sub(r"\s+", " ", shape.text_frame.text or "").strip()
                if txt:
                    slide_texts.append(txt)

            if shape.has_table:
                rows = [
                    [re.sub(r"\s+", " ", c.text or "").strip() for c in r.cells] for r in shape.table.rows
                ]
                if len(rows) < 2:
                    continue
                headers = [h.lower() for h in rows[0]]
                reg_col = next((i for i, h in enumerate(headers) if "regulatory" in h), None)
                int_col = next((i for i, h in enumerate(headers) if "internal" in h), None)
                util_col = next((i for i, h in enumerate(headers) if "util" in h), None)

                for data_row in rows[1:]:
                    row_blob = " ".join(data_row)
                    if not row_blob.strip() or "capital market" not in row_blob.lower():
                        continue
                    if reg_col is not None and reg_col < len(data_row) and "cme_reg_limit_pct" not in seen:
                        m = re.search(r"([\d.]+)\s*%", data_row[reg_col])
                        if m:
                            seen.add("cme_reg_limit_pct")
                            fields.append(
                                _make_field(
                                    doc,
                                    "cme_reg_limit_pct",
                                    "CME Regulatory Limit (% of Net Worth)",
                                    "exposure",
                                    fmt_decimal(Decimal(m.group(1))),
                                    data_row[reg_col],
                                    "PCT",
                                    slide_idx,
                                    sec,
                                    row_blob,
                                    page_text=row_blob,
                                    method="table_cell",
                                    binding="1",
                                    ocr_engine="python_pptx",
                                )
                            )
                    if (
                        int_col is not None
                        and int_col < len(data_row)
                        and "cme_internal_limit_pct" not in seen
                    ):
                        m = re.search(r"([\d.]+)\s*%", data_row[int_col])
                        if m:
                            seen.add("cme_internal_limit_pct")
                            fields.append(
                                _make_field(
                                    doc,
                                    "cme_internal_limit_pct",
                                    "CME Internal Limit (% of Net Worth)",
                                    "exposure",
                                    fmt_decimal(Decimal(m.group(1))),
                                    data_row[int_col],
                                    "PCT",
                                    slide_idx,
                                    sec,
                                    row_blob,
                                    page_text=row_blob,
                                    method="table_cell",
                                    binding="1",
                                    ocr_engine="python_pptx",
                                )
                            )
                    if (
                        util_col is not None
                        and util_col < len(data_row)
                        and "cme_utilisation_pct" not in seen
                    ):
                        m = re.search(r"([\d.]+)\s*%", data_row[util_col])
                        if m:
                            seen.add("cme_utilisation_pct")
                            fields.append(
                                _make_field(
                                    doc,
                                    "cme_utilisation_pct",
                                    "CME Current Utilisation (% of Net Worth)",
                                    "exposure",
                                    fmt_decimal(Decimal(m.group(1))),
                                    data_row[util_col],
                                    "PCT",
                                    slide_idx,
                                    sec,
                                    row_blob,
                                    page_text=row_blob,
                                    method="table_cell",
                                    binding="1",
                                    ocr_engine="python_pptx",
                                )
                            )

        joined = " | ".join(slide_texts)
        if "cme_existing_exposure_cr" not in seen:
            exp_m = re.search(
                r"Exposure\s+as\s+on\s+([A-Za-z]+\s+\d{1,2},?\s+\d{4}|\d{1,2}[\s\-/][A-Za-z]+[\s\-/]\d{4})\s*(?:is|of|:)?\s*(?:₹|Rs\.?)?\s*([\d,.]+)\s*(Crore|Cr\.?)",
                joined,
                re.I,
            )
            if not exp_m:
                exp_m = re.search(r"([\d,.]+)\s*(Crore|Cr\.?)", joined, re.I)
            if exp_m:
                if exp_m.lastindex and exp_m.lastindex >= 3:
                    dt_str = _exposure_as_of(exp_m.group(1))
                    amt = parse_indian_number(exp_m.group(2))
                else:
                    dt_str = _exposure_as_of(joined)
                    amt = parse_indian_number(exp_m.group(1))
                if amt is not None:
                    seen.add("cme_existing_exposure_cr")
                    fields.append(
                        _make_field(
                            doc,
                            "cme_existing_exposure_cr",
                            "Existing Capital Market Exposure (INR Cr)",
                            "exposure",
                            fmt_decimal(amt),
                            exp_m.group(0),
                            "INR_CR",
                            slide_idx,
                            sec,
                            exp_m.group(0),
                            period=f"AS_ON_{dt_str}" if dt_str else "ISSUE",
                            ocr_engine="python_pptx",
                            page_text=joined,
                        )
                    )
                if dt_str and "cme_as_on_date" not in seen:
                    seen.add("cme_as_on_date")
                    fields.append(
                        _make_field(
                            doc,
                            "cme_as_on_date",
                            "CME Reporting As-On Date",
                            "exposure",
                            dt_str,
                            exp_m.group(0),
                            "DATE",
                            slide_idx,
                            sec,
                            exp_m.group(0),
                            ocr_engine="python_pptx",
                            page_text=joined,
                        )
                    )

        if "cme_as_on_date" not in seen:
            dt_fallback = _exposure_as_of(joined)
            if dt_fallback:
                seen.add("cme_as_on_date")
                fields.append(
                    _make_field(
                        doc,
                        "cme_as_on_date",
                        "CME Reporting As-On Date",
                        "exposure",
                        dt_fallback,
                        joined[:160],
                        "DATE",
                        slide_idx,
                        sec,
                        joined[:160],
                        ocr_engine="python_pptx",
                        page_text=joined,
                    )
                )

    return fields


# ---------------------------------------------------------------------------
# 8. Public Snapshot Parser (JSON / HTML / DOCX with GMP Caveat & 24h Staleness Gate)
# ---------------------------------------------------------------------------

GMP_NON_RELIANCE_CAVEAT = "Unofficial unregulated market indicator; non-reliance caveat applies"


class _SimpleHTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.chunks: list[str] = []

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.chunks.append(data.strip())


def parse_public_snapshot(doc: DocumentRecord, path: Path | str) -> list[ExtractedFieldRecord]:
    """Parse JSON/HTML/DOCX public market snapshot with mandatory retrieval staleness & GMP caveats."""
    src = Path(path)
    suffix = src.suffix.lower()
    fields: list[ExtractedFieldRecord] = []

    retrieved_ts = doc.retrieved_at
    raw_text = ""
    payload: dict[str, Any] = {}

    if suffix == ".json":
        raw_text = src.read_text(encoding="utf-8")
        payload = json.loads(raw_text, parse_float=Decimal)
        if retrieved_ts is None and payload.get("retrieved_at"):
            try:
                parsed_ts = datetime.fromisoformat(str(payload["retrieved_at"]).replace("Z", "+00:00"))
                if parsed_ts.tzinfo is None:
                    parsed_ts = parsed_ts.replace(tzinfo=timezone.utc)
                retrieved_ts = parsed_ts
            except ValueError:
                retrieved_ts = None
    elif suffix in {".html", ".htm"}:
        parser = _SimpleHTMLTextExtractor()
        parser.feed(src.read_text(encoding="utf-8", errors="ignore"))
        raw_text = "\n".join(parser.chunks)
    elif suffix == ".docx":
        d = docx.Document(str(src))
        raw_text = "\n".join(p.text.strip() for p in d.paragraphs if p.text.strip())
    else:
        raw_text = src.read_text(encoding="utf-8", errors="ignore")

    # Compute 24-hour staleness strictly from retrieved_at!
    is_stale = doc.is_stale
    if retrieved_ts is None:
        is_stale = True
    else:
        ts_utc = retrieved_ts if retrieved_ts.tzinfo else retrieved_ts.replace(tzinfo=timezone.utc)
        is_stale = (utc_now() - ts_utc).total_seconds() > 24.0 * 3600.0
    doc.is_stale = is_stale
    if retrieved_ts is not None:
        doc.retrieved_at = retrieved_ts

    val_status: Any = "NEEDS_REVIEW" if is_stale else "EXTRACTED"
    stale_suffix = " | STALE (>24h old — refresh before IC review)" if is_stale else ""

    def emit_market(
        key: str,
        name: str,
        val: str,
        raw_v: str,
        unit: Any,
        excerpt: str,
        *,
        is_gmp: bool = False,
        evidence_token: str | None = None,
    ) -> None:
        cav: str | None = None
        if is_gmp:
            cav = f"{GMP_NON_RELIANCE_CAVEAT}{stale_suffix}"
        elif is_stale:
            cav = "STALE_MARKET_DATA (>24h old or missing retrieved_at)"
        fields.append(
            _make_field(
                doc,
                key,
                name,
                "market",
                val,
                raw_v,
                unit,
                1,
                "Public Market Snapshot",
                excerpt,
                ocr_engine="manual",
                method="labelled_row" if payload else "regex_scoped",
                page_text=raw_text,
                binding="0.85" if payload else "0.65",
                evidence_token=evidence_token,
                validation_status=val_status,
                is_mandatory=False,
                criticality="NON_CRITICAL",
                caveat=cav,
            )
        )

    # Structured JSON keys first
    if payload:
        for jkey, fkey, fname, unit, is_gmp in [
            ("gmp_inr", "gmp_inr", "Grey Market Premium (INR)", "INR", True),
            ("gmp_pct", "gmp_pct", "Grey Market Premium (%)", "PCT", True),
            ("qib_subscription_x", "qib_subscription_x", "QIB Subscription Multiple", "X", False),
            ("nib_subscription_x", "nib_subscription_x", "NIB Subscription Multiple", "X", False),
            ("retail_subscription_x", "retail_subscription_x", "Retail Subscription Multiple", "X", False),
            ("total_subscription_x", "total_subscription_x", "Total Subscription Multiple", "X", False),
        ]:
            value = payload.get(jkey)
            if value is not None:
                d = value if isinstance(value, Decimal) else parse_indian_number(str(value))
                entry = re.finditer(rf'{re.escape(json.dumps(jkey))}\s*:\s*("(?:\\.|[^"\\])*"|[-+\d.eE]+)', raw_text)
                matches = [m for m in entry if json.loads(m[1], parse_float=Decimal) == value]
                if d is not None and d.is_finite() and len(matches) == 1:
                    emit_market(
                        fkey,
                        fname,
                        fmt_decimal(d),
                        str(value),
                        unit,
                        matches[0][0],
                        is_gmp=is_gmp,
                        evidence_token=matches[0][1],
                    )
    else:
        # Regex extraction on HTML / text / DOCX snapshots
        gmp_m = re.search(
            r"(?:GMP|Grey\s+Market\s+Premium)\s*[:=\-]?\s*(?:₹|Rs\.?)\s*([+-]?\d+(?:\.\d+)?)", raw_text, re.I
        )
        if gmp_m and parse_indian_number(gmp_m.group(1)) is not None:
            emit_market(
                "gmp_inr",
                "Grey Market Premium (INR)",
                fmt_decimal(parse_indian_number(gmp_m.group(1)) or Decimal("0")),
                gmp_m.group(0),
                "INR",
                gmp_m.group(0),
                is_gmp=True,
            )

        for key, label, pat in [
            (
                "qib_subscription_x",
                "QIB Subscription Multiple",
                r"QIB\s+Subscription\s*[:=\-]?\s*([\d.]+)\s*x",
            ),
            (
                "nib_subscription_x",
                "NIB Subscription Multiple",
                r"(?:NIB|NII)\s+Subscription\s*[:=\-]?\s*([\d.]+)\s*x",
            ),
            (
                "retail_subscription_x",
                "Retail Subscription Multiple",
                r"(?:Retail|RII)\s+Subscription\s*[:=\-]?\s*([\d.]+)\s*x",
            ),
            (
                "total_subscription_x",
                "Total Subscription Multiple",
                r"Total\s+Subscription\s*[:=\-]?\s*([\d.]+)\s*x",
            ),
        ]:
            sm = re.search(pat, raw_text, re.I)
            if sm and parse_indian_number(sm.group(1)) is not None:
                emit_market(
                    key,
                    label,
                    fmt_decimal(parse_indian_number(sm.group(1)) or Decimal("0")),
                    sm.group(0),
                    "X",
                    sm.group(0),
                    is_gmp=False,
                )

    # Always capture reference portal URLs if present (e.g. Chittorgarh / InvestorGain / NSE link docx).
    urls = sorted(set(re.findall(r"https?://[^\s\"'<>]+", raw_text)))
    if urls:
        emit_market(
            "public_portal_links",
            "Public Reference Portal URLs",
            "; ".join(urls),
            "; ".join(urls),
            "TEXT",
            "; ".join(urls),
            is_gmp=False,
        )

    return fields


# ---------------------------------------------------------------------------
# 9. Legacy Excel Hygiene Scanner (Tier 6 Format Reference ONLY — Never Factual Evidence)
# ---------------------------------------------------------------------------

_FORMULA_ERROR_TOKENS = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!")
_HR_PII_PATTERNS = re.compile(
    r"\b(?:promotion|appraisal|salary|joined\s+in\s+[a-z]+\s+\d{4}|delivers\s+high-quality\s+work|"
    r"company['’]s\s+values|performance\s+review|employee\s+id|pan\s+card|aadhaar)\b",
    re.I,
)
_EMAIL_OR_PHONE_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b|(?:\+91[\s\-]?)?[6-9]\d{9}\b")
_GENERIC_SHEET_RE = re.compile(r"^sheet\s*\d+$", re.I)


def scan_legacy_excel_hygiene(xlsx_path: Path | str) -> list[dict[str, Any]]:
    """Inspect a prior Excel working strictly for hygiene issues (#REF!, unexpected/PII sheets).

    NEVER treats legacy workbooks as primary factual evidence (Tier 6 format reference only).
    """
    path = Path(xlsx_path)
    findings: list[dict[str, Any]] = []

    wb_formulas = openpyxl.load_workbook(str(path), data_only=False)
    wb_values = openpyxl.load_workbook(str(path), data_only=True)
    try:
        for name in wb_formulas.sheetnames:
            ws_f = wb_formulas[name]
            ws_v = wb_values[name]

            # 1) Detect broken Excel formula cells (#REF!, #DIV/0!, #VALUE!, etc.)
            broken_cells: list[dict[str, str]] = []
            for row in ws_f.iter_rows():
                for cell in row:
                    raw = str(cell.value or "")
                    if any(err in raw for err in _FORMULA_ERROR_TOKENS):
                        broken_cells.append({"cell": cell.coordinate, "formula": raw[:120]})
            if broken_cells:
                sample = ", ".join(f"{c['cell']} ({c['formula']})" for c in broken_cells[:6])
                findings.append(
                    {
                        "category": "BROKEN_FORMULA",
                        "severity": "HIGH",
                        "file_name": path.name,
                        "sheet": name,
                        "count": len(broken_cells),
                        "cells": [c["cell"] for c in broken_cells],
                        "detail": f"Detected {len(broken_cells)} broken formula cell(s) in '{name}': {sample}",
                    }
                )

            # 2) Detect unexpected non-IPO scratch sheets or HR/PII leakage!
            text_cells: list[tuple[str, str]] = []
            for row in ws_v.iter_rows():
                for cell in row:
                    if cell.value is not None and isinstance(cell.value, str) and cell.value.strip():
                        text_cells.append((cell.coordinate, cell.value.strip()))

            hr_hits = [(coord, txt) for coord, txt in text_cells if _HR_PII_PATTERNS.search(txt)]
            pii_hits = [(coord, txt) for coord, txt in text_cells if _EMAIL_OR_PHONE_RE.search(txt)]

            if hr_hits:
                findings.append(
                    {
                        "category": "PII_OR_HR_LEAKAGE",
                        "severity": "CRITICAL",
                        "file_name": path.name,
                        "sheet": name,
                        "count": len(hr_hits),
                        "cells": [c for c, _ in hr_hits],
                        "detail": (
                            f"Unexpected HR/employee appraisal text found in sheet '{name}' "
                            f"(e.g. {hr_hits[0][0]}: '{_clean_excerpt(hr_hits[0][1], 100)}'). "
                            "Must be purged before institutional circulation."
                        ),
                    }
                )
            elif pii_hits:
                findings.append(
                    {
                        "category": "PII_OR_HR_LEAKAGE",
                        "severity": "HIGH",
                        "file_name": path.name,
                        "sheet": name,
                        "count": len(pii_hits),
                        "cells": [c for c, _ in pii_hits],
                        "detail": f"Personal contact/email PII detected in legacy sheet '{name}' ({len(pii_hits)} cell(s)).",
                    }
                )
            elif _GENERIC_SHEET_RE.match(name.strip()) and text_cells:
                findings.append(
                    {
                        "category": "UNEXPECTED_SCRATCH_SHEET",
                        "severity": "MEDIUM",
                        "file_name": path.name,
                        "sheet": name,
                        "count": len(text_cells),
                        "cells": [c for c, _ in text_cells[:6]],
                        "detail": (
                            f"Unlabelled scratch sheet '{name}' contains {len(text_cells)} leftover non-template text cell(s) "
                            f"(sample: '{_clean_excerpt(text_cells[0][1], 80)}')."
                        ),
                    }
                )
    finally:
        wb_formulas.close()
        wb_values.close()

    return findings
