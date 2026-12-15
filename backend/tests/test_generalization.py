"""SYNTHETIC DEMO DATA regression probes. Copyright (c) Dev Kumar Sharma."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.contracts.schemas import DealBundle, DealSummary, DocumentRecord
from app.ingestion import pack_parsers as parsers
from app.ingestion import toc_router as router
from app.ingestion.traceability import verify_bundle_traceability


class FakePDF:
    def __len__(self):
        return 80

    def close(self):
        pass

    def get_toc(self):
        return []


def test_roman_frontmatter_offset(monkeypatch):
    titles = [
        ("RISK FACTORS", 2),
        ("THE OFFER", 4),
        ("CAPITAL STRUCTURE", 6),
        ("OUR BUSINESS", 8),
        ("RESTATED SUMMARY STATEMENTS", 10),
    ]
    pages = {1: "TABLE OF CONTENTS\n" + "\n".join(f"{t} .... {p}" for t, p in titles)}
    pages.update({n: f"({'i' if n == 2 else 'xx'})" for n in range(2, 22)})
    pages[22] = "SECTION I\nDEFINITIONS\n1"
    pages.update({p + 21: f"{p}\n{title}\nSYNTHETIC DEMO DATA" for title, p in titles})
    monkeypatch.setattr(router.pdfium, "PdfDocument", lambda _: FakePDF())
    monkeypatch.setattr(router, "_extract_page_text", lambda _, p: pages.get(p, ""))
    index = router.build_rhp_chapter_index(Path("SYNTHETIC.pdf"))
    for key in ("risk_factors", "the_offer", "capital_structure", "our_business", "restated_financials"):
        assert index[key]["offset"] == 21
        assert index[key]["physical_start"] == index[key]["printed_start"] + 21


@pytest.fixture
def synthetic_rhp(monkeypatch):
    pages = {
        1: "SYNTHETIC DEMO DATA\n100% Book Built Offer\nSAMPLE CREDIT LIMITED\n"
        "CORPORATE IDENTITY NUMBER: U12345MH2010PLC123456\n"
        "OUR PROMOTERS: ALPHA HOLDINGS LIMITED\n"
        "Fresh Issue and Offer for Sale\nface value of Rs.10 each",
        2: "BOOK RUNNING LEAD MANAGERS\nNAME AND LOGO\nFirst Securities Limited Contact One\n"
        "Second Capital Limited\nREGISTRAR TO THE OFFER\n"
        "NAME OF THE REGISTRAR\nSample Registry Limited Contact Two\nBID/OFFER PERIOD",
        3: "Registered and Corporate Office: 1 Sample Road,\nSample City\nTel: 123\n"
        "COMPRISING A FRESH ISSUE OF UP TO [\u25cf] EQUITY SHARES "
        "OF FACE VALUE OF Rs. 10 EACH AGGREGATING UP TO Rs. 1,200 MILLION "
        "AND AN OFFER FOR SALE OF UP TO 2,000,000 EQUITY SHARES",
        4: "SUMMARY RESTATED STATEMENT OF PROFIT AND LOSS\n(Rs. in million)\n"
        "March 31, 2026 2025 2024\nRevenue from operations\n"
        "Interest income 900 800 700\nTotal revenue from operations 1000 900 800\n"
        "Total income 1100 950 850\nProfit for the period/year 100 90 80",
        5: "SUMMARY RESTATED ASSETS AND LIABILITIES\n(Rs. in million)\n"
        "March 31, 2026 2025 2024\nNet Worth 2000 1800 1600",
        6: "(Rs. in million)\nMarch 31, 2026 2025 2024\n"
        "Cash and cash equivalents at the end of the\nperiod/year\n300 200 100",
    }
    index = {"summary_financials": {"physical_start": 4, "physical_end": 6}}
    monkeypatch.setattr(parsers, "build_rhp_chapter_index", lambda _: index)
    monkeypatch.setattr(parsers.pdfium, "PdfDocument", lambda _: FakePDF())
    monkeypatch.setattr(parsers.pdfplumber, "open", lambda _: FakePDF())
    monkeypatch.setattr(parsers, "_pdf_page_text", lambda _, p: pages[p])
    monkeypatch.setattr(parsers, "_find_line_bbox_pdfplumber", lambda *a: None)
    monkeypatch.setattr(parsers, "render_page_crop", lambda *a, **kw: None)
    doc = DocumentRecord(
        doc_id="synthetic",
        deal_id="synthetic",
        file_name="SYNTHETIC.pdf",
        doc_type="RHP",
        source_tier=1,
        sha256="0" * 64,
        page_count=6,
    )
    return doc, pages


def test_mixed_nbfc_fields_and_strict_citations(synthetic_rhp):
    doc, pages = synthetic_rhp
    fields, _ = parsers.parse_rhp(doc, "SYNTHETIC.pdf", ".")
    values = {f.field_key: f.value for f in fields}
    assert values["offer_structure"] == "MIXED_FRESH_AND_OFS"
    assert values["fresh_issue_cr"] == "120"
    assert values.get("fresh_issue_shares") is None
    assert values.get("total_offer_shares") is None
    assert values["ofs_shares"] == "2000000"
    assert values["face_value"] == "10"
    assert values["cin"] == "U12345MH2010PLC123456"
    assert values["promoters"] == "Alpha Holdings Limited"
    assert values["brlm_names"] == "First Securities Limited, Second Capital Limited"
    assert values["registrar_name"] == "Sample Registry Limited"
    assert values["registered_office"] == "1 Sample Road, Sample City"
    assert values["revenue_fy26"] == "100"
    assert values["pat_fy26"] == "10"
    assert values["net_worth_fy26"] == "200"
    assert values["cash_equivalents_fy26"] == "30"
    assert values.get("ebitda_fy26") is None
    bundle = DealBundle(
        deal=DealSummary(deal_id="synthetic", issuer_name="SYNTHETIC DEMO DATA"),
        documents=[doc],
        fields=fields,
    )
    report = verify_bundle_traceability(bundle, {(doc.doc_id, p): t for p, t in pages.items()}, 0.80)
    assert report["all_passed"], report


@pytest.mark.parametrize(("unit", "expected"), [("million", "10"), ("lakh", "1"), ("crore", "100")])
def test_financial_units_and_total_income_fallback(synthetic_rhp, unit, expected):
    doc, pages = synthetic_rhp
    pages[4] = (
        f"STATEMENT OF PROFIT AND LOSS\n(Rs. in {unit})\n"
        "March 31, 2026 2025 2024\nTotal income 100 90 80\nProfit for the year 20 10 5"
    )
    fields, _ = parsers.parse_rhp(doc, "SYNTHETIC.pdf", ".")
    assert next(f.value for f in fields if f.field_key == "revenue_fy26") == expected


def test_do_not_steal_next_named_row():
    import re

    text = "Revenue from operations\nInterest income 100 90 80"
    assert parsers._extract_numeric_row_values(text, re.compile("Revenue from operations"), 3) is None


def test_signed_financial_losses():
    import re

    result = parsers._extract_numeric_row_values("Total Income -40 -30 -20", re.compile("Total Income"), 3)
    assert result[0] == ["-40", "-30", "-20"]


def test_placeholder_fresh_amount_does_not_capture_ofs(synthetic_rhp):
    doc, pages = synthetic_rhp
    pages[3] = pages[3].replace("1,200 MILLION", "[\u25cf] MILLION") + " AGGREGATING UP TO Rs. 450 MILLION"
    fields, _ = parsers.parse_rhp(doc, "SYNTHETIC.pdf", ".")
    values = {f.field_key: f.value for f in fields}
    assert values.get("fresh_issue_cr") is None
    assert values["offer_structure"] == "MIXED_FRESH_AND_OFS"


def test_no_identifiable_promoter(synthetic_rhp):
    doc, pages = synthetic_rhp
    pages[1] = pages[1].replace(
        "OUR PROMOTERS: ALPHA HOLDINGS LIMITED",
        "OUR COMPANY IS A PROFESSIONALLY MANAGED COMPANY AND DOES NOT HAVE AN IDENTIFIABLE PROMOTER",
    )
    fields, _ = parsers.parse_rhp(doc, "SYNTHETIC.pdf", ".")
    assert next(f.value for f in fields if f.field_key == "promoters") == "NO_IDENTIFIABLE_PROMOTER"


def test_fresh_only_does_not_fabricate_ofs_or_crash(synthetic_rhp):
    doc, pages = synthetic_rhp
    pages[1] = pages[1].replace("Fresh Issue and Offer for Sale", "Fresh Issue")
    pages[3] = (
        "FRESH ISSUE OF UP TO 100 EQUITY SHARES OF FACE VALUE OF Rs. 10 EACH AGGREGATING UP TO Rs. 1 MILLION"
    )
    fields, _ = parsers.parse_rhp(doc, "SYNTHETIC.pdf", ".")
    values = {f.field_key: f.value for f in fields}
    assert values["offer_structure"] == "FRESH_ISSUE"
    assert values["fresh_issue_shares"] == "100"
    assert values.get("ofs_shares") is None
    assert values["fresh_issue_cr"] == "0.1"


def test_mixed_with_placeholder_ofs_count(synthetic_rhp):
    doc, pages = synthetic_rhp
    pages[3] = pages[3].replace("2,000,000 EQUITY", "[\u25cf] EQUITY")
    fields, _ = parsers.parse_rhp(doc, "SYNTHETIC.pdf", ".")
    values = {f.field_key: f.value for f in fields}
    assert values["offer_structure"] == "MIXED_FRESH_AND_OFS"
    assert values.get("ofs_shares") is None


def test_risks_do_not_cross_citation_page(synthetic_rhp, monkeypatch):
    doc, pages = synthetic_rhp
    pages[4] = "RISK FACTORS\n1. Our lending business exposes us to material borrower default risk."
    pages[5] = "2. Our borrowing costs could rise and reduce future profitability."
    monkeypatch.setattr(
        parsers,
        "build_rhp_chapter_index",
        lambda _: {"risk_factors": {"physical_start": 4, "physical_end": 5}},
    )
    fields, _ = parsers.parse_rhp(doc, "SYNTHETIC.pdf", ".")
    risks = next(f for f in fields if f.field_key == "top_risks")
    assert risks.citation.page_number == 4
    assert "2." not in risks.value
    assert risks.value in risks.citation.excerpt


def test_comparative_stubs_keep_distinct_keys(synthetic_rhp):
    doc, pages = synthetic_rhp
    pages[4] = (
        "STATEMENT OF PROFIT AND LOSS\n(Rs. in million)\n"
        "period ended September 30, 2026 period ended September 30, 2025 "
        "March 31, 2026 2025 2024\nTotal income 100 90 80 70 60\n"
        "Profit for the year 10 9 8 7 6"
    )
    fields, _ = parsers.parse_rhp(doc, "SYNTHETIC.pdf", ".")
    values = {f.field_key: f.value for f in fields}
    assert values["revenue_stub"] == "10"
    assert values["revenue_h1fy26"] == "9"
    assert values["pat_stub"] == "1"
    assert values["pat_h1fy26"] == "0.9"


@pytest.mark.parametrize("invalid_citation", [False, True])
def test_harness_reports_empty_or_invalid_evidence(synthetic_rhp, monkeypatch, invalid_citation):
    import runpy

    from app.contracts.schemas import ExtractedFieldRecord, SourceCitation

    module = runpy.run_path(str(Path(__file__).resolve().parents[2] / "eval/run_generalization_test.py"))
    benchmark = module["benchmark"]
    state = benchmark.__globals__
    state["build_rhp_chapter_index"] = lambda _: {}
    state["_pdf_page_text"] = lambda *a: ""
    records = []
    if invalid_citation:
        records = [
            ExtractedFieldRecord(
                deal_id="benchmark",
                field_key="issuer_name",
                field_name="Issuer",
                category="issuer",
                value="SYNTHETIC",
                citation=SourceCitation(
                    doc_id="public-rhp", file_name="test.py", page_number=999, excerpt="SYNTHETIC"
                ),
            )
        ]
    state["parse_rhp"] = lambda *a: (records, [])

    class ContextPDF(FakePDF):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.close()

    monkeypatch.setattr(state["pdfium"], "PdfDocument", lambda _: ContextPDF())
    result = benchmark(Path(__file__))
    assert not result["traceability"]["all_passed"]
    assert result["traceability"]["coverage_pct"] == 0
    assert result["engine"]["extracted_offer_structure"] is None
    assert result["engine"]["smoke_test_offer_structure"] == "MIXED_FRESH_AND_OFS"
    assert "0.00%" in module["markdown"](result)


@pytest.mark.skipif(not os.environ.get("AURIC_UNSEEN_RHP_PDF"), reason="Local public PDF is optional")
def test_optional_public_pdf():
    import runpy

    module = runpy.run_path(str(Path(__file__).resolve().parents[2] / "eval/run_generalization_test.py"))
    result = module["benchmark"](Path(os.environ["AURIC_UNSEEN_RHP_PDF"]))
    assert result["traceability"]["all_passed"]
    assert result["engine"]["crashed"] is False
    structure = result["core_fields"]["offer_structure"]
    if structure is not None:
        assert result["engine"]["extracted_offer_structure"] == structure
        assert result["engine"]["smoke_test_offer_structure"] == structure
