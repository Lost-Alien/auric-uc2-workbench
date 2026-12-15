"""Lane 1 Ingestion Package: Zero-AGPL RHP TOC Router, Cached RapidOCR Cropper & Pack Parsers.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from app.ingestion.ocr_cropper import compute_sha256, ocr_pdf_pages, render_page_crop
from app.ingestion.pack_parsers import (
    GMP_NON_RELIANCE_CAVEAT,
    fmt_decimal,
    ingest_document,
    normalize_to_crores,
    parse_anchor_letter,
    parse_cme_pptx,
    parse_date_iso,
    parse_indian_number,
    parse_nse_post_anchor,
    parse_price_band_ad,
    parse_public_snapshot,
    parse_rating_rationale,
    parse_rhp,
    scan_legacy_excel_hygiene,
)
from app.ingestion.toc_router import build_rhp_chapter_index

__all__ = [
    "GMP_NON_RELIANCE_CAVEAT",
    "build_rhp_chapter_index",
    "compute_sha256",
    "fmt_decimal",
    "ingest_document",
    "normalize_to_crores",
    "ocr_pdf_pages",
    "parse_anchor_letter",
    "parse_cme_pptx",
    "parse_date_iso",
    "parse_indian_number",
    "parse_nse_post_anchor",
    "parse_price_band_ad",
    "parse_public_snapshot",
    "parse_rating_rationale",
    "parse_rhp",
    "render_page_crop",
    "scan_legacy_excel_hygiene",
]
