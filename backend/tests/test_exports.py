"""Comprehensive unit & integration tests for AURIC Lane 3 Exports (`.xlsx`, `.docx`, `.csv`, `.json`).

Covers:
- Mainboard (`OFS_ONLY`) DealBundle with Anchor Book, Peers, GMP, Q1FY27 3M stub,
  RESTRICTED internal document, all 6+ exception classes, 4 compliance states,
  reviewer comments, and immutable audit events.
- SME (`FRESH_ISSUE`) DealBundle with NO anchor book, NO peers, missing credit rating,
  H1FY27 6M stub, and SME Market Maker & Lead Manager Track Record.
- REQ-18 role-based confidentiality masking (`REVIEWER` vs `ANALYST` vs `AUDITOR`).
- Live Excel `=` formula validation, zero `#REF!` checks, and headless LibreOffice helper.

All test data is explicitly labeled `SYNTHETIC DEMO DATA`.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import patch

import openpyxl
import pytest
from docx import Document

from app.contracts.schemas import (
    AnchorInvestorRow,
    AuditEvent,
    BidSimulationResult,
    CalculatedMetricRecord,
    ComplianceTestRecord,
    DealBundle,
    DealSummary,
    DocumentRecord,
    ExceptionRecord,
    ExtractedFieldRecord,
    ICNoteSection,
    PeerCompanyRow,
    ReviewerComment,
    SourceCitation,
    UserRole,
)
from app.exports import (
    SHEET_NAMES,
    convert_docx_to_pdf,
    export_audit_csv,
    export_audit_json,
    export_exceptions_csv,
    export_ic_note_docx,
    export_ipo_working_xlsx,
    mask_bundle_for_role,
    verify_xlsx_with_libreoffice,
)
from app.exports.audit_exporter import scrub_pii_text
from app.exports.excel_exporter import EXCEL_ERROR_TOKENS, extract_formula_sheet_refs


def _cite(
    doc: DocumentRecord,
    page: int | None,
    section: str,
    excerpt: str,
    ocr_engine: str | None = "pdfplumber",
) -> SourceCitation:
    return SourceCitation(
        doc_id=doc.doc_id,
        file_name=doc.file_name,
        page_number=page,
        section=section,
        excerpt=excerpt,
        ocr_engine=ocr_engine,
        retrieved_at=doc.retrieved_at,
    )


def _build_mainboard_ofs_bundle() -> tuple[DealBundle, BidSimulationResult]:
    """Synthetic Mainboard 100% OFS deal bundle exercising every export capability."""
    deal = DealSummary(
        deal_id="deal_mb_synth01",
        issuer_name="BharatOptics Precision Ltd. (SYNTHETIC DEMO)",
        symbol="BHOPTICS",
        segment="MAINBOARD",
        offer_structure="OFS_ONLY",
        is_tech_led=False,
        is_synthetic=True,
        active_revision=2,
        policy_version="AU_EQ_POLICY_2026_V1",
    )

    doc_rhp = DocumentRecord(
        doc_id="doc_rhp_01",
        deal_id=deal.deal_id,
        file_name="BharatOptics_RHP.pdf",
        stored_path="/vault/mb/BharatOptics_RHP.pdf",
        doc_type="RHP",
        source_tier=1,
        language="en",
        version_or_date="2026-10-08",
        source_owner="SEBI / BRLM (SYNTHETIC)",
        confidentiality="PUBLIC",
        sha256="a" * 64,
        page_count=512,
    )
    doc_fe = DocumentRecord(
        doc_id="doc_fe_02",
        deal_id=deal.deal_id,
        file_name="PriceBand_FE_EN.pdf",
        stored_path="/vault/mb/PriceBand_FE_EN.pdf",
        doc_type="PRICE_BAND_AD",
        source_tier=2,
        language="en",
        version_or_date="2026-10-12",
        source_owner="Financial Express (SYNTHETIC)",
        confidentiality="PUBLIC",
        sha256="b" * 64,
        page_count=2,
        is_scanned=True,
    )
    doc_hi = DocumentRecord(
        doc_id="doc_hi_03",
        deal_id=deal.deal_id,
        file_name="PriceBand_Jansatta_HI.pdf",
        stored_path="/vault/mb/PriceBand_Jansatta_HI.pdf",
        doc_type="PRICE_BAND_AD",
        source_tier=2,
        language="hi",
        version_or_date="2026-10-12",
        source_owner="Jansatta Hindi (SYNTHETIC)",
        confidentiality="PUBLIC",
        sha256="c" * 64,
        page_count=2,
        is_scanned=True,
    )
    doc_anchor = DocumentRecord(
        doc_id="doc_anc_04",
        deal_id=deal.deal_id,
        file_name="Anchor_Intimation_Letter.pdf",
        stored_path="/vault/mb/Anchor_Intimation_Letter.pdf",
        doc_type="ANCHOR_FILING",
        source_tier=3,
        language="en",
        version_or_date="2026-10-14",
        source_owner="NSE / BRLM (SYNTHETIC)",
        confidentiality="PUBLIC",
        sha256="d" * 64,
        page_count=8,
    )
    doc_rating = DocumentRecord(
        doc_id="doc_rat_05",
        deal_id=deal.deal_id,
        file_name="Rating_Rationale.pdf",
        stored_path="/vault/mb/Rating_Rationale.pdf",
        doc_type="RATING_RATIONALE",
        source_tier=2,
        language="en",
        version_or_date="2026-09-20",
        source_owner="India Ratings (SYNTHETIC)",
        confidentiality="PUBLIC",
        sha256="e" * 64,
        page_count=6,
    )
    doc_cme = DocumentRecord(
        doc_id="doc_cme_06",
        deal_id=deal.deal_id,
        file_name="Internal_Treasury_CME_Restricted.pptx",
        stored_path="/vault/restricted/Internal_Treasury_CME.pptx",
        doc_type="CME_EXPOSURE",
        source_tier=4,
        language="en",
        version_or_date="2026-09-30",
        source_owner="AU Bank Treasury (SYNTHETIC)",
        confidentiality="RESTRICTED",
        sha256="f" * 64,
        page_count=4,
    )
    doc_snap = DocumentRecord(
        doc_id="doc_snp_07",
        deal_id=deal.deal_id,
        file_name="Public_Portal_Snapshot.json",
        stored_path="/vault/mb/Public_Portal_Snapshot.json",
        doc_type="PUBLIC_SNAPSHOT",
        source_tier=5,
        language="en",
        version_or_date="2026-10-15",
        retrieved_at=datetime(2026, 10, 15, 9, 30, tzinfo=timezone.utc),
        source_owner="Public Market Snapshot (SYNTHETIC)",
        confidentiality="PUBLIC",
        sha256="1" * 64,
        page_count=1,
        is_stale=True,
    )

    def _f(
        fid: str,
        key: str,
        name: str,
        cat: Any,
        val: str | None,
        unit: Any,
        doc: DocumentRecord,
        page: int,
        sec: str,
        excerpt: str,
        *,
        raw: str | None = None,
        period: str = "ISSUE",
        months: int | None = None,
        status: Any = "VERIFIED",
        conf: float = 0.97,
        active: bool = True,
    ) -> ExtractedFieldRecord:
        return ExtractedFieldRecord(
            field_id=fid,
            deal_id=deal.deal_id,
            revision_id=2,
            field_key=key,
            field_name=name,
            category=cat,
            raw_value=raw if raw is not None else val,
            value=val,
            unit=unit,
            period=period,
            period_months=months,
            source_tier=doc.source_tier,
            citation=_cite(doc, page, sec, excerpt),
            confidence=conf,
            validation_status=status,
            is_active=active,
        )

    fields = [
        _f("fld_cin", "cin", "Corporate Identity Number (CIN)", "issuer", "U33110KA2012PLC099999", "TEXT", doc_rhp, 1, "Cover Page", "CIN: U33110KA2012PLC099999"),
        _f("fld_sec", "sector", "Industry / Sector", "issuer", "Defence Electro-Optics & Thermal Imaging OEM", "TEXT", doc_rhp, 112, "Our Business", "Global defence electro-optics OEM"),
        _f("fld_yrs", "operating_years", "Operating Track Record (Years)", "issuer", "14", "COUNT", doc_rhp, 145, "History", "Incorporated in 2012 (14 years track record)"),
        _f("fld_prom", "promoters", "Promoters", "governance", "Arvind Menon & Co-Founders (Synthetic)", "TEXT", doc_rhp, 198, "Promoters", "Promoters hold 18.58% pre-issue"),
        _f("fld_ppre", "promoter_holding_pre_pct", "Promoter Shareholding (Pre-Issue)", "governance", "18.58", "PCT", doc_rhp, 84, "Capital Structure", "Pre-issue promoter holding 18.58%"),
        _f("fld_ppost", "promoter_holding_post_pct", "Promoter Shareholding (Post-Issue)", "governance", "14.56", "PCT", doc_rhp, 84, "Capital Structure", "Post-issue promoter holding 14.56%"),
        _f("fld_ff", "post_issue_free_float_pct", "Post-Issue Free Float (%)", "governance", "85.44", "PCT", doc_rhp, 85, "Capital Structure", "Post-issue public shareholding 85.44%"),
        _f("fld_pl", "offer_price_lower", "Price Band — Lower", "issue", "665", "INR", doc_fe, 1, "Price Band Ad", "Price Band: Rs. 665 to Rs. 700 per equity share", raw="₹665"),
        _f("fld_pu", "offer_price_upper", "Price Band — Upper", "issue", "700", "INR", doc_fe, 1, "Price Band Ad", "Upper price band verified at Rs. 700", raw="₹700", status="OVERRIDDEN"),
        _f("fld_fv", "face_value", "Face Value per Share", "issue", "2", "INR", doc_rhp, 1, "Cover Page", "Face Value of Rs. 2 each", raw="₹2"),
        _f("fld_lot", "lot_size", "Bid Lot Size", "issue", "21", "SHARES", doc_fe, 1, "Price Band Ad", "Minimum Bid Lot: 21 Equity Shares"),
        _f("fld_totsh", "total_offer_shares", "Total Offer Shares", "issue", "12174046", "SHARES", doc_rhp, 1, "Cover Page", "Offer for Sale of up to 12,174,046 Equity Shares"),
        _f("fld_frsh", "fresh_issue_shares", "Fresh Issue Shares", "issue", "0", "SHARES", doc_rhp, 1, "Cover Page", "100% Offer for Sale — zero fresh issue shares"),
        _f("fld_ofssh", "ofs_shares", "Offer for Sale (OFS) Shares", "issue", "12174046", "SHARES", doc_rhp, 1, "Cover Page", "12,174,046 Equity Shares via OFS"),
        _f("fld_empsh", "employee_reserved_shares", "Employee Reservation Shares", "issue", "50000", "SHARES", doc_fe, 1, "Price Band Ad", "Employee reservation of 50,000 shares"),
        _f("fld_empd", "employee_discount", "Employee Discount per Share", "issue", "65", "INR", doc_fe, 1, "Price Band Ad", "Discount of Rs. 65 per share to eligible employees"),
        _f("fld_presh", "pre_issue_shares", "Pre-Issue Equity Shares", "issue", "57282193", "SHARES", doc_rhp, 82, "Capital Structure", "Pre-issue equity shares: 57,282,193"),
        _f("fld_postsh", "post_issue_shares", "Post-Issue Equity Shares", "issue", "57282193", "SHARES", doc_rhp, 82, "Capital Structure", "Post-issue equity shares: 57,282,193"),
        _f("fld_open", "issue_open_date", "Issue Open Date", "issue", "2026-10-15", "DATE", doc_fe, 1, "Timetable", "Bid/Offer Opens: October 15, 2026"),
        _f("fld_close", "issue_close_date", "Issue Close Date", "issue", "2026-10-19", "DATE", doc_fe, 1, "Timetable", "Bid/Offer Closes: October 19, 2026"),
        _f("fld_allot", "allotment_date", "Basis of Allotment Date", "issue", "2026-10-22", "DATE", doc_fe, 1, "Timetable", "Finalisation of Basis of Allotment: October 22, 2026"),
        _f("fld_list", "listing_date", "Expected Listing Date", "issue", "2026-10-23", "DATE", doc_fe, 1, "Timetable", "Listing on NSE/BSE: October 23, 2026"),
        _f("fld_exch", "listing_exchanges", "Listing Exchanges", "issue", "NSE (Designated) / BSE", "TEXT", doc_rhp, 1, "Cover Page", "Proposed to be listed on NSE and BSE"),
        _f("fld_brlm", "brlm", "Book Running Lead Managers", "issue", "Axis Capital, IIFL Capital (Synthetic)", "TEXT", doc_rhp, 2, "Cover Page", "BRLMs: Axis Capital, IIFL Capital"),
        _f("fld_reg", "registrar", "Registrar to the Offer", "issue", "MUFG Intime India Pvt Ltd (Synthetic)", "TEXT", doc_rhp, 2, "Cover Page", "Registrar: MUFG Intime India"),
        _f("fld_rat", "credit_rating", "Long-Term Credit Rating", "governance", "IND A-", "RATING", doc_rating, 1, "Rating Summary", "Long-Term Issuer Rating: IND A-/Stable"),
        _f("fld_out", "credit_rating_outlook", "Credit Rating Outlook", "governance", "Stable", "TEXT", doc_rating, 1, "Rating Summary", "Outlook: Stable"),
        _f("fld_obj", "objects_of_issue", "Objects of the Offer", "objects", "100% OFS — Company will not receive any proceeds from the Offer.", "TEXT", doc_rhp, 96, "Objects of the Offer", "Company will not receive any proceeds from the Offer"),
        _f("fld_str1", "strength_proprietary_rd", "Proprietary Electro-Optics R&D", "issuer", "Over 28,000 field-deployed thermal and night-vision systems across 24 countries with asset-light design model.", "TEXT", doc_rhp, 118, "Competitive Strengths", "28,000 systems deployed across 24 countries"),
        _f("fld_risk1", "risk_customer_conc", "Government & Defence Customer Concentration", "risk", "Top 5 defence customers accounted for 61.4% of FY26 revenue; lumpiness in sovereign order execution.", "TEXT", doc_rhp, 38, "Risk Factors", "Top 5 customers contribute 61.4% of revenue"),
        _f("fld_risk2", "risk_contingent_liab", "Contingent Liabilities & Pending Tax Disputes", "risk", "Restated contingent liabilities of Rs. 18.40 Cr as of June 30, 2026 across customs and GST assessments.", "TEXT", doc_rhp, 362, "Contingent Liabilities", "Contingent liabilities Rs. 18.40 Cr"),
        # Multi-period financials: FY24, FY25, FY26 (with FY26 in INR_MILLION to prove live Excel Cr scaling!) + Q1FY27 3M stub!
        _f("fld_rev24", "revenue_from_ops", "Revenue from Operations", "financial", "428.19", "INR_CR", doc_rhp, 290, "Restated P&L", "FY24 Revenue Rs 428.19 Cr", period="FY24", months=12),
        _f("fld_inc24", "total_income", "Total Income", "financial", "436.10", "INR_CR", doc_rhp, 290, "Restated P&L", "FY24 Total Income Rs 436.10 Cr", period="FY24", months=12),
        _f("fld_eb24", "ebitda", "EBITDA", "financial", "104.20", "INR_CR", doc_rhp, 291, "Restated P&L", "FY24 EBITDA Rs 104.20 Cr", period="FY24", months=12),
        _f("fld_pat24", "pat", "Profit After Tax (PAT)", "financial", "68.54", "INR_CR", doc_rhp, 291, "Restated P&L", "FY24 PAT Rs 68.54 Cr", period="FY24", months=12),
        _f("fld_ast24", "total_assets", "Total Assets", "financial", "492.00", "INR_CR", doc_rhp, 292, "Restated BS", "FY24 Total Assets", period="FY24", months=12),
        _f("fld_eq24", "total_equity", "Total Equity", "financial", "298.50", "INR_CR", doc_rhp, 292, "Restated BS", "FY24 Net Worth", period="FY24", months=12),
        _f("fld_dbt24", "total_borrowings", "Total Borrowings", "financial", "48.20", "INR_CR", doc_rhp, 292, "Restated BS", "FY24 Borrowings", period="FY24", months=12),
        _f("fld_csh24", "cash_and_equivalents", "Cash & Cash Equivalents", "financial", "71.10", "INR_CR", doc_rhp, 292, "Restated BS", "FY24 Cash", period="FY24", months=12),
        _f("fld_cfo24", "cfo", "Operating Cash Flow", "financial", "81.40", "INR_CR", doc_rhp, 294, "Restated CF", "FY24 CFO", period="FY24", months=12),
        _f("fld_rev25", "revenue_from_ops", "Revenue from Operations", "financial", "469.08", "INR_CR", doc_rhp, 290, "Restated P&L", "FY25 Revenue Rs 469.08 Cr", period="FY25", months=12),
        _f("fld_inc25", "total_income", "Total Income", "financial", "478.40", "INR_CR", doc_rhp, 290, "Restated P&L", "FY25 Total Income Rs 478.40 Cr", period="FY25", months=12),
        _f("fld_eb25", "ebitda", "EBITDA", "financial", "116.80", "INR_CR", doc_rhp, 291, "Restated P&L", "FY25 EBITDA Rs 116.80 Cr", period="FY25", months=12),
        _f("fld_pat25", "pat", "Profit After Tax (PAT)", "financial", "72.76", "INR_CR", doc_rhp, 291, "Restated P&L", "FY25 PAT Rs 72.76 Cr", period="FY25", months=12),
        _f("fld_ast25", "total_assets", "Total Assets", "financial", "560.30", "INR_CR", doc_rhp, 292, "Restated BS", "FY25 Total Assets", period="FY25", months=12),
        _f("fld_eq25", "total_equity", "Total Equity", "financial", "371.26", "INR_CR", doc_rhp, 292, "Restated BS", "FY25 Net Worth", period="FY25", months=12),
        _f("fld_dbt25", "total_borrowings", "Total Borrowings", "financial", "42.50", "INR_CR", doc_rhp, 292, "Restated BS", "FY25 Borrowings", period="FY25", months=12),
        _f("fld_csh25", "cash_and_equivalents", "Cash & Cash Equivalents", "financial", "95.40", "INR_CR", doc_rhp, 292, "Restated BS", "FY25 Cash", period="FY25", months=12),
        _f("fld_cfo25", "cfo", "Operating Cash Flow", "financial", "92.10", "INR_CR", doc_rhp, 294, "Restated CF", "FY25 CFO", period="FY25", months=12),
        # FY26 stored in INR_MILLION (3626.50 million = 362.65 Cr!) to test live Excel Cr scaling
        _f("fld_rev26", "revenue_from_ops", "Revenue from Operations", "financial", "3626.50", "INR_MILLION", doc_rhp, 290, "Restated P&L", "FY26 Revenue Rs 3,626.50 million", raw="₹3,626.50 million", period="FY26", months=12),
        _f("fld_inc26", "total_income", "Total Income", "financial", "3742.00", "INR_MILLION", doc_rhp, 290, "Restated P&L", "FY26 Total Income Rs 3,742.00 million", period="FY26", months=12),
        _f("fld_eb26", "ebitda", "EBITDA", "financial", "894.00", "INR_MILLION", doc_rhp, 291, "Restated P&L", "FY26 EBITDA Rs 894.00 million", period="FY26", months=12),
        _f("fld_pat26", "pat", "Profit After Tax (PAT)", "financial", "508.80", "INR_MILLION", doc_rhp, 291, "Restated P&L", "FY26 PAT Rs 508.80 million", period="FY26", months=12),
        _f("fld_ast26", "total_assets", "Total Assets", "financial", "6125.00", "INR_MILLION", doc_rhp, 292, "Restated BS", "FY26 Assets Rs 6,125.00 million", period="FY26", months=12),
        _f("fld_eq26", "total_equity", "Total Equity", "financial", "4221.40", "INR_MILLION", doc_rhp, 292, "Restated BS", "FY26 Net Worth Rs 4,221.40 million", period="FY26", months=12),
        _f("fld_dbt26", "total_borrowings", "Total Borrowings", "financial", "350.00", "INR_MILLION", doc_rhp, 292, "Restated BS", "FY26 Borrowings Rs 350.00 million", period="FY26", months=12),
        _f("fld_csh26", "cash_and_equivalents", "Cash & Cash Equivalents", "financial", "1120.00", "INR_MILLION", doc_rhp, 292, "Restated BS", "FY26 Cash Rs 1,120.00 million", period="FY26", months=12),
        _f("fld_cfo26", "cfo", "Operating Cash Flow", "financial", "645.00", "INR_MILLION", doc_rhp, 294, "Restated CF", "FY26 CFO Rs 645.00 million", period="FY26", months=12),
        # Q1FY27 3M stub period (must be flagged 3M STUB — NON-COMPARABLE!)
        _f("fld_revq1", "revenue_from_ops", "Revenue from Operations", "financial", "108.40", "INR_CR", doc_rhp, 290, "Restated P&L", "3M ended June 30, 2026 Revenue Rs 108.40 Cr", period="Q1FY27", months=3),
        _f("fld_incq1", "total_income", "Total Income", "financial", "111.20", "INR_CR", doc_rhp, 290, "Restated P&L", "3M ended June 30, 2026 Total Income", period="Q1FY27", months=3),
        _f("fld_ebq1", "ebitda", "EBITDA", "financial", "27.10", "INR_CR", doc_rhp, 291, "Restated P&L", "3M ended June 30, 2026 EBITDA", period="Q1FY27", months=3),
        _f("fld_patq1", "pat", "Profit After Tax (PAT)", "financial", "16.20", "INR_CR", doc_rhp, 291, "Restated P&L", "3M ended June 30, 2026 PAT", period="Q1FY27", months=3),
        _f("fld_eqq1", "total_equity", "Total Equity", "financial", "438.34", "INR_CR", doc_rhp, 292, "Restated BS", "As on June 30, 2026 Net Worth", period="Q1FY27", months=3),
        _f("fld_dbtq1", "total_borrowings", "Total Borrowings", "financial", "31.00", "INR_CR", doc_rhp, 292, "Restated BS", "As on June 30, 2026 Borrowings", period="Q1FY27", months=3),
        _f("fld_cshq1", "cash_and_equivalents", "Cash & Cash Equivalents", "financial", "118.50", "INR_CR", doc_rhp, 292, "Restated BS", "As on June 30, 2026 Cash", period="Q1FY27", months=3),
        # RESTRICTED internal CME field (to test REQ-18 role masking)
        _f("fld_cme", "existing_cme_total_cr", "AU Bank Existing Aggregate CME", "exposure", "900.00", "INR_CR", doc_cme, 2, "CME Summary", "Confidential AU Bank CME Rs. 900.00 Cr as on Sep 30, 2026", period="AS_ON_2026-09-30"),
        # Unregulated GMP (to trigger mandatory GMP non-reliance caveat)
        _f("fld_gmp", "gmp_inr", "Grey Market Premium (Informal)", "market", "495", "INR", doc_snap, 1, "Unregulated Snapshot", "Indicative GMP Rs. 495 (~70.71%)", raw="₹495 (~70.71%)", conf=0.62, status="NEEDS_REVIEW"),
    ]

    anchor_rows = [
        AnchorInvestorRow(sr_no=1, investor_name="SBI Mutual Fund (Synthetic)", category="MUTUAL_FUND", shares_allocated=500000, pct_of_anchor="13.71", allocation_price="700", amount_inr="350000000", page_number=2),
        AnchorInvestorRow(sr_no=2, investor_name="HDFC Mutual Fund (Synthetic)", category="MUTUAL_FUND", shares_allocated=450000, pct_of_anchor="12.34", allocation_price="700", amount_inr="315000000", page_number=2),
        AnchorInvestorRow(sr_no=3, investor_name="ICICI Prudential MF (Synthetic)", category="MUTUAL_FUND", shares_allocated=420000, pct_of_anchor="11.51", allocation_price="700", amount_inr="294000000", page_number=2),
        AnchorInvestorRow(sr_no=4, investor_name="Nippon India MF (Synthetic)", category="MUTUAL_FUND", shares_allocated=380000, pct_of_anchor="10.42", allocation_price="700", amount_inr="266000000", page_number=3),
        AnchorInvestorRow(sr_no=5, investor_name="Nomura India Investment Fund (Synthetic)", category="FPI", shares_allocated=350000, pct_of_anchor="9.59", allocation_price="700", amount_inr="245000000", page_number=3),
        AnchorInvestorRow(sr_no=6, investor_name="Goldman Sachs Funds (Synthetic)", category="FPI", shares_allocated=320000, pct_of_anchor="8.77", allocation_price="700", amount_inr="224000000", page_number=4),
        AnchorInvestorRow(sr_no=7, investor_name="SBI Life Insurance (Synthetic)", category="INSURANCE", shares_allocated=280000, pct_of_anchor="7.68", allocation_price="700", amount_inr="196000000", page_number=4),
        AnchorInvestorRow(sr_no=8, investor_name="Aditya Birla Sun Life MF (Synthetic)", category="MUTUAL_FUND", shares_allocated=250000, pct_of_anchor="6.85", allocation_price="700", amount_inr="175000000", page_number=5),
        AnchorInvestorRow(sr_no=9, investor_name="Morgan Stanley Asia (Synthetic)", category="FPI", shares_allocated=220000, pct_of_anchor="6.03", allocation_price="700", amount_inr="154000000", page_number=5),
        AnchorInvestorRow(sr_no=10, investor_name="Motilal Oswal AIF (Synthetic)", category="AIF", shares_allocated=198013, pct_of_anchor="5.43", allocation_price="700", amount_inr="138609100", page_number=6),
        AnchorInvestorRow(sr_no=11, investor_name="Kotak Mahindra Life (Synthetic)", category="INSURANCE", shares_allocated=160000, pct_of_anchor="4.39", allocation_price="700", amount_inr="112000000", page_number=6),
        AnchorInvestorRow(sr_no=12, investor_name="WhiteOak Capital AIF (Synthetic)", category="AIF", shares_allocated=120000, pct_of_anchor="3.29", allocation_price="700", amount_inr="84000000", page_number=7),
    ]

    peer_rows = [
        PeerCompanyRow(company_name="Paras Defence & Space (Synthetic)", face_value="10", eps_diluted="11.40", pe_ratio="88.50", ronw_pct="11.20", nav_per_share="102.30", page_number=104),
        PeerCompanyRow(company_name="Data Patterns India (Synthetic)", face_value="2", eps_diluted="34.20", pe_ratio="72.40", ronw_pct="14.80", nav_per_share="235.10", page_number=104),
        PeerCompanyRow(company_name="MTAR Technologies (Synthetic)", face_value="10", eps_diluted="22.10", pe_ratio="76.90", ronw_pct="10.40", nav_per_share="215.60", page_number=104),
        PeerCompanyRow(company_name="Astra Microwave (Synthetic)", face_value="2", eps_diluted="13.85", pe_ratio="64.20", ronw_pct="13.10", nav_per_share="105.40", page_number=104),
        PeerCompanyRow(company_name="Bharat Electronics (Synthetic)", face_value="1", eps_diluted="6.15", pe_ratio="49.80", ronw_pct="24.50", nav_per_share="25.10", page_number=104),
    ]

    compliance_tests = [
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=2,
            rule_key="RULE_CREDIT_RATING",
            rule_name="Issuer Long-Term Credit Rating",
            policy_version=deal.policy_version,
            policy_clause="Sec. vi (Rating), Policy p.40 / Extract p.5",
            operator="RATING_GTE",
            threshold="BBB- Stable",
            actual_value="IND A- (Stable)",
            status="PASS",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=2,
            rule_key="RULE_MIN_MCAP_2000CR",
            rule_name="Post-Issue Market Capitalisation",
            policy_version=deal.policy_version,
            policy_clause="Sec. vi (Post-Issue Market Capitalization), Policy p.40 / Extract p.5",
            operator=">=",
            threshold="2000",
            actual_value="4009.75",
            status="PASS",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=2,
            rule_key="RULE_PROFITABILITY_3YR",
            rule_name="3-Year Positive Profitability",
            policy_version=deal.policy_version,
            policy_clause="Sec. vi (Other limits, bullet 1), Policy p.40 / Extract p.5",
            operator="ALL_GT_ZERO",
            threshold="3 FYs > 0",
            actual_value="FY24: 68.54 | FY25: 72.76 | FY26: 50.88",
            status="PASS",
            reviewer_note="All 3 FYs positive; YoY decline in FY26 flagged qualitatively.",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=2,
            rule_key="RULE_FREE_FLOAT_10PCT",
            rule_name="Post-Issue Free Float (excl. Promoter & Lock-In)",
            policy_version=deal.policy_version,
            policy_clause="Sec. vi (Other limits, bullet 2), Policy p.40 / Extract p.5",
            operator=">=",
            threshold="10.0%",
            actual_value="85.44%",
            status="PASS",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=2,
            rule_key="RULE_BANK_HOLDING_LT_1PCT",
            rule_name="Post-IPO Bank Shareholding Cap (< 1%)",
            policy_version=deal.policy_version,
            policy_clause="Sec. vi (Other limits, bullet 3), Policy p.40 / Extract p.5",
            operator="<",
            threshold="1.0%",
            actual_value="0.5935%",
            status="PASS",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=2,
            rule_key="RULE_STOP_LOSS_5PCT",
            rule_name="Post-Allotment Equity IPO Stop-Loss Covenant (5%)",
            policy_version=deal.policy_version,
            policy_clause="Sec. VI (Stop Loss Limits — Equity-IPO Mainline/SME), Policy p.46 / Extract p.10",
            operator="COVENANT_MONITOR",
            threshold="5.0%",
            actual_value="665.00",
            status="CONDITIONAL",
            reviewer_note="Active post-allotment monitoring covenant (80% MAT alert).",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=2,
            rule_key="RULE_INDUSTRY_GROUP_50CR",
            rule_name="Industry / Group Allotment Concentration (<= Rs 50 Cr)",
            policy_version=deal.policy_version,
            policy_clause="Sec. vi (Other limits, bullet 4), Policy p.40 / Extract p.5",
            operator="<=",
            threshold="50.0",
            actual_value="54.20",
            limit_amount="50.00",
            current_utilisation="30.40",
            proposed_addition="23.80",
            post_bid_utilisation="54.20",
            headroom="-4.20",
            status="FAIL",
            auto_blocked_reason="Hypothetical group allotment test breaches Rs 50 Cr threshold unless CFO deviation obtained.",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=2,
            rule_key="RULE_TRACK_RECORD_5YR_DEFAULTER",
            rule_name="5-Year Track Record, No Material Legal Cases / RBI Defaulter Check",
            policy_version=deal.policy_version,
            policy_clause="Sec. vi (Other conditions), Policy p.40 / Extract p.5",
            operator="QUALITATIVE_GATE",
            threshold=">= 5 yrs & clean defaulter check",
            actual_value="14 yrs; RBI defaulter clearance pending human attestation",
            status="MANUAL_REVIEW",
            auto_blocked_reason="Qualitative legal & RBI wilful defaulter check requires human compliance sign-off.",
        ),
    ]

    exceptions = [
        ExceptionRecord(
            exception_id="exc_conf_01",
            deal_id=deal.deal_id,
            revision_id=2,
            category="CONFLICTING_VALUE",
            severity="HIGH",
            target_key="offer_price_upper",
            summary="Hindi newspaper scan OCR initially read ₹708 vs English FE statutory ad ₹700.",
            candidates=[
                {"field_id": "fld_pu", "doc_id": doc_fe.doc_id, "source_tier": 2, "file": doc_fe.file_name, "page": 1, "value": "700"},
                {"field_id": "fld_pu_hi", "doc_id": doc_hi.doc_id, "source_tier": 2, "file": doc_hi.file_name, "page": 1, "value": "708"},
            ],
            suggested_tier1_id="fld_pu",
            status="RESOLVED",
            resolved_by="dcm.reviewer@aubank.demo",
            selected_value="700",
            selected_source="PriceBand_FE_EN.pdf p.1",
            resolution_rationale="Cross-checked against NSE price band circular and Devanagari crop; confirmed ₹700.",
            resolved_at=datetime(2026, 10, 15, 11, 10, tzinfo=timezone.utc),
        ),
        ExceptionRecord(
            exception_id="exc_miss_02",
            deal_id=deal.deal_id,
            revision_id=2,
            category="MISSING_FIELD",
            severity="MEDIUM",
            target_key="rbi_defaulter_certificate",
            summary="Explicit RBI wilful defaulter screening confirmation not yet uploaded.",
            status="OPEN",
        ),
        ExceptionRecord(
            exception_id="exc_stale_03",
            deal_id=deal.deal_id,
            revision_id=2,
            category="STALE_MARKET_DATA",
            severity="LOW",
            target_key="gmp_inr",
            summary="Public market snapshot exceeds 24h staleness window; non-reliant unregulated indicator.",
            status="ACKNOWLEDGED",
            resolution_rationale="Noted as non-reliant market context only.",
        ),
        ExceptionRecord(
            exception_id="exc_calc_04",
            deal_id=deal.deal_id,
            revision_id=2,
            category="UNSUPPORTED_CALCULATION",
            severity="MEDIUM",
            target_key="ronw_q1fy27",
            summary="Q1FY27 is a 3-month stub period; annualised RoNW blocked per REQ-12 comparability guard.",
            status="OPEN",
        ),
        ExceptionRecord(
            exception_id="exc_lowc_05",
            deal_id=deal.deal_id,
            revision_id=2,
            category="LOW_CONFIDENCE",
            severity="LOW",
            target_key="gmp_inr",
            summary="Extraction confidence 0.62 below 0.75 threshold on public portal screenshot.",
            status="OPEN",
        ),
        ExceptionRecord(
            exception_id="exc_polb_06",
            deal_id=deal.deal_id,
            revision_id=2,
            category="POLICY_BREACH",
            severity="CRITICAL",
            target_key="RULE_INDUSTRY_GROUP_50CR",
            summary="Hypothetical group allotment Rs 54.20 Cr exceeds Rs 50.00 Cr cap.",
            status="OPEN",
        ),
        ExceptionRecord(
            exception_id="exc_polu_07",
            deal_id=deal.deal_id,
            revision_id=2,
            category="POLICY_UNCERTAIN",
            severity="HIGH",
            target_key="RULE_TRACK_RECORD_5YR_DEFAULTER",
            summary="Qualitative defaulter gate requires manual compliance verification.",
            status="OPEN",
        ),
    ]

    ic_sections = [
        ICNoteSection(
            deal_id=deal.deal_id,
            revision_id=2,
            section_key="exec_summary",
            section_name="Executive Summary & Issuer Snapshot",
            order_index=1,
            verified_facts=["fld_pu", "fld_totsh"],
            calculated_facts=["met_mcap_upper"],
            narrative=(
                "BharatOptics Precision Ltd. (SYNTHETIC DEMO) proposes a 100% Offer for Sale of 12,174,046 equity shares "
                "at Rs. 665–700 per share, implying a post-issue market capitalisation of Rs. 4,009.75 Cr at the upper band."
            ),
            sources=[_cite(doc_rhp, 1, "Cover Page", "12,174,046 OFS shares"), _cite(doc_fe, 1, "Price Band Ad", "Rs. 665 to Rs. 700")],
            reviewer_status="NEEDS_RE_REVIEW",
            stale_reason="offer_price_upper verified in v2 after Hindi/English conflict resolution.",
        ),
        ICNoteSection(
            deal_id=deal.deal_id,
            revision_id=2,
            section_key="strengths",
            section_name="Key Strengths & Growth Drivers",
            order_index=5,
            verified_facts=["fld_str1"],
            narrative="Asset-light electro-optics R&D capabilities with 28,000 deployed systems across 24 defence markets.",
            sources=[_cite(doc_rhp, 118, "Competitive Strengths", "28,000 systems deployed")],
            reviewer_status="APPROVED",
        ),
    ]

    metrics = [
        CalculatedMetricRecord(
            metric_id="met_mcap_upper",
            deal_id=deal.deal_id,
            revision_id=2,
            metric_key="post_issue_mcap_upper",
            metric_name="Post-Issue Market Capitalisation (Upper)",
            result="4009.75351",
            display_value="₹4,009.75 Cr",
            formula="post_issue_shares * offer_price_upper / 1e7",
            period="ISSUE",
            unit="INR_CR",
        ),
    ]

    comments = [
        ReviewerComment(
            deal_id=deal.deal_id,
            revision_id=2,
            target_type="FIELD",
            target_key="offer_price_upper",
            author="A. Sharma",
            author_role="REVIEWER",
            body="Confirmed ₹700 upper band against NSE exchange notice; Hindi OCR artifact resolved.",
        ),
    ]

    audit_events = [
        AuditEvent(
            deal_id=deal.deal_id,
            version=1,
            actor="SYSTEM",
            actor_role="SYSTEM",
            action="DOC_INGESTED",
            target_type="DOCUMENT",
            target_key=doc_rhp.doc_id,
            source_file=doc_rhp.file_name,
            page_or_section="All 512 pages",
            before_value=None,
            after_value=doc_rhp.sha256,
            reason="Initial RHP ingestion",
        ),
        AuditEvent(
            deal_id=deal.deal_id,
            version=2,
            actor="dcm.reviewer@aubank.demo",
            actor_role="REVIEWER",
            action="CONFLICT_RESOLVED",
            target_type="FIELD",
            target_key="offer_price_upper",
            source_file=doc_fe.file_name,
            page_or_section="p.1 / Price Band Ad",
            before_value="708",
            after_value="700",
            reason="Verified upper band against Financial Express ad and NSE filing",
        ),
    ]

    bid_sim = BidSimulationResult(
        is_deal_eligible=True,
        blocking_reasons=[],
        offer_price_used="700",
        lot_size=21,
        proposed_application_cr="595.00",
        expected_oversubscription_x="25",
        expected_allotment_cr="23.80",
        lot_floored_allotment_shares=339990,
        lot_floored_allotment_cr="23.7993",
        post_allotment_bank_holding_pct="0.5935",
        bank_holding_cap_pct="1.00",
        bank_holding_pass=True,
        industry_group_post_allotment_cr="23.7993",
        industry_group_pass=True,
        mainboard_or_sme_limit_cr="2925.00",
        mainboard_or_sme_headroom_before_cr="625.00",
        mainboard_or_sme_headroom_after_cr="30.00",
        max_valid_allotment_cr="40.0968",
        max_valid_application_cr="625.00",
        stop_loss_trigger_price="665.00",
    )

    bundle = DealBundle(
        deal=deal,
        documents=[doc_rhp, doc_fe, doc_hi, doc_anchor, doc_rating, doc_cme, doc_snap],
        fields=fields,
        metrics=metrics,
        compliance_tests=compliance_tests,
        exceptions=exceptions,
        ic_sections=ic_sections,
        anchor_rows=anchor_rows,
        peer_rows=peer_rows,
        comments=comments,
        audit_events=audit_events,
    )
    return bundle, bid_sim


def _build_sme_fresh_bundle() -> tuple[DealBundle, BidSimulationResult]:
    """Synthetic SME Fresh Issue bundle: NO anchor book, NO peers, missing credit rating, Market Maker."""
    deal = DealSummary(
        deal_id="deal_sme_synth02",
        issuer_name="Kalyani MicroSensors SME Ltd. (SYNTHETIC DEMO)",
        symbol="KMSME",
        segment="SME",
        offer_structure="FRESH_ISSUE",
        is_tech_led=False,
        is_synthetic=True,
        active_revision=1,
        policy_version="AU_EQ_POLICY_2026_V1",
    )
    doc_rhp = DocumentRecord(
        doc_id="doc_sme_rhp",
        deal_id=deal.deal_id,
        file_name="Kalyani_SME_RHP.pdf",
        stored_path="/vault/sme/Kalyani_SME_RHP.pdf",
        doc_type="RHP",
        source_tier=1,
        language="en",
        version_or_date="2026-10-10",
        source_owner="NSE Emerge (SYNTHETIC)",
        confidentiality="PUBLIC",
        sha256="2" * 64,
        page_count=264,
    )

    def _f(
        fid: str,
        key: str,
        name: str,
        cat: Any,
        val: str | None,
        unit: Any,
        page: int,
        sec: str,
        excerpt: str,
        *,
        period: str = "ISSUE",
        months: int | None = None,
        status: Any = "EXTRACTED",
    ) -> ExtractedFieldRecord:
        return ExtractedFieldRecord(
            field_id=fid,
            deal_id=deal.deal_id,
            revision_id=1,
            field_key=key,
            field_name=name,
            category=cat,
            raw_value=val,
            value=val,
            unit=unit,
            period=period,
            period_months=months,
            source_tier=1,
            citation=_cite(doc_rhp, page, sec, excerpt),
            confidence=0.95,
            validation_status=status,
            is_active=True,
        )

    fields = [
        _f("sf_pl", "offer_price_lower", "Offer Price — Lower", "issue", "120", "INR", 1, "Cover", "Price Band Rs. 120 to Rs. 125"),
        _f("sf_pu", "offer_price_upper", "Offer Price — Upper", "issue", "125", "INR", 1, "Cover", "Upper band Rs. 125"),
        _f("sf_fv", "face_value", "Face Value", "issue", "10", "INR", 1, "Cover", "Face value Rs. 10"),
        _f("sf_lot", "lot_size", "SME Market Lot Size", "issue", "1000", "SHARES", 2, "The Issue", "Lot size: 1,000 shares (min 2 lots)"),
        _f("sf_tot", "total_offer_shares", "Total Offer Shares", "issue", "3200000", "SHARES", 1, "Cover", "Fresh issue of 3,200,000 shares"),
        _f("sf_fr", "fresh_issue_shares", "Fresh Issue Shares", "issue", "3200000", "SHARES", 1, "Cover", "100% Fresh Issue"),
        _f("sf_post", "post_issue_shares", "Post-Issue Equity Shares", "issue", "12000000", "SHARES", 56, "Capital Structure", "Post-issue shares: 12,000,000"),
        _f("sf_ff", "post_issue_free_float_pct", "Post-Issue Free Float (%)", "governance", "26.67", "PCT", 57, "Capital Structure", "Post-issue public float 26.67%"),
        _f("sf_exch", "listing_exchanges", "Listing Platform", "issue", "NSE Emerge", "TEXT", 1, "Cover", "Proposed listing on NSE Emerge"),
        _f("sf_mm", "market_maker", "Designated Market Maker", "issue", "Nikunj Stock Brokers Ltd. (Synthetic)", "TEXT", 12, "Market Making", "Market Maker appointed for 3 years"),
        _f("sf_mmsh", "market_maker_shares", "Market Maker Reservation Shares", "issue", "160000", "SHARES", 12, "Market Making", "160,000 shares reserved for Market Maker"),
        _f("sf_lmtr", "lm_track_record", "Lead Manager Price Track Record", "governance", "12 SME issues handled in last 3 FYs; 10 listed above issue price (Synthetic).", "TEXT", 210, "Other Disclosures", "Lead manager past issue track record"),
        _f("sf_obj1", "objects_capex", "Plant & Machinery Expansion", "objects", "26.50", "INR_CR", 68, "Objects of the Issue", "Rs. 26.50 Cr for SMT sensor line"),
        _f("sf_obj2", "objects_wc", "Working Capital Requirements", "objects", "9.50", "INR_CR", 68, "Objects of the Issue", "Rs. 9.50 Cr for working capital"),
        # Missing credit rating (MUST remain None -> UNAVAILABLE, never fabricated!)
        _f("sf_rat", "credit_rating", "Issuer Credit Rating", "governance", None, "RATING", 190, "Statutory Disclosures", "Not rated by any CRA", status="MISSING_CRITICAL"),
        # SME financials: FY25, FY26 + H1FY27 (6M stub)
        _f("sf_rev25", "revenue_from_ops", "Revenue from Operations", "financial", "48.20", "INR_CR", 155, "Restated P&L", "FY25 Revenue", period="FY25", months=12),
        _f("sf_inc25", "total_income", "Total Income", "financial", "49.10", "INR_CR", 155, "Restated P&L", "FY25 Total Income", period="FY25", months=12),
        _f("sf_eb25", "ebitda", "EBITDA", "financial", "9.60", "INR_CR", 155, "Restated P&L", "FY25 EBITDA", period="FY25", months=12),
        _f("sf_pat25", "pat", "Profit After Tax", "financial", "5.40", "INR_CR", 155, "Restated P&L", "FY25 PAT", period="FY25", months=12),
        _f("sf_eq25", "total_equity", "Total Equity", "financial", "24.80", "INR_CR", 156, "Restated BS", "FY25 Equity", period="FY25", months=12),
        _f("sf_dbt25", "total_borrowings", "Total Borrowings", "financial", "11.20", "INR_CR", 156, "Restated BS", "FY25 Debt", period="FY25", months=12),
        _f("sf_csh25", "cash_and_equivalents", "Cash & Equivalents", "financial", "3.10", "INR_CR", 156, "Restated BS", "FY25 Cash", period="FY25", months=12),
        _f("sf_rev26", "revenue_from_ops", "Revenue from Operations", "financial", "64.50", "INR_CR", 155, "Restated P&L", "FY26 Revenue", period="FY26", months=12),
        _f("sf_inc26", "total_income", "Total Income", "financial", "65.80", "INR_CR", 155, "Restated P&L", "FY26 Total Income", period="FY26", months=12),
        _f("sf_eb26", "ebitda", "EBITDA", "financial", "13.40", "INR_CR", 155, "Restated P&L", "FY26 EBITDA", period="FY26", months=12),
        _f("sf_pat26", "pat", "Profit After Tax", "financial", "8.10", "INR_CR", 155, "Restated P&L", "FY26 PAT", period="FY26", months=12),
        _f("sf_eq26", "total_equity", "Total Equity", "financial", "32.90", "INR_CR", 156, "Restated BS", "FY26 Equity", period="FY26", months=12),
        _f("sf_dbt26", "total_borrowings", "Total Borrowings", "financial", "9.80", "INR_CR", 156, "Restated BS", "FY26 Debt", period="FY26", months=12),
        _f("sf_csh26", "cash_and_equivalents", "Cash & Equivalents", "financial", "4.20", "INR_CR", 156, "Restated BS", "FY26 Cash", period="FY26", months=12),
        _f("sf_revh1", "revenue_from_ops", "Revenue from Operations", "financial", "36.10", "INR_CR", 155, "Restated P&L", "H1FY27 6M Revenue", period="H1FY27", months=6),
        _f("sf_path1", "pat", "Profit After Tax", "financial", "4.65", "INR_CR", 155, "Restated P&L", "H1FY27 6M PAT", period="H1FY27", months=6),
        _f("sf_eqh1", "total_equity", "Total Equity", "financial", "37.55", "INR_CR", 156, "Restated BS", "H1FY27 Equity", period="H1FY27", months=6),
    ]

    compliance_tests = [
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=1,
            rule_key="RULE_SME_INTERNAL_LIMIT_1_5PCT_NW",
            rule_name="Internal SME IPO Subscription Limit (1.5% of Net Worth)",
            policy_version=deal.policy_version,
            policy_clause="Sec. vii (Internal Limit), Policy p.42 / Extract p.7",
            operator="<=",
            threshold="292.50",
            actual_value="5.00",
            status="PASS",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=1,
            rule_key="RULE_SME_PROFITABILITY_2YR",
            rule_name="SME 2-Year Positive Profitability",
            policy_version=deal.policy_version,
            policy_clause="Sec. vii (Other limits, bullet 1), Policy p.42 / Extract p.7",
            operator="ALL_GT_ZERO",
            threshold="2 FYs > 0",
            actual_value="FY25: 5.40 | FY26: 8.10",
            status="PASS",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=1,
            rule_key="RULE_SME_FREE_FLOAT_20PCT",
            rule_name="SME Post-Issue Free Float (>= 20%)",
            policy_version=deal.policy_version,
            policy_clause="Sec. vii (Other limits, bullet 2), Policy p.42 / Extract p.7",
            operator=">=",
            threshold="20.0%",
            actual_value="26.67%",
            status="PASS",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=1,
            rule_key="RULE_SME_BANK_HOLDING_LT_5PCT",
            rule_name="SME Post-IPO Bank Shareholding Cap (< 5%)",
            policy_version=deal.policy_version,
            policy_clause="Sec. vii (Other limits, bullet 3), Policy p.42 / Extract p.7",
            operator="<",
            threshold="5.0%",
            actual_value="0.3333%",
            status="PASS",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=1,
            rule_key="RULE_STOP_LOSS_5PCT",
            rule_name="Post-Allotment Equity IPO Stop-Loss Covenant (5%)",
            policy_version=deal.policy_version,
            policy_clause="Sec. VI (Stop Loss Limits — Equity-IPO Mainline/SME), Policy p.46 / Extract p.10",
            operator="COVENANT_MONITOR",
            threshold="5.0%",
            actual_value="118.75",
            status="CONDITIONAL",
        ),
        ComplianceTestRecord(
            deal_id=deal.deal_id,
            revision_id=1,
            rule_key="RULE_SME_TRACK_RECORD_2YR",
            rule_name="SME 2-Year Track Record, Market Maker & LM Price Track Record",
            policy_version=deal.policy_version,
            policy_clause="Sec. vii (Other conditions & Appraisal Note), Policy p.42 / Extract p.7",
            operator="QUALITATIVE_GATE",
            threshold="2 yrs + Market Maker + LM review",
            actual_value="Market Maker appointed; awaiting SME IC attestation",
            status="MANUAL_REVIEW",
            auto_blocked_reason="SME qualitative appraisal & credit rating absence require human review.",
        ),
    ]

    exceptions = [
        ExceptionRecord(
            exception_id="exc_sme_rat",
            deal_id=deal.deal_id,
            revision_id=1,
            category="MISSING_FIELD",
            severity="HIGH",
            target_key="credit_rating",
            summary="No external credit rating available for SME issuer.",
            status="OPEN",
        ),
    ]

    audit_events = [
        AuditEvent(
            deal_id=deal.deal_id,
            version=1,
            actor="SYSTEM",
            actor_role="SYSTEM",
            action="DEAL_CREATED",
            target_type="DEAL",
            target_key=deal.deal_id,
            source_file=doc_rhp.file_name,
            page_or_section="Cover Page",
            before_value=None,
            after_value="SME / FRESH_ISSUE",
            reason="SME synthetic fixture created",
        ),
    ]

    bid_sim = BidSimulationResult(
        is_deal_eligible=True,
        blocking_reasons=[],
        offer_price_used="125",
        lot_size=1000,
        proposed_application_cr="5.00",
        expected_oversubscription_x="10",
        expected_allotment_cr="0.50",
        lot_floored_allotment_shares=40000,
        lot_floored_allotment_cr="0.50",
        post_allotment_bank_holding_pct="0.3333",
        bank_holding_cap_pct="5.00",
        bank_holding_pass=True,
        industry_group_post_allotment_cr="0.50",
        industry_group_pass=True,
        mainboard_or_sme_limit_cr="292.50",
        mainboard_or_sme_headroom_before_cr="292.50",
        mainboard_or_sme_headroom_after_cr="287.50",
        max_valid_allotment_cr="7.4875",
        max_valid_application_cr="292.50",
        stop_loss_trigger_price="118.75",
    )

    bundle = DealBundle(
        deal=deal,
        documents=[doc_rhp],
        fields=fields,
        compliance_tests=compliance_tests,
        exceptions=exceptions,
        anchor_rows=[],
        peer_rows=[],
        audit_events=audit_events,
    )
    return bundle, bid_sim


def _collect_docx_text(docx_path: Path) -> str:
    doc = Document(docx_path)
    chunks: list[str] = []
    for sec in doc.sections:
        chunks.extend(p.text for p in sec.header.paragraphs if p.text)
        chunks.extend(p.text for p in sec.footer.paragraphs if p.text)
    for p in doc.paragraphs:
        if p.text:
            chunks.append(p.text)
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                chunks.append(cell.text)
    return "\n".join(chunks)


def test_mainboard_xlsx_structure_formulas_and_verification(tmp_path: Path) -> None:
    bundle, bid_sim = _build_mainboard_ofs_bundle()
    out_xlsx = tmp_path / "BharatOptics_IPO_Working_v2.xlsx"

    result_path = export_ipo_working_xlsx(bundle, out_xlsx, bid_sim=bid_sim, role="REVIEWER")
    assert result_path == out_xlsx
    assert out_xlsx.exists()

    wb = openpyxl.load_workbook(out_xlsx, data_only=False)
    assert wb.sheetnames == SHEET_NAMES

    # Count all live formulas, ensure zero error literals, and verify all cross-sheet references target valid sheets
    formula_count = 0
    for sname in wb.sheetnames:
        ws = wb[sname]
        for row in ws.iter_rows():
            for cell in row:
                val = cell.value
                if isinstance(val, str):
                    for err in EXCEL_ERROR_TOKENS:
                        assert err not in val, f"Excel error token {err} found at {sname}!{cell.coordinate}: {val}"
                    if val.startswith("="):
                        formula_count += 1
                        for ref_sheet, _coord in extract_formula_sheet_refs(val):
                            assert ref_sheet in wb.sheetnames, f"Broken sheet ref {ref_sheet} in {sname}!{cell.coordinate}"

    assert formula_count >= 100, f"Expected rich live formulas (>=100), got {formula_count}"

    # Verify Inputs uses genuine numeric values (not text strings) + Comment citations
    ws_in = wb["Inputs"]
    price_rows = [r for r in range(6, ws_in.max_row + 1) if ws_in.cell(r, 2).value == "offer_price_upper"]
    assert len(price_rows) == 1
    p_row = price_rows[0]
    assert isinstance(ws_in.cell(p_row, 8).value, (int, float, Decimal))
    assert ws_in.cell(p_row, 8).value == 700
    assert ws_in.cell(p_row, 8).comment is not None
    assert "[PriceBand_FE_EN.pdf · p.1]" in ws_in.cell(p_row, 8).comment.text
    assert str(ws_in.cell(p_row, 11).value).startswith("=")

    # Verify Financials flags Q1FY27 3M stub explicitly and has live ratio/growth formulas
    ws_fin = wb["Financials"]
    fin_headers = [str(ws_fin.cell(4, c).value or "") for c in range(1, ws_fin.max_column + 1)]
    assert any("3M STUB — NON-COMPARABLE" in h for h in fin_headers)
    assert any("YoY Growth" in h for h in fin_headers)
    assert any("CAGR" in h for h in fin_headers)

    # Verify EVERY calculated cell in Valuation starts with `=`
    ws_val = wb["Valuation"]
    calc_val_rows = [
        r for r in range(6, ws_val.max_row + 1) if ws_val.cell(r, 2).value == "[CALCULATED]"
    ]
    assert len(calc_val_rows) >= 12
    for r in calc_val_rows:
        assert str(ws_val.cell(r, 3).value).startswith("="), f"Valuation!C{r} must be a live formula"
        assert str(ws_val.cell(r, 4).value).startswith("="), f"Valuation!D{r} must be a live formula"
    # Peer median & premium formulas exist
    val_formulas = [
        str(c.value)
        for row in ws_val.iter_rows()
        for c in row
        if isinstance(c.value, str) and c.value.startswith("=")
    ]
    assert any("MEDIAN(" in f for f in val_formulas)
    assert any("*0.95" in f for f in val_formulas)

    # Verify Anchor formulas (SUM, SUMIF, LARGE)
    ws_anc = wb["Anchor"]
    anc_formulas = [
        str(c.value)
        for row in ws_anc.iter_rows()
        for c in row
        if isinstance(c.value, str) and c.value.startswith("=")
    ]
    assert any("SUM(" in f for f in anc_formulas)
    assert any("SUMIF(" in f for f in anc_formulas)
    assert any("LARGE(" in f for f in anc_formulas)

    # Verify EVERY calculated cell in Limits (Headroom Section A + QIB Sensitivity Section B) starts with `=`
    ws_lim = wb["Limits"]
    for r in range(6, 15):  # 9 Mainboard headroom rows
        for col_idx in (5, 7, 9, 10, 11, 12):
            v = ws_lim.cell(r, col_idx).value
            assert isinstance(v, str) and v.startswith("="), f"Limits row {r} col {col_idx} must be a live formula, got {v!r}"

    # Verify QIB sensitivity table (1x, 10x, 25x, 50x, 75x, 100x) uses ROUNDDOWN lot-rounding live formulas
    sens_rows = [
        r for r in range(16, ws_lim.max_row + 1) if ws_lim.cell(r, 1).value in {1, 10, 25, 50, 75, 100}
    ]
    assert len(sens_rows) == 6
    for r in sens_rows:
        for col_idx in range(2, 12):
            v = ws_lim.cell(r, col_idx).value
            assert isinstance(v, str) and v.startswith("="), f"Limits sensitivity row {r} col {col_idx} must be formula"
        assert "ROUNDDOWN(" in str(ws_lim.cell(r, 3).value)

    # Verify Summary has live cross-sheet links + governance banner + GMP non-reliance caveat
    ws_sum = wb["Summary"]
    sum_text = "\n".join(
        str(c.value) for row in ws_sum.iter_rows() for c in row if c.value is not None
    )
    assert "DECISION-SUPPORT ONLY" in sum_text
    assert "GMP NON-RELIANCE CAVEAT" in sum_text
    assert "=Valuation!" in sum_text
    assert "=Policy!" in sum_text
    assert "=Limits!" in sum_text

    wb.close()

    # Run LibreOffice verification helper (runs full calc if soffice installed, static verification otherwise)
    expected = {
        "Valuation!D14": "851.86",   # Net Offer Size Upper (852.18322 - 0.325)
        "Valuation!D16": "4009.75",  # Post-Issue Market Cap Upper (57,282,193 * 700 / 1e7)
        "Valuation!D19": "78.81",    # Post-Issue P/E Upper (700 / 8.8823415...)
        "Valuation!D24": "665.00",   # 5% Stop-Loss Trigger (700 * 0.95)
        "Anchor!G17": "255.36",      # Total Anchor Book Cr (3,648,013 * 700 / 1e7)
        "Limits!C27": "339990",      # 25x QIB Lot-Floored Shares (ROUNDDOWN)
        "Summary!B8": "851.86",      # Live cross-sheet Summary Net Offer Size
    }
    lo_report = verify_xlsx_with_libreoffice(out_xlsx, expected_values=expected)
    assert lo_report["formula_count"] == formula_count
    assert lo_report["errors"] == []
    if lo_report["libreoffice_available"]:
        assert lo_report["verified"] is True
        assert lo_report["mismatches"] == []


def test_sme_xlsx_adapts_cleanly_without_anchor_or_peers(tmp_path: Path) -> None:
    bundle, bid_sim = _build_sme_fresh_bundle()
    out_xlsx = tmp_path / "Kalyani_SME_Working_v1.xlsx"

    export_ipo_working_xlsx(bundle, out_xlsx, bid_sim=bid_sim, role="REVIEWER")
    wb = openpyxl.load_workbook(out_xlsx, data_only=False)
    assert wb.sheetnames == SHEET_NAMES

    # Anchor sheet must cleanly render NOT APPLICABLE without breaking formulas
    anchor_text = str(wb["Anchor"]["A4"].value)
    assert "NOT APPLICABLE" in anchor_text

    # Credit rating missing -> UNAVAILABLE (never zeroed/fabricated)
    ws_in = wb["Inputs"]
    rat_rows = [r for r in range(6, ws_in.max_row + 1) if ws_in.cell(r, 2).value == "credit_rating"]
    assert len(rat_rows) == 1
    assert ws_in.cell(rat_rows[0], 8).value == "UNAVAILABLE"

    # Limits uses SME 1.5% Net Worth and < 5.0% Bank Holding cap
    lim_text = "\n".join(str(c.value) for row in wb["Limits"].iter_rows() for c in row if c.value is not None)
    assert "1.5% Net Worth" in lim_text
    assert "< 5.0%" in lim_text

    # Financials flags H1FY27 6M stub
    fin_headers = [str(wb["Financials"].cell(4, c).value or "") for c in range(1, wb["Financials"].max_column + 1)]
    assert any("6M STUB — NON-COMPARABLE" in h for h in fin_headers)

    # Summary has NO spurious GMP caveat
    sum_text = "\n".join(str(c.value) for row in wb["Summary"].iter_rows() for c in row if c.value is not None)
    assert "GMP NON-RELIANCE CAVEAT" not in sum_text
    wb.close()

    lo_report = verify_xlsx_with_libreoffice(out_xlsx)
    assert lo_report["formula_count"] >= 25
    assert lo_report["errors"] == []
    if lo_report["libreoffice_available"]:
        assert lo_report["verified"] is True


def test_mainboard_docx_sections_badges_citations_gmp_and_signoff(tmp_path: Path) -> None:
    bundle, bid_sim = _build_mainboard_ofs_bundle()
    out_docx = tmp_path / "BharatOptics_IC_Note_v2.docx"

    res_path = export_ic_note_docx(bundle, out_docx, bid_sim=bid_sim, role="REVIEWER")
    assert res_path == out_docx
    assert out_docx.exists()

    full_text = _collect_docx_text(out_docx)

    # All 10 standard sections present
    for expected_heading in [
        "1. Executive Summary & Issuer Snapshot",
        "2. Company, Industry & Promoter Profile",
        "3. Issue Structure & Objects of the Offer",
        "4. Restated Financial Analysis",
        "5. Key Strengths & Growth Drivers",
        "6. Key Risks & Contingent Liabilities",
        "7. Valuation & Peer Comparison",
        "8. Anchor Book Assessment",
        "9. Investment Policy Compliance, Regulatory Limits & Bid Headroom",
        "10. Open Exceptions Summary, Reviewer Comments & Human-Only IC Sign-Off",
    ]:
        assert expected_heading in full_text, f"Missing heading: {expected_heading}"

    # Evidence separation tags & XML inline shading verified
    for tag in ("[EXTRACTED]", "[CALCULATED]", "[AI NARRATIVE]", "[NOT APPLICABLE]"):
        assert tag in full_text, f"Missing evidence tag: {tag}"

    doc = Document(out_docx)
    xml_blob = doc.element.xml
    assert 'w:fill="EBF3FE"' in xml_blob  # [EXTRACTED] indigo badge fill
    assert 'w:fill="DCFCE7"' in xml_blob  # [CALCULATED] emerald badge fill
    assert 'w:fill="F3E8FF"' in xml_blob  # [AI NARRATIVE] plum badge fill

    # Citations, 100% OFS handling, stub guard, GMP caveat, and Human-Only IC Sign-Off
    assert "[BharatOptics_RHP.pdf · p." in full_text
    assert "[PriceBand_FE_EN.pdf · p.1]" in full_text
    assert "100% OFFER FOR SALE (OFS)" in full_text
    assert "3M STUB — NON-COMPARABLE" in full_text
    assert "GMP NON-RELIANCE CAVEAT" in full_text
    assert "SBI Mutual Fund" in full_text
    assert "☐ Bid" in full_text
    assert "☐ Do Not Bid" in full_text
    assert "☐ Defer" in full_text
    assert "AURIC NEVER makes, recommends, or executes an investment decision" in full_text
    assert "Proposed By" in full_text
    assert "Checked By" in full_text
    assert "Final Approval (CFO" in full_text


def test_sme_docx_market_maker_and_not_applicable_anchor(tmp_path: Path) -> None:
    bundle, bid_sim = _build_sme_fresh_bundle()
    out_docx = tmp_path / "Kalyani_SME_IC_Note_v1.docx"

    export_ic_note_docx(bundle, out_docx, bid_sim=bid_sim, role="REVIEWER")
    full_text = _collect_docx_text(out_docx)

    assert "3.2 Market Maker & Lead Manager Track Record" in full_text
    assert "Nikunj Stock Brokers" in full_text
    assert "12 SME issues handled" in full_text
    assert "Anchor Book Assessment: NOT APPLICABLE" in full_text
    assert "UNAVAILABLE" in full_text  # Missing credit rating rendered cleanly
    assert "6M STUB — NON-COMPARABLE" in full_text
    assert "GMP NON-RELIANCE CAVEAT" not in full_text
    assert "☐ Bid" in full_text
    assert "☐ Do Not Bid" in full_text
    assert "☐ Defer" in full_text


def test_audit_and_exceptions_csv_json_exports(tmp_path: Path) -> None:
    bundle, _ = _build_mainboard_ofs_bundle()

    exc_csv = export_exceptions_csv(bundle, tmp_path / "exceptions.csv")
    aud_csv = export_audit_csv(bundle, tmp_path / "audit.csv")
    aud_json = export_audit_json(bundle, tmp_path / "audit.json")

    # Exceptions CSV covers all 7 seeded records across categories
    with exc_csv.open("r", encoding="utf-8", newline="") as fh:
        exc_rows = list(csv.DictReader(fh))
    assert len(exc_rows) == len(bundle.exceptions) == 7
    categories = {r["category"] for r in exc_rows}
    assert {
        "MISSING_FIELD",
        "CONFLICTING_VALUE",
        "STALE_MARKET_DATA",
        "UNSUPPORTED_CALCULATION",
        "LOW_CONFIDENCE",
        "POLICY_BREACH",
        "POLICY_UNCERTAIN",
    }.issubset(categories)
    resolved_row = next(r for r in exc_rows if r["exception_id"] == "exc_conf_01")
    assert resolved_row["selected_value"] == "700"
    assert "NSE price band circular" in resolved_row["resolution_rationale"]

    # Audit CSV contains every AuditEvent + required columns
    required_cols = {
        "source_file",
        "page_or_section",
        "before_value",
        "after_value",
        "actor",
        "reason",
        "timestamp",
        "version",
    }
    with aud_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert required_cols.issubset(set(reader.fieldnames or []))
        aud_rows = list(reader)
    assert len(aud_rows) == len(bundle.audit_events) == 2
    assert aud_rows[1]["before_value"] == "708"
    assert aud_rows[1]["after_value"] == "700"
    assert aud_rows[1]["source_file"] == "PriceBand_FE_EN.pdf"

    # Audit JSON contains every AuditEvent + SHA-256 document inventory
    payload = json.loads(aud_json.read_text(encoding="utf-8"))
    assert payload["audit_event_count"] == 2
    assert len(payload["audit_events"]) == 2
    for ev in payload["audit_events"]:
        assert required_cols.issubset(set(ev.keys()))
    assert len(payload["document_inventory"]) == len(bundle.documents)
    assert payload["exception_summary"]["total"] == 7


def test_role_masking_req18_excel_and_word(tmp_path: Path) -> None:
    bundle, bid_sim = _build_mainboard_ofs_bundle()

    # REVIEWER sees unmasked RESTRICTED field
    rev_copy = mask_bundle_for_role(bundle, "REVIEWER")
    rev_cme = next(f for f in rev_copy.fields if f.field_id == "fld_cme")
    assert rev_cme.value == "900.00"
    assert "Confidential AU Bank CME" in rev_cme.citation.excerpt

    # ANALYST sees masked raw/excerpt on RESTRICTED field
    ana_copy = mask_bundle_for_role(bundle, "ANALYST")
    ana_cme = next(f for f in ana_copy.fields if f.field_id == "fld_cme")
    assert ana_cme.raw_value == "[MASKED — RESTRICTED]"
    assert ana_cme.citation.excerpt == "[MASKED — RESTRICTED]"

    # AUDITOR sees fully masked value/raw/excerpt on RESTRICTED field, while original bundle is untouched
    aud_copy = mask_bundle_for_role(bundle, "AUDITOR")
    aud_cme = next(f for f in aud_copy.fields if f.field_id == "fld_cme")
    assert aud_cme.value == "[MASKED — RESTRICTED]"
    assert aud_cme.raw_value == "[MASKED — RESTRICTED]"
    assert len(aud_copy.audit_events) == len(bundle.audit_events)

    orig_cme = next(f for f in bundle.fields if f.field_id == "fld_cme")
    assert orig_cme.value == "900.00"  # Never mutated in place

    # Export under AUDITOR role — must mask RESTRICTED rows cleanly with zero formula errors!
    xlsx_aud = export_ipo_working_xlsx(bundle, tmp_path / "auditor_working.xlsx", bid_sim=bid_sim, role="AUDITOR")
    wb = openpyxl.load_workbook(xlsx_aud, data_only=False)
    ws_in = wb["Inputs"]
    cme_rows = [r for r in range(6, ws_in.max_row + 1) if ws_in.cell(r, 1).value == "fld_cme"]
    assert len(cme_rows) == 1
    assert ws_in.cell(cme_rows[0], 8).value == "[MASKED — RESTRICTED]"
    assert "[MASKED — RESTRICTED]" in ws_in.cell(cme_rows[0], 8).comment.text
    wb.close()

    lo_res = verify_xlsx_with_libreoffice(xlsx_aud)
    assert lo_res["errors"] == []

    docx_aud = export_ic_note_docx(bundle, tmp_path / "auditor_note.docx", bid_sim=bid_sim, role="AUDITOR")
    aud_text = _collect_docx_text(docx_aud)
    assert "[MASKED — RESTRICTED]" in aud_text
    assert "Confidential AU Bank CME Rs. 900.00 Cr" not in aud_text


def test_scrub_pii_preserves_financial_numbers_and_cin() -> None:
    prose = (
        "PAN ABCDE1234F; mail test.user@example.com; mobile: 09876543210; tel +91-87654-32109; "
        "keys sk-Synthetic_Key_12345 ghp_SyntheticToken12345. "
        "CIN U26700KA2003PLC033043, shares 57282100, amounts 1234567890.00 and 9876543210.00."
    )
    assert scrub_pii_text(prose) == (
        "PAN [REDACTED-PAN]; mail [REDACTED-EMAIL]; [REDACTED-PHONE]; tel [REDACTED-PHONE]; "
        "keys [REDACTED-KEY] [REDACTED-KEY]. "
        "CIN U26700KA2003PLC033043, shares 57282100, amounts 1234567890.00 and 9876543210.00."
    )
    assert scrub_pii_text("contact: 9876543210.00") == "contact: 9876543210.00"
    assert scrub_pii_text(None) is None


@pytest.mark.parametrize("role", ["ANALYST", "AUDITOR"])
def test_bundle_pii_scrub_preserves_original(role: UserRole) -> None:
    bundle, _ = _build_mainboard_ofs_bundle()
    field = next(f for f in bundle.fields if f.field_key == "offer_price_upper")
    section = bundle.ic_sections[0]
    exception = next(exc for exc in bundle.exceptions if exc.target_key == "offer_price_upper")
    event = bundle.audit_events[0]
    comment = bundle.comments[0]
    email = "synthetic@example.com"
    field.citation.excerpt = field.caveat = email
    event.reason = event.after_value = email
    exception.summary = exception.resolution_rationale = email
    comment.body = section.narrative = email
    section.sources = [field.citation.model_copy()]
    original = bundle.model_dump(mode="json")

    masked = mask_bundle_for_role(bundle, role)
    assert email not in masked.model_dump_json()
    assert masked.model_dump_json().count("[REDACTED-EMAIL]") == 9
    assert bundle.model_dump(mode="json") == original
    assert mask_bundle_for_role(bundle, "REVIEWER").model_dump(mode="json") == original


def test_libreoffice_helper_graceful_skip_and_mocked_reconciliation(tmp_path: Path) -> None:
    bundle, bid_sim = _build_mainboard_ofs_bundle()
    out_xlsx = export_ipo_working_xlsx(bundle, tmp_path / "recalc_test.xlsx", bid_sim=bid_sim)

    # 1. Graceful skip when soffice is absent
    with patch("app.exports.excel_exporter.locate_soffice", return_value=None):
        res_skip = verify_xlsx_with_libreoffice(out_xlsx, expected_values={"Valuation!D16": "4009.75"})
        assert res_skip["libreoffice_available"] is False
        assert res_skip["verified"] is False
        assert res_skip["formula_count"] >= 100
        assert res_skip["errors"] == []

    with patch("app.exports.word_exporter.locate_soffice", return_value=None):
        assert convert_docx_to_pdf(tmp_path / "dummy.docx", tmp_path / "dummy.pdf") is None

    # 2. Mocked LibreOffice recalculation verifying Decimal reconciliation & error detection
    def _fake_soffice_run(cmd: list[str], **_kwargs: Any) -> Any:
        out_dir = Path(cmd[cmd.index("--outdir") + 1])
        src_file = Path(cmd[-1])
        # Build a recalculated workbook mirroring expected cached numeric outputs
        eval_wb = openpyxl.Workbook()
        ws_v = eval_wb.active
        ws_v.title = "Valuation"
        ws_v["D16"] = Decimal("4009.75351")
        ws_v["D24"] = Decimal("665.00")
        eval_wb.save(out_dir / src_file.name)

        class _Proc:
            returncode = 0
            stderr = ""

        return _Proc()

    with (
        patch("app.exports.excel_exporter.locate_soffice", return_value=Path("soffice")),
        patch("app.exports.excel_exporter.subprocess.run", side_effect=_fake_soffice_run),
    ):
        res_ok = verify_xlsx_with_libreoffice(
            out_xlsx,
            expected_values={"Valuation!D16": "4009.75", "Valuation!D24": "665.00"},
        )
        assert res_ok["libreoffice_available"] is True
        assert res_ok["verified"] is True
        assert res_ok["errors"] == []
        assert res_ok["mismatches"] == []

        res_bad = verify_xlsx_with_libreoffice(
            out_xlsx,
            expected_values={"Valuation!D16": "3999.00"},
        )
        assert res_bad["verified"] is False
        assert len(res_bad["mismatches"]) == 1


def test_empty_bundle_resilience_and_pdf_conversion(tmp_path: Path) -> None:
    """Ensure minimal/empty deals never crash or produce #REF!, and test PDF export if soffice exists."""
    empty_bundle = DealBundle(
        deal=DealSummary(
            deal_id="deal_empty_01",
            issuer_name="Blank Issuer Corp. (SYNTHETIC DEMO)",
            segment="MAINBOARD",
            offer_structure="MIXED_FRESH_AND_OFS",
            is_synthetic=True,
        )
    )
    empty_xlsx = export_ipo_working_xlsx(empty_bundle, tmp_path / "empty.xlsx")
    lo_empty = verify_xlsx_with_libreoffice(empty_xlsx)
    assert lo_empty["errors"] == []
    if lo_empty["libreoffice_available"]:
        assert lo_empty["verified"] is True

    empty_docx = export_ic_note_docx(empty_bundle, tmp_path / "empty.docx")
    text = _collect_docx_text(empty_docx)
    assert "UNAVAILABLE" in text
    assert "☐ Bid" in text

    pdf_out = convert_docx_to_pdf(empty_docx, tmp_path / "empty.pdf")
    if lo_empty["libreoffice_available"]:
        assert pdf_out is not None and pdf_out.exists()
        assert pdf_out.read_bytes().startswith(b"%PDF-")


@pytest.mark.parametrize("local_override", [False, True])
def test_p0_p1_aliases_limits_reconciliation_neg_pe_and_stub_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, local_override: bool
) -> None:
    """Check Tonbo field aliases, CME reconciliation, and valuation guardrails."""
    local_path = tmp_path / "local_baselines.yaml"
    monkeypatch.setenv("AURIC_LOCAL_BASELINES_PATH", str(local_path))
    paid_up, pipeline, equity, sme = map(Decimal, ("20000.00", "2300.00", "15.00", "0"))
    if local_override:
        paid_up, pipeline, equity, sme = map(Decimal, ("20100.00", "2312.00", "14.20", "2.00"))
        local_path.write_text(
            f"bank_capital_defaults:\n  paid_up_capital_and_reserves_cr: {paid_up}\n"
            f"  existing_mainboard_pipeline_cr: {pipeline}\n  existing_direct_equity_cme_cr: {equity}\n"
            f"  existing_sme_pipeline_cr: {sme}\n",
            encoding="utf-8",
        )
    deal = DealSummary(
        deal_id="deal_tonbo_alias_01",
        issuer_name="Tonbo Alias Check Corp. (SYNTHETIC DEMO)",
        symbol="TALIAS",
        segment="MAINBOARD",
        offer_structure="OFS_ONLY",
        is_synthetic=True,
        active_revision=1,
        policy_version="AU_EQ_POLICY_2026_V1",
    )
    doc_rhp = DocumentRecord(
        doc_id="doc_rhp_a",
        deal_id=deal.deal_id,
        file_name="Tonbo_RHP.pdf",
        doc_type="RHP",
        source_tier=1,
        confidentiality="PUBLIC",
        sha256="a" * 64,
        page_count=420,
    )
    doc_cme = DocumentRecord(
        doc_id="doc_cme_a",
        deal_id=deal.deal_id,
        file_name="CME_Internal.pptx",
        doc_type="CME_EXPOSURE",
        source_tier=4,
        confidentiality="RESTRICTED",
        sha256="b" * 64,
        page_count=1,
    )

    def _f(
        fid: str,
        key: str,
        name: str,
        cat: Any,
        val: str,
        unit: Any,
        doc: DocumentRecord = doc_rhp,
        period: str = "ISSUE",
        months: int | None = None,
    ) -> ExtractedFieldRecord:
        return ExtractedFieldRecord(
            field_id=fid,
            deal_id=deal.deal_id,
            revision_id=1,
            field_key=key,
            field_name=name,
            category=cat,
            raw_value=val,
            value=val,
            unit=unit,
            period=period,
            period_months=months,
            source_tier=doc.source_tier,
            citation=_cite(doc, 1, "Cover", f"{key}={val}"),
            confidence=0.98,
            validation_status="VERIFIED",
            is_active=True,
        )

    fields = [
        _f("fa_pl", "offer_price_lower", "Lower Price", "issue", "665", "INR"),
        _f("fa_pu", "offer_price_upper", "Upper Price", "issue", "700", "INR"),
        _f("fa_fv", "face_value", "Face Value", "issue", "2", "INR"),
        _f("fa_lot", "min_bid_lot_shares", "Min Bid Lot", "issue", "21", "SHARES"),
        _f("fa_tot", "total_offer_shares", "Total Offer Shares", "issue", "12174046", "SHARES"),
        _f("fa_ofs", "ofs_shares", "OFS Shares", "issue", "12174046", "SHARES"),
        _f("fa_emp", "employee_reservation_shares", "Employee Reservation", "issue", "14000", "SHARES"),
        _f("fa_empd", "employee_discount_inr", "Employee Discount", "issue", "65", "INR"),
        _f("fa_pre", "pre_issue_shares", "Pre-Issue Shares", "issue", "57282100", "SHARES"),
        _f("fa_post", "post_issue_shares", "Post-Issue Shares", "issue", "57282100", "SHARES"),
        _f("fa_ppre", "promoter_shares_pre", "Promoter Shares Pre", "governance", "10642300", "SHARES"),
        _f("fa_ppost", "promoter_shares_post", "Promoter Shares Post", "governance", "8342600", "SHARES"),
        _f("fa_brlm", "brlm_names", "BRLMs", "issue", "JM Financial, IIFL Capital", "TEXT"),
        _f("fa_reg", "registrar_name", "Registrar", "issue", "KFin Technologies", "TEXT"),
        _f("fa_op", "operating_history_years", "Operating History", "issuer", "23", "COUNT"),
        _f("fa_cme", "cme_existing_exposure_cr", "Existing CME", "exposure", "900.00", "INR_CR", doc=doc_cme, period="AS_ON_2026-09-30"),
        _f("fa_prop", "proposed_application_cr", "Proposed Bid", "exposure", "595", "INR_CR"),
        _f("fa_ov", "expected_qib_oversubscription_x", "Expected QIB Oversub", "exposure", "25", "X"),
        _f("fa_rev26", "revenue_fy26", "Revenue FY26", "financial", "362.648", "INR_CR", period="FY26", months=12),
        _f("fa_eb26", "ebitda_fy26", "EBITDA FY26", "financial", "104.618", "INR_CR", period="FY26", months=12),
        _f("fa_pat26", "pat_fy26", "PAT FY26", "financial", "50.88", "INR_CR", period="FY26", months=12),
        _f("fa_nw26", "net_worth_fy26", "Net Worth FY26", "financial", "553.159", "INR_CR", period="FY26", months=12),
        _f("fa_dt26", "total_debt_fy26", "Total Debt FY26", "financial", "116.064", "INR_CR", period="FY26", months=12),
        _f("fa_cs26", "cash_equivalents_fy26", "Cash FY26", "financial", "38.632", "INR_CR", period="FY26", months=12),
        _f("fa_ronw", "ronw_fy26", "RHP RoNW FY26", "valuation", "9.75", "PCT", period="FY26", months=12),
    ]
    peers = [
        PeerCompanyRow(company_name="Positive Peer A", face_value="2", eps_diluted="10", pe_ratio="60.00", ronw_pct="14.0", nav_per_share="80", page_number=100),
        PeerCompanyRow(company_name="Positive Peer B", face_value="2", eps_diluted="12", pe_ratio="80.00", ronw_pct="16.0", nav_per_share="90", page_number=100),
        PeerCompanyRow(company_name="Loss Peer NegPE", face_value="2", eps_diluted="-5", pe_ratio="-25.00", ronw_pct="-8.0", nav_per_share="40", page_number=100),
        PeerCompanyRow(company_name="Zero PE Peer", face_value="2", eps_diluted="0", pe_ratio="0", ronw_pct="0.0", nav_per_share="50", page_number=100),
    ]
    bundle = DealBundle(
        deal=deal,
        documents=[doc_rhp, doc_cme],
        fields=fields,
        peer_rows=peers,
    )

    out_xl = export_ipo_working_xlsx(bundle, tmp_path / "tonbo_aliases.xlsx")
    wb = openpyxl.load_workbook(out_xl, data_only=False)
    ws_val = wb["Valuation"]
    ws_lim = wb["Limits"]
    # Verify negative/zero P/E peers excluded via positive-only MEDIAN and AVERAGEIF > 0
    val_formulas = [str(c.value) for row in ws_val.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("=")]
    assert any('AVERAGEIF(' in f and '">0"' in f for f in val_formulas)
    # Verify Limits uses live CellIsRule conditional formatting instead of hardcoded green FILL_PASS
    assert len(ws_lim.conditional_formatting) >= 2
    assert ws_lim["L6"].fill.fgColor.rgb != "00DCFCE7"
    assert ws_lim["F25"].fill.fgColor.rgb != "00DCFCE7"
    # Verify Limits Total CME and Direct Equity formulas include pipeline cells
    assert "+" in str(ws_lim["F6"].value)
    assert "+" in str(ws_lim["F7"].value)
    wb.close()

    total_cme = Decimal("900.00") + pipeline + sme
    direct_cme = equity + pipeline + sme
    total_headroom = paid_up * Decimal("0.40") - total_cme - Decimal("595")
    expected_cells = {
        "Valuation!D13": "0.091",
        "Valuation!D14": "852.09222",
        "Valuation!D16": "4009.747",
        "Valuation!D20": "4087.179",
        "Valuation!D32": "70.00",  # Median of [60, 80] excluding -25 and 0!
        "Valuation!D33": "70.00",  # Average of [60, 80] excluding -25 and 0!
        "Limits!C19": "21",
        "Limits!F6": str(total_cme),
        "Limits!J6": str(total_headroom),
        "Limits!F7": str(direct_cme),
        "Limits!J7": str(paid_up * Decimal("0.20") - direct_cme - Decimal("595")),
    }
    lo = verify_xlsx_with_libreoffice(out_xl, expected_values=expected_cells)
    assert lo["errors"] == []
    if lo["libreoffice_available"]:
        assert lo["verified"] is True, f"Mismatches: {lo['mismatches']}"

    out_docx = export_ic_note_docx(bundle, tmp_path / "tonbo_aliases.docx")
    txt = _collect_docx_text(out_docx)
    assert "852.09 Cr" in txt
    assert "21 shares" in txt
    assert "18.58%" in txt and "14.56%" in txt
    assert "JM Financial, IIFL Capital" in txt
    assert "KFin Technologies" in txt
    assert "70.00x" in txt  # Peer median excludes negative/zero P/E peers
    assert f"{total_cme:,.2f}" in txt and f"{total_headroom:,.2f}" in txt
    assert "closing Net Worth" in txt and "9.75%" in txt  # RoNW footnote present

    # Stub-only financial bundle must NOT fall back to stub period for valuation P/E
    stub_bundle = DealBundle(
        deal=deal.model_copy(update={"deal_id": "deal_stub_only"}),
        documents=[doc_rhp],
        fields=[
            _f("fs_pu", "offer_price_upper", "Upper Price", "issue", "700", "INR"),
            _f("fs_post", "post_issue_shares", "Post-Issue Shares", "issue", "57282100", "SHARES"),
            _f("fs_patq1", "pat_stub", "PAT Q1FY27", "financial", "12.50", "INR_CR", period="Q1FY27", months=3),
            _f("fs_revq1", "revenue_stub", "Revenue Q1FY27", "financial", "80.00", "INR_CR", period="Q1FY27", months=3),
        ],
    )
    stub_docx = export_ic_note_docx(stub_bundle, tmp_path / "stub_only.docx")
    stub_txt = _collect_docx_text(stub_docx)
    assert "3M STUB — NON-COMPARABLE" in stub_txt
    assert "Post-Issue P/E Multiple" in stub_txt and "UNAVAILABLE" in stub_txt


def test_role_masking_overridden_restricted_fields_and_audit_sections() -> None:
    """Verify P0-7: overridden cme_/bank_/existing_ fields, audit events, compliance tests,
    policy_compliance narrative, and restricted exceptions NEVER leak under AUDITOR.
    """
    bundle, _ = _build_mainboard_ofs_bundle()
    # Add an overridden cme_ field whose doc_id is NOT in restricted_doc_ids (e.g. manual override)
    bundle.fields.append(
        ExtractedFieldRecord(
            field_id="fld_cme_ovr",
            deal_id=bundle.deal.deal_id,
            revision_id=2,
            field_key="cme_existing_exposure_cr",
            field_name="Existing CME Overridden",
            category="exposure",
            raw_value="945.55",
            value="945.55",
            unit="INR_CR",
            period="AS_ON_2026-09-30",
            source_tier=4,
            citation=SourceCitation(
                doc_id="doc_manual_new",
                file_name="Reviewer Override",
                page_number=None,
                section="Human Override",
                excerpt="Overridden cme_existing_exposure_cr from 900.00 to 945.55",
            ),
            validation_status="OVERRIDDEN",
            is_active=True,
            caveat="Human override by VP: Confirmed 945.55 Cr with Treasury",
        )
    )
    bundle.audit_events.append(
        AuditEvent(
            deal_id=bundle.deal.deal_id,
            version=2,
            actor="DCM_VP",
            actor_role="REVIEWER",
            action="FIELD_OVERRIDDEN",
            target_type="FIELD",
            target_key="cme_existing_exposure_cr",
            source_file="Internal_Treasury_CME_Restricted.pptx",
            before_value="900.00",
            after_value="945.55",
            reason="Updated CME from 900.00 to 945.55 per secret Treasury email",
        )
    )
    bundle.compliance_tests.append(
        ComplianceTestRecord(
            deal_id=bundle.deal.deal_id,
            revision_id=2,
            rule_key="RULE_REG_TOTAL_CME_40PCT",
            rule_name="Regulatory Total CME (40%)",
            policy_version=bundle.deal.policy_version,
            policy_clause="Sec. 8.6",
            operator="<=",
            threshold="40%",
            actual_value="3840.55",
            current_utilisation="3245.55",
            post_bid_utilisation="3840.55",
            headroom="4159.45",
            status="PASS",
            reviewer_note="Internal CME buffer 4159.45 Cr",
        )
    )
    bundle.ic_sections.append(
        ICNoteSection(
            deal_id=bundle.deal.deal_id,
            revision_id=2,
            section_key="policy_compliance",
            section_name="AU Bank Investment Policy & Exposure Compliance",
            order_index=9,
            narrative="AU Bank existing CME is Rs. 945.55 Cr with Rs. 4,159.45 Cr headroom.",
        )
    )
    bundle.exceptions.append(
        ExceptionRecord(
            exception_id="exc_cme_res",
            deal_id=bundle.deal.deal_id,
            revision_id=2,
            category="CONFLICTING_VALUE",
            severity="HIGH",
            target_key="cme_existing_exposure_cr",
            summary="CME mismatch 900.00 vs 945.55",
            status="RESOLVED",
            selected_value="945.55",
            resolution_rationale="Confirmed 945.55 with Treasury",
        )
    )

    aud = mask_bundle_for_role(bundle, "AUDITOR")
    blob = aud.model_dump_json()
    for leaked in ("900.00", "945.55", "3840.55", "3245.55", "4159.45", "secret Treasury email"):
        assert leaked not in blob, f"RESTRICTED secret '{leaked}' leaked in AUDITOR bundle!"
    cme_pol = next(t for t in aud.compliance_tests if t.rule_key == "RULE_REG_TOTAL_CME_40PCT")
    assert cme_pol.actual_value == "[MASKED — RESTRICTED]"
    assert cme_pol.current_utilisation == "[MASKED — RESTRICTED]"
    assert cme_pol.post_bid_utilisation == "[MASKED — RESTRICTED]"
    assert cme_pol.headroom == "[MASKED — RESTRICTED]"
    assert cme_pol.reviewer_note == "[MASKED — RESTRICTED]"
    pol_sec = next(s for s in aud.ic_sections if s.section_key == "policy_compliance")
    assert "[MASKED — RESTRICTED]" in pol_sec.narrative


