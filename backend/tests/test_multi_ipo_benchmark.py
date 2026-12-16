"""SYNTHETIC DEMO DATA benchmark tests. Copyright (c) Dev Kumar Sharma."""

from collections import Counter
from decimal import Decimal
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
from urllib.parse import urlsplit

EVAL = Path(__file__).resolve().parents[2] / "eval"
HARNESS = run_path(str(EVAL / "run_multi_ipo_benchmark.py"))
classify_cover_filing_type = HARNESS["classify_cover_filing_type"]
detect_field_anomalies = HARNESS["detect_field_anomalies"]
summarize_confidence_distribution = HARNESS["summarize_confidence_distribution"]
aggregate_corpus_results = HARNESS["aggregate_corpus_results"]
render_markdown_report = HARNESS["render_markdown_report"]
numeric_token_on_page = HARNESS["numeric_token_on_page"]
sentinel_fields = HARNESS["sentinel_fields"]


def _field(key, value, *, unit="TEXT", confidence=0.98, raw=None, period_months=None):
    return SimpleNamespace(
        field_key=key,
        value=value,
        unit=unit,
        confidence=confidence,
        raw_value=raw,
        period_months=period_months,
    )


def test_classify_cover_filing_type():
    cases = [
        (["Issuer", "RED HERRING PROSPECTUS\nDated: May 1"], "RHP"),
        (["DRAFT\nRED HERRING PROSPECTUS\nPlease read Section 32"], "DRHP"),
        (["PROSPECTUS\nDated: May 2", "Red Herring Prospectus"], "PROSPECTUS"),
        (["FINAL PROSPECTUS (Dated: May 2)\nSee the Draft Red Herring Prospectus."], "PROSPECTUS"),
        (["Prospectus: has the meaning specified below.", "RED HERRING PROSPECTUS"], "RHP"),
        (["See the Red Herring Prospectus", "ABRIDGED PROSPECTUS", "", "PROSPECTUS"], "UNKNOWN"),
    ]
    for pages, expected in cases:
        assert classify_cover_filing_type(iter(pages)) == expected


def test_confidence_distribution():
    flat = summarize_confidence_distribution([0.98] * 12)
    assert flat["flat_collapse"]
    assert flat["min"] == flat["median"] == flat["max"] == 0.98
    assert flat["unique_confidence_values"] == 1
    assert summarize_confidence_distribution([0.98] * 4 + [0.70])["flat_collapse"]
    spread = summarize_confidence_distribution([0.42, 0.65, 0.84, 0.98, 0.98])
    assert not spread["flat_collapse"]
    assert (spread["min"], spread["median"], spread["max"], spread["unique_confidence_values"]) == (
        0.42,
        0.84,
        0.98,
        4,
    )
    assert not summarize_confidence_distribution([])["flat_collapse"]


def test_detect_field_anomalies():
    fields = [
        _field("offer_structure", "MIXED_FRESH_AND_OFS"),
        _field("objects_of_issue", "Our Company will not receive any proceeds from the Offer for Sale."),
        _field("registered_office", "1 Sample Road Contact\nPerson: Analyst"),
        _field("issue_close_date", "2026-02-31", unit="DATE"),
        _field("issue_open_date", "2024-02-29", unit="DATE", confidence=0.9),
        _field("anchor_date", None, unit="DATE", confidence=0.8),
    ]
    flags = detect_field_anomalies(
        fields, [{"field_key": "face_value", "reasons": ["NUMERIC_TOKEN_MISSING"]}]
    )
    assert Counter(flag["code"] for flag in flags) == {
        "FLAT_CONFIDENCE_COLLAPSE": 1,
        "OFS_DISCLAIMER_IN_MIXED_OBJECTS": 1,
        "REGISTER_OFFICE_CONTACT_LEAK": 1,
        "INVALID_CALENDAR_DATE": 1,
        "EXCERPT_MISMATCH": 1,
    }
    assert (
        next(flag for flag in flags if flag["code"] == "INVALID_CALENDAR_DATE")["field_key"]
        == "issue_close_date"
    )
    assert not detect_field_anomalies([_field("date", None, unit="DATE")])
    assert not any(
        flag["code"] == "OFS_DISCLAIMER_IN_MIXED_OBJECTS"
        for flag in detect_field_anomalies([_field("offer_structure", "OFS_ONLY"), fields[1]])
    )


def test_numeric_tokens_use_signed_source_scale_and_boundaries():
    field = _field("pat_fy25", "-123.4", unit="INR_CR", raw="(1,234.00) (INR_MILLION)")
    assert numeric_token_on_page(field, "Profit (1,234.00) 500.00")
    assert numeric_token_on_page(field, "Profit: \N{MINUS SIGN}1,234.00")
    assert numeric_token_on_page(field, "Profit - 1,234.00")
    assert numeric_token_on_page(field, "Profit( 1,234.00 )")
    assert not numeric_token_on_page(field, "Profit 1,234.00 (11,234.00) -123.4")
    assert not numeric_token_on_page(field, "Profit -1234.01")
    shares = _field("ofs_shares", "1234567", unit="SHARES")
    assert numeric_token_on_page(shares, "Up to 12,34,567 shares")
    assert not numeric_token_on_page(shares, "Reference X1234567, 12345670 shares")
    face_value = _field("face_value", "100", unit="INR")
    assert numeric_token_on_page(face_value, "Face value INR100")
    assert numeric_token_on_page(face_value, "Face value Rs.100")
    ronw = _field("ronw_fy26", "-67.05", unit="PCT", raw="(67.05%)")
    assert numeric_token_on_page(ronw, "March 31, 2026 (67.05%) 3")
    borrowing = _field("long_borrowings_fy24", "95.977", unit="INR_CR", raw="959.77")
    assert numeric_token_on_page(borrowing, "Borrowings 1,546.08 - 959.77 - -")
    nil_borrowing = _field("long_borrowings_fy23", "0", unit="INR_CR", raw="-")
    assert numeric_token_on_page(nil_borrowing, "Borrowings 1,546.08 - 959.77 - -")
    assert not numeric_token_on_page(face_value, "Loss( 100 ); deficit - 100")


def test_strict_traceability_rejects_metadata_only_and_wrong_numeric_token():
    document = SimpleNamespace(doc_id="synthetic", page_count=3, file_name="synthetic.pdf")
    fields = []
    for page in (1, 2, 3):
        field = _field("face_value", "100", unit="INR")
        field.field_id = f"field-{page}"
        field.citation = SimpleNamespace(
            doc_id=document.doc_id,
            page_number=page,
            file_name=document.file_name,
            section="Cover",
            excerpt="face value",
        )
        fields.append(field)
    bundle = SimpleNamespace(fields=fields, documents=[document])
    trace = HARNESS["strict_traceability"](
        bundle, {("synthetic", 1): "face value INR 100", ("synthetic", 2): "face value INR 1,100"}
    )
    assert trace["passed_count"] == 1
    assert trace["total_material_fields"] == 3
    assert [failure["reasons"] for failure in trace["failures"]] == [
        ["NUMERIC_TOKEN_MISSING"],
        ["PAGE_TEXT_UNAVAILABLE"],
    ]


def test_sentinels_match_latest_annual_keys_and_preserve_missing():
    fields = [
        _field("revenue_fy23", "25"),
        _field("revenue_fy24", "30"),
        _field("revenue_fy25", "15", period_months=6),
        _field("revenue_h1fy25", "15"),
        _field("pat_fy2024", "0"),
        _field("pat_fy25", None),
        _field("cin", "  "),
        _field("diluted_eps_fy24", "1"),
    ]
    coverage = sentinel_fields(fields)
    assert len(coverage) == 18
    assert coverage["revenue_latest_fy"] == "revenue_fy24"
    assert coverage["pat_latest_fy"] == "pat_fy2024"
    assert coverage["net_worth_latest_fy"] is None
    assert coverage["cin"] is None
    assert coverage["diluted_eps_latest_fy"] == "diluted_eps_fy24"
    assert coverage["total_debt_latest_fy"] is None


def _filing(kind="RHP", split="dev", toc=1.0, passed=1, total=1):
    return {
        "filename": "synthetic.pdf",
        "filing_type": kind,
        "metadata": {"split": split},
        "pages": 3,
        "toc_seconds": toc,
        "parse_seconds": 2.0,
        "errors": {},
        "engine": {},
        "sentinel_fields": dict.fromkeys(HARNESS["SENTINELS"], "present"),
        "confidence_scores": [0.8],
        "confidence": summarize_confidence_distribution([0.8]),
        "traceability": {"passed_count": passed, "total_material_fields": total},
        "anomalies": [{"code": "FLAT_CONFIDENCE_COLLAPSE"}],
    }


def test_aggregate_mass_weights_traceability_and_keeps_failed_attempts():
    rows = [
        _filing(toc=1.0, passed=9, total=9),
        _filing(split="holdout", toc=5.0, passed=0, total=1),
        _filing(kind="PROSPECTUS", toc=9.0, passed=0, total=0),
        {"filename": "broken.pdf", "filing_type": "UNKNOWN", "errors": {"cover": "bad PDF"}},
    ]
    summary = aggregate_corpus_results(rows)
    all_filings = summary["overall"]
    assert all_filings["filings_evaluated"] == 4
    assert all_filings["total_pages"] == 9
    assert all_filings["zero_crash_rate_pct"] == Decimal(75)
    assert all_filings["toc_seconds"] == {"samples": 3, "median": 5, "p95": 9}
    assert all_filings["median_sentinel_coverage_pct"] == Decimal(100)
    assert all_filings["strict_excerpt_traceability_pct"] == Decimal(90)
    assert all_filings["confidence_spread"]["flat_collapse_filings"] == 3
    assert all_filings["anomalies"]["FLAT_CONFIDENCE_COLLAPSE"] == 3
    assert summary["by_filing_type"]["RHP"]["filings_evaluated"] == 2
    assert summary["by_filing_type"]["PROSPECTUS"]["strict_excerpt_traceability_pct"] is None
    assert summary["by_filing_type"]["DRHP"]["zero_crash_rate_pct"] is None
    assert summary["rhp_by_split"]["holdout"]["strict_excerpt_traceability_pct"] == Decimal(0)
    assert summary["rhp_by_split"]["dev"]["filings_evaluated"] == 1


def test_aggregate_counts_extracted_facts_when_traceability_crashes():
    failure = _filing()
    del failure["traceability"]
    failure["non_null_fields"] = 3
    failure["errors"]["traceability"] = "verification failed"
    overall = aggregate_corpus_results([_filing(), failure])["overall"]
    assert overall["strict_excerpt_traceability_counts"] == {"passed": 1, "total": 4}
    assert overall["strict_excerpt_unchecked_fields"] == 3
    assert overall["strict_excerpt_traceability_pct"] == Decimal(25)
    assert overall["zero_crash_rate_pct"] == Decimal(50)


def test_example_manifest():
    entries = list(HARNESS["load_manifest"](EVAL / "sebi_rhp_manifest.example.json").values())
    assert len(entries) == len({row["slug"] for row in entries}) == 16
    assert len({row["issuer"] for row in entries}) == 16
    assert Counter(row["split"] for row in entries) == {"dev": 8, "holdout": 8}
    assert Counter(row["segment"] for row in entries) == {"MAINBOARD": 12, "SME": 4}
    assert Counter((row["split"], row["segment"]) for row in entries) == {
        ("dev", "MAINBOARD"): 6,
        ("dev", "SME"): 2,
        ("holdout", "MAINBOARD"): 6,
        ("holdout", "SME"): 2,
    }
    assert all(row["filing_type"] == "RHP" and row["sector"] for row in entries)
    public_hosts = {
        "www.sebi.gov.in",
        "nsearchives.nseindia.com",
        "www.bseindia.com",
        "ganeshgreen.com",
        "www.bawejastudios.com",
        "www.threempaper.com",
    }
    for row in entries:
        for link in (row["source_url"], row.get("pdf_url", row["source_url"])):
            parsed = urlsplit(link)
            assert parsed.scheme == "https" and parsed.hostname in public_hosts


def test_markdown_is_clean_and_shows_observed_filing_type():
    rows = [_filing(kind="PROSPECTUS")]
    rows[0].update(filename="synthetic \N{EM DASH} filing.pdf", metadata={"filing_type": "RHP"})
    markdown = render_markdown_report(
        {
            "filings": rows,
            "summary": aggregate_corpus_results(rows),
            "timing_scope": "Synthetic benchmark",
        }
    )
    assert markdown.startswith("# Multi-IPO benchmark\n\n")
    assert "\N{EM DASH}" not in markdown
    assert "## Confidence spread and red flags" in markdown
    assert "| synthetic - filing.pdf | PROSPECTUS | RHP |" in markdown
    assert "| RHP | 0 |" in markdown
