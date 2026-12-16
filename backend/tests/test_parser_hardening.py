"""SYNTHETIC DEMO DATA. Copyright (c) Dev Kumar Sharma."""

from decimal import Decimal
from pathlib import Path

import pytest

from app.contracts.schemas import DocumentRecord
from app.ingestion import pack_parsers as parser
from app.ingestion import toc_router as router
from app.ingestion.confidence import measure_text_match, score_evidence


@pytest.fixture
def parse_pages(monkeypatch, tmp_path):
    def parse(pages, chapters):
        class FakePDF:
            pages = []

            def __len__(self):
                return max(pages)

            def close(self):
                pass

            def get_toc(self):
                return []

        index = {
            key: {"physical_start": first, "physical_end": last}
            for key, (first, last) in chapters.items()
        }
        monkeypatch.setattr(parser, "build_rhp_chapter_index", lambda _: index)
        monkeypatch.setattr(parser.pdfium, "PdfDocument", lambda _: FakePDF())
        monkeypatch.setattr(parser.pdfplumber, "open", lambda _: FakePDF())
        monkeypatch.setattr(parser, "_pdf_page_text", lambda _, page: pages.get(page, ""))
        monkeypatch.setattr(parser, "_find_line_bbox_pdfplumber", lambda *args: None)
        monkeypatch.setattr(parser, "render_page_crop", lambda *args, **kwargs: None)
        doc = DocumentRecord(
            deal_id="synthetic", file_name="SYNTHETIC.pdf", doc_type="RHP",
            sha256="0" * 64, source_tier=1, page_count=max(pages),
        )
        pdf_path = tmp_path / "SYNTHETIC.pdf"
        fields, peers = parser.parse_rhp(doc, pdf_path, tmp_path)
        return {field.field_key: field for field in fields}, peers

    return parse


@pytest.mark.parametrize(("token", "expected"), [
    ("(100)", Decimal("-100")), ("(67.05%)", Decimal("-67.05")),
    ("(100)(2)", Decimal("-100")),
    ("12,34,56", None), ("1,23,456", Decimal("123456")),
    ("−1,234.56^", Decimal("-1234.56")), ("[●]", None),
])
def test_signed_and_grouped_numbers(token, expected):
    assert parser.parse_indian_number(token) == expected


@pytest.mark.parametrize(("token", "expected"), [
    ("31 February 2026", None), ("2026-02-29", None), ("Dec 2026", None),
    ("29 February 2024", "2024-02-29"), ("TUESDAY DECEMBER 15, 2026*", "2026-12-15"),
])
def test_dates_require_a_calendar_day(token, expected):
    assert parser.parse_date_iso(token) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("(₹ in lakh)", "INR_LAKH"), ("Rs. in lacs", "INR_LAKH"), ("INR mn", "INR_MILLION"),
    ("(in ₹ cr)", "INR_CR"), ("(in Indian rupees)", "INR"), ("Units are pending", None),
    ("(₹ in lakh) (INR million)", None),
])
def test_explicit_units(text, expected):
    assert parser._detect_unit_from_header(text) == expected


def test_interim_and_year_columns_bind_wrapped_rows_and_note_column(parse_pages):
    header = "Six months ended Sep 30, 2026 and Sep 30, 2025 for the year ended March 31, 2026 2025 2024"
    pages = {
        4: f"RESTATED CONSOLIDATED STATEMENT OF PROFITS AND LOSS\n(INR million)\n"
           f"Particulars Note {header}\n(a) Revenue from operations 21a 9636.10 6518.55 12937.67(1) 9595.12 7969.76\n"
           "Total income 9900 6700 13240 10000 8270\nProfit / (loss) after tax for\n"
           "the period / year\n158.96 (699.72) (1488.81) (1174.05) (1990.80)",
        5: "Continued\n(ii) Diluted profit/(loss) per equity share\n0.49 (1.49) (3.09) (2.62) (5.07)",
    }
    facts, _ = parse_pages(pages, {"summary_financials": (4, 5)})
    assert facts["revenue_stub"].period == "H1FY27"
    assert facts["revenue_stub"].value == "963.61"
    assert facts["revenue_h1fy26"].value == "651.855"
    assert facts["revenue_fy26"].value == "1293.767"
    assert facts["pat_stub"].value == "15.896"
    assert facts["pat_h1fy26"].value == "-69.972"
    assert facts["pat_fy26"].value == "-148.881"
    assert facts["pat_fy25"].value == "-117.405"
    assert facts["pat_fy24"].value == "-199.08"
    assert facts["diluted_eps_fy26"].value == "-3.09"
    assert facts["diluted_eps_fy26"].citation.page_number == 5


def test_split_headers_day_first_and_mismatched_rows(parse_pages):
    dates = "As at September 30, As at March 31,\n2026 2025 2026 2025 2024"
    assert parser._parse_financial_columns(dates) == [
        ("H1FY27", 6), ("H1FY26", 6), ("FY26", 12), ("FY25", 12), ("FY24", 12),
    ]
    assert parser._parse_financial_columns("30 September 2026, 31 March 2026 31 March 2025") == [
        ("H1FY27", 6), ("FY26", 12), ("FY25", 12),
    ]
    assert parser._parse_financial_columns("For the three months ended September 30, 2026") == []
    pages = {
        4: f"STATEMENT OF PROFIT AND LOSS\n(₹ in million)\nParticulars {dates}\n"
           "Revenue from operations 100 90 80 70 60 50\nProfit for the year - 2 (100) 4 5",
        6: "RESTATED STATEMENT OF PROFIT AND LOSS\n(₹ in million)\nParticulars Note\n"
           "30 September 2026 30 September 2025 31 March 2026 31 March 2025 31 March 2024\n"
           "Revenue from operations 21 100 90 80 70 60",
    }
    facts, _ = parse_pages(pages, {"summary_financials": (4, 4), "restated_financials": (6, 6)})
    assert facts["revenue_fy26"].citation.page_number == 6
    assert facts["revenue_fy26"].value == "8"
    assert facts["pat_fy26"].value == "-10"
    assert "pat_stub" not in facts  # H1FY27 exists as a column but has no value.


def test_peer_kpi_binding_requires_complete_explicit_entity_blocks(parse_pages):
    header = (
        "Our Company Peer One Limited Peer Two Limited\n"
        "June 30, 2026 June 30, 2025 June 30, 2026 June 30, 2025 June 30, 2026 June 30, 2025\n"
    )
    table = (
        "Comparison with Listed Industry Peers\nKey Performance Indicators Unit\n" + header
        + "Adjusted EBITDA (₹ In Million) 900 901 902 903 904 905\n"
          "EBITDA (₹ In Million) 1,240.78 787.31 1,266.51 1,075.76 143.63 119.08"
    )
    route = {"basis_for_offer_price": (4, 4)}
    fields, _ = parse_pages({4: table}, route)
    assert fields["ebitda_stub"].value == "124.078"
    assert fields["ebitda_q1fy26"].value == "78.731"
    fields, _ = parse_pages({4: table.replace("Our Company", "Unidentified issuer")}, route)
    assert not any(key.startswith("ebitda") for key in fields)
    fields, _ = parse_pages({4: table.replace("1,240.78 ", "", 1)}, route)
    assert not any(key.startswith("ebitda") for key in fields)
    headings = "Key Performance Indicators Unit\nOur Company Peer Limited\nJune 30, 2026 June 30, 2025\n"
    fields, _ = parse_pages({4: headings + "EBITDA (₹ In Million) 1240 119"}, route)
    assert not any(key.startswith("ebitda") for key in fields)


def test_statement_continuation_keeps_units_and_cash_definition(parse_pages):
    header = "Particulars As at March 31, 2026 2025"
    pages = {
        4: f"RESTATED BALANCE SHEET\n(Rs. in lakhs)\n{header}\nAssets\n"
           "Cash and cash equivalents 842.42 389.61\nOther bank balances 2411.52 1695.05\n"
           "Total equity 11,674.03 7,325.81\nNon - Current Liabilities\n"
           "Borrowings 1,650.62 789.17\nCurrent liabilities",
        5: f"{header}\nFinancial liabilities\nBorrowings 7,083.28 7,688.26\n"
           "Total equity and liabilities 34,219.33 29,352.42",
        6: "Basis for Offer Price\nKey Performance Indicators Unit\nMarch 31, 2026 2025\nEBITDA 4,874.23 3,926.38",
        7: f"CASH FLOW STATEMENT\n(Rs. in lakhs)\n{header}\n"
           "Cash and cash equivalents at the end of the\nperiod / year\n800.00 389.61",
    }
    facts, _ = parse_pages(pages, {
        "summary_financials": (4, 5), "basis_for_offer_price": (6, 6), "restated_financials": (7, 7),
    })
    assert facts["net_worth_fy26"].value == "116.7403"
    assert "Balance Sheet Total Equity" in facts["net_worth_fy26"].caveat
    assert facts["short_borrowings_fy26"].value == "70.8328"
    assert "inherited unit" in facts["short_borrowings_fy26"].caveat
    assert facts["total_debt_fy26"].value == "87.339"
    assert facts["cash_equivalents_fy26"].value == "8.4242"
    assert "ebitda_fy26" not in facts
    pages[4] = pages[4].replace("Total equity 11,674.03 7,325.81\n", "")
    pages[5] = pages[5].replace("March 31, 2026 2025", "March 31, 2025 2024")
    facts, _ = parse_pages(pages, {"summary_financials": (4, 5)})
    assert "net_worth_fy26" not in facts
    assert "total_debt_fy26" not in facts


@pytest.mark.parametrize("next_page", [
    "(INR million) (INR lakh)\nParticulars As at March 31, 2026\n",
    "RESTATED BALANCE SHEET\nParticulars As at March 31, 2026\n",
])
def test_same_period_is_insufficient_to_inherit_unit(parse_pages, next_page):
    pages = {
        4: "RESTATED BALANCE SHEET\n(INR million)\nParticulars As at March 31, 2026\nAssets\nTotal Equity 500",
        5: next_page + "Assets\nCash and cash equivalents 80",
    }
    facts, _ = parse_pages(pages, {"summary_financials": (4, 5)})
    assert "cash_equivalents_fy26" not in facts


def test_disclosed_net_worth_and_nbfc_debt_with_interim_contingencies(parse_pages):
    pages = {
        4: "STATEMENT OF ASSETS AND LIABILITIES\n(₹ in million)\nParticulars As at March 31, 2026\n"
           "Debt securities 9558.53\nBorrowings (other than debt securities) 64182.44\nTotal Equity 31268.78",
        5: "OTHER FINANCIAL INFORMATION\n(Rs. in million)\nParticulars As at 31 March 2026\nNet Worth 31276.62",
        6: "SUMMARY OF CONTINGENT LIABILITIES\n(INR million)\nParticulars As at September 30, 2026\nTotal 300",
    }
    facts, _ = parse_pages(pages, {"summary_financials": (4, 4), "contingent_liabilities": (6, 6)})
    assert facts["net_worth_fy26"].value == "3127.662"
    assert facts["total_debt_fy26"].value == "7374.097"
    assert facts["contingent_liabilities_h1fy27"].value == "30"
    assert "contingent_liabilities_fy26" not in facts


def test_standalone_valuation_tables_and_signed_ronw(parse_pages):
    pages = {
        4: "BASIS FOR OFFER PRICE\nA. Basic and Diluted Earnings per share\n"
           "Fiscal ended Basic EPS (in ₹) Diluted EPS (in ₹) Weight\nMarch 31, 2026 (2.50) (3.09) 3\n"
           "B. Return on Net Worth (RoNW)\nPeriod ended RoNW (%) Weight\nMarch 31, 2026 (67.05%) 3\n"
           "March 31, 2025 (108.80%) 2\nMarch 31, 2024 (98.83%) 1\n"
           "Weighted Average for the above three\nFinancial Years#\n(86.26%)\n"
           "C. Net Asset Value (NAV) per Share\nNAV per Share Amount (in ₹)\nAs at March 31, 2026 5.21\n"
           "There are no comparable listed peers.",
    }
    facts, peers = parse_pages(pages, {"basis_for_offer_price": (4, 4)})
    assert not peers
    assert facts["diluted_eps_fy26"].value == "-3.09"
    assert facts["ronw_fy26"].value == "-67.05"
    assert facts["weighted_avg_ronw_3yr"].value == "-86.26"
    assert facts["nav_per_share_fy26"].value == "5.21"


def test_cover_dates_objects_and_pre_offer_capital(parse_pages):
    pages = {
        1: "SYNTHETIC DEMO DATA\n100% Book Built Offer\nSAMPLE APPLIANCES LIMITED\n"
           "The Promoters of our Company are Alex Rao and Sam Das",
        3: "Registered and Corporate Office: 1 Sample Road, Sample City Contact Person: Eve Doe\n"
           "INITIAL PUBLIC OFFER OF UP TO [●] EQUITY SHARES COMPRISING A FRESH ISSUE OF UP TO [●] EQUITY SHARES "
           "AGGREGATING UP TO Rs. 100 MILLION AND AN OFFER FOR SALE OF UP TO 500 EQUITY SHARES\n"
           "We received “in-principle” approvals from BSE and NSE.\n"
           "The Designated Stock Exchange shall be National Stock Exchange of India Limited.\n"
           "BID/ OFFER PROGRAMME\nAnchor Investor Bid/Offer Period: THURSDAY, DECEMBER 10, 2026^\n"
           "BID/ OFFER OPENS ON FRIDAY DECEMBER 11, 2026\nBID/ OFFER CLOSES ON TUESDAY DECEMBER 15, 2026*",
        4: "CAPITAL STRUCTURE\nPaid-Up Share Capital (BEFORE THE OFFER)\n515,251,381 Equity Shares\n"
           "Paid-Up Share Capital (AFTER THE OFFER)\n[●] Equity Shares",
        5: "OBJECTS OF THE OFFER\nOur Company will not receive any proceeds from the Offer for Sale.\n"
           "The Net Proceeds are proposed to be utilized in the following manner:\n(a) Repayment of existing debt;",
        6: "(b) Brand awareness and performance marketing;\n(c) Investment in research and development.",
        7: "RISK FACTORS\n1. A change in demand may materially affect\nour business and future cash flows.",
        8: "2. Our credit risk may rise if borrowers default on time.",
        9: "OUR BUSINESS\nOverview\nWe sell essential equipment across several regions.\n"
           "1 Source note should stay out of the description.",
    }
    facts, _ = parse_pages(pages, {
        "capital_structure": (4, 4), "objects_of_offer": (5, 6), "risk_factors": (7, 8), "our_business": (9, 9),
    })
    assert facts["registered_office"].value == "1 Sample Road, Sample City"
    assert facts["promoters"].value == "Alex Rao and Sam Das"
    assert facts["listing_exchanges"].value == "BSE, NSE"
    assert facts["designated_exchange"].value == "NSE"
    assert facts["issue_close_date"].value == "2026-12-15"
    assert facts["issue_open_date"].value == "2026-12-11"
    assert facts["anchor_date"].value == "2026-12-10"
    assert facts["pre_issue_shares"].value == "515251381"
    assert facts["post_issue_shares"].value is None
    assert "Repayment" in facts["objects_of_issue"].value
    assert "performance marketing" in facts["objects_of_issue_part_2"].value
    assert facts["objects_of_issue_part_2"].citation.page_number == 6
    assert "will not receive" not in facts["objects_of_issue"].value
    assert facts["top_risks"].value.endswith("future cash flows.")
    assert facts["top_risk_2"].citation.page_number == 8
    assert "Source note" not in facts["business_overview"].value


def test_filing_date_prioritizes_dated_cover(monkeypatch, tmp_path):
    class FakePDF:
        def __len__(self):
            return 3

        def close(self):
            pass

    path = tmp_path / "SYNTHETIC-2026-07-01.pdf"
    path.write_bytes(b"SYNTHETIC DEMO DATA")
    pages = {
        1: "RED HERRING PROSPECTUS\nDated: December 6, 2026\n",
        3: "Our certificate of conversion was dated July 1, 2026.",
    }
    monkeypatch.setattr(parser.pdfium, "PdfDocument", lambda _: FakePDF())
    monkeypatch.setattr(parser, "_pdf_page_text", lambda _, page: pages.get(page, ""))
    record = parser.ingest_document("synthetic", path, "RHP", 1, "PUBLIC", None, tmp_path)
    assert record.version_or_date == "2026-12-06"


def test_routes_summary_and_restated_independently(monkeypatch):
    class FakePDF:
        def __len__(self):
            return 10

        def close(self):
            pass

        def get_toc(self):
            return []

    pages = {
        1: "TABLE OF CONTENTS\nSUMMARY FINANCIAL INFORMATION ... 2\nCAPITAL STRUCTURE ... 3\n"
           "THE OFFER ... 4\nOBJECTS OF THE OFFER ... 5",
        2: "SECTION I: DEFINITIONS\n1",
        3: "2\nSUMMARY FINANCIAL INFORMATION",
        4: "3\nCAPITAL STRUCTURE",
        5: "4\nTHE OFFER",
        6: "5\nOBJECTS OF THE OFFER",
        9: "8\nRESTATED CONSOLIDATED SUMMARY STATEMENTS",
    }
    monkeypatch.setattr(router.pdfium, "PdfDocument", lambda _: FakePDF())
    monkeypatch.setattr(router, "_extract_page_text", lambda _, page: pages.get(page, ""))
    index = router.build_rhp_chapter_index(Path("SYNTHETIC.pdf"))
    assert index["summary_financials"]["physical_start"] == 3
    assert index["restated_financials"]["physical_start"] == 9
    assert router._match_canonical_key("RESTATED STANDALONE SUMMARY STATEMENTS") == "restated_financials"
    assert router._match_canonical_key("RESTATED STATEMENT OF PROFITS AND LOSS") == "profit_and_loss"


def test_evidence_formula_caps_and_signed_token_matching():
    native, reason = score_evidence("labelled_row", 1, "0.85", 1, 1)
    lower, _ = score_evidence("fallback_heuristic", "0.95", "0.65", "0.80", 1)
    assert native == 0.8968
    assert 0.49 < lower < native
    assert "Evidence quality" in reason and "exact token" in reason and "single source" in reason
    assert score_evidence("table_cell", 1, "0.40", 1, 1)[0] <= 0.49
    assert score_evidence("table_cell", 1, 1, "0.40", 1, monetary=True)[0] <= 0.49
    assert score_evidence("table_cell", 1, 1, 1, 1, exact_token=False)[0] <= 0.49
    assert score_evidence("table_cell", 1, 1, 1, 1, 0)[0] <= 0.49
    assert score_evidence("ocr_line", "0.95", 1, 1, 1, ocr_score="0.99")[0] <= 0.74
    assert measure_text_match("PAT (100)", "PAT (100)", "(100)") == (Decimal(1), True)
    assert not measure_text_match("PAT 100", "PAT (100)\nDebt 1,100", "100")[1]
    assert not measure_text_match("PAT 100", "PAT − 100", "100")[1]
    assert not measure_text_match("Revenue 50", "Revenue (50) other 50", "50")[1]
    assert score_evidence("table_cell", "0.01", 1, 1, 1)[0] <= 0.49


def test_indian_hyphenated_fy_columns():
    cols = parser._parse_financial_columns("Particulars FY 2023-24 FY 2022-23 FY 2021-22 FY 2020-21")
    assert cols == [("FY24", 12), ("FY23", 12), ("FY22", 12), ("FY21", 12)]
    assert parser._parse_financial_columns("Fiscal 2024-2025 Fiscal 2023-24") == [("FY25", 12), ("FY24", 12)]
