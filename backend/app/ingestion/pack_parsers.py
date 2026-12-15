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
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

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
    normalized = value.normalize()
    if normalized == 0:
        return "0"
    text = format(normalized, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def parse_indian_number(text: str | None, *, dash_is_zero: bool = False) -> Decimal | None:
    """Parse Indian/Western formatted numbers, accounting negatives ``(177.37)``, and currency symbols.

    Returns ``None`` for NA/blank/placeholder tokens (never fabricates zero unless ``dash_is_zero``
    is explicitly set for balance-sheet ``-`` entries).
    """
    if text is None:
        return None
    s = str(text).strip()
    if not s or "[●]" in s or "[•]" in s or "[*]" in s or "●" in s:
        return None
    low = re.sub(r"[\*\^#@]+", "", s).strip().lower()
    if low in {"-", "–", "—", "nil"}:
        return Decimal("0") if dash_is_zero else None
    if low in _NA_TOKENS:
        return None

    # Strip trailing/leading footnote markers, currency symbols, %, /-
    cleaned = re.sub(r"^(?:₹|Rs\.?|Re\.?|INR|\?)\s*", "", s, flags=re.I)
    cleaned = re.sub(r"(?:/-|%|\*+|#+|\^+|\(\d+\))+$", "", cleaned).strip()

    negative = False
    if cleaned.startswith("(") and cleaned.endswith(")"):
        negative = True
        cleaned = cleaned[1:-1].strip()
    elif cleaned.startswith(("−", "–", "-")):
        negative = True
        cleaned = cleaned[1:].strip()

    cleaned = re.sub(r"^(?:₹|Rs\.?|INR)\s*", "", cleaned, flags=re.I)
    cleaned = cleaned.replace(",", "").replace(" ", "").rstrip("%*#^")
    if not cleaned or not re.fullmatch(r"\d+(?:\.\d+)?", cleaned):
        return None
    try:
        num = Decimal(cleaned)
    except InvalidOperation:
        return None
    return -num if negative else num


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


def parse_date_iso(text: str | None) -> str | None:
    """Parse common Indian financial date formats into ISO YYYY-MM-DD."""
    if not text:
        return None
    s = re.sub(r"\s+", " ", text).strip()

    # 15-Oct-2026 or 15 Oct 2026
    m = re.search(r"\b(\d{1,2})[\s\-/]([A-Za-z]{3,9})[\s\-/,]+(\d{4})\b", s)
    if m:
        mon = _MONTHS.get(m.group(2).lower())
        if mon:
            return f"{int(m.group(3)):04d}-{mon:02d}-{int(m.group(1)):02d}"

    # October 14, 2026 or September 30, 2026
    m = re.search(r"\b([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", s)
    if m:
        mon = _MONTHS.get(m.group(1).lower())
        if mon:
            return f"{int(m.group(3)):04d}-{mon:02d}-{int(m.group(2)):02d}"

    # DD.MM.YYYY or DD/MM/YYYY or DD-MM-YYYY
    m = re.search(r"\b(\d{1,2})[./\-](\d{1,2})[./\-](\d{4})\b", s)
    if m:
        day, mon, yr = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mon <= 12 and 1 <= day <= 31:
            return f"{yr:04d}-{mon:02d}-{day:02d}"

    # YYYY-MM-DD
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", s)
    if m:
        return m.group(0)

    # Month YYYY (e.g. Sep 2026 -> end of month heuristic for exposure slides)
    m = re.search(r"\b([A-Za-z]{3,9})['’]?\s*(\d{4})\b", s)
    if m:
        mon = _MONTHS.get(m.group(1).lower())
        if mon:
            yr = int(m.group(2))
            if mon == 12:
                last_day = 31
            else:
                last_day = (datetime(yr, mon + 1, 1) - timedelta(days=1)).day
            return f"{yr:04d}-{mon:02d}-{last_day:02d}"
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


def _detect_unit_from_header(text: str) -> str:
    """Detect tabular financial unit scale from table header text."""
    low = text.lower()
    if re.search(r"(?:₹|rs\.?|inr)\s*(?:in\s*)?millions?|\(\s*in\s*₹?\s*millions?\s*\)", low):
        return "INR_MILLION"
    if re.search(r"(?:₹|rs\.?|inr)\s*(?:in\s*)?lakhs?|\(\s*in\s*₹?\s*lakhs?\s*\)", low):
        return "INR_LAKH"
    if re.search(r"(?:₹|rs\.?|inr)\s*(?:in\s*)?crores?|\(\s*in\s*₹?\s*crores?\s*\)", low):
        return "INR_CR"
    if "million" in low:
        return "INR_MILLION"
    if "lakh" in low:
        return "INR_LAKH"
    return "INR_CR"


def _find_line_bbox_pdfplumber(
    plumber_pdf: pdfplumber.PDF,
    page_number: int,
    needle: str,
) -> list[float] | None:
    """Locate normalized [x0, y0, x1, y1] for a line matching needle on a digital PDF page."""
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
    confidence: float = 0.98,
    validation_status: Any = "EXTRACTED",
    is_mandatory: bool = True,
    criticality: Any = "CRITICAL",
    caveat: str | None = None,
) -> ExtractedFieldRecord:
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
        confidence=round(max(0.0, min(1.0, float(confidence))), 4),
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
            if version_or_date == "UNKNOWN" and first_text:
                m = re.search(
                    r"(?:Dated|Date[:\s]+)\s*([A-Za-z]+\s+\d{1,2},?\s+\d{4}|\d{1,2}[\s\-/][A-Za-z]+[\s\-/]\d{4})",
                    first_text,
                    re.I,
                )
                if m:
                    version_or_date = parse_date_iso(m.group(1)) or "UNKNOWN"
                else:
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


def _parse_financial_columns(header_text: str) -> list[tuple[str, int]]:
    """Parse financial statement column order into list of (period_label, period_months).

    Handles arbitrary column orderings across Indian RHPs (stub + 3 FYs, 3 FYs only,
    ascending or descending fiscal years, 3M / 6M / 9M interim stubs).
    """
    compact = re.sub(r"\s+", " ", header_text)
    columns: list[tuple[str, int]] = []

    # Locate stub date phrases (June 30, YYYY -> Q1FY{yy+1}, Sep 30 -> H1, Dec 31 -> 9M).
    stub_matches: list[tuple[int, str, int]] = []
    for m in re.finditer(
        r"(?:ended|as\s+at|period\s+ended)\s+(June\s+30|September\s+30|December\s+31),?\s*(\d{4})",
        compact,
        re.I,
    ):
        mon_phrase = m.group(1).lower()
        yr = int(m.group(2))
        next_yy = (yr + 1) % 100
        if "june" in mon_phrase:
            label, months = f"Q1FY{next_yy:02d}", 3
        elif "september" in mon_phrase:
            label, months = f"H1FY{next_yy:02d}", 6
        else:
            label, months = f"9MFY{next_yy:02d}", 9
        stub_matches.append((m.start(), label, months))

    # Locate March 31 fiscal year headers (either "March 31, 2026 2025 2024" or repeated "March 31, 2026 ... March 31, 2025").
    fy_matches: list[tuple[int, str, int]] = []
    march_block = re.search(
        r"March\s+31,?\s*((?:20\d{2}\s*){1,4})",
        compact,
        re.I,
    )
    if march_block:
        years = re.findall(r"20\d{2}", march_block.group(1))
        if len(years) >= 2:
            for idx, yr_s in enumerate(years):
                fy_matches.append((march_block.start() + idx, f"FY{int(yr_s) % 100:02d}", 12))
    if not fy_matches:
        for m in re.finditer(r"March\s+31,?\s*(20\d{2})", compact, re.I):
            fy_matches.append((m.start(), f"FY{int(m.group(1)) % 100:02d}", 12))
    if not fy_matches:
        for m in re.finditer(r"\bFiscal\s*(20\d{2})\b|\bFY\s*(\d{2,4})\b", compact, re.I):
            raw_yr = m.group(1) or m.group(2)
            yy = int(raw_yr) % 100
            fy_matches.append((m.start(), f"FY{yy:02d}", 12))

    merged = sorted(stub_matches + fy_matches, key=lambda item: item[0])
    seen: set[str] = set()
    for _, label, months in merged:
        if label not in seen:
            seen.add(label)
            columns.append((label, months))
    return columns


def _extract_numeric_row_values(
    text: str, row_regex: re.Pattern[str], expected_cols: int
) -> tuple[list[str], str] | None:
    """Locate a row matching ``row_regex`` in multi-line text and extract its trailing numeric/dash tokens."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    num_token_re = re.compile(
        r"\(\d[\d,]*(?:\.\d+)?%?\)|[-\u2212]?\d[\d,]*(?:\.\d+)?%?|(?<!\w)-(?!\w)|NA|N\.A\.", re.I
    )

    for idx, ln in enumerate(lines):
        if not row_regex.search(ln):
            continue
        # Remove the label prefix so numbers embedded in labels like "face value of ₹ 2 each" are ignored.
        m = row_regex.search(ln)
        tail = ln[m.end() :] if m else ln
        # Strip parenthetical notes like "(face value of ₹ 2 each) (in ₹)" or "(5)" from KPI labels.
        tail = re.sub(r"\((?:face\s+value[^)]*|in\s*₹[^)]*|\d+)\)", " ", tail, flags=re.I)
        tail = re.sub(r"₹\s*million|₹\s*crore|₹\s*lakh", " ", tail, flags=re.I)
        toks = num_token_re.findall(tail)
        excerpt = ln
        # Some labels wrap onto the next line with numbers on line idx+1.
        if len(toks) < expected_cols and idx + 1 < len(lines):
            next_ln = lines[idx + 1]
            if re.fullmatch(r"(?:period|year)(?:/period|/year)?", next_ln, re.I) and idx + 2 < len(lines):
                next_ln += " " + lines[idx + 2]
                excerpt = f"{ln} {next_ln}"
            next_toks = num_token_re.findall(next_ln)
            if len(next_toks) >= expected_cols and not re.search(
                r"[A-Za-z]", re.sub(r"^(?:period|year)(?:/period|/year)?\s+", "", next_ln, flags=re.I)
            ):
                toks = next_toks
                excerpt = f"{ln} {next_ln}"
            elif len(toks) + len(next_toks) >= expected_cols and not re.search(
                r"[A-Za-z]", re.sub(r"^(?:period|year)(?:/period|/year)?\s+", "", next_ln, flags=re.I)
            ):
                toks = toks + next_toks
                excerpt = f"{ln} {next_ln}"
        if len(toks) >= expected_cols:
            return toks[-expected_cols:], excerpt
    return None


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
                if not re.match(r"^(?:\(?\d[\d,]*(?:\.\d+)?\)?|NA|N\.A\.|-)$", tok, re.I):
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
        total_pages = len(pdf)

        def cite_crop(pno: int, needle: str) -> tuple[list[float] | None, str | None]:
            bbox = _find_line_bbox_pdfplumber(plumber, pno, needle)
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
        ) -> None:
            bbox, crop_path = cite_crop(pno, needle or excerpt[:60])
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
                    confidence=0.98,
                    is_mandatory=is_mandatory,
                    criticality=criticality,
                )
            )

            fields[-1].citation.excerpt = re.sub(r"\s+", " ", excerpt).strip()

        # ---- A. Cover Pages (physical 1..3) ----
        cover_end = min(3, total_pages)
        cover_texts = {pno: _pdf_page_text(pdf, pno) for pno in range(1, cover_end + 1)}
        p1_text = cover_texts.get(1, "")
        p3_text = cover_texts.get(3, "") or p1_text
        primary_cover_pg = 3 if 3 in cover_texts and len(cover_texts[3]) > len(p1_text) else 1

        # Issuer name
        issuer_m = re.search(
            r"(?:100%\s*Book\s*Built\s*(?:Offer|Issue)|Fixed\s*Price\s*(?:Offer|Issue)|RED\s*HERRING\s*PROSPECTUS)[^\n]*\n\s*([A-Z][A-Z0-9\s&.,\-]+?(?:LIMITED|LTD\.?))\s*\n",
            p1_text,
            re.I,
        )
        if not issuer_m:
            issuer_m = re.search(
                r"OF\s+([A-Z][A-Z0-9\s&.,\-]+?LIMITED)\s*\([“\"]?OUR\s+COMPANY",
                p3_text,
                re.I,
            )
        if issuer_m:
            raw_issuer = re.sub(r"\s+", " ", issuer_m.group(1)).strip()
            norm_issuer = raw_issuer.title() if raw_issuer.isupper() else raw_issuer
            add_rhp_field(
                "issuer_name",
                "Issuer Legal Name",
                "issuer",
                norm_issuer,
                raw_issuer,
                "TEXT",
                1,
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

        # Registered Office
        reg_m = re.search(
            r"Registered\s+(?:and\s+Corporate\s+)?Office:\s*(.+?)(?=\r?\n\s*(?:Tel|Telephone|Website|E-mail|Corporate\s+Office)\b|$)",
            p3_text,
            re.I | re.S,
        )
        if reg_m:
            reg_addr = re.sub(r"\s+", " ", reg_m.group(1)).strip()
            add_rhp_field(
                "registered_office",
                "Registered Office Address",
                "issuer",
                reg_addr,
                reg_m.group(0),
                "TEXT",
                primary_cover_pg,
                "Cover Page",
                reg_m.group(0),
                needle="Registered Office",
                criticality="NON_CRITICAL",
            )

        # Promoters
        prom_m = re.search(r"OUR\s+PROMOTERS?:\s*(.+?)(?:\r?\n)", p1_text + "\n" + p3_text, re.I)
        if prom_m:
            raw_prom = re.sub(r"\s+", " ", prom_m.group(1)).strip()
            norm_prom = (
                re.sub(
                    r"\b([A-Za-z])([’'])([a-z])",
                    lambda mm: f"{mm.group(1)}{mm.group(2)}{mm.group(3).upper()}",
                    raw_prom.title().replace(" And ", " and "),
                )
                if raw_prom.isupper()
                else raw_prom
            )
            add_rhp_field(
                "promoters",
                "Promoters",
                "governance",
                norm_prom,
                raw_prom,
                "TEXT",
                1 if prom_m.group(1) in p1_text else primary_cover_pg,
                "Cover Page",
                prom_m.group(0),
                needle="OUR PROMOTERS",
            )

        no_promoter = re.search(
            r"OUR\s+COMPANY\s+IS\s+A\s+PROFESSIONALLY\s+MANAGED\s+COMPANY\s+AND\s+DOES\s+NOT\s+HAVE\s+AN\s+IDENTIFIABLE\s+PROMOTER",
            p1_text,
            re.I,
        )
        if no_promoter and not prom_m:
            add_rhp_field(
                "promoters",
                "Promoter disclosure",
                "governance",
                "NO_IDENTIFIABLE_PROMOTER",
                no_promoter.group(0),
                "TEXT",
                1,
                "Cover Page",
                no_promoter.group(0),
            )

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
                inc_m.group(0)[:240],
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
                    fv_m.group(0),
                    "INR",
                    1,
                    "Cover Page",
                    fv_m.group(0),
                    needle="face value of",
                )

        # Offer structure, Fresh Issue, OFS, Total Offer Shares, Employee Reservation
        p3_flat = re.sub(r"\s+", " ", p3_text)
        total_m = re.search(
            r"INITIAL\s+PUBLIC\s+(?:OFFER|ISSUE)\s+OF\s+UP\s+TO\s+([\d,]+)\s+EQUITY\s+SHARES",
            p3_flat,
            re.I,
        )
        fresh_m = re.search(
            r"FRESH\s+ISSUE\s+OF\s+UP\s+TO\s+([\d,]+)\s+EQUITY\s+SHARES",
            p3_flat,
            re.I,
        )
        ofs_m = re.search(
            r"(?:THROUGH\s+AN\s+|COMPRISING\s+AN?\s+)?OFFER\s+FOR\s+SALE\s*(?:\([^)]*\))?\s*OF\s+UP\s+TO\s+([\d,]+)\s+EQUITY\s+SHARES",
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
            r"FRESH\s+ISSUE\s+OF\s+(?:UP\s+TO\s+)?(?:\[\u25cf\]|[\d,]+)\s+EQUITY\s+SHARES(?:(?!OFFER\s+FOR\s+SALE).)*?AGGREGATING\s+UP\s+TO\s*(?:\u20b9|Rs\.?)\s*([\d,.]+)\s*(MILLION|CRORE|LAKH)S?",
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
        if has_fresh and re.search(r"OFFER\s+FOR\s+SALE", p3_flat, re.I):
            offer_struct = "MIXED_FRESH_AND_OFS"
        elif p1_ofs_only or (
            total_shares_dec
            and not fresh_shares_dec
            and re.search(r"THROUGH\s+AN\s+OFFER\s+FOR\s+SALE", p3_flat, re.I)
        ):
            offer_struct = "OFS_ONLY"
            fresh_shares_dec = Decimal("0")
            ofs_shares_dec = total_shares_dec
        elif fresh_shares_dec and ofs_shares_dec and fresh_shares_dec > 0 and ofs_shares_dec > 0:
            offer_struct = "MIXED_FRESH_AND_OFS"
        elif fresh_shares_dec and fresh_shares_dec > 0:
            offer_struct = "FRESH_ISSUE"
        else:
            offer_struct = "OFS_ONLY" if ofs_shares_dec else None

        add_rhp_field(
            "offer_structure",
            "Offer Structure",
            "issue",
            offer_struct,
            "Offer for Sale (Not applicable Fresh Issue)" if offer_struct == "OFS_ONLY" else offer_struct,
            "TEXT",
            3 if 3 in cover_texts else 1,
            "Cover Page - Details of Offer",
            p3_flat[: p3_flat.upper().find("RISKS IN RELATION")]
            if "RISKS IN RELATION" in p3_flat.upper()
            else p3_flat,
            needle="DETAILS OF THE OFFER",
        )
        if fresh_amount_m:
            amount = parse_indian_number(fresh_amount_m.group(1))
            if amount is not None:
                add_rhp_field(
                    "fresh_issue_cr",
                    "Fresh Issue Amount",
                    "issue",
                    fmt_decimal(normalize_to_crores(amount, fresh_amount_m.group(2))),
                    fresh_amount_m.group(1),
                    "INR_CR",
                    3 if 3 in cover_texts else 1,
                    "Cover Page - Fresh Issue",
                    fresh_amount_m.group(0),
                )
        if fresh_shares_dec is not None:
            add_rhp_field(
                "fresh_issue_shares",
                "Fresh Issue Equity Shares",
                "issue",
                fmt_decimal(fresh_shares_dec),
                "Not applicable" if fresh_shares_dec == 0 else fmt_decimal(fresh_shares_dec),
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
                "Offer for Sale (OFS) Equity Shares",
                "issue",
                fmt_decimal(ofs_shares_dec),
                ofs_m.group(1) if ofs_m else total_m.group(1),
                "SHARES",
                3 if 3 in cover_texts else 1,
                "Cover Page - Details of Offer",
                ofs_m.group(0) if ofs_m else total_m.group(0),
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
            r"RESERVATION\s+OF\s+UP\s+TO\s+([\d,]+)\s+EQUITY\s+SHARES.*?ELIGIBLE\s+EMPLOYEES",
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

        # Listing exchanges & designated exchange
        exch_m = re.search(
            r"in-principle\s+approvals?\s+from\s+(BSE\s+and\s+NSE|NSE\s+and\s+BSE|NSE\s+Emerge|BSE\s+SME|NSE|BSE)",
            p3_flat,
            re.I,
        )
        if exch_m:
            raw_ex = exch_m.group(1)
            ex_list = [e for e in ("BSE", "NSE") if e in raw_ex.upper()]
            norm_ex = ", ".join(ex_list) if ex_list else raw_ex
            add_rhp_field(
                "listing_exchanges",
                "Proposed Listing Exchanges",
                "issue",
                norm_ex,
                raw_ex,
                "TEXT",
                primary_cover_pg,
                "Cover Page - Listing",
                exch_m.group(0),
                needle="in-principle approvals",
            )
        desig_m = re.search(
            r"(NSE|BSE|National\s+Stock\s+Exchange|BSE\s+Limited)\s+shall\s+be\s+the\s+Designated\s+Stock\s+Exchange",
            p3_flat,
            re.I,
        )
        if desig_m:
            desig_raw = desig_m.group(1)
            desig_norm = "NSE" if "nse" in desig_raw.lower() or "national" in desig_raw.lower() else "BSE"
            add_rhp_field(
                "designated_exchange",
                "Designated Stock Exchange",
                "issue",
                desig_norm,
                desig_m.group(0),
                "TEXT",
                primary_cover_pg,
                "Cover Page - Listing",
                desig_m.group(0),
                needle="Designated Stock Exchange",
            )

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
                intermediary_text[intermediary_text.upper().find("BOOK RUNNING LEAD MANAGERS") :],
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
        prog_m = re.search(r"BID/OFFER\s+PROGRAMME.*", p3_flat, re.I)
        prog_blob = prog_m.group(0) if prog_m else p3_flat
        for key, label, pat in [
            (
                "anchor_date",
                "Anchor Investor Bidding Date",
                r"Anchor\s+Investor\s+Bidding\s+Date\s*[:\-]?\s*(?:[A-Za-z]+,\s*)?([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
            ),
            (
                "issue_open_date",
                "Bid / Offer Opening Date",
                r"(?:Bid\s*/\s*Offer|Issue)\s+opens?\s+on\s*[:\-]?\s*(?:[A-Za-z]+,\s*)?([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
            ),
            (
                "issue_close_date",
                "Bid / Offer Closing Date",
                r"(?:Bid\s*/\s*Offer|Issue)\s+closes?\s+on(?:\(\d+\))?\s*[:\-]?\s*(?:[A-Za-z]+,\s*)?([A-Za-z]+\s+\d{1,2},?\s+\d{4})",
            ),
        ]:
            dm = re.search(pat, prog_blob, re.I)
            if dm:
                iso = parse_date_iso(dm.group(1))
                if iso:
                    add_rhp_field(
                        key,
                        label,
                        "issue",
                        iso,
                        dm.group(1),
                        "DATE",
                        primary_cover_pg,
                        "Cover Page - Bid/Offer Programme",
                        dm.group(0),
                        needle=dm.group(1),
                    )

        # ---- B. Capital Structure & Shareholding ----
        cap_info = chapter_index.get("capital_structure")
        offer_info = chapter_index.get("the_offer")
        pre_shares_dec: Decimal | None = None
        post_shares_dec: Decimal | None = None

        if cap_info:
            cap_p1 = cap_info["physical_start"]
            cap_text = _pdf_page_text(pdf, cap_p1)
            cap_flat = re.sub(r"\s+", " ", cap_text)
            pre_m = re.search(
                r"PAID-UP\s+(?:EQUITY\s+)?SHARE\s+CAPITAL\s+BEFORE\s+THE\s+(?:OFFER|ISSUE).*?([\d,]+)\s+Equity\s+Shares",
                cap_flat,
                re.I,
            )
            post_m = re.search(
                r"PAID-UP\s+(?:EQUITY\s+)?SHARE\s+CAPITAL\s+AFTER\s+THE\s+(?:OFFER|ISSUE).*?([\d,]+)\s+Equity\s+Shares",
                cap_flat,
                re.I,
            )
            if pre_m:
                pre_shares_dec = parse_indian_number(pre_m.group(1))
                if pre_shares_dec is not None:
                    add_rhp_field(
                        "pre_issue_shares",
                        "Pre-Issue Paid-Up Equity Shares",
                        "issue",
                        fmt_decimal(pre_shares_dec),
                        pre_m.group(1),
                        "SHARES",
                        cap_p1,
                        "Capital Structure",
                        pre_m.group(0)[:200],
                        needle=pre_m.group(1),
                    )
            if post_m:
                post_shares_dec = parse_indian_number(post_m.group(1))
                if post_shares_dec is not None:
                    add_rhp_field(
                        "post_issue_shares",
                        "Post-Issue Paid-Up Equity Shares",
                        "issue",
                        fmt_decimal(post_shares_dec),
                        post_m.group(1),
                        "SHARES",
                        cap_p1,
                        "Capital Structure",
                        post_m.group(0)[:200],
                        needle="AFTER THE OFFER",
                    )

        if pre_shares_dec is None and offer_info:
            off_p1 = offer_info["physical_start"]
            off_flat = re.sub(r"\s+", " ", _pdf_page_text(pdf, off_p1))
            eq_m = re.search(
                r"Equity\s+Shares\s+outstanding\s+prior\s+to\s+and\s+after\s+the\s+Offer.*?([\d,]+)\s+Equity\s+Shares",
                off_flat,
                re.I,
            )
            if eq_m:
                val_dec = parse_indian_number(eq_m.group(1))
                if val_dec is not None:
                    pre_shares_dec = val_dec
                    post_shares_dec = val_dec
                    add_rhp_field(
                        "pre_issue_shares",
                        "Pre-Issue Paid-Up Equity Shares",
                        "issue",
                        fmt_decimal(val_dec),
                        eq_m.group(1),
                        "SHARES",
                        off_p1,
                        "The Offer",
                        eq_m.group(0),
                        needle=eq_m.group(1),
                    )
                    add_rhp_field(
                        "post_issue_shares",
                        "Post-Issue Paid-Up Equity Shares",
                        "issue",
                        fmt_decimal(val_dec),
                        eq_m.group(1),
                        "SHARES",
                        off_p1,
                        "The Offer",
                        eq_m.group(0),
                        needle=eq_m.group(1),
                    )

        # Shareholding pattern (Promoter & Promoter Group vs Public)
        if cap_info:
            for phys in range(
                cap_info["physical_start"], min(cap_info["physical_end"], cap_info["physical_start"] + 30) + 1
            ):
                txt = _pdf_page_text(pdf, phys)
                flat = re.sub(r"\s+", " ", txt)
                if "shareholding pattern" in flat.lower() and "promoters and promoter group" in flat.lower():
                    prom_sh_m = re.search(
                        r"\(A\)\s*Promoters?\s+and\s+Promoter\s+Group\s+\d+\s+([\d,]+)", flat, re.I
                    )
                    pub_sh_m = re.search(r"\(B\)\s*Public\s+\d+\s+([\d,]+)", flat, re.I)
                    emp_trust_m = re.search(
                        r"\(C2\)\s*Shares\s+held\s+by\s+Employee\s+Trusts?\s+\d+\s+([\d,]+)", flat, re.I
                    )
                    prom_pre = parse_indian_number(prom_sh_m.group(1)) if prom_sh_m else None
                    pub_b = parse_indian_number(pub_sh_m.group(1)) if pub_sh_m else None
                    emp_c2 = parse_indian_number(emp_trust_m.group(1)) if emp_trust_m else Decimal("0")
                    if prom_pre is not None:
                        add_rhp_field(
                            "promoter_shares_pre",
                            "Promoter & Promoter Group Pre-Issue Shares",
                            "governance",
                            fmt_decimal(prom_pre),
                            prom_sh_m.group(1),
                            "SHARES",
                            phys,
                            "Capital Structure - Shareholding Pattern",
                            prom_sh_m.group(0),
                            needle="Promoters and Promoter Group",
                        )
                        # Compute non-promoter (Public + Employee Trust) pre-issue shares cleanly.
                        pub_pre = (
                            (pre_shares_dec - prom_pre)
                            if pre_shares_dec is not None
                            else ((pub_b + (emp_c2 or Decimal("0"))) if pub_b is not None else None)
                        )
                        if pub_pre is not None:
                            add_rhp_field(
                                "public_shares_pre",
                                "Public & Non-Promoter Pre-Issue Shares",
                                "governance",
                                fmt_decimal(pub_pre),
                                f"Public {pub_sh_m.group(1) if pub_sh_m else fmt_decimal(pub_pre)} + Non-Promoter",
                                "SHARES",
                                phys,
                                "Capital Structure - Shareholding Pattern",
                                f"(B) Public + (C2) Employee Trust = {fmt_decimal(pub_pre)} shares",
                                needle="Public",
                            )

                        # Determine Promoter & Promoter Group OFS shares sold from Cover Page 3 verbatim disclosure!
                        prom_ofs_total = Decimal("0")
                        # Promoter selling shareholders block: "... UP TO X ... (COLLECTIVELY REFERRED TO AS THE 'PROMOTER SELLING SHAREHOLDERS')"
                        prom_ofs_block = re.search(
                            r"OFFER\s+FOR\s+SALE.*?PROMOTER\s+SELLING\s+SHAREHOLDERS?[”\"]?\)",
                            p3_flat,
                            re.I,
                        )
                        if prom_ofs_block:
                            for sm in re.finditer(
                                r"UP\s+TO\s+([\d,]+)\s+EQUITY\s+SHARES", prom_ofs_block.group(0), re.I
                            ):
                                d = parse_indian_number(sm.group(1))
                                if d is not None:
                                    prom_ofs_total += d
                        # Promoter Group selling shareholder(s) right after Promoter Selling Shareholders.
                        pg_ofs_block = re.search(
                            r"PROMOTER\s+SELLING\s+SHAREHOLDERS?[”\"]?\).*?PROMOTER\s+GROUP\s+SELLING\s+SHAREHOLDERS?[”\"]?\)",
                            p3_flat,
                            re.I,
                        )
                        if pg_ofs_block:
                            for sm in re.finditer(
                                r"UP\s+TO\s+([\d,]+)\s+EQUITY\s+SHARES", pg_ofs_block.group(0), re.I
                            ):
                                d = parse_indian_number(sm.group(1))
                                if d is not None:
                                    prom_ofs_total += d

                        prom_post = prom_pre - prom_ofs_total
                        add_rhp_field(
                            "promoter_shares_post",
                            "Promoter & Promoter Group Post-Issue Shares",
                            "governance",
                            fmt_decimal(prom_post),
                            f"{fmt_decimal(prom_pre)} - {fmt_decimal(prom_ofs_total)} (Promoter/Group OFS)",
                            "SHARES",
                            phys,
                            "Capital Structure - Shareholding Pattern",
                            f"Pre-Offer Promoter & Group ({fmt_decimal(prom_pre)}) less Promoter & Group OFS ({fmt_decimal(prom_ofs_total)}) = {fmt_decimal(prom_post)}",
                            needle="Promoters and Promoter Group",
                        )
                        if post_shares_dec is not None:
                            pub_post = post_shares_dec - prom_post
                            add_rhp_field(
                                "public_shares_post",
                                "Public & Non-Promoter Post-Issue Shares",
                                "governance",
                                fmt_decimal(pub_post),
                                f"{fmt_decimal(post_shares_dec)} - {fmt_decimal(prom_post)}",
                                "SHARES",
                                phys,
                                "Capital Structure - Shareholding Pattern",
                                f"Post-Offer Total ({fmt_decimal(post_shares_dec)}) less Promoter & Group Post ({fmt_decimal(prom_post)}) = {fmt_decimal(pub_post)}",
                                needle="Public",
                            )
                    break

        # ---- C. Objects of the Offer ----
        obj_info = chapter_index.get("objects_of_offer")
        if obj_info:
            obj_p1 = obj_info["physical_start"]
            obj_txt = _pdf_page_text(pdf, obj_p1)
            obj_lines = [
                ln.strip()
                for ln in obj_txt.splitlines()
                if ln.strip() and not re.fullmatch(r"\d{1,4}", ln.strip())
            ]
            body = " ".join(obj_lines)
            body = re.sub(r"^OBJECTS\s+OF\s+THE\s+(?:OFFER|ISSUE)\s*", "", body, flags=re.I)
            sentences = re.split(r"(?<=[.!?])\s+", body)
            summary_obj = " ".join(sentences[:2]).strip()
            if (
                "will not receive any proceeds" in body.lower()
                and "will not receive any proceeds" not in summary_obj.lower()
            ):
                no_proc_m = re.search(
                    r"Our\s+Company\s+will\s+not\s+receive\s+any\s+proceeds[^.]+\.", body, re.I
                )
                if no_proc_m:
                    summary_obj = f"{no_proc_m.group(0)} {summary_obj}"
            add_rhp_field(
                "objects_of_issue",
                "Objects of the Offer / Utilisation of Proceeds",
                "objects",
                _clean_excerpt(summary_obj, 500),
                _clean_excerpt(summary_obj, 500),
                "TEXT",
                obj_p1,
                "Objects of the Offer",
                body,
                needle="The objects of the Offer",
            )

        # ---- D. Summary Restated Financials (Balance Sheet, P&L, Cash Flow) ----
        fin_info = chapter_index.get("summary_financials") or chapter_index.get("restated_financials")
        latest_fy_suffix = "fy26"  # Dynamically overwritten by actual latest FY column in the RHP!
        latest_fy_label = "FY26"
        bs_cols: list[tuple[str, int]] = []
        pl_cols: list[tuple[str, int]] = []
        lt_borrow_fy_latest: Decimal | None = None
        st_borrow_fy_latest: Decimal | None = None
        debt_page: int | None = None
        debt_excerpt = ""
        cash_from_cf_found = False

        if fin_info:
            fin_start = fin_info["physical_start"]
            fin_end = min(fin_info["physical_end"], fin_start + 12)
            for phys in range(fin_start, fin_end + 1):
                txt = _pdf_page_text(pdf, phys)
                low = txt.lower()
                src_unit = _detect_unit_from_header(txt[:600])

                # 1) Restated Statement of Profit and Loss
                if "profit and loss" in low and any(
                    label in low for label in ("revenue from operations", "total income")
                ):
                    pl_cols = _parse_financial_columns(txt[:650])
                    full_fys = [lbl for lbl, mths in pl_cols if mths == 12]
                    if full_fys:
                        latest_fy_label = sorted(full_fys, key=lambda x: int(x[2:]))[-1]
                        latest_fy_suffix = latest_fy_label.lower()

                    if pl_cols:
                        # Revenue from Operations
                        rev_res = None
                        for revenue_label in (
                            r"^Total\s+revenue\s+from\s+operations\b",
                            r"^Revenue\s+from\s+operations\b",
                            r"^Total\s+income\b",
                        ):
                            rev_res = _extract_numeric_row_values(
                                txt, re.compile(revenue_label, re.I), len(pl_cols)
                            )
                            if rev_res:
                                break
                        if rev_res:
                            toks, ex = rev_res
                            for (lbl, mths), tok in zip(pl_cols, toks):
                                dec = parse_indian_number(tok)
                                if dec is None:
                                    continue
                                cr_val = fmt_decimal(normalize_to_crores(dec, src_unit))
                                fkey = f"revenue_{lbl.lower()}"
                                if mths < 12 and lbl == max(
                                    (p for p, n in pl_cols if n < 12), key=lambda p: int(p[-2:])
                                ):
                                    fkey = "revenue_stub"
                                add_rhp_field(
                                    fkey,
                                    f"Revenue from Operations ({lbl})",
                                    "financial",
                                    cr_val,
                                    f"{tok} ({src_unit})",
                                    "INR_CR",
                                    phys,
                                    "Summary Restated P&L",
                                    ex,
                                    needle="Revenue from Operations",
                                    period=lbl,
                                    period_months=mths,
                                )

                        # Restated Profit for the year/period, net of Tax (PAT)
                        pat_res = _extract_numeric_row_values(
                            txt,
                            re.compile(
                                r"(?:Restated\s+)?Profit(?:\s*/\s*\(Loss\))?\s+for\s+the\s+(?:year|period)(?:\s*/\s*(?:year|period))?[^0-9(]*",
                                re.I,
                            ),
                            len(pl_cols),
                        )
                        if pat_res:
                            toks, ex = pat_res
                            for (lbl, mths), tok in zip(pl_cols, toks):
                                dec = parse_indian_number(tok)
                                if dec is None:
                                    continue
                                cr_val = fmt_decimal(normalize_to_crores(dec, src_unit))
                                fkey = f"pat_{lbl.lower()}"
                                if mths < 12 and lbl == max(
                                    (p for p, n in pl_cols if n < 12), key=lambda p: int(p[-2:])
                                ):
                                    fkey = "pat_stub"
                                add_rhp_field(
                                    fkey,
                                    f"Restated PAT ({lbl})",
                                    "financial",
                                    cr_val,
                                    f"{tok} ({src_unit})",
                                    "INR_CR",
                                    phys,
                                    "Summary Restated P&L",
                                    ex,
                                    needle="Restated Profit",
                                    period=lbl,
                                    period_months=mths,
                                )

                        # Diluted EPS (latest full FY)
                        eps_res = _extract_numeric_row_values(
                            txt,
                            re.compile(r"Diluted\s+earnings?\s+per\s+(?:equity\s+)?share[^0-9(]*", re.I),
                            len(pl_cols),
                        )
                        if eps_res:
                            toks, ex = eps_res
                            for (lbl, mths), tok in zip(pl_cols, toks):
                                if lbl == latest_fy_label:
                                    dec = parse_indian_number(tok)
                                    if dec is not None:
                                        add_rhp_field(
                                            f"diluted_eps_{latest_fy_suffix}",
                                            f"Diluted EPS ({latest_fy_label})",
                                            "valuation",
                                            fmt_decimal(dec),
                                            tok,
                                            "INR",
                                            phys,
                                            "Summary Restated P&L",
                                            ex,
                                            needle="Diluted earnings per share",
                                            period=latest_fy_label,
                                            period_months=12,
                                        )

                # 2) Restated Balance Sheet (Assets & Liabilities)
                if (
                    "assets and liabilities" in low
                    or ("total equity" in low and "borrowings" in low)
                    or "net worth" in low
                ):
                    bs_cols = _parse_financial_columns(txt[:650]) or pl_cols
                    if bs_cols:
                        full_fys = [lbl for lbl, mths in bs_cols if mths == 12]
                        if full_fys:
                            latest_fy_label = sorted(full_fys, key=lambda x: int(x[2:]))[-1]
                            latest_fy_suffix = latest_fy_label.lower()

                        # Total Equity -> Net Worth
                        nw_res = _extract_numeric_row_values(
                            txt, re.compile(r"^(?:Total\s+Equity|Net\s+Worth)\b", re.I), len(bs_cols)
                        )
                        if nw_res:
                            toks, ex = nw_res
                            for (lbl, _), tok in zip(bs_cols, toks):
                                if lbl == latest_fy_label:
                                    dec = parse_indian_number(tok)
                                    if dec is not None:
                                        add_rhp_field(
                                            f"net_worth_{latest_fy_suffix}",
                                            f"Net Worth / Total Equity ({latest_fy_label})",
                                            "financial",
                                            fmt_decimal(normalize_to_crores(dec, src_unit)),
                                            f"{tok} ({src_unit})",
                                            "INR_CR",
                                            phys,
                                            "Summary Restated Balance Sheet",
                                            ex,
                                            needle="Total Equity",
                                            period=latest_fy_label,
                                            period_months=12,
                                        )

                        # Long-Term & Short-Term Borrowings -> Total Debt
                        lt_res = _extract_numeric_row_values(
                            txt,
                            re.compile(r"Long\s*Term\s+Borrowings|Non-?Current\s+Borrowings", re.I),
                            len(bs_cols),
                        )
                        st_res = _extract_numeric_row_values(
                            txt,
                            re.compile(r"Short\s*Term\s+Borrowings|Current\s+Borrowings", re.I),
                            len(bs_cols),
                        )
                        if lt_res:
                            for (lbl, _), tok in zip(bs_cols, lt_res[0]):
                                if lbl == latest_fy_label:
                                    lt_borrow_fy_latest = parse_indian_number(tok, dash_is_zero=True)
                                    debt_page = phys
                                    debt_excerpt = lt_res[1]
                        if st_res:
                            for (lbl, _), tok in zip(bs_cols, st_res[0]):
                                if lbl == latest_fy_label:
                                    st_borrow_fy_latest = parse_indian_number(tok, dash_is_zero=True)
                                    debt_page = phys
                                    debt_excerpt = f"{debt_excerpt}; {st_res[1]}".strip("; ")

                        if (lt_borrow_fy_latest is not None or st_borrow_fy_latest is not None) and debt_page:
                            total_debt_src = (lt_borrow_fy_latest or Decimal("0")) + (
                                st_borrow_fy_latest or Decimal("0")
                            )
                            add_rhp_field(
                                f"total_debt_{latest_fy_suffix}",
                                f"Total Borrowings ({latest_fy_label})",
                                "financial",
                                fmt_decimal(normalize_to_crores(total_debt_src, src_unit)),
                                f"{fmt_decimal(total_debt_src)} ({src_unit})",
                                "INR_CR",
                                debt_page,
                                "Summary Restated Balance Sheet",
                                debt_excerpt,
                                needle="Short Term Borrowings",
                                period=latest_fy_label,
                                period_months=12,
                            )

                # 3) Cash & Cash Equivalents from Summary Cash Flow closing balance
                if "cash and cash equivalents at the end" in low:
                    cf_cols = _parse_financial_columns(txt[:500]) or pl_cols or bs_cols
                    cf_unit = (
                        _detect_unit_from_header(txt[:400])
                        if ("million" in low or "lakh" in low or "crore" in low)
                        else "INR_MILLION"
                    )
                    if cf_cols:
                        cf_res = _extract_numeric_row_values(
                            txt,
                            re.compile(r"Cash\s+and\s+cash\s+equivalents\s+at\s+the\s+end", re.I),
                            len(cf_cols),
                        )
                        if cf_res:
                            toks, ex = cf_res
                            for (lbl, _), tok in zip(cf_cols, toks):
                                if lbl == latest_fy_label:
                                    dec = parse_indian_number(tok)
                                    if dec is not None:
                                        add_rhp_field(
                                            f"cash_equivalents_{latest_fy_suffix}",
                                            f"Cash & Cash Equivalents ({latest_fy_label})",
                                            "financial",
                                            fmt_decimal(normalize_to_crores(dec, cf_unit)),
                                            f"{tok} ({cf_unit})",
                                            "INR_CR",
                                            phys,
                                            "Summary Restated Cash Flows",
                                            ex,
                                            needle="Cash and cash equivalents",
                                            period=latest_fy_label,
                                            period_months=12,
                                        )
                                        cash_from_cf_found = True

        # Fallback for cash_equivalents from Balance Sheet Cash + Other Bank Balances if Cash Flow summary lacked it.
        if not cash_from_cf_found and fin_info and bs_cols:
            for phys in range(
                fin_info["physical_start"], min(fin_info["physical_end"], fin_info["physical_start"] + 6) + 1
            ):
                txt = _pdf_page_text(pdf, phys)
                if "cash and bank balances" in txt.lower():
                    src_unit = _detect_unit_from_header(txt[:600])
                    c1 = _extract_numeric_row_values(
                        txt,
                        re.compile(r"Cash\s+and\s+(?:Bank\s+Balances|Cash\s+Equivalents)", re.I),
                        len(bs_cols),
                    )
                    c2 = _extract_numeric_row_values(
                        txt, re.compile(r"Other\s+Bank\s+Balances", re.I), len(bs_cols)
                    )
                    v1 = Decimal("0")
                    v2 = Decimal("0")
                    got = False
                    if c1:
                        for (lbl, _), tok in zip(bs_cols, c1[0]):
                            if lbl == latest_fy_label and parse_indian_number(tok) is not None:
                                v1 = parse_indian_number(tok) or Decimal("0")
                                got = True
                    if c2:
                        for (lbl, _), tok in zip(bs_cols, c2[0]):
                            if lbl == latest_fy_label and parse_indian_number(tok) is not None:
                                v2 = parse_indian_number(tok) or Decimal("0")
                    if got:
                        add_rhp_field(
                            f"cash_equivalents_{latest_fy_suffix}",
                            f"Cash & Bank Balances ({latest_fy_label})",
                            "financial",
                            fmt_decimal(normalize_to_crores(v1 + v2, src_unit)),
                            f"{fmt_decimal(v1 + v2)} ({src_unit})",
                            "INR_CR",
                            phys,
                            "Summary Restated Balance Sheet",
                            f"{c1[1] if c1 else ''}; {c2[1] if c2 else ''}",
                            needle="Cash and Bank Balances",
                            period=latest_fy_label,
                            period_months=12,
                        )
                    break

        # ---- E. Contingent Liabilities ----
        cl_info = chapter_index.get("contingent_liabilities")
        if cl_info:
            cl_p1 = cl_info["physical_start"]
            cl_txt = _pdf_page_text(pdf, cl_p1)
            cl_unit = _detect_unit_from_header(cl_txt[:500])
            tot_m = re.search(r"\bTotal\s+([\d,]+(?:\.\d+)?)", cl_txt, re.I)
            if tot_m:
                cl_dec = parse_indian_number(tot_m.group(1))
                if cl_dec is not None:
                    # Include GST/tax contingent disputes summary in excerpt for full reviewer visibility.
                    ex_lines = [
                        ln.strip()
                        for ln in cl_txt.splitlines()
                        if "total" in ln.lower()
                        or "bank guarantee" in ln.lower()
                        or "goods and services tax" in ln.lower()
                    ]
                    add_rhp_field(
                        f"contingent_liabilities_{latest_fy_suffix}",
                        "Contingent Liabilities (Total Disclosed)",
                        "risk",
                        fmt_decimal(normalize_to_crores(cl_dec, cl_unit)),
                        f"{tot_m.group(1)} ({cl_unit})",
                        "INR_CR",
                        cl_p1,
                        "Summary of Contingent Liabilities",
                        " | ".join(ex_lines[:4]) or tot_m.group(0),
                        needle="Bank Guarantee",
                        period=latest_fy_label,
                        is_mandatory=False,
                        criticality="NON_CRITICAL",
                    )

        # ---- F. Basis for Offer Price (RoNW, Weighted Avg RoNW, NAV, EBITDA KPIs, Listed Peers) ----
        basis_info = chapter_index.get("basis_for_offer_price")
        if basis_info:
            b_start = basis_info["physical_start"]
            b_end = min(basis_info["physical_end"], b_start + 16)

            # 1) Listed Industry Peers via coordinate-aligned column binding!
            peers, issuer_peer_meta = _parse_peer_table_from_basis(plumber, b_start, b_end)

            ronw_found = False
            wavg_ronw_found = False
            nav_found = False
            ebitda_found = False

            for phys in range(b_start, b_end + 1):
                txt = _pdf_page_text(pdf, phys)
                low = txt.lower()

                # RoNW table
                if "return on net worth" in low and not wavg_ronw_found:
                    ronw_block_m = re.search(r"Return\s+on\s+Net\s+Worth.*?(?:Notes?:|$)", txt, re.I | re.S)
                    if ronw_block_m:
                        rb = ronw_block_m.group(0)
                        fy_yr_full = f"20{latest_fy_label[2:]}"
                        r_fy_m = re.search(rf"March\s+31,\s*{fy_yr_full}\s+([\d.]+)", rb, re.I)
                        if r_fy_m and not ronw_found:
                            d = parse_indian_number(r_fy_m.group(1))
                            if d is not None:
                                add_rhp_field(
                                    f"ronw_{latest_fy_suffix}",
                                    f"Return on Net Worth ({latest_fy_label})",
                                    "valuation",
                                    fmt_decimal(d),
                                    f"{r_fy_m.group(1)}%",
                                    "PCT",
                                    phys,
                                    "Basis for Offer Price - RoNW",
                                    r_fy_m.group(0),
                                    needle=f"March 31, {fy_yr_full}",
                                    period=latest_fy_label,
                                    period_months=12,
                                )
                                ronw_found = True
                        wa_m = re.search(r"Weighted\s+Average\s+([\d.]+)", rb, re.I)
                        if wa_m:
                            d = parse_indian_number(wa_m.group(1))
                            if d is not None:
                                add_rhp_field(
                                    "weighted_avg_ronw_3yr",
                                    "Weighted Average RoNW (3 Years)",
                                    "valuation",
                                    fmt_decimal(d),
                                    f"{wa_m.group(1)}%",
                                    "PCT",
                                    phys,
                                    "Basis for Offer Price - RoNW",
                                    wa_m.group(0),
                                    needle="Weighted Average",
                                    period="3YR_WEIGHTED",
                                )
                                wavg_ronw_found = True

                # KPI Table -> EBITDA across FYs + stub
                if (
                    not ebitda_found
                    and "key performance indicators" in low
                    and "ebitda" in low
                    and "revenue from operations" in low
                ):
                    kpi_cols = _parse_financial_columns(txt[:900])
                    if kpi_cols:
                        eb_res = _extract_numeric_row_values(
                            txt,
                            re.compile(r"\bEBITDA\s*(?:\(\d+\))?", re.I),
                            len(kpi_cols),
                        )
                        if eb_res:
                            toks, ex = eb_res
                            kpi_unit = (
                                _detect_unit_from_header(ex)
                                if ("million" in ex.lower() or "lakh" in ex.lower() or "crore" in ex.lower())
                                else "INR_MILLION"
                            )
                            for (lbl, mths), tok in zip(kpi_cols, toks):
                                dec = parse_indian_number(tok)
                                if dec is None:
                                    continue
                                fkey = "ebitda_stub" if mths < 12 else f"ebitda_{lbl.lower()}"
                                add_rhp_field(
                                    fkey,
                                    f"EBITDA ({lbl})",
                                    "financial",
                                    fmt_decimal(normalize_to_crores(dec, kpi_unit)),
                                    f"{tok} ({kpi_unit})",
                                    "INR_CR",
                                    phys,
                                    "Basis for Offer Price - KPIs",
                                    ex,
                                    needle="EBITDA",
                                    period=lbl,
                                    period_months=mths,
                                )
                            ebitda_found = True

            # NAV per share from issuer row in Peer Comparison table (verified against Basis for Offer Price).
            if issuer_peer_meta.get("nav_per_share") and not nav_found:
                add_rhp_field(
                    f"nav_per_share_{latest_fy_suffix}",
                    f"Net Asset Value (NAV) per Share ({latest_fy_label})",
                    "valuation",
                    issuer_peer_meta["nav_per_share"],
                    issuer_peer_meta["nav_per_share"],
                    "INR",
                    issuer_peer_meta["page_number"],
                    "Basis for Offer Price - Peer Comparison",
                    issuer_peer_meta["excerpt"],
                    needle="Our Company",
                    period=latest_fy_label,
                    period_months=12,
                )
                nav_found = True
            if not ronw_found and issuer_peer_meta.get("ronw_pct"):
                add_rhp_field(
                    f"ronw_{latest_fy_suffix}",
                    f"Return on Net Worth ({latest_fy_label})",
                    "valuation",
                    issuer_peer_meta["ronw_pct"],
                    issuer_peer_meta["ronw_pct"],
                    "PCT",
                    issuer_peer_meta["page_number"],
                    "Basis for Offer Price - Peer Comparison",
                    issuer_peer_meta["excerpt"],
                    needle="Our Company",
                    period=latest_fy_label,
                    period_months=12,
                )

        # ---- G. Business Overview (Our Business) ----
        biz_info = chapter_index.get("our_business")
        if biz_info:
            for phys in range(
                biz_info["physical_start"], min(biz_info["physical_end"], biz_info["physical_start"] + 3) + 1
            ):
                txt = _pdf_page_text(pdf, phys)
                ov_m = re.search(r"\bOverview\b\s*\r?\n(.+)", txt, re.I | re.S)
                if ov_m:
                    paras = [
                        p.strip() for p in re.split(r"\r?\n\s*\r?\n", ov_m.group(1)) if len(p.strip()) > 60
                    ]
                    raw_ov = re.sub(r"\s+", " ", paras[0] if paras else ov_m.group(1)[:600]).strip()
                    sents = re.split(r"(?<=[.!?])\s+", raw_ov)
                    concise_ov = " ".join(sents[:3]).strip()
                    add_rhp_field(
                        "business_overview",
                        "Business Overview",
                        "issuer",
                        _clean_excerpt(concise_ov, 520),
                        _clean_excerpt(concise_ov, 520),
                        "TEXT",
                        phys,
                        "Our Business - Overview",
                        concise_ov,
                        needle="Overview",
                        criticality="NON_CRITICAL",
                    )
                    break

        # ---- H. Top Risk Factors ----
        rf_info = chapter_index.get("risk_factors")
        if rf_info:
            rf_snippets: list[str] = []
            rf_page = rf_info["physical_start"]
            for phys in range(
                rf_info["physical_start"], min(rf_info["physical_end"], rf_info["physical_start"] + 5) + 1
            ):
                if rf_snippets and phys != rf_page:
                    break  # One citation cannot support risk headings from other physical pages.
                txt = _pdf_page_text(pdf, phys)
                # Numbered risk headings: "1. Our business..." / "2. ..."
                for m in re.finditer(r"(?:^|\n)\s*([1-5])\.\s+([A-Z][^\n]{25,220}(?:\n[^\n]{10,160})?)", txt):
                    num_idx = int(m.group(1))
                    if len(rf_snippets) + 1 == num_idx:
                        if num_idx == 1:
                            rf_page = phys
                        clean_rf = re.sub(r"\s+", " ", m.group(2)).strip()
                        first_sent = re.split(r"(?<=[.!?])\s+", clean_rf)[0]
                        rf_snippets.append(f"{num_idx}. {first_sent}")
                if len(rf_snippets) >= 5:
                    break
            if rf_snippets:
                joined_risks = " | ".join(rf_snippets)
                add_rhp_field(
                    "top_risks",
                    "Top Disclosed Risk Factors",
                    "risk",
                    _clean_excerpt(joined_risks, 650),
                    _clean_excerpt(joined_risks, 650),
                    "TEXT",
                    rf_page,
                    "Risk Factors",
                    _pdf_page_text(pdf, rf_page),
                    needle=rf_snippets[0][:40],
                    criticality="NON_CRITICAL",
                )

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
                confidence=float(line["confidence"]),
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
                            main_total_excerpt = f"TOTAL: {c2} shares ({c3}) = ₹{c5}"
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
                    fmt_decimal(main_total_inr),
                    "INR",
                    main_total_page,
                    "Anchor Allocation Table - Total",
                    main_total_excerpt,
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
                    fmt_decimal(main_total_shares),
                    "SHARES",
                    main_total_page,
                    "Anchor Allocation Table - Total",
                    main_total_excerpt,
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
                    f"Agency: {agency}",
                    crop_image_path=p1_crop,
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
                                    f"{rows[0][reg_col]}: {data_row[reg_col]}",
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
                                    f"{rows[0][int_col]}: {data_row[int_col]}",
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
                                    f"{rows[0][util_col]}: {data_row[util_col]}",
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
                    dt_str = parse_date_iso(exp_m.group(1))
                    amt = parse_indian_number(exp_m.group(2))
                else:
                    dt_str = parse_date_iso(joined)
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
                        )
                    )

        if "cme_as_on_date" not in seen:
            dt_fallback = parse_date_iso(joined)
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
        payload = json.loads(src.read_text(encoding="utf-8"))
        if retrieved_ts is None and payload.get("retrieved_at"):
            try:
                parsed_ts = datetime.fromisoformat(str(payload["retrieved_at"]).replace("Z", "+00:00"))
                if parsed_ts.tzinfo is None:
                    parsed_ts = parsed_ts.replace(tzinfo=timezone.utc)
                retrieved_ts = parsed_ts
            except ValueError:
                retrieved_ts = None
        raw_text = json.dumps(payload, ensure_ascii=False)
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
                confidence=0.90 if not is_stale else 0.70,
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
            if payload.get(jkey) is not None:
                d = parse_indian_number(str(payload[jkey]))
                if d is not None:
                    emit_market(
                        fkey,
                        fname,
                        fmt_decimal(d),
                        str(payload[jkey]),
                        unit,
                        f"{jkey}={payload[jkey]}",
                        is_gmp=is_gmp,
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
