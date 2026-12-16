"""SYNTHETIC DEMO DATA benchmark tests. Copyright (c) Dev Kumar Sharma."""

import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest

EVAL = Path(__file__).resolve().parents[2] / "eval"
HARNESS = run_path(str(EVAL / "run_multi_ipo_benchmark.py"))
classify_cover_filing_type = HARNESS["classify_cover_filing_type"]
detect_field_anomalies = HARNESS["detect_field_anomalies"]
summarize_confidence_distribution = HARNESS["summarize_confidence_distribution"]
aggregate_corpus_results = HARNESS["aggregate_corpus_results"]
render_markdown_report = HARNESS["render_markdown_report"]
numeric_token_on_page = HARNESS["numeric_token_on_page"]
sentinel_fields = HARNESS["sentinel_fields"]
load_semantic_gold = HARNESS["load_semantic_gold"]
compare_semantic_field = HARNESS["compare_semantic_field"]
score_holdout_semantics = HARNESS["score_holdout_semantics"]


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


def _label(expected="100.25", unit="INR_CR", **extra):
    return {"expected": expected, "unit": unit, "page": 1,
            "source_note": "SYNTHETIC DEMO DATA source excerpt", **extra}


def _gold(fields=None):
    return {"schema_version": "1.0", "filings": {"synthetic.pdf": {
        "issuer": "SYNTHETIC DEMO DATA", "segment": "MAINBOARD", "split": "holdout",
        "fields": fields if fields is not None else {"revenue_fy25": _label()},
    }}}


def _fact(value="100.25", key="revenue_fy25", unit="INR_CR", **extra):
    return {"field_key": key, "value": value, "unit": unit, **extra}


def test_load_semantic_gold_and_primary_source_labels():
    gold = load_semantic_gold(EVAL / "public_rhp_holdout_gold.json")
    assert len(gold["filings"]) == 6
    assert sum(len(filing["fields"]) for filing in gold["filings"].values()) == 44
    swara = gold["filings"]["12_swara_baby_rhp.pdf"]["fields"]
    assert swara["pat_fy26"]["expected"] == "95.589"
    assert swara["revenue_fy26"]["expected"] == "1163.90"
    assert swara["revenue_fy26"]["page"] == 480
    assert "net_worth_fy26" not in swara  # Raw excerpt has no year header.
    encube = gold["filings"]["11_encube_ethicals_rhp.pdf"]["fields"]
    assert encube["offer_structure"]["expected"] == "OFS_ONLY"
    assert "issue_close_date" not in encube  # Closing year was truncated.
    three_m = gold["filings"]["14_three_m_paper_sme_rhp.pdf"]["fields"]
    assert three_m["diluted_eps_fy23"]["expected"] == "5.05"
    assert three_m["diluted_eps_fy24"]["expected"] == "8.60"
    assert "revenue_fy24" not in three_m
    assert "\N{EM DASH}" not in json.dumps(gold, ensure_ascii=False)


@pytest.mark.parametrize("change", [
    {"expected": 1.25}, {"expected": None}, {"expected": "NaN"},
    {"expected": "Infinity"}, {"unit": "UNKNOWN"}, {"page": 0},
    {"page": True}, {"source_note": ""}, {"expected": "2026-02-31", "unit": "DATE"},
])
def test_gold_rejects_invalid_labels(tmp_path, change):
    path = tmp_path / "gold.json"
    path.write_text(json.dumps(_gold({"test": _label(**change)})), encoding="utf-8")
    with pytest.raises(ValueError):
        load_semantic_gold(path)


@pytest.mark.parametrize("payload", [[], {}, {"schema_version": "2.0"},
                                         {"schema_version": "1.0", "filings": {}}])
def test_gold_rejects_invalid_schema(tmp_path, payload):
    path = tmp_path / "gold.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError):
        load_semantic_gold(path)


def test_gold_rejects_duplicate_json_keys(tmp_path):
    path = tmp_path / "gold.json"
    path.write_text('{"schema_version": "1.0", "schema_version": "1.0"}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate semantic gold key"):
        load_semantic_gold(path)


@pytest.mark.parametrize("actual,expected_status", [
    ("100.250", "exact_match"), ("100.26", "exact_match"),
    ("100.26000000000000000001", "value_mismatch"),
    ("-100.25", "sign_error"), ("1002.5", "unit_scale_error"),
    ("10025", "unit_scale_error"), ("10.025", "unit_scale_error"),
    ("1.0025", "unit_scale_error"), ("1003", "unit_scale_error"),
    ("1050", "value_mismatch"), ("99", "value_mismatch"),
    (None, "missing"), ("  ", "missing"), ("garbage", "value_mismatch"),
    ("NaN", "value_mismatch"), ("Infinity", "value_mismatch"),
    (100.25, "value_mismatch"),
])
def test_exact_decimal_classification(actual, expected_status):
    assert compare_semantic_field("revenue_fy25", _label(), _fact(actual)) == expected_status


def test_source_rounding_integer_tolerances_and_zero():
    label = _label(raw_pdf_unit="INR_MILLION")
    assert compare_semantic_field("revenue_fy25", label, _fact("100.255")) == "exact_match"
    assert compare_semantic_field("revenue_fy25", label, _fact("100.25500000001")) == "value_mismatch"
    label["raw_pdf_unit"] = "INR_LAKH"
    assert compare_semantic_field("revenue_fy25", label, _fact("100.245")) == "exact_match"
    for key, unit in [("face_value", "INR"), ("ofs_shares", "SHARES"),
                      ("count", "COUNT"), ("days", "DAYS")]:
        assert compare_semantic_field(key, _label("10", unit), _fact("10.001", key, unit)) == "value_mismatch"
    assert compare_semantic_field("pat_fy25", _label("0"), _fact("-0")) == "exact_match"
    assert compare_semantic_field("pat_fy25", _label("0"), _fact("10")) == "value_mismatch"
    assert compare_semantic_field("pat_fy25", _label("-100.25"), _fact("100.25")) == "sign_error"


def test_numeric_units_and_exact_large_share_values():
    assert compare_semantic_field("revenue_fy25", _label(), _fact("1002.5", unit="INR_MILLION")) == "exact_match"
    assert compare_semantic_field("revenue_fy25", _label(), _fact(unit="PCT")) == "value_mismatch"
    assert compare_semantic_field("ofs_shares", _label("9007199254740993", "SHARES"),
                                  _fact("9007199254740992", "ofs_shares", "SHARES")) == "value_mismatch"
    assert compare_semantic_field("pat_fy25", _label("-123.45"), _fact("(1,234.5)", unit="INR_MILLION")) == "exact_match"
    # Unit conversion must retain differences beyond the default 28-digit context.
    label = _label("123456789012345678901234567890.02")
    actual = _fact("1234567890123456789012345678900.2", unit="INR_MILLION")
    assert compare_semantic_field("revenue_fy25", label, actual) == "exact_match"
    actual["value"] = "1234567890123456789012345678900.4"
    assert compare_semantic_field("revenue_fy25", label, actual) == "value_mismatch"


@pytest.mark.parametrize("key,expected,actual,status", [
    ("cin", "ABC123", " abc123\n", "exact_match"),
    ("issuer_name", "Example Limited", " example \n LIMITED ", "exact_match"),
    ("offer_structure", "OFS_ONLY", "MIXED_FRESH_AND_OFS", "value_mismatch"),
    ("issue_open_date", "2026-12-03", "2026-12-03", "exact_match"),
    ("issue_open_date", "2026-12-03", "2026-12-02", "value_mismatch"),
    ("cin", "ABC123", None, "missing"),
])
def test_semantic_text_and_dates(key, expected, actual, status):
    unit = "DATE" if key.endswith("date") else "TEXT"
    assert compare_semantic_field(key, _label(expected, unit), _fact(actual, key, unit)) == status


def test_semantic_period_checks_and_conflicting_duplicates():
    row = _filing(split="holdout")
    for facts in [
        [_fact(period="FY24")], [_fact(period="H1FY25")], [_fact(period_months=6)],
        [_fact(key="revenue_fy24", period="FY24")],
        [_fact(key="revenue_stub", period="H1FY25")],
    ]:
        row["facts"] = facts
        result = score_holdout_semantics([row], _gold())
        assert result["wrong_periods"] == 1
        assert result["missing_fields"] == 0
        assert result["emitted_gold_fields"] == 1
    row["facts"] = [_fact(key="revenue_fy2025", period="FY2025", period_months=12)]
    assert score_holdout_semantics([row], _gold())["exact_matches"] == 1
    row["facts"] = [_fact(), _fact("50")]
    result = score_holdout_semantics([row], _gold())
    assert result["exact_matches"] == 0
    assert result["gold_fields_evaluated"] == 1
    assert len(result["mismatches"][0]["actual"]) == 2


def test_semantic_missing_gold_missing_values_and_weighted_metrics():
    row = _filing(split="holdout")
    row["facts"] = [_fact(), _fact("-10", "pat_fy25"), _fact(None, "cin", "TEXT")]
    gold = _gold({"revenue_fy25": _label(), "pat_fy25": _label("10"),
                  "cin": _label("ABC123", "TEXT"), "face_value": _label("1", "INR")})
    other = {**_filing(split="holdout"), "filename": "unlabeled.pdf"}
    result = score_holdout_semantics([row, other], gold)
    assert result["gold_fields_evaluated"] == 4
    assert result["semantic_accuracy_pct"] == Decimal(25)
    assert result["precision_on_emitted_pct"] == Decimal(50)
    assert result["missing_fields"] == 2
    assert result["sign_errors"] == 1
    assert result["holdout_filings_without_gold"] == ["unlabeled.pdf"]
    assert score_holdout_semantics([row], None)["semantic_accuracy_pct"] is None
    assert score_holdout_semantics([], gold)["gold_filings_not_evaluated"] == ["synthetic.pdf"]
    # A failed parser is still an attempted filing and all its gold labels are missing.
    row.pop("facts")
    result = score_holdout_semantics([row], gold)
    assert result["missing_fields"] == 4
    assert result["precision_on_emitted_pct"] is None


def test_period_shift_in_conflicting_eps_candidates():
    gold = _gold({"diluted_eps_fy24": _label("8.60", "INR"),
                  "diluted_eps_fy23": _label("5.05", "INR")})
    row = _filing(split="holdout")
    row["facts"] = [_fact("8.6", "diluted_eps_fy24", "INR"),
                    _fact("8.6", "diluted_eps_fy23", "INR", citation={"page_number": 1}),
                    _fact("5.05", "diluted_eps_fy23", "INR")]
    result = score_holdout_semantics([row], gold)
    assert result["exact_matches"] == result["wrong_periods"] == 1
    # A coincident value on an unrelated cited page cannot prove a period shift.
    row["facts"][1]["citation"] = {"page_number": 99}
    assert score_holdout_semantics([row], gold)["value_mismatches"] == 1
    row["facts"][1].pop("citation")
    assert score_holdout_semantics([row], gold)["value_mismatches"] == 1


def test_missing_placeholder_does_not_hide_emitted_fact_and_aggregate_is_weighted():
    gold = _gold({"cin": _label("ABC", "TEXT")})
    gold["filings"]["second.pdf"] = {
        "issuer": "SYNTHETIC DEMO DATA second", "segment": "SME", "split": "holdout",
        "fields": {"cin": _label("DEF", "TEXT"), "pat_fy25": _label("10"),
                   "revenue_fy25": _label()},
    }
    rows = [{"filename": "synthetic.pdf", "facts": [_fact(None, "cin", "TEXT"),
                                                     _fact("ABC", "cin", "TEXT")]},
            {"filename": "second.pdf", "facts": []}]
    result = score_holdout_semantics(rows, gold)
    assert result["exact_matches"] == 1
    assert result["missing_fields"] == 3
    assert result["semantic_accuracy_pct"] == Decimal(25)
    assert result["filings"][0]["semantic_accuracy_pct"] == Decimal(100)
    assert result["filings"][1]["semantic_accuracy_pct"] == Decimal(0)


@pytest.mark.parametrize("unit", ["INR", "INR_CR", "INR_LAKH", "INR_MILLION",
                                  "PCT", "X", "DAYS", "COUNT", "SHARES"])
def test_all_numeric_units_use_decimal(unit):
    assert compare_semantic_field("number", _label("100", unit),
                                  _fact("100.00", "number", unit)) == "exact_match"


def test_semantic_markdown_table_and_mismatches():
    row = _filing(split="holdout")
    row["facts"] = [_fact("-100.25")]
    markdown = render_markdown_report({"filings": [row], "timing_scope": "SYNTHETIC DEMO DATA",
                                      "summary": aggregate_corpus_results([row], _gold())})
    assert "## Holdout semantic accuracy" in markdown
    assert "| Aggregate | 1 | 1 | 0 | 0.00 | 0.00 | 1 | 0 | 0 | 0 | 0 |" in markdown
    assert "| synthetic.pdf | revenue_fy25 | sign_error |" in markdown
    assert "\N{EM DASH}" not in markdown
    assert "Not evaluated: no semantic gold loaded" in render_markdown_report({
        "filings": [row], "timing_scope": "SYNTHETIC DEMO DATA",
        "summary": aggregate_corpus_results([row]),
    })


@pytest.mark.parametrize("options", [["--auto-gold"], ["--gold-json"], ["--gold-json", "PATH"]])
def test_cli_gold_options(tmp_path, monkeypatch, options):
    path = tmp_path / "gold.json"
    path.write_text(json.dumps(_gold()), encoding="utf-8")
    (tmp_path / "synthetic.pdf").write_bytes(b"SYNTHETIC DEMO DATA")
    row = _filing(split="holdout")
    row["facts"] = [_fact()]
    main = HARNESS["main"]
    monkeypatch.setitem(main.__globals__, "DEFAULT_GOLD", path)
    monkeypatch.setitem(main.__globals__, "benchmark_filing", lambda *args: row)
    output = tmp_path / "report.json"
    markdown = tmp_path / "report.md"
    options = [str(path) if value == "PATH" else value for value in options]
    assert main(["--corpus-dir", str(tmp_path), "--json-out", str(output),
                 "--md-out", str(markdown), *options]) == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["summary"]["holdout_semantic_accuracy"]["exact_matches"] == 1
    assert report["summary"]["holdout_semantic_accuracy"]["semantic_accuracy_pct"] == "100"
    assert "## Holdout semantic accuracy" in markdown.read_text(encoding="utf-8")
    assert "\N{EM DASH}" not in output.read_text(encoding="utf-8")


def test_cli_auto_gold_absent_and_explicit_missing_gold(tmp_path, monkeypatch):
    path = tmp_path / "absent.json"
    main = HARNESS["main"]
    monkeypatch.setitem(main.__globals__, "DEFAULT_GOLD", path)
    monkeypatch.setitem(main.__globals__, "benchmark_filing", lambda *args: _filing())
    (tmp_path / "synthetic.pdf").write_bytes(b"SYNTHETIC DEMO DATA")
    output = tmp_path / "report.json"
    args = ["--corpus-dir", str(tmp_path), "--json-out", str(output)]
    assert main([*args, "--auto-gold"]) == 0
    assert json.loads(output.read_text(encoding="utf-8"))["summary"]["holdout_semantic_accuracy"]["status"] == "no_gold"
    with pytest.raises(SystemExit) as error:
        main([*args, "--gold-json"])
    assert error.value.code == 2


def test_cli_cannot_overwrite_gold(tmp_path, monkeypatch):
    path = tmp_path / "gold.json"
    original = json.dumps(_gold())
    path.write_text(original, encoding="utf-8")
    main = HARNESS["main"]
    monkeypatch.setitem(main.__globals__, "DEFAULT_GOLD", path)
    with pytest.raises(SystemExit) as error:
        main(["--corpus-dir", str(tmp_path), "--gold-json", str(path),
              "--json-out", str(path)])
    assert error.value.code == 2
    assert path.read_text(encoding="utf-8") == original
