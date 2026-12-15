"""Lane 1 Ingestion, OCR & Extraction Unit + Official Pack Integration Tests.

Covers:
  - Zero-AGPL static hygiene check (no PyMuPDF / fitz imports anywhere)
  - Exact Decimal Indian number & unit normalization (million/lakh/INR -> INR_CR)
  - RHP TOC routing & printed-to-physical page offset calibration + regex fallback
  - Public snapshot 24-hour staleness gate & mandatory GMP non-reliance caveat
  - Legacy Excel hygiene scanner (#REF! broken formulas + HR/PII sheet leakage)
  - SQLite SHA-256 OCR cache short-circuit & low-confidence triage preservation
  - 10-section IC Note drafting with Mainboard/SME/OFS adaptation & confidentiality guard
  - End-to-end integration test on AU Bank's official Tonbo Imaging India Limited pack
    (auto-skipped cleanly on checkouts without the organiser pack).

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import json
import os
import time
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import openpyxl
import pytest

from app.contracts.schemas import (
    DealSummary,
    DocumentRecord,
    utc_now,
)
from app.extraction.pipeline import draft_ic_sections, ingest_official_tonbo_pack
from app.ingestion.ocr_cropper import compute_sha256, ocr_pdf_pages
from app.ingestion.pack_parsers import (
    GMP_NON_RELIANCE_CAVEAT,
    fmt_decimal,
    normalize_to_crores,
    parse_indian_number,
    parse_public_snapshot,
    scan_legacy_excel_hygiene,
)
from app.ingestion.toc_router import build_rhp_chapter_index
from app.llm.provider import OpenAICompatProvider
from app.storage.db import AuricStore

OFFICIAL_PACK = Path(
    os.getenv("AURIC_OFFICIAL_PACK_DIR")
    or str(
        Path(__file__).resolve().parents[2]
        / "Resources_by_AUbank"
        / "Hackathon Final (1)02e060b"
        / "Hackathon Final"
        / "usecase 2_IPO Working Note"
    )
)


def _write_minimal_text_pdf(out_path: Path, pages_text: list[str]) -> Path:
    """Create a valid multi-page ASCII text PDF with pure Python (zero AGPL dependencies)."""

    def _pdf_escape(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    objects: list[bytes] = []
    # Obj 1: Catalog, Obj 2: Pages, Obj 3: Helvetica Font
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    page_obj_ids = [4 + i * 2 for i in range(len(pages_text))]
    kids = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages_text)} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    for i, text in enumerate(pages_text):
        page_id = 4 + i * 2
        content_id = page_id + 1
        lines = text.splitlines()
        stream_parts = ["BT", "/F1 11 Tf", "50 760 Td", "14 TL"]
        for ln in lines:
            stream_parts.append(f"({_pdf_escape(ln)}) Tj T*")
        stream_parts.append("ET")
        stream_bytes = "\n".join(stream_parts).encode("latin-1", errors="ignore")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>".encode("ascii")
        )
        objects.append(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii") + stream_bytes + b"\nendstream"
        )

    buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj_num, body in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{obj_num} 0 obj\n".encode("ascii"))
        buf.extend(body)
        buf.extend(b"\nendobj\n")

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    out_path.write_bytes(bytes(buf))
    return out_path


# ---------------------------------------------------------------------------
# Pure Unit Tests (Always Pass in Clean CI)
# ---------------------------------------------------------------------------


def test_zero_agpl_no_fitz_imports() -> None:
    backend_app = Path(__file__).resolve().parents[1] / "app"
    for subdir in ("ingestion", "extraction"):
        for py_file in (backend_app / subdir).rglob("*.py"):
            src = py_file.read_text(encoding="utf-8")
            assert "import fitz" not in src, f"AGPL PyMuPDF import detected in {py_file}"
            assert "from fitz" not in src, f"AGPL PyMuPDF import detected in {py_file}"
            assert "pymupdf" not in src.lower(), f"AGPL PyMuPDF reference detected in {py_file}"


def test_exact_decimal_indian_number_and_crore_normalization() -> None:
    assert parse_indian_number("36,48,013") == Decimal("3648013")
    assert parse_indian_number("12,174,046") == Decimal("12174046")
    assert parse_indian_number("(177.37)") == Decimal("-177.37")
    assert parse_indian_number("₹508.80") == Decimal("508.80")
    assert parse_indian_number("NA") is None
    assert parse_indian_number("[●]") is None
    assert parse_indian_number("-") is None
    assert parse_indian_number("-", dash_is_zero=True) == Decimal("0")

    # 1 Cr = 10 million = 100 lakh = 10,000,000 INR (exact Decimal, zero float drift!)
    assert fmt_decimal(normalize_to_crores(Decimal("508.80"), "INR_MILLION")) == "50.88"
    assert fmt_decimal(normalize_to_crores(Decimal("-177.37"), "INR_MILLION")) == "-17.737"
    assert fmt_decimal(normalize_to_crores(Decimal("3626.48"), "INR_MILLION")) == "362.648"
    assert fmt_decimal(normalize_to_crores(Decimal("1525"), "INR_LAKH")) == "15.25"
    assert fmt_decimal(normalize_to_crores(Decimal("2553609100"), "INR")) == "255.36091"
    assert fmt_decimal(Decimal("10000")) == "10000"  # No scientific notation "1E+4"


def test_toc_router_printed_offset_and_header_fallback(tmp_path: Path) -> None:
    # 1) Printed TOC with 2 cover pages + TOC page => offset = 3 (printed p.1 == physical p.4)
    pages_with_toc = [
        "RED HERRING PROSPECTUS\nSYNTHETIC SME ISSUER LIMITED",
        "(This page is intentionally left blank)",
        (
            "TABLE OF CONTENTS\n"
            "SECTION I - GENERAL ........................................... 1\n"
            "SECTION II - RISK FACTORS ..................................... 2\n"
            "CAPITAL STRUCTURE ............................................. 3\n"
            "OBJECTS OF THE ISSUE .......................................... 4\n"
            "BASIS FOR ISSUE PRICE ......................................... 5\n"
            "RESTATED FINANCIAL INFORMATION ................................ 6\n"
        ),
        "1\nSECTION I - GENERAL\nDEFINITIONS AND ABBREVIATIONS",
        "2\nSECTION II - RISK FACTORS\n1. Key business risks.",
        "3\nCAPITAL STRUCTURE\nPaid up share capital.",
        "4\nOBJECTS OF THE ISSUE\nWorking capital requirements.",
        "5\nBASIS FOR ISSUE PRICE\nQuantitative factors.",
        "6\nRESTATED FINANCIAL INFORMATION\nSummary P&L.",
    ]
    pdf_toc = _write_minimal_text_pdf(tmp_path / "synthetic_with_toc.pdf", pages_with_toc)
    idx = build_rhp_chapter_index(pdf_toc)
    assert idx["cover"]["physical_start"] == 1
    assert idx["risk_factors"]["physical_start"] == 5
    assert idx["risk_factors"]["offset"] == 3
    assert idx["capital_structure"]["physical_start"] == 6
    assert idx["objects_of_offer"]["physical_start"] == 7
    assert idx["basis_for_offer_price"]["physical_start"] == 8
    assert idx["restated_financials"]["physical_start"] == 9

    # 2) Header regex fallback when TOC is absent (e.g. unseen SME prospectus)
    pages_no_toc = [
        "SME DRAFT PROSPECTUS\nNO BOOKMARKS NO TOC",
        "RISK FACTORS\n1. SME liquidity risk.",
        "CAPITAL STRUCTURE\nShareholding details.",
        "OBJECTS OF THE ISSUE\nCapex plan.",
        "BASIS FOR ISSUE PRICE\nPeer metrics.",
        "RESTATED FINANCIAL STATEMENTS\nBalance sheet.",
    ]
    pdf_no_toc = _write_minimal_text_pdf(tmp_path / "synthetic_no_toc.pdf", pages_no_toc)
    idx_fb = build_rhp_chapter_index(pdf_no_toc)
    assert idx_fb["risk_factors"]["method"] == "header_regex_fallback"
    assert idx_fb["risk_factors"]["physical_start"] == 2
    assert idx_fb["capital_structure"]["physical_start"] == 3
    assert idx_fb["objects_of_offer"]["physical_start"] == 4
    assert idx_fb["basis_for_offer_price"]["physical_start"] == 5
    assert idx_fb["restated_financials"]["physical_start"] == 6


def test_parse_public_snapshot_staleness_and_gmp_caveat(tmp_path: Path) -> None:
    snap_json = tmp_path / "snapshot.json"
    stale_time = utc_now() - timedelta(hours=36)
    snap_json.write_text(
        json.dumps(
            {
                "retrieved_at": stale_time.isoformat(),
                "gmp_inr": "85",
                "qib_subscription_x": "14.25",
            }
        ),
        encoding="utf-8",
    )

    doc_stale = DocumentRecord(
        deal_id="deal_test",
        file_name=snap_json.name,
        doc_type="PUBLIC_SNAPSHOT",
        source_tier=5,
        sha256=compute_sha256(snap_json),
        retrieved_at=stale_time,
    )
    fields_stale = parse_public_snapshot(doc_stale, snap_json)
    assert doc_stale.is_stale is True
    by_k = {f.field_key: f for f in fields_stale}
    assert by_k["gmp_inr"].value == "85"
    assert by_k["gmp_inr"].validation_status == "NEEDS_REVIEW"
    assert by_k["gmp_inr"].caveat is not None
    assert GMP_NON_RELIANCE_CAVEAT in by_k["gmp_inr"].caveat
    assert "STALE" in by_k["gmp_inr"].caveat
    assert by_k["qib_subscription_x"].value == "14.25"

    # Fresh snapshot (< 24h) is NOT stale, yet STILL enforces the GMP non-reliance caveat!
    fresh_time = utc_now() - timedelta(hours=2)
    doc_fresh = DocumentRecord(
        deal_id="deal_test",
        file_name=snap_json.name,
        doc_type="PUBLIC_SNAPSHOT",
        source_tier=5,
        sha256=compute_sha256(snap_json),
        retrieved_at=fresh_time,
    )
    fields_fresh = parse_public_snapshot(doc_fresh, snap_json)
    assert doc_fresh.is_stale is False
    fresh_gmp = next(f for f in fields_fresh if f.field_key == "gmp_inr")
    assert fresh_gmp.validation_status == "EXTRACTED"
    assert fresh_gmp.caveat == GMP_NON_RELIANCE_CAVEAT


def test_scan_legacy_excel_hygiene_catches_ref_and_pii_sheets(tmp_path: Path) -> None:
    xlsx_path = tmp_path / "legacy_working.xlsx"
    wb = openpyxl.Workbook()
    ws_work = wb.active
    ws_work.title = "IPO working"
    ws_work["A1"] = "Offer Price"
    ws_work["B3"] = "=+#REF!"
    ws_work["B12"] = "=+(#REF!)*95%"

    ws_hr = wb.create_sheet("Sheet3")
    ws_hr["B2"] = "He is consistently exceptional and delivers high-quality work assigned to him."
    ws_hr["B3"] = "He has Joined in Sept 2018 and Till now has got 1 Promotion in AY 21-22"

    ws_scratch = wb.create_sheet("Sheet1")
    ws_scratch["A1"] = "Zomato"
    ws_scratch["B1"] = 9375

    wb.save(xlsx_path)

    findings = scan_legacy_excel_hygiene(xlsx_path)
    cats = {f["category"] for f in findings}
    assert "BROKEN_FORMULA" in cats
    assert "PII_OR_HR_LEAKAGE" in cats
    assert "UNEXPECTED_SCRATCH_SHEET" in cats

    ref_finding = next(f for f in findings if f["category"] == "BROKEN_FORMULA")
    assert set(ref_finding["cells"]) == {"B3", "B12"}
    pii_finding = next(f for f in findings if f["category"] == "PII_OR_HR_LEAKAGE")
    assert pii_finding["sheet"] == "Sheet3"
    assert pii_finding["severity"] == "CRITICAL"


def test_ocr_cache_short_circuits_and_preserves_low_confidence(tmp_path: Path) -> None:
    pdf_path = _write_minimal_text_pdf(tmp_path / "scanned_stub.pdf", ["Page 1 text"])
    store = AuricStore(tmp_path / "cache.db")
    sha = compute_sha256(pdf_path)

    seeded_lines = [
        {
            "page_number": 1,
            "text": "PRICE BAND: 665 TO 700",
            "confidence": 0.96,
            "bbox_norm": [0.1, 0.2, 0.8, 0.25],
            "low_confidence": False,
            "vlm_refined": False,
        },
        {
            "page_number": 1,
            "text": "blurry footnote 65",
            "confidence": 0.61,
            "bbox_norm": [0.1, 0.5, 0.5, 0.53],
            "low_confidence": True,
            "vlm_refined": False,
        },
    ]
    store.set_ocr_cache(sha, "rapidocr_ppocrv4", {"pages": {"1": seeded_lines}, "page_count": 1})

    t0 = time.perf_counter()
    lines = ocr_pdf_pages(pdf_path, pages=[1], store=store)
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.5
    assert len(lines) == 2
    assert lines[0]["low_confidence"] is False
    assert lines[1]["low_confidence"] is True


def test_draft_ic_sections_adapts_sme_ofs_and_guards_confidentiality() -> None:
    deal_sme = DealSummary(
        issuer_name="Synthetic SME Tech Limited",
        symbol="SMETECH",
        segment="SME",
        offer_structure="OFS_ONLY",
        is_synthetic=True,
    )
    # Pass an external cloud provider — MUST NOT crash or egress on INTERNAL_REDACTED sections!
    cloud_provider = OpenAICompatProvider(
        base_url="https://api.openai.com/v1",
        model="gpt-4o-mini",
        api_key="dummy-never-called",
        is_local_airgapped=False,
    )
    sections = draft_ic_sections(
        deal=deal_sme,
        fields=[],
        metrics=[],
        compliance_tests=[],
        exceptions=[],
        anchor_rows=[],
        peer_rows=[],
        llm_provider=cloud_provider,
    )
    assert len(sections) == 10
    by_key = {s.section_key: s for s in sections}
    assert by_key["anchor_demand"].is_applicable is False
    assert "OFS_ONLY" in by_key["objects_of_issue"].narrative
    assert "SME Market Maker" in by_key["market_maker_liquidity"].section_name
    assert all(s.prose_numeric_verified is True for s in sections)
    assert all(s.unverified_tokens == [] for s in sections)


# ---------------------------------------------------------------------------
# Integration Tests Against Official AU Bank Tonbo Imaging India Limited Pack
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not OFFICIAL_PACK.exists(), reason="Official AU Bank UC2 pack not present in checkout")
def test_official_rhp_toc_router_fast_and_accurate() -> None:
    rhp_path = OFFICIAL_PACK / "02_Public_Input_Data" / "Tonbo imaging India limited RHP.pdf"
    t0 = time.perf_counter()
    index = build_rhp_chapter_index(rhp_path)
    elapsed = time.perf_counter() - t0

    assert elapsed < 3.0, f"RHP TOC routing took {elapsed:.2f}s (expected < 3.0s)"
    required_chapters = {
        "cover",
        "risk_factors",
        "the_offer",
        "summary_financials",
        "contingent_liabilities",
        "capital_structure",
        "objects_of_offer",
        "basis_for_offer_price",
        "our_business",
        "restated_financials",
        "offer_structure",
    }
    assert required_chapters.issubset(index.keys())
    assert index["capital_structure"]["offset"] == 5
    assert index["capital_structure"]["physical_start"] == 111
    assert index["objects_of_offer"]["physical_start"] == 139
    assert index["basis_for_offer_price"]["physical_start"] == 143
    assert index["restated_financials"]["physical_start"] == 327


@pytest.mark.skipif(not OFFICIAL_PACK.exists(), reason="Official AU Bank UC2 pack not present in checkout")
def test_official_pack_full_ingestion_and_cached_rerun(tmp_path: Path) -> None:
    store = AuricStore(tmp_path / "auric_tonbo.db")
    deal = store.create_deal(
        DealSummary(
            issuer_name="Tonbo Imaging India Limited",
            symbol="TONBO",
            segment="MAINBOARD",
            offer_structure="OFS_ONLY",
        )
    )
    crops_dir = tmp_path / "crops"

    result = ingest_official_tonbo_pack(
        deal_id=deal.deal_id,
        pack_dir=OFFICIAL_PACK,
        store=store,
        crops_dir=crops_dir,
        llm_provider=None,
    )

    documents = result["documents"]
    fields = result["fields"]
    anchor_rows = result["anchor_rows"]
    peer_rows = result["peer_rows"]
    hygiene = result["hygiene_findings"]

    assert len(documents) >= 9
    doc_ids = {d.doc_id for d in documents}

    # Index extracted field values per canonical key (sorted by highest-authority source_tier first).
    by_key: dict[str, list] = {}
    for f in sorted(fields, key=lambda x: x.source_tier):
        by_key.setdefault(f.field_key, []).append(f)

    def val(key: str) -> str | None:
        items = by_key.get(key) or []
        return items[0].value if items else None

    # Mandatory Tonbo assertions (file-driven, exact Decimal strings!)
    assert val("issuer_name") == "Tonbo Imaging India Limited"
    assert val("symbol") == "TONBO"
    assert val("cin") == "U26700KA2003PLC033043"
    assert val("offer_structure") == "OFS_ONLY"
    assert val("fresh_issue_shares") == "0"
    assert val("total_offer_shares") == "12174046"
    assert val("ofs_shares") == "12174046"
    assert val("employee_reservation_shares") == "14000"
    assert val("face_value") == "2"
    assert val("offer_price_lower") == "665"
    assert val("offer_price_upper") == "700"
    assert val("min_bid_lot_shares") == "21"
    assert val("employee_discount_inr") == "65"
    assert val("pre_issue_shares") == "57282100"
    assert val("post_issue_shares") == "57282100"
    assert val("promoter_shares_pre") == "10642300"
    assert val("promoter_shares_post") == "8342600"
    assert val("public_shares_pre") == "46639800"
    assert val("public_shares_post") == "48939500"
    assert val("brlm_names") == "JM Financial Limited, IIFL Capital Services Limited"
    assert val("registrar_name") == "KFin Technologies Limited"

    # Price Band Ad OCR metrics
    assert val("offer_size_lower_cr") == "809.483"
    assert val("offer_size_upper_cr") == "852.092"
    assert val("mcap_lower_cr") == "3809.26"
    assert val("mcap_upper_cr") == "4009.747"
    assert val("pe_upper_ad") == "78.83"
    assert val("pe_lower_ad") == "74.89"
    assert val("industry_peer_pe_avg") == "81.62"

    # Credit Rating Rationale
    assert val("credit_rating_grade") == "BBB+"
    assert val("credit_rating_outlook") == "Stable"
    assert val("short_term_rating") == "Crisil A2"
    assert val("rated_facilities_cr") == "500"

    # Internal CME PPTX
    assert Decimal(val("cme_existing_exposure_cr")) > 0
    assert val("cme_reg_limit_pct") == "40"
    assert val("cme_internal_limit_pct") == "15"
    assert Decimal("0") < Decimal(val("cme_utilisation_pct")) < Decimal("100")
    assert val("cme_as_on_date") == "2026-09-30"

    # Anchor Book (exact 43 rows, exact share sum)
    assert val("anchor_shares") == "3648013"
    assert val("anchor_price") == "700"
    assert val("anchor_total_inr") == "2553609100"
    assert val("anchor_domestic_mf_shares") == "2105565"
    assert val("anchor_domestic_mf_pct") == "57.72"
    assert val("anchor_mf_count") == "12"
    assert val("anchor_mf_scheme_count") == "25"
    assert len(anchor_rows) == 43
    assert sum(r.shares_allocated for r in anchor_rows) == 3648013

    # Restated Financials (exact INR_CR + negative 3-month stub!)
    assert val("revenue_fy24") == "428.189"
    assert val("revenue_fy25") == "469.08"
    assert val("revenue_fy26") == "362.648"
    assert val("revenue_stub") == "36.008"
    assert val("ebitda_fy26") == "104.618"
    assert val("pat_fy24") == "68.543"
    assert val("pat_fy25") == "72.757"
    assert val("pat_fy26") == "50.88"
    pat_stub_field = by_key["pat_stub"][0]
    assert pat_stub_field.value is not None
    assert Decimal(pat_stub_field.value) < 0
    assert pat_stub_field.period_months == 3
    assert val("net_worth_fy26") == "553.159"
    assert val("total_debt_fy26") == "116.064"
    assert val("cash_equivalents_fy26") == "38.632"
    assert val("diluted_eps_fy26") == "8.88"
    assert val("nav_per_share_fy26") == "96.57"
    assert val("ronw_fy26") == "9.75"
    assert val("weighted_avg_ronw_3yr") == "20.4"

    # Listed Industry Peers (RoNW vs Diluted EPS strictly separated!)
    assert len(peer_rows) == 5
    peer_by_name = {p.company_name: p for p in peer_rows}
    assert peer_by_name["Data Patterns (India) Limited"].ronw_pct == "17"
    assert peer_by_name["Data Patterns (India) Limited"].eps_diluted == "48.47"
    assert peer_by_name["Paras Defence and Space Technologies Limited"].ronw_pct is None
    assert peer_by_name["Paras Defence and Space Technologies Limited"].eps_diluted == "10.93"
    assert peer_by_name["Bharat Electronics Limited"].ronw_pct is None

    # 100% citation traceability across ALL extracted material fields
    for f in fields:
        assert f.citation.doc_id in doc_ids
        assert f.citation.page_number is not None and f.citation.page_number >= 1
        assert bool(f.citation.excerpt.strip())
        if f.citation.file_name.lower().endswith(".pdf"):
            assert f.citation.crop_image_path is not None
            crop_p = Path(f.citation.crop_image_path)
            assert crop_p.exists() and crop_p.stat().st_size > 0

    # Legacy Excel hygiene findings (Tier 6 format/hygiene scan only)
    hygiene_cats = {h["category"] for h in hygiene}
    assert "BROKEN_FORMULA" in hygiene_cats
    assert "PII_OR_HR_LEAKAGE" in hygiene_cats

    # Draft 10 IC Note sections & verify zero unverified hallucinated prose numbers
    sections = draft_ic_sections(
        deal=deal,
        fields=fields,
        metrics=[],
        compliance_tests=[],
        exceptions=[],
        anchor_rows=anchor_rows,
        peer_rows=peer_rows,
        llm_provider=None,
    )
    assert len(sections) == 10
    assert all(s.prose_numeric_verified is True for s in sections)
    assert all(s.unverified_tokens == [] for s in sections)

    # Cached OCR rerun must complete both Price Band Ads in < 1.0s combined!
    deal_cached = store.create_deal(
        DealSummary(
            issuer_name="Tonbo Cached Rerun",
            symbol="TONBO",
            segment="MAINBOARD",
            offer_structure="OFS_ONLY",
        )
    )
    cached_res = ingest_official_tonbo_pack(
        deal_id=deal_cached.deal_id,
        pack_dir=OFFICIAL_PACK,
        store=store,
        crops_dir=crops_dir,
        llm_provider=None,
    )
    assert cached_res["timing_seconds"]["price_band_fe_sec"] < 1.0
    assert cached_res["timing_seconds"]["price_band_jansatta_sec"] < 1.0
