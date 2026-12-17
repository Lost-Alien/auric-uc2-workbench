"""Lane 2 Adversarial Fault-Injection (FAULT-01..FAULT-15), AST Guard & Tonbo Math Oracle Tests.

Verifies every deterministic invariant of ``backend/app/engine/``:
- AST guard: ZERO LLM or network imports anywhere in ``backend/app/engine/``.
- Pure ``decimal.Decimal`` math (unrounded compute, ROUND_HALF_UP display, ROUND_FLOOR caps).
- All 15 UC2 fault-injection scenarios (FAULT-01 through FAULT-15).
- Exact Real Tonbo Imaging India Ltd. math oracle + AU Bank bid-sizing verification.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import ast
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from app.contracts.schemas import (
    AnchorInvestorRow,
    BidSimulationRequest,
    DealBundle,
    DealSummary,
    DocumentRecord,
    ExtractedFieldRecord,
    ICNoteSection,
    PeerCompanyRow,
    SourceCitation,
)
from app.engine import (
    apply_override_cascade,
    compute_metrics,
    evaluate_policy,
    load_policy_config,
    reconcile_fields,
    simulate_bid,
)

FORBIDDEN_IMPORT_PREFIXES = (
    "openai",
    "anthropic",
    "google",
    "boto3",
    "botocore",
    "ollama",
    "httpx",
    "requests",
    "urllib",
    "urllib3",
    "aiohttp",
    "http",
    "socket",
    "app.llm",
)


@pytest.fixture(autouse=True)
def use_public_policy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AURIC_LOCAL_BASELINES_PATH", str(tmp_path / "absent.yaml"))


# ---------------------------------------------------------------------------
# Test Helpers
# ---------------------------------------------------------------------------


def _cite(
    doc_id: str = "doc_rhp",
    file_name: str = "RHP.pdf",
    page: int = 1,
    section: str = "Issue Summary",
    ocr_engine: str = "pdfplumber",
) -> SourceCitation:
    return SourceCitation(
        doc_id=doc_id,
        file_name=file_name,
        page_number=page,
        section=section,
        excerpt=f"Extracted from {file_name} p.{page}",
        ocr_engine=ocr_engine,
    )


def _fld(
    deal_id: str,
    key: str,
    value: str | None,
    *,
    unit: str = "INR_CR",
    category: str = "financial",
    period: str = "ISSUE",
    period_months: int | None = None,
    source_tier: int = 1,
    confidence: float = 0.99,
    doc_id: str = "doc_rhp",
    file_name: str = "RHP.pdf",
    page: int = 1,
    is_mandatory: bool = True,
    criticality: str = "CRITICAL",
    validation_status: str = "EXTRACTED",
) -> ExtractedFieldRecord:
    return ExtractedFieldRecord(
        deal_id=deal_id,
        revision_id=1,
        field_key=key,
        field_name=key.replace("_", " ").title(),
        category=category,  # type: ignore[arg-type]
        raw_value=value,
        value=value,
        unit=unit,  # type: ignore[arg-type]
        period=period,
        period_months=period_months,
        source_tier=source_tier,  # type: ignore[arg-type]
        citation=_cite(doc_id=doc_id, file_name=file_name, page=page),
        confidence=confidence,
        validation_status=validation_status,  # type: ignore[arg-type]
        is_mandatory=is_mandatory,
        criticality=criticality,  # type: ignore[arg-type]
    )


def _bharat_optics_v1_bundle() -> tuple[DealBundle, BidSimulationRequest]:
    """Build canonical SYNTHETIC DEMO DATA fixture: BharatOptics Precision Ltd. (v1 @ ₹102)."""
    deal = DealSummary(
        deal_id="deal_bharat_synth",
        issuer_name="BharatOptics Precision Ltd. (SYNTHETIC DEMO DATA)",
        symbol="BHARATOPT",
        segment="MAINBOARD",
        offer_structure="OFS_ONLY",
        is_synthetic=True,
        active_revision=1,
    )
    docs = [
        DocumentRecord(
            doc_id="doc_bo_rhp",
            deal_id=deal.deal_id,
            file_name="BharatOptics_RHP_SYNTHETIC.pdf",
            doc_type="RHP",
            source_tier=1,
            sha256="1" * 64,
            page_count=120,
        ),
        DocumentRecord(
            doc_id="doc_bo_fe",
            deal_id=deal.deal_id,
            file_name="FE_PriceBand_EN_SYNTHETIC.pdf",
            doc_type="PRICE_BAND_AD",
            source_tier=2,
            language="en",
            sha256="2" * 64,
            page_count=1,
        ),
    ]
    fields = [
        _fld(deal.deal_id, "offer_price_upper", "102", unit="INR", category="issue", source_tier=2, doc_id="doc_bo_fe", file_name="FE_PriceBand_EN_SYNTHETIC.pdf"),
        _fld(deal.deal_id, "offer_price_lower", "102", unit="INR", category="issue", source_tier=2, doc_id="doc_bo_fe", file_name="FE_PriceBand_EN_SYNTHETIC.pdf"),
        _fld(deal.deal_id, "face_value", "2", unit="INR", category="issue", doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "post_issue_shares", "200000000", unit="SHARES", category="issue", doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "total_offer_shares", "40000000", unit="SHARES", category="issue", doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "lot_size", "150", unit="COUNT", category="issue", source_tier=2, doc_id="doc_bo_fe"),
        _fld(deal.deal_id, "credit_rating", "CRISIL A- (Stable)", unit="RATING", category="governance", source_tier=2, doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "revenue_fy26", "520.00", period="FY26", period_months=12, doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "revenue_fy25", "450.00", period="FY25", period_months=12, doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "revenue_fy24", "380.00", period="FY24", period_months=12, doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "ebitda_fy26", "110.00", period="FY26", period_months=12, doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "pat_fy26", "60.00", period="FY26", period_months=12, doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "pat_fy25", "52.00", period="FY25", period_months=12, doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "pat_fy24", "40.00", period="FY24", period_months=12, doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "total_debt_fy26", "30.00", period="FY26", period_months=12, doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "cash_and_eq_fy26", "45.00", period="FY26", period_months=12, doc_id="doc_bo_rhp"),
        _fld(deal.deal_id, "net_worth_fy26", "300.00", period="FY26", period_months=12, doc_id="doc_bo_rhp"),
    ]
    bid_req = BidSimulationRequest(
        proposed_application_cr="15.00",
        expected_qib_oversubscription_x="1",
        existing_au_shares=0,
        existing_industry_group_allotment_cr="17.00",
        existing_mainboard_pipeline_cr="1000.00",
        existing_equity_portfolio_cr="15.00",
    )
    active, gate_excs = reconcile_fields(deal.deal_id, 1, fields, docs)
    metrics, calc_excs = compute_metrics(deal, active, [], [])
    tests, _, pol_excs = evaluate_policy(deal, active, metrics, bid_request=bid_req)

    ic_sections = [
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="exec_summary", section_name="1. Executive Summary", order_index=1, reviewer_status="APPROVED"),
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="company_profile", section_name="2. Company Profile", order_index=2, reviewer_status="APPROVED"),
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="strengths", section_name="5. Key Strengths", order_index=5, reviewer_status="APPROVED"),
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="valuation", section_name="7. Valuation & Pricing", order_index=7, reviewer_status="APPROVED"),
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="compliance", section_name="9. Policy Compliance", order_index=9, reviewer_status="APPROVED"),
    ]
    bundle = DealBundle(
        deal=deal,
        documents=docs,
        fields=fields,
        metrics=metrics,
        compliance_tests=tests,
        exceptions=gate_excs + calc_excs + pol_excs,
        ic_sections=ic_sections,
    )
    return bundle, bid_req


# ---------------------------------------------------------------------------
# 0. AST Zero-LLM / Zero-Network Guard Test
# ---------------------------------------------------------------------------


def test_engine_ast_zero_llm_or_network_imports() -> None:
    """Every Python file under backend/app/engine/ MUST have ZERO LLM/network imports."""
    engine_dir = Path(__file__).resolve().parents[1] / "app" / "engine"
    py_files = sorted(engine_dir.rglob("*.py"))
    assert len(py_files) >= 5, f"Expected at least 5 engine files, found {len(py_files)}"

    violations: list[str] = []
    for py_file in py_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for bad in FORBIDDEN_IMPORT_PREFIXES:
                        if alias.name == bad or alias.name.startswith(f"{bad}."):
                            violations.append(f"{py_file.name}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                for bad in FORBIDDEN_IMPORT_PREFIXES:
                    if node.module == bad or node.module.startswith(f"{bad}."):
                        violations.append(f"{py_file.name}: from {node.module} import ...")

    assert violations == [], f"Forbidden LLM/network imports inside engine/: {violations}"


# ---------------------------------------------------------------------------
# FAULT-01 through FAULT-15
# ---------------------------------------------------------------------------


def test_fault_01_missing_credit_rating_never_fabricated_or_passed() -> None:
    """FAULT-01: Missing credit rating stays null -> MISSING_FIELD + MANUAL_REVIEW."""
    deal = DealSummary(issuer_name="Missing Rating Co", segment="MAINBOARD")
    fields = [
        _fld(deal.deal_id, "credit_rating", None, unit="RATING", category="governance", criticality="CRITICAL"),
        _fld(deal.deal_id, "post_issue_shares", "200000000", unit="SHARES", category="issue"),
        _fld(deal.deal_id, "offer_price_upper", "150", unit="INR", category="issue"),
    ]
    active, gate_excs = reconcile_fields(
        deal.deal_id, 1, fields, [], mandatory_keys=["credit_rating"]
    )
    assert active["credit_rating"].value is None
    assert active["credit_rating"].validation_status == "MISSING_CRITICAL"
    assert any(
        e.category == "MISSING_FIELD" and e.severity == "CRITICAL" and e.target_key == "credit_rating"
        for e in gate_excs
    )

    metrics, _ = compute_metrics(deal, active, [], [])
    tests, _, _ = evaluate_policy(deal, active, metrics)
    rating_test = next(t for t in tests if t.rule_key == "RULE_CREDIT_RATING")
    assert rating_test.status == "MANUAL_REVIEW"
    assert rating_test.actual_value is None
    assert rating_test.auto_blocked_reason is not None


def test_fault_02_cross_lingual_conflict_never_silently_auto_picked() -> None:
    """FAULT-02: Hindi Jansatta ₹690 vs EN FE ₹700 -> OPEN CONFLICTING_VALUE; Tier-6 excluded."""
    deal = DealSummary(issuer_name="Cross Lingual IPO", segment="MAINBOARD")
    docs = [
        DocumentRecord(
            doc_id="doc_fe",
            deal_id=deal.deal_id,
            file_name="Financial_Express_EN.pdf",
            doc_type="PRICE_BAND_AD",
            source_tier=2,
            language="en",
            sha256="a" * 64,
        ),
        DocumentRecord(
            doc_id="doc_jan",
            deal_id=deal.deal_id,
            file_name="Jansatta_HI.pdf",
            doc_type="PRICE_BAND_AD",
            source_tier=2,
            language="hi",
            sha256="b" * 64,
        ),
        DocumentRecord(
            doc_id="doc_prev",
            deal_id=deal.deal_id,
            file_name="Prior_IC_Note_2025.docx",
            doc_type="PREVIOUS_NOTE",
            source_tier=6,
            language="en",
            sha256="c" * 64,
        ),
    ]
    fe_field = _fld(
        deal.deal_id, "offer_price_upper", "700", unit="INR", category="issue",
        source_tier=2, confidence=0.96, doc_id="doc_fe", file_name="Financial_Express_EN.pdf",
    )
    hi_field = _fld(
        deal.deal_id, "offer_price_upper", "690", unit="INR", category="issue",
        source_tier=2, confidence=0.88, doc_id="doc_jan", file_name="Jansatta_HI.pdf",
    )
    tier6_only = _fld(
        deal.deal_id, "credit_rating", "AAA Stable", unit="RATING", category="governance",
        source_tier=6, confidence=0.99, doc_id="doc_prev", file_name="Prior_IC_Note_2025.docx",
    )

    active, excs = reconcile_fields(
        deal.deal_id,
        1,
        [hi_field, fe_field, tier6_only],
        docs,
        mandatory_keys=["credit_rating"],
    )

    # Conflict raised, NOT silently auto-picked
    conflict_excs = [e for e in excs if e.category == "CONFLICTING_VALUE" and e.target_key == "offer_price_upper"]
    assert len(conflict_excs) == 1
    ce = conflict_excs[0]
    assert ce.severity == "HIGH"
    assert ce.status == "OPEN"
    assert len(ce.candidates) == 2
    assert {c["value"] for c in ce.candidates} == {"690", "700"}
    assert ce.suggested_tier1_id == fe_field.field_id  # Display hint ONLY
    assert active["offer_price_upper"].validation_status == "CONFLICT"
    assert active["offer_price_upper"].is_active is False

    # Tier 6 PREVIOUS_NOTE NEVER used as primary factual evidence
    assert "credit_rating" not in active
    assert any(e.category == "MISSING_FIELD" and e.target_key == "credit_rating" for e in excs)


def test_fault_03_split_market_cap_band_conditional() -> None:
    """FAULT-03: Lower M-Cap ₹1,950 Cr / Upper ₹2,050 Cr -> CONDITIONAL with dual-band note."""
    deal = DealSummary(issuer_name="Split Band Ltd", segment="MAINBOARD")
    active = {
        "post_issue_shares": _fld(deal.deal_id, "post_issue_shares", "100000000", unit="SHARES", category="issue"),
        "offer_price_lower": _fld(deal.deal_id, "offer_price_lower", "195", unit="INR", category="issue"),
        "offer_price_upper": _fld(deal.deal_id, "offer_price_upper", "205", unit="INR", category="issue"),
    }
    metrics, _ = compute_metrics(deal, active, [], [])
    m_by_k = {m.metric_key: m for m in metrics}
    assert m_by_k["post_issue_mcap_lower_cr"].result == "1950"
    assert m_by_k["post_issue_mcap_upper_cr"].result == "2050"

    tests, _, _ = evaluate_policy(deal, active, metrics)
    mcap_test = next(t for t in tests if t.rule_key == "RULE_MIN_MCAP_2000CR")
    assert mcap_test.status == "CONDITIONAL"
    assert mcap_test.reviewer_note is not None
    assert "1950" in mcap_test.reviewer_note and "2050" in mcap_test.reviewer_note


def test_fault_04_exact_mcap_boundary_unrounded_precision() -> None:
    """FAULT-04: ₹1,999.99999 Cr -> FAIL vs ₹2,000.00000 Cr -> PASS."""
    deal = DealSummary(issuer_name="Boundary MCap Co", segment="MAINBOARD")

    # 200,000,000 * 99.9999995 / 1e7 = 1999.99999 Cr -> MUST FAIL
    active_below = {
        "post_issue_shares": _fld(deal.deal_id, "post_issue_shares", "200000000", unit="SHARES", category="issue"),
        "offer_price_lower": _fld(deal.deal_id, "offer_price_lower", "99.9999995", unit="INR", category="issue"),
        "offer_price_upper": _fld(deal.deal_id, "offer_price_upper", "99.9999995", unit="INR", category="issue"),
    }
    metrics_below, _ = compute_metrics(deal, active_below, [], [])
    m_below = {m.metric_key: m for m in metrics_below}
    assert m_below["post_issue_mcap_upper_cr"].result == "1999.99999"
    tests_below, sim_below, _ = evaluate_policy(deal, active_below, metrics_below)
    assert next(t for t in tests_below if t.rule_key == "RULE_MIN_MCAP_2000CR").status == "FAIL"
    assert sim_below.is_deal_eligible is False
    assert sim_below.max_valid_allotment_cr == "0"

    # 200,000,000 * 100 / 1e7 = 2000.00000 Cr -> MUST PASS
    active_exact = {
        "post_issue_shares": _fld(deal.deal_id, "post_issue_shares", "200000000", unit="SHARES", category="issue"),
        "offer_price_lower": _fld(deal.deal_id, "offer_price_lower", "100", unit="INR", category="issue"),
        "offer_price_upper": _fld(deal.deal_id, "offer_price_upper", "100", unit="INR", category="issue"),
    }
    metrics_exact, _ = compute_metrics(deal, active_exact, [], [])
    m_exact = {m.metric_key: m for m in metrics_exact}
    assert m_exact["post_issue_mcap_upper_cr"].result == "2000"
    tests_exact, _, _ = evaluate_policy(deal, active_exact, metrics_exact)
    assert next(t for t in tests_exact if t.rule_key == "RULE_MIN_MCAP_2000CR").status == "PASS"


def test_fault_05_strict_bank_holding_cap_exact_boundary() -> None:
    """FAULT-05: Strict < 1% Mainboard (exact 1.00000% FAIL, 0.999975% PASS) & < 5% SME."""
    deal_mb = DealSummary(issuer_name="Holding Cap MB", segment="MAINBOARD")
    active_mb = {
        "post_issue_shares": _fld(deal_mb.deal_id, "post_issue_shares", "200000000", unit="SHARES", category="issue"),
        "offer_price_upper": _fld(deal_mb.deal_id, "offer_price_upper", "100", unit="INR", category="issue"),
        "lot_size": _fld(deal_mb.deal_id, "lot_size", "1", unit="COUNT", category="issue"),
    }
    metrics_mb, _ = compute_metrics(deal_mb, active_mb, [], [])

    # Exact 1.00000%: 2,000,000 shares / 200,000,000 shares = 1% -> MUST FAIL
    bid_exact_1 = BidSimulationRequest(
        proposed_application_cr="20.00",
        expected_qib_oversubscription_x="1",
    )
    tests_fail, sim_fail, _ = evaluate_policy(deal_mb, active_mb, metrics_mb, bid_request=bid_exact_1)
    hold_fail = next(t for t in tests_fail if t.rule_key == "RULE_BANK_HOLDING_LT_1PCT")
    assert hold_fail.actual_value == "1"
    assert hold_fail.status == "FAIL"
    assert sim_fail.bank_holding_pass is False

    # 0.999975%: 1,999,950 shares / 200,000,000 shares -> MUST PASS
    bid_below_1 = BidSimulationRequest(
        proposed_application_cr="0",
        expected_qib_oversubscription_x="1",
        existing_au_shares=1_999_950,
    )
    tests_pass, sim_pass, _ = evaluate_policy(deal_mb, active_mb, metrics_mb, bid_request=bid_below_1)
    hold_pass = next(t for t in tests_pass if t.rule_key == "RULE_BANK_HOLDING_LT_1PCT")
    assert hold_pass.actual_value == "0.999975"
    assert hold_pass.status == "PASS"
    assert sim_pass.bank_holding_pass is True

    # SME strict < 5%: exact 5.00000% MUST FAIL
    deal_sme = DealSummary(issuer_name="Holding Cap SME", segment="SME")
    active_sme = {
        "post_issue_shares": _fld(deal_sme.deal_id, "post_issue_shares", "10000000", unit="SHARES", category="issue"),
        "offer_price_upper": _fld(deal_sme.deal_id, "offer_price_upper", "100", unit="INR", category="issue"),
        "lot_size": _fld(deal_sme.deal_id, "lot_size", "1", unit="COUNT", category="issue"),
    }
    metrics_sme, _ = compute_metrics(deal_sme, active_sme, [], [])
    bid_exact_5 = BidSimulationRequest(
        proposed_application_cr="5.00",
        expected_qib_oversubscription_x="1",
    )
    tests_sme_fail, sim_sme_fail, _ = evaluate_policy(deal_sme, active_sme, metrics_sme, bid_request=bid_exact_5)
    sme_hold = next(t for t in tests_sme_fail if t.rule_key == "RULE_SME_BANK_HOLDING_LT_5PCT")
    assert sme_hold.actual_value == "5"
    assert sme_hold.status == "FAIL"
    assert sim_sme_fail.bank_holding_pass is False


def test_fault_06_negative_pat_and_ebitda_guarded_as_neg_denom() -> None:
    """FAULT-06: Negative PAT / stub PAT / EBITDA -> NEG_DENOM + ExceptionRecord + Profitability FAIL."""
    deal = DealSummary(issuer_name="Loss Maker Ltd", segment="MAINBOARD")
    active = {
        "post_issue_shares": _fld(deal.deal_id, "post_issue_shares", "100000000", unit="SHARES", category="issue"),
        "offer_price_upper": _fld(deal.deal_id, "offer_price_upper", "250", unit="INR", category="issue"),
        "offer_price_lower": _fld(deal.deal_id, "offer_price_lower", "240", unit="INR", category="issue"),
        "pat_fy26": _fld(deal.deal_id, "pat_fy26", "-12.50", period="FY26", period_months=12),
        "pat_fy25": _fld(deal.deal_id, "pat_fy25", "10.00", period="FY25", period_months=12),
        "pat_fy24": _fld(deal.deal_id, "pat_fy24", "8.00", period="FY24", period_months=12),
        "pat_stub": _fld(deal.deal_id, "pat_stub", "-3.20", period="Q1FY27", period_months=3),
        "ebitda_fy26": _fld(deal.deal_id, "ebitda_fy26", "-5.00", period="FY26", period_months=12),
        "total_debt_fy26": _fld(deal.deal_id, "total_debt_fy26", "40.00", period="FY26"),
        "cash_and_eq_fy26": _fld(deal.deal_id, "cash_and_eq_fy26", "10.00", period="FY26"),
    }
    metrics, calc_excs = compute_metrics(deal, active, [], [])
    m = {x.metric_key: x for x in metrics}

    assert m["pe_upper_unrounded"].result is None
    assert m["pe_upper_unrounded"].exception_status == "NEG_DENOM"
    assert m["pe_lower_unrounded"].exception_status == "NEG_DENOM"
    assert m["pe_stub_annualized_guard"].result is None
    assert m["pe_stub_annualized_guard"].exception_status == "NEG_DENOM"
    assert m["ev_ebitda_upper"].result is None
    assert m["ev_ebitda_upper"].exception_status == "NEG_DENOM"
    assert any(e.category == "UNSUPPORTED_CALCULATION" and e.target_key == "pe_upper_unrounded" for e in calc_excs)
    assert any(e.category == "UNSUPPORTED_CALCULATION" and e.target_key == "pe_stub_annualized_guard" for e in calc_excs)

    tests, sim, _ = evaluate_policy(deal, active, metrics)
    assert next(t for t in tests if t.rule_key == "RULE_PROFITABILITY_3YR").status == "FAIL"
    assert sim.is_deal_eligible is False


def test_fault_07_zero_denominators_guarded_as_div_by_zero() -> None:
    """FAULT-07: Zero net worth / zero revenue -> DIV_BY_ZERO, zero crash, ExceptionRecord emitted."""
    deal = DealSummary(issuer_name="Zero Denom Co", segment="MAINBOARD")
    active = {
        "post_issue_shares": _fld(deal.deal_id, "post_issue_shares", "100000000", unit="SHARES", category="issue"),
        "offer_price_upper": _fld(deal.deal_id, "offer_price_upper", "220", unit="INR", category="issue"),
        "revenue_fy26": _fld(deal.deal_id, "revenue_fy26", "0", period="FY26", period_months=12),
        "ebitda_fy26": _fld(deal.deal_id, "ebitda_fy26", "10", period="FY26", period_months=12),
        "pat_fy26": _fld(deal.deal_id, "pat_fy26", "5", period="FY26", period_months=12),
        "total_debt_fy26": _fld(deal.deal_id, "total_debt_fy26", "25", period="FY26", period_months=12),
        "net_worth_fy26": _fld(deal.deal_id, "net_worth_fy26", "0", period="FY26", period_months=12),
    }
    metrics, calc_excs = compute_metrics(deal, active, [], [])
    m = {x.metric_key: x for x in metrics}

    for key in ("debt_to_equity_fy26", "ronw_fy26_pct", "pb_ratio_upper", "ebitda_margin_fy26_pct", "pat_margin_fy26_pct"):
        assert m[key].result is None
        assert m[key].exception_status == "DIV_BY_ZERO"
        assert any(e.category == "UNSUPPORTED_CALCULATION" and e.target_key == key for e in calc_excs)

    # Also verify negative net worth yields NEG_DENOM on debt_to_equity_fy26 & pb_ratio_upper
    active["net_worth_fy26"] = _fld(deal.deal_id, "net_worth_fy26", "-40", period="FY26", period_months=12)
    metrics_neg, calc_excs_neg = compute_metrics(deal, active, [], [])
    m_neg = {x.metric_key: x for x in metrics_neg}
    assert m_neg["debt_to_equity_fy26"].exception_status == "NEG_DENOM"
    assert m_neg["pb_ratio_upper"].exception_status == "NEG_DENOM"
    assert any(e.category == "UNSUPPORTED_CALCULATION" and e.target_key == "debt_to_equity_fy26" for e in calc_excs_neg)


def test_fault_08_stub_period_vs_full_fy_period_mismatch() -> None:
    """FAULT-08: 3M or 6M stub period vs 12M FY26 -> PERIOD_MISMATCH + UNSUPPORTED_CALCULATION."""
    deal = DealSummary(issuer_name="Stub Period Co", segment="MAINBOARD")
    for period_label, months in [("Q1FY27", 3), ("H1FY27", 6)]:
        active = {
            "revenue_fy26": _fld(deal.deal_id, "revenue_fy26", "400.00", period="FY26", period_months=12),
            "revenue_stub": _fld(deal.deal_id, "revenue_stub", "120.00", period=period_label, period_months=months),
        }
        metrics, calc_excs = compute_metrics(deal, active, [], [])
        m = {x.metric_key: x for x in metrics}
        stub_g = m["revenue_stub_vs_fy26_growth"]
        assert stub_g.result is None
        assert stub_g.exception_status == "PERIOD_MISMATCH"
        assert stub_g.display_value == "UNSUPPORTED (PERIOD_MISMATCH)"
        assert any(
            e.category == "UNSUPPORTED_CALCULATION" and e.target_key == "revenue_stub_vs_fy26_growth"
            for e in calc_excs
        )


def test_fault_09_stale_public_snapshot_flagged() -> None:
    """FAULT-09: PUBLIC_SNAPSHOT >24h old or is_stale=True -> STALE_MARKET_DATA."""
    deal = DealSummary(issuer_name="Stale Snapshot Co", segment="MAINBOARD")
    now = datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc)
    docs = [
        DocumentRecord(
            doc_id="doc_old_snap",
            deal_id=deal.deal_id,
            file_name="NSE_Subscription_Old.pdf",
            doc_type="PUBLIC_SNAPSHOT",
            source_tier=5,
            retrieved_at=now - timedelta(hours=30),
            sha256="d" * 64,
        ),
        DocumentRecord(
            doc_id="doc_fresh_snap",
            deal_id=deal.deal_id,
            file_name="NSE_Subscription_Fresh.pdf",
            doc_type="PUBLIC_SNAPSHOT",
            source_tier=5,
            retrieved_at=now - timedelta(hours=2),
            sha256="e" * 64,
        ),
    ]
    _, excs = reconcile_fields(deal.deal_id, 1, [], docs, reference_time=now)
    stale_excs = [e for e in excs if e.category == "STALE_MARKET_DATA"]
    assert len(stale_excs) == 1
    assert stale_excs[0].target_key == "doc_old_snap"
    assert "30.0h" in stale_excs[0].summary


def test_fault_10_low_ocr_confidence_flagged_and_ofs_zero_fresh_valid() -> None:
    """FAULT-10: OCR confidence 0.62 < 0.75 -> LOW_CONFIDENCE; 100% OFS fresh=0 valid."""
    deal = DealSummary(issuer_name="Low OCR Co", segment="MAINBOARD", offer_structure="OFS_ONLY")
    fields = [
        _fld(deal.deal_id, "offer_price_upper", "700", unit="INR", category="issue", confidence=0.62, source_tier=2),
        _fld(deal.deal_id, "total_offer_shares", "10000000", unit="SHARES", category="issue", confidence=0.98),
        _fld(deal.deal_id, "post_issue_shares", "50000000", unit="SHARES", category="issue", confidence=0.98),
    ]
    active, excs = reconcile_fields(deal.deal_id, 1, fields, [])
    low_excs = [e for e in excs if e.category == "LOW_CONFIDENCE" and e.target_key == "offer_price_upper"]
    assert len(low_excs) == 1
    assert active["offer_price_upper"].validation_status == "NEEDS_REVIEW"

    # 100% OFS has valid fresh_issue_size_upper_cr == "0" (not missing!)
    metrics, _ = compute_metrics(deal, active, [], [])
    m = {x.metric_key: x for x in metrics}
    assert m["fresh_issue_size_upper_cr"].result == "0"
    assert m["fresh_issue_size_upper_cr"].exception_status == "OK"


def test_fault_11_override_blank_rationale_rejected() -> None:
    """FAULT-11: Override with empty or whitespace rationale raises ValueError."""
    v1_bundle, bid_req = _bharat_optics_v1_bundle()
    for bad_reason in ("", "   \t\n  "):
        with pytest.raises(ValueError, match="rationale"):
            apply_override_cascade(
                bundle=v1_bundle,
                field_key="offer_price_upper",
                new_value="99",
                new_source_file="Corrigendum.pdf",
                reason=bad_reason,
                actor="vp_dcm",
                actor_role="REVIEWER",
                bid_request=bid_req,
            )
    assert v1_bundle.deal.active_revision == 1
    assert len(v1_bundle.audit_events) == 0


def test_fault_12_bharat_optics_102_to_99_cascade_and_immutability() -> None:
    """FAULT-12: BharatOptics ₹102 -> ₹99 flips M-Cap PASS->FAIL, zeroes bid cap, preserves v1."""
    v1_bundle, bid_req = _bharat_optics_v1_bundle()
    v1_snapshot_json = v1_bundle.model_dump_json()

    # Verify v1 baselines
    v1_m = {m.metric_key: m for m in v1_bundle.metrics}
    v1_t = {t.rule_key: t for t in v1_bundle.compliance_tests}
    v1_active = {f.field_key: f for f in v1_bundle.fields if f.is_active}
    v1_sim = simulate_bid(v1_bundle.deal, v1_active, v1_bundle.metrics, v1_bundle.compliance_tests, bid_req)

    assert v1_m["post_issue_mcap_upper_cr"].result == "2040"
    assert v1_t["RULE_MIN_MCAP_2000CR"].status == "PASS"
    assert v1_m["stop_loss_trigger_price"].result == "96.9"
    assert v1_sim.is_deal_eligible is True
    # Strict < 1% of 20 Cr shares = 1,999,999 -> floor to lot 150 = 13,333 lots * 150 = 1,999,950 shares * 102 / 1e7 = 20.39949 Cr
    assert v1_sim.max_valid_allotment_cr == "20.39949"

    # Trigger human override ₹102 -> ₹99
    v2_bundle, impact, audit_ev = apply_override_cascade(
        bundle=v1_bundle,
        field_key="offer_price_upper",
        new_value="99",
        new_source_file="NSE_Corrigendum_SYNTHETIC.pdf",
        reason="Corrigendum price-band notice verified against NSE exchange filing",
        actor="dcm_vp_reviewer",
        actor_role="REVIEWER",
        bid_request=bid_req,
    )

    # v1 MUST remain 100% immutable!
    assert v1_bundle.model_dump_json() == v1_snapshot_json
    assert v1_bundle.deal.active_revision == 1

    # Verify v2 recalculated state
    assert v2_bundle.deal.active_revision == 2
    v2_m = {m.metric_key: m for m in v2_bundle.metrics}
    v2_t = {t.rule_key: t for t in v2_bundle.compliance_tests}
    v2_active, _ = reconcile_fields(v2_bundle.deal.deal_id, 2, v2_bundle.fields, v2_bundle.documents)
    v2_sim = simulate_bid(v2_bundle.deal, v2_active, v2_bundle.metrics, v2_bundle.compliance_tests, bid_req)

    assert v2_m["post_issue_mcap_upper_cr"].result == "1980"
    assert v2_t["RULE_MIN_MCAP_2000CR"].status == "FAIL"
    assert v2_m["stop_loss_trigger_price"].result == "94.05"
    assert v2_sim.is_deal_eligible is False
    assert v2_sim.max_valid_allotment_cr == "0"
    assert v2_sim.max_valid_application_cr == "0"

    # Verify CascadeImpactSummary & selective IC section invalidation
    assert impact.trigger_key == "offer_price_upper"
    assert impact.from_revision == 1
    assert impact.to_revision == 2
    assert "post_issue_mcap_upper_cr" in impact.recomputed_metrics
    assert "stop_loss_trigger_price" in impact.recomputed_metrics
    assert any(
        fr["rule_key"] == "RULE_MIN_MCAP_2000CR"
        and fr["from_status"] == "PASS"
        and fr["to_status"] == "FAIL"
        for fr in impact.flipped_rules
    )
    assert {"exec_summary", "valuation", "compliance"}.issubset(set(impact.flagged_ic_sections))
    assert set(impact.preserved_approved_sections) == {"company_profile", "strengths"}

    v2_sec = {s.section_key: s for s in v2_bundle.ic_sections}
    assert v2_sec["exec_summary"].reviewer_status == "NEEDS_RE_REVIEW"
    assert v2_sec["valuation"].reviewer_status == "NEEDS_RE_REVIEW"
    assert v2_sec["compliance"].reviewer_status == "NEEDS_RE_REVIEW"
    assert v2_sec["company_profile"].reviewer_status == "APPROVED"
    assert v2_sec["strengths"].reviewer_status == "APPROVED"

    # Verify immutable AuditEvent
    assert audit_ev.action == "FIELD_OVERRIDDEN"
    assert audit_ev.version == 2
    assert audit_ev.before_value == "102"
    assert audit_ev.after_value == "99"
    assert audit_ev.actor == "dcm_vp_reviewer"
    assert len(v2_bundle.audit_events) == 1


def test_fault_13_sme_segment_profile_switches_cleanly() -> None:
    """FAULT-13: SME profile uses 1.5% NW limit, 2yr PAT, >=20% float, <5% holding, zero ₹2000Cr breach, N/A anchor."""
    deal = DealSummary(
        issuer_name="Precision Gears SME Ltd (SYNTHETIC DEMO DATA)",
        segment="SME",
        offer_structure="FRESH_ISSUE",
        is_synthetic=True,
    )
    active = {
        "post_issue_shares": _fld(deal.deal_id, "post_issue_shares", "12000000", unit="SHARES", category="issue"),
        "total_offer_shares": _fld(deal.deal_id, "total_offer_shares", "3200000", unit="SHARES", category="issue"),
        "fresh_issue_shares": _fld(deal.deal_id, "fresh_issue_shares", "3200000", unit="SHARES", category="issue"),
        "offer_price_upper": _fld(deal.deal_id, "offer_price_upper", "100", unit="INR", category="issue"),
        "offer_price_lower": _fld(deal.deal_id, "offer_price_lower", "95", unit="INR", category="issue"),
        "lot_size": _fld(deal.deal_id, "lot_size", "1200", unit="COUNT", category="issue"),
        "pat_fy26": _fld(deal.deal_id, "pat_fy26", "8.40", period="FY26", period_months=12),
        "pat_fy25": _fld(deal.deal_id, "pat_fy25", "6.10", period="FY25", period_months=12),
        "operating_history_years": _fld(deal.deal_id, "operating_history_years", "6", unit="COUNT", category="governance"),
        "rbi_defaulter_check": _fld(deal.deal_id, "rbi_defaulter_check", "CLEAR", unit="TEXT", category="governance"),
        "market_maker_name": _fld(deal.deal_id, "market_maker_name", "Nikunj Stock Brokers Ltd", unit="TEXT", category="governance"),
    }
    metrics, _ = compute_metrics(deal, active, anchor_rows=[], peer_rows=[])
    m = {x.metric_key: x for x in metrics}

    # M-Cap is ₹120 Cr (< ₹2,000 Cr), Anchor is N/A without crashing
    assert m["post_issue_mcap_upper_cr"].result == "120"
    assert m["anchor_total_cr"].result is None
    assert "N/A" in m["anchor_total_cr"].display_value
    assert m["full_book_ex_anchor_cr"].result == "32"

    bid_req = BidSimulationRequest(
        proposed_application_cr="5.00",
        expected_qib_oversubscription_x="1",
        existing_sme_pipeline_cr="10.00",
    )
    tests, sim, _ = evaluate_policy(deal, active, metrics, bid_request=bid_req)
    t = {x.rule_key: x for x in tests}

    assert "RULE_MIN_MCAP_2000CR" not in t
    assert t["RULE_SME_INTERNAL_LIMIT_1_5PCT_NW"].limit_amount == "292.5"
    assert t["RULE_SME_INTERNAL_LIMIT_1_5PCT_NW"].status == "PASS"
    assert t["RULE_SME_PROFITABILITY_2YR"].status == "PASS"
    assert t["RULE_SME_FREE_FLOAT_20PCT"].status == "PASS"
    assert t["RULE_SME_BANK_HOLDING_LT_5PCT"].status == "PASS"  # 499,200 / 12,000,000 = 4.16% < 5%
    assert t["RULE_STOP_LOSS_5PCT"].status == "CONDITIONAL"
    assert t["RULE_SME_TRACK_RECORD_2YR"].status == "PASS"
    assert sim.is_deal_eligible is True
    assert sim.bank_holding_cap_pct == "5"
    assert sim.mainboard_or_sme_limit_cr == "292.5"


def test_fault_14_auditor_role_forbidden_from_override() -> None:
    """FAULT-14: AUDITOR role attempting override raises PermissionError."""
    v1_bundle, bid_req = _bharat_optics_v1_bundle()
    with pytest.raises(PermissionError, match="AUDITOR"):
        apply_override_cascade(
            bundle=v1_bundle,
            field_key="offer_price_upper",
            new_value="99",
            new_source_file="Corrigendum.pdf",
            reason="Attempting unauthorized edit",
            actor="internal_auditor",
            actor_role="AUDITOR",
            bid_request=bid_req,
        )
    assert v1_bundle.deal.active_revision == 1


def test_fault_15_unverified_policy_blocks_automated_pass() -> None:
    """FAULT-15: is_verified_policy=False blocks ALL automated PASS -> MANUAL_REVIEW."""
    v1_bundle, bid_req = _bharat_optics_v1_bundle()
    unverified_cfg = load_policy_config()
    unverified_cfg["policy_version"] = "PLACEHOLDER_BRIEF_V0"
    unverified_cfg["is_verified_policy"] = False

    v1_active = {f.field_key: f for f in v1_bundle.fields if f.is_active}
    tests, _, pol_excs = evaluate_policy(
        v1_bundle.deal,
        v1_active,
        v1_bundle.metrics,
        bid_request=bid_req,
        policy_config=unverified_cfg,
    )
    assert all(t.status != "PASS" for t in tests), "Unverified policy must NEVER emit automated PASS"
    mcap_t = next(t for t in tests if t.rule_key == "RULE_MIN_MCAP_2000CR")
    assert mcap_t.status == "MANUAL_REVIEW"
    assert mcap_t.auto_blocked_reason is not None
    assert any(e.category == "POLICY_UNCERTAIN" for e in pol_excs)


# ---------------------------------------------------------------------------
# Exact Real Tonbo Imaging India Ltd. Math Oracle + Policy + Bid Sizing Test
# ---------------------------------------------------------------------------


def test_tonbo_real_math_oracle_and_bid_sizing() -> None:
    """Verify exact Decimal outputs on real Tonbo Imaging parameters & ₹595 Cr @ 25x bid."""
    deal = DealSummary(
        deal_id="deal_tonbo_oracle",
        issuer_name="Tonbo Imaging India Limited",
        symbol="TONBO",
        segment="MAINBOARD",
        offer_structure="OFS_ONLY",
        is_tech_led=False,
        is_synthetic=False,
        active_revision=1,
    )
    active = {
        "post_issue_shares": _fld(deal.deal_id, "post_issue_shares", "57282100", unit="SHARES", category="issue"),
        "offer_price_lower": _fld(deal.deal_id, "offer_price_lower", "665", unit="INR", category="issue", source_tier=2),
        "offer_price_upper": _fld(deal.deal_id, "offer_price_upper", "700", unit="INR", category="issue", source_tier=2),
        "face_value": _fld(deal.deal_id, "face_value", "2", unit="INR", category="issue"),
        "total_offer_shares": _fld(deal.deal_id, "total_offer_shares", "12174046", unit="SHARES", category="issue"),
        "ofs_shares": _fld(deal.deal_id, "ofs_shares", "12174046", unit="SHARES", category="issue"),
        "employee_reservation_shares": _fld(deal.deal_id, "employee_reservation_shares", "14000", unit="SHARES", category="issue"),
        "employee_discount_inr": _fld(deal.deal_id, "employee_discount_inr", "65", unit="INR", category="issue"),
        "lot_size": _fld(deal.deal_id, "lot_size", "21", unit="COUNT", category="issue", source_tier=2),
        "public_shares_post": _fld(deal.deal_id, "public_shares_post", "48939470", unit="SHARES", category="issue"),
        "anchor_shares": _fld(deal.deal_id, "anchor_shares", "3648013", unit="SHARES", category="anchor", source_tier=3),
        "anchor_price": _fld(deal.deal_id, "anchor_price", "700", unit="INR", category="anchor", source_tier=3),
        "revenue_fy26": _fld(deal.deal_id, "revenue_fy26", "468.90", period="FY26", period_months=12),
        "revenue_fy25": _fld(deal.deal_id, "revenue_fy25", "401.20", period="FY25", period_months=12),
        "revenue_fy24": _fld(deal.deal_id, "revenue_fy24", "289.10", period="FY24", period_months=12),
        "ebitda_fy26": _fld(deal.deal_id, "ebitda_fy26", "106.50", period="FY26", period_months=12),
        "pat_fy26": _fld(deal.deal_id, "pat_fy26", "50.88", period="FY26", period_months=12),
        "pat_fy25": _fld(deal.deal_id, "pat_fy25", "65.10", period="FY25", period_months=12),
        "pat_fy24": _fld(deal.deal_id, "pat_fy24", "42.30", period="FY24", period_months=12),
        "diluted_eps_fy26": _fld(deal.deal_id, "diluted_eps_fy26", "8.88", unit="INR", category="valuation", period="FY26"),
        "total_debt_fy26": _fld(deal.deal_id, "total_debt_fy26", "32.40", period="FY26", period_months=12),
        "cash_and_eq_fy26": _fld(deal.deal_id, "cash_and_eq_fy26", "85.20", period="FY26", period_months=12),
        "net_worth_fy26": _fld(deal.deal_id, "net_worth_fy26", "345.00", period="FY26", period_months=12),
        "credit_rating": _fld(deal.deal_id, "credit_rating", "CRISIL A- / Stable", unit="RATING", category="governance", source_tier=2),
    }

    anchor_rows = [
        AnchorInvestorRow(sr_no=1, investor_name="HDFC Mutual Fund", category="MUTUAL_FUND", shares_allocated=1_000_000, pct_of_anchor="27.41", allocation_price="700", amount_inr="700000000", page_number=1),
        AnchorInvestorRow(sr_no=2, investor_name="ICICI Pru Mutual Fund", category="MUTUAL_FUND", shares_allocated=800_000, pct_of_anchor="21.93", allocation_price="700", amount_inr="560000000", page_number=1),
        AnchorInvestorRow(sr_no=3, investor_name="Nomura India Fund", category="FPI", shares_allocated=700_000, pct_of_anchor="19.19", allocation_price="700", amount_inr="490000000", page_number=1),
        AnchorInvestorRow(sr_no=4, investor_name="SBI Life Insurance", category="INSURANCE", shares_allocated=600_000, pct_of_anchor="16.45", allocation_price="700", amount_inr="420000000", page_number=2),
        AnchorInvestorRow(sr_no=5, investor_name="Kotak AIF", category="AIF", shares_allocated=548_013, pct_of_anchor="15.02", allocation_price="700", amount_inr="383609100", page_number=2),
    ]
    peer_rows = [
        PeerCompanyRow(company_name="Data Patterns (India) Ltd", pe_ratio="62.40"),
        PeerCompanyRow(company_name="Paras Defence & Space Tech", pe_ratio="95.10"),
        PeerCompanyRow(company_name="MTAR Technologies Ltd", pe_ratio="72.00"),
    ]

    metrics, calc_excs = compute_metrics(deal, active, anchor_rows=anchor_rows, peer_rows=peer_rows)
    assert calc_excs == []
    m = {x.metric_key: x for x in metrics}

    # Exact Tonbo Decimal Assertions
    assert m["employee_discount_total_cr"].result == "0.091"
    assert m["gross_issue_size_upper_cr"].result == "852.18322"
    assert m["net_issue_size_upper_cr"].result == "852.09222"
    assert m["net_issue_size_lower_cr"].result == "809.483059"
    assert m["post_issue_mcap_upper_cr"].result == "4009.747"
    assert m["post_issue_mcap_lower_cr"].result == "3809.25965"
    assert m["post_issue_share_capital_cr"].result == "11.45642"
    assert m["pre_issue_share_capital_cr"].result == "11.45642"

    assert m["anchor_total_cr"].result == "255.36091"
    assert m["anchor_investor_count"].result == "5"
    assert m["anchor_top5_pct"].result == "100"
    assert m["anchor_top10_pct"].result == "100"
    assert Decimal(m["anchor_domestic_mf_pct"].result or "0").quantize(Decimal("0.01")) == Decimal("49.34")
    assert m["full_book_ex_anchor_cr"].result == "595.84231"

    assert m["free_float_offer_pct"].result is not None
    assert m["free_float_offer_pct"].result.startswith("21.25279")
    assert m["public_shareholding_post_pct"].result is not None
    assert m["public_shareholding_post_pct"].result.startswith("85.435")

    assert m["eps_unrounded_fy26"].result is not None
    assert m["eps_unrounded_fy26"].result.startswith("8.882355919")
    assert m["pe_upper_unrounded"].result is not None
    assert m["pe_upper_unrounded"].result.startswith("78.8079")
    assert m["pe_lower_unrounded"].result is not None
    assert m["pe_lower_unrounded"].result.startswith("74.8675")
    assert m["pe_upper_rhp_diluted"].result is not None
    assert m["pe_upper_rhp_diluted"].result.startswith("78.8288")
    assert m["pe_upper_rhp_diluted"].display_value == "78.83x"

    assert m["peer_median_pe"].result == "72"
    assert m["stop_loss_drop_inr"].result == "35"
    assert m["stop_loss_trigger_price"].result == "665"

    # 100% OFS P/B does NOT add OFS proceeds to net worth (4009.747 / 345)
    assert Decimal(m["pb_ratio_upper"].result or "0") == Decimal("4009.747") / Decimal("345")

    # Bid simulation: ₹595 Cr @ 25x oversubscription on illustrative Sep 2026 baselines
    bid_req = BidSimulationRequest(
        proposed_application_cr="595.00",
        expected_qib_oversubscription_x="25",
        existing_au_shares=0,
        existing_industry_group_allotment_cr="0",
        existing_mainboard_pipeline_cr="2300.00",
        existing_equity_portfolio_cr="15.00",
    )
    tests, sim, _ = evaluate_policy(deal, active, metrics, bid_request=bid_req)
    t = {x.rule_key: x for x in tests}

    assert sim.is_deal_eligible is True
    assert sim.expected_allotment_cr == "23.8"
    assert sim.lot_floored_allotment_shares == 339_990
    assert sim.lot_floored_allotment_cr == "23.7993"
    assert Decimal(sim.post_allotment_bank_holding_pct).quantize(Decimal("0.0001")) == Decimal("0.5935")
    assert sim.bank_holding_pass is True
    assert sim.mainboard_or_sme_limit_cr == "2925"
    assert sim.mainboard_or_sme_headroom_before_cr == "625"
    assert sim.mainboard_or_sme_headroom_after_cr == "30"
    assert sim.stop_loss_trigger_price == "665"

    assert t["RULE_MIN_MCAP_2000CR"].status == "PASS"
    assert t["RULE_CREDIT_RATING"].status == "PASS"
    assert t["RULE_PROFITABILITY_3YR"].status == "PASS"
    assert t["RULE_PROFITABILITY_3YR"].reviewer_note is not None
    assert "declined YoY" in t["RULE_PROFITABILITY_3YR"].reviewer_note
    assert t["RULE_FREE_FLOAT_10PCT"].status == "PASS"
    assert t["RULE_BANK_HOLDING_LT_1PCT"].status == "PASS"
    assert t["RULE_INDUSTRY_GROUP_50CR"].status == "PASS"
    assert t["RULE_STOP_LOSS_5PCT"].status == "CONDITIONAL"
    assert "80% MAT" in (t["RULE_STOP_LOSS_5PCT"].reviewer_note or "")
    assert t["RULE_INTERNAL_SINGLE_IPO_10PCT_NW"].status == "PASS"
    assert t["RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW"].status == "PASS"
    assert t["RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW"].headroom == "30"
    assert t["RULE_REG_DIRECT_EQUITY_CME_20PCT"].status == "PASS"
    assert t["RULE_REG_TOTAL_CME_40PCT"].status == "PASS"
    assert t["RULE_BR_ACT_SEC19_2_30PCT"].status == "PASS"
    assert t["RULE_SINGLE_BORROWER_10PCT_CAPFUNDS"].status == "PASS"
    assert t["RULE_TRACK_RECORD_5YR_DEFAULTER"].status == "MANUAL_REVIEW"


def test_tech_led_carveout_and_negative_rating_outlook_fail() -> None:
    """Verify 2-year tech-led profitability carve-out and Negative credit rating outlook FAIL."""
    deal = DealSummary(issuer_name="TechLed AI Ltd", segment="MAINBOARD", is_tech_led=True)
    active = {
        "credit_rating": _fld(deal.deal_id, "credit_rating", "ICRA A (Negative)", unit="RATING", category="governance"),
        "pat_fy26": _fld(deal.deal_id, "pat_fy26", "15.00", period="FY26", period_months=12),
        "pat_fy25": _fld(deal.deal_id, "pat_fy25", "5.00", period="FY25", period_months=12),
        "pat_fy24": _fld(deal.deal_id, "pat_fy24", "-10.00", period="FY24", period_months=12),
    }
    metrics, _ = compute_metrics(deal, active, [], [])
    tests, sim, _ = evaluate_policy(deal, active, metrics)
    t = {x.rule_key: x for x in tests}
    assert t["RULE_PROFITABILITY_3YR"].status == "PASS"
    assert t["RULE_CREDIT_RATING"].status == "FAIL"
    assert sim.is_deal_eligible is False


def test_industry_group_50cr_breach_and_unverified_single_clause() -> None:
    """Verify ₹50 Cr group concentration FAIL and single-rule UNVERIFIED_CLAUSE gate."""
    v1_bundle, _ = _bharat_optics_v1_bundle()
    v1_active = {f.field_key: f for f in v1_bundle.fields if f.is_active}

    # Existing group ₹40 Cr + ₹15 Cr allotment = ₹55 Cr > ₹50 Cr -> FAIL
    breach_bid = BidSimulationRequest(
        proposed_application_cr="15.00",
        expected_qib_oversubscription_x="1",
        existing_industry_group_allotment_cr="40.00",
    )
    tests, sim, _ = evaluate_policy(v1_bundle.deal, v1_active, v1_bundle.metrics, bid_request=breach_bid)
    grp_t = next(t for t in tests if t.rule_key == "RULE_INDUSTRY_GROUP_50CR")
    assert grp_t.status == "FAIL"
    assert grp_t.post_bid_utilisation == "55"
    assert grp_t.headroom == "-5"
    assert sim.industry_group_pass is False

    # Single-rule UNVERIFIED_CLAUSE blocks PASS on that rule even when is_verified_policy=True
    cfg = load_policy_config()
    for r in cfg["segments"]["MAINBOARD"]["rules"]:
        if r["rule_key"] == "RULE_MIN_MCAP_2000CR":
            r["policy_clause"] = "UNVERIFIED_CLAUSE (awaiting addendum)"
    tests_u, _, excs_u = evaluate_policy(
        v1_bundle.deal, v1_active, v1_bundle.metrics, bid_request=breach_bid, policy_config=cfg
    )
    mcap_u = next(t for t in tests_u if t.rule_key == "RULE_MIN_MCAP_2000CR")
    assert mcap_u.status == "MANUAL_REVIEW"
    assert mcap_u.auto_blocked_reason is not None
    assert any(e.category == "POLICY_UNCERTAIN" and e.target_key == "RULE_MIN_MCAP_2000CR" for e in excs_u)


# ---------------------------------------------------------------------------
# Surgical P0 / P1 Regression Tests
# ---------------------------------------------------------------------------


def test_p0_1_min_bid_lot_shares_alias_lot_flooring() -> None:
    """P0-1: min_bid_lot_shares alias floors shares to exact multiples of 21, 1200, and 150."""
    # 1. Tonbo Mainboard: min_bid_lot_shares=21 (no lot_size key)
    deal_tonbo = DealSummary(issuer_name="Tonbo Alias Test", segment="MAINBOARD", offer_structure="OFS_ONLY")
    active_tonbo = {
        "post_issue_shares": _fld(deal_tonbo.deal_id, "post_issue_shares", "57282100", unit="SHARES", category="issue"),
        "total_offer_shares": _fld(deal_tonbo.deal_id, "total_offer_shares", "12174046", unit="SHARES", category="issue"),
        "offer_price_upper": _fld(deal_tonbo.deal_id, "offer_price_upper", "700", unit="INR", category="issue"),
        "offer_price_lower": _fld(deal_tonbo.deal_id, "offer_price_lower", "665", unit="INR", category="issue"),
        "min_bid_lot_shares": _fld(deal_tonbo.deal_id, "min_bid_lot_shares", "21", unit="SHARES", category="issue"),
        "credit_rating": _fld(deal_tonbo.deal_id, "credit_rating", "CRISIL BBB+ (Stable)", unit="RATING", category="governance"),
        "pat_fy26": _fld(deal_tonbo.deal_id, "pat_fy26", "50.88", period="FY26", period_months=12),
        "pat_fy25": _fld(deal_tonbo.deal_id, "pat_fy25", "72.757", period="FY25", period_months=12),
        "pat_fy24": _fld(deal_tonbo.deal_id, "pat_fy24", "68.543", period="FY24", period_months=12),
    }
    m_tonbo, _ = compute_metrics(deal_tonbo, active_tonbo, [], [])
    bid_tonbo = BidSimulationRequest(proposed_application_cr="595.00", expected_qib_oversubscription_x="25")
    sim_tonbo = simulate_bid(deal_tonbo, active_tonbo, m_tonbo, None, bid_tonbo)
    assert sim_tonbo.lot_size == 21
    assert sim_tonbo.lot_floored_allotment_shares == 339_990
    assert sim_tonbo.lot_floored_allotment_shares % 21 == 0
    assert sim_tonbo.lot_floored_allotment_cr == "23.7993"
    assert sim_tonbo.max_valid_allotment_cr == "40.09719"

    # 2. SME: min_bid_lot_shares=1200 (no lot_size key)
    deal_sme = DealSummary(issuer_name="SME Alias Test", segment="SME", offer_structure="FRESH_ISSUE")
    active_sme = {
        "post_issue_shares": _fld(deal_sme.deal_id, "post_issue_shares", "12000000", unit="SHARES", category="issue"),
        "total_offer_shares": _fld(deal_sme.deal_id, "total_offer_shares", "3200000", unit="SHARES", category="issue"),
        "offer_price_upper": _fld(deal_sme.deal_id, "offer_price_upper", "120", unit="INR", category="issue"),
        "min_bid_lot_shares": _fld(deal_sme.deal_id, "min_bid_lot_shares", "1200", unit="SHARES", category="issue"),
        "pat_fy26": _fld(deal_sme.deal_id, "pat_fy26", "9.40", period="FY26", period_months=12),
        "pat_fy25": _fld(deal_sme.deal_id, "pat_fy25", "6.80", period="FY25", period_months=12),
    }
    m_sme, _ = compute_metrics(deal_sme, active_sme, [], [])
    bid_sme = BidSimulationRequest(
        proposed_application_cr="5.00",
        expected_qib_oversubscription_x="1",
        existing_sme_pipeline_cr="0",
    )
    sim_sme = simulate_bid(deal_sme, active_sme, m_sme, None, bid_sme)
    assert sim_sme.lot_size == 1200
    assert sim_sme.lot_floored_allotment_shares == 416_400
    assert sim_sme.lot_floored_allotment_shares % 1200 == 0
    assert sim_sme.lot_floored_allotment_cr == "4.9968"
    assert sim_sme.max_valid_allotment_cr == "7.1856"

    # 3. BharatOptics: min_bid_lot_shares=150 (no lot_size key)
    deal_bo = DealSummary(issuer_name="BharatOptics Alias Test", segment="MAINBOARD", offer_structure="OFS_ONLY")
    active_bo = {
        "post_issue_shares": _fld(deal_bo.deal_id, "post_issue_shares", "200000000", unit="SHARES", category="issue"),
        "total_offer_shares": _fld(deal_bo.deal_id, "total_offer_shares", "50000000", unit="SHARES", category="issue"),
        "offer_price_upper": _fld(deal_bo.deal_id, "offer_price_upper", "102", unit="INR", category="issue"),
        "offer_price_lower": _fld(deal_bo.deal_id, "offer_price_lower", "100", unit="INR", category="issue"),
        "min_bid_lot_shares": _fld(deal_bo.deal_id, "min_bid_lot_shares", "150", unit="SHARES", category="issue"),
        "credit_rating": _fld(deal_bo.deal_id, "credit_rating", "CRISIL A- (Stable)", unit="RATING", category="governance"),
        "pat_fy26": _fld(deal_bo.deal_id, "pat_fy26", "41.20", period="FY26", period_months=12),
        "pat_fy25": _fld(deal_bo.deal_id, "pat_fy25", "38.50", period="FY25", period_months=12),
        "pat_fy24": _fld(deal_bo.deal_id, "pat_fy24", "32.00", period="FY24", period_months=12),
    }
    m_bo, _ = compute_metrics(deal_bo, active_bo, [], [])
    bid_bo = BidSimulationRequest(
        proposed_application_cr="15.00",
        expected_qib_oversubscription_x="1",
        existing_industry_group_allotment_cr="17.00",
    )
    sim_bo = simulate_bid(deal_bo, active_bo, m_bo, None, bid_bo)
    assert sim_bo.lot_size == 150
    assert sim_bo.lot_floored_allotment_shares == 1_470_450
    assert sim_bo.lot_floored_allotment_shares % 150 == 0
    assert sim_bo.lot_floored_allotment_cr == "14.99859"
    assert sim_bo.max_valid_allotment_cr == "20.39949"


def test_p0_3_cash_equivalents_fy26_computes_ev_and_canonical_sections() -> None:
    """P0-3 & P0-6: cash_equivalents_fy26 computes ev_upper_cr & ev_ebitda_upper, and affected_sections match _SECTION_SPECS."""
    canonical_sections = {
        "exec_summary",
        "company_profile",
        "issue_structure",
        "objects_of_issue",
        "financial_performance",
        "valuation_peers",
        "anchor_demand",
        "risks_governance",
        "policy_compliance",
        "market_maker_liquidity",
    }
    deal = DealSummary(issuer_name="Tonbo EV Test", segment="MAINBOARD", offer_structure="OFS_ONLY")
    active = {
        "post_issue_shares": _fld(deal.deal_id, "post_issue_shares", "57282100", unit="SHARES", category="issue"),
        "offer_price_upper": _fld(deal.deal_id, "offer_price_upper", "700", unit="INR", category="issue"),
        "total_debt_fy26": _fld(deal.deal_id, "total_debt_fy26", "116.064", period="FY26", period_months=12),
        "cash_equivalents_fy26": _fld(deal.deal_id, "cash_equivalents_fy26", "38.632", period="FY26", period_months=12),
        "ebitda_fy26": _fld(deal.deal_id, "ebitda_fy26", "104.618", period="FY26", period_months=12),
    }
    metrics, _ = compute_metrics(deal, active, [], [])
    m = {x.metric_key: x for x in metrics}

    assert m["ev_upper_cr"].exception_status == "OK"
    assert m["ev_upper_cr"].result == "4087.179"
    assert m["ev_ebitda_upper"].exception_status == "OK"
    assert Decimal(m["ev_ebitda_upper"].result or "0") == Decimal("4087.179") / Decimal("104.618")

    # Every metric's affected_sections must strictly use canonical _SECTION_SPECS keys
    for rec in metrics:
        assert set(rec.affected_sections).issubset(canonical_sections), (
            f"Metric {rec.metric_key} has non-canonical affected_sections: {rec.affected_sections}"
        )


def test_p0_4_explicit_zero_cme_and_fallback_bid_fields() -> None:
    """P0-4: Explicit '0' CME never falls back to 900.00, and bid_request=None reads active_fields fallbacks."""
    deal = DealSummary(issuer_name="Zero CME Co", segment="MAINBOARD", offer_structure="OFS_ONLY")
    for cme_key in ("bank_existing_cme_total_cr", "cme_existing_exposure_cr", "existing_cme_total_cr"):
        active = {
            "post_issue_shares": _fld(deal.deal_id, "post_issue_shares", "200000000", unit="SHARES", category="issue"),
            "offer_price_upper": _fld(deal.deal_id, "offer_price_upper", "102", unit="INR", category="issue"),
            cme_key: _fld(deal.deal_id, cme_key, "0", unit="INR_CR", category="exposure", source_tier=4),
        }
        metrics, _ = compute_metrics(deal, active, [], [])
        zero_bid = BidSimulationRequest(
            proposed_application_cr="0",
            expected_qib_oversubscription_x="1",
            existing_mainboard_pipeline_cr="0",
            existing_equity_portfolio_cr="0",
            existing_sme_pipeline_cr="0",
        )
        tests, _, _ = evaluate_policy(deal, active, metrics, bid_request=zero_bid)
        cme_t = next(t for t in tests if t.rule_key == "RULE_REG_TOTAL_CME_40PCT")
        assert cme_t.current_utilisation == "0", f"{cme_key}='0' fell back to {cme_t.current_utilisation}"
        assert cme_t.headroom == "8000"

    # When bid_request is None, evaluate_policy preserves optional fallback fields from active_fields
    active_fb = {
        "post_issue_shares": _fld(deal.deal_id, "post_issue_shares", "200000000", unit="SHARES", category="issue"),
        "offer_price_upper": _fld(deal.deal_id, "offer_price_upper", "102", unit="INR", category="issue"),
        "cme_existing_exposure_cr": _fld(deal.deal_id, "cme_existing_exposure_cr", "0", unit="INR_CR", category="exposure", source_tier=4),
        "proposed_application_cr": _fld(deal.deal_id, "proposed_application_cr", "20.00", unit="INR_CR", category="exposure"),
        "expected_qib_oversubscription_x": _fld(deal.deal_id, "expected_qib_oversubscription_x", "2", unit="X", category="exposure"),
        "existing_industry_group_allotment_cr": _fld(deal.deal_id, "existing_industry_group_allotment_cr", "17.00", unit="INR_CR", category="exposure"),
        "existing_mainboard_pipeline_cr": _fld(deal.deal_id, "existing_mainboard_pipeline_cr", "1000.00", unit="INR_CR", category="exposure"),
        "existing_equity_portfolio_cr": _fld(deal.deal_id, "existing_equity_portfolio_cr", "25.00", unit="INR_CR", category="exposure"),
        "existing_sme_pipeline_cr": _fld(deal.deal_id, "existing_sme_pipeline_cr", "0", unit="INR_CR", category="exposure"),
    }
    m_fb, _ = compute_metrics(deal, active_fb, [], [])
    tests_fb, sim_fb, _ = evaluate_policy(deal, active_fb, m_fb, bid_request=None)
    t_fb = {t.rule_key: t for t in tests_fb}
    assert t_fb["RULE_INDUSTRY_GROUP_50CR"].current_utilisation == "17"
    assert t_fb["RULE_INDUSTRY_GROUP_50CR"].proposed_addition == "10"
    assert t_fb["RULE_INDUSTRY_GROUP_50CR"].post_bid_utilisation == "27"
    assert t_fb["RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW"].current_utilisation == "1000"
    assert t_fb["RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW"].post_bid_utilisation == "1020"
    assert t_fb["RULE_REG_DIRECT_EQUITY_CME_20PCT"].post_bid_utilisation == "1045"
    assert t_fb["RULE_REG_TOTAL_CME_40PCT"].current_utilisation == "1000"
    assert sim_fb.proposed_application_cr == "20"


def test_bid_mechanics_resolve_optional_configured_exposures() -> None:
    cfg = load_policy_config()
    cfg["bank_capital_defaults"].update(
        existing_mainboard_pipeline_cr="2400.25",
        existing_direct_equity_cme_cr="16.25",
        existing_sme_pipeline_cr="1.50",
    )
    deal = DealSummary(issuer_name="SYNTHETIC DEMO DATA", segment="MAINBOARD")
    request = BidSimulationRequest(proposed_application_cr="0")
    tests, sim, _ = evaluate_policy(deal, {}, [], bid_request=request, policy_config=cfg)
    exposure = {test.rule_key: test.current_utilisation for test in tests}
    assert Decimal(exposure["RULE_REG_DIRECT_EQUITY_CME_20PCT"]) == Decimal("2418.00")
    assert Decimal(exposure["RULE_REG_TOTAL_CME_40PCT"]) == Decimal("3301.75")
    assert sim.mainboard_or_sme_headroom_before_cr == "524.75"
    # Policy snapshots may use a zero addition. The public what-if simulator requires a proposed bid.
    with pytest.raises(ValueError, match="proposed_application_cr"):
        simulate_bid(deal, {}, [], tests, request, policy_config=cfg)

    zero_request = request.model_copy(update={
        "existing_mainboard_pipeline_cr": "0",
        "existing_equity_portfolio_cr": "0",
        "existing_sme_pipeline_cr": "0",
    })
    tests, sim, _ = evaluate_policy(deal, {}, [], bid_request=zero_request, policy_config=cfg)
    exposure = {test.rule_key: test.current_utilisation for test in tests}
    assert exposure["RULE_REG_DIRECT_EQUITY_CME_20PCT"] == "0"
    assert exposure["RULE_REG_TOTAL_CME_40PCT"] == "900"
    assert sim.mainboard_or_sme_headroom_before_cr == "2925"


def test_p0_5_simulate_bid_offer_price_override_re_evaluates_eligibility() -> None:
    """P0-5: offer_price_override='50' flips BharatOptics ineligible and clamps caps to '0'; MANUAL_REVIEW warns."""
    v1_bundle, _ = _bharat_optics_v1_bundle()
    v1_active = {f.field_key: f for f in v1_bundle.fields if f.is_active}

    # Drop price via offer_price_override='50.00' (M-Cap drops from ₹2,040 Cr -> ₹1,000 Cr < ₹2,000 Cr)
    drop_bid = BidSimulationRequest(
        proposed_application_cr="15.00",
        expected_qib_oversubscription_x="1",
        existing_industry_group_allotment_cr="17.00",
        offer_price_override="50.00",
    )
    sim_drop = simulate_bid(
        v1_bundle.deal,
        v1_active,
        v1_bundle.metrics,
        v1_bundle.compliance_tests,
        drop_bid,
    )
    assert sim_drop.is_deal_eligible is False
    assert sim_drop.offer_price_used == "50"
    assert sim_drop.max_valid_allotment_cr == "0"
    assert sim_drop.max_valid_application_cr == "0"
    assert any("RULE_MIN_MCAP_2000CR" in reason and "FAILED" in reason for reason in sim_drop.blocking_reasons)

    # Hard gate in MANUAL_REVIEW (missing credit_rating=None) surfaces a clear warning in blocking_reasons
    active_no_rating = dict(v1_active)
    active_no_rating["credit_rating"] = _fld(
        v1_bundle.deal.deal_id, "credit_rating", None, unit="RATING", category="governance"
    )
    sim_warn = simulate_bid(
        v1_bundle.deal,
        active_no_rating,
        v1_bundle.metrics,
        None,
        BidSimulationRequest(proposed_application_cr="15.00", expected_qib_oversubscription_x="1"),
    )
    assert any("RULE_CREDIT_RATING" in r and "MANUAL_REVIEW" in r for r in sim_warn.blocking_reasons)


def test_p0_6_cascade_flags_policy_compliance_and_preserves_reconciled_before_value() -> None:
    """P0-6: Cascade flags policy_compliance NEEDS_RE_REVIEW and records reconciled v1 before_value='102'."""
    v1_bundle, bid_req = _bharat_optics_v1_bundle()
    deal = v1_bundle.deal
    doc_hi = DocumentRecord(
        doc_id="doc_bo_hi",
        deal_id=deal.deal_id,
        file_name="Jansatta_HI_SYNTHETIC.pdf",
        doc_type="PRICE_BAND_AD",
        source_tier=2,
        language="hi",
        sha256="3" * 64,
        page_count=1,
    )
    # Give EN (102, conf=0.95) a lexicographically SMALLER field_id than HI (99, conf=0.91)
    # to guarantee reconciled active value ('102') is chosen over UUID-max ('99').
    fields_conflict = [f for f in v1_bundle.fields if f.field_key != "offer_price_upper"]
    fields_conflict.append(
        _fld(
            deal.deal_id, "offer_price_upper", "102", unit="INR", category="issue",
            source_tier=2, confidence=0.95, doc_id="doc_bo_fe", file_name="FE_PriceBand_EN_SYNTHETIC.pdf",
        ).model_copy(update={"field_id": "fld_0000000001"})
    )
    fields_conflict.append(
        _fld(
            deal.deal_id, "offer_price_upper", "99", unit="INR", category="issue",
            source_tier=2, confidence=0.91, doc_id="doc_bo_hi", file_name="Jansatta_HI_SYNTHETIC.pdf",
        ).model_copy(update={"field_id": "fld_zzzzzzzzzz"})
    )
    canonical_ic_sections = [
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="exec_summary", section_name="Executive Summary", order_index=1, reviewer_status="APPROVED"),
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="company_profile", section_name="Company Profile", order_index=2, reviewer_status="APPROVED"),
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="issue_structure", section_name="Issue Structure", order_index=3, reviewer_status="APPROVED"),
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="valuation_peers", section_name="Valuation & Peers", order_index=6, reviewer_status="APPROVED"),
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="policy_compliance", section_name="Policy Compliance", order_index=9, reviewer_status="APPROVED"),
        ICNoteSection(deal_id=deal.deal_id, revision_id=1, section_key="market_maker_liquidity", section_name="Liquidity & Stop-Loss", order_index=10, reviewer_status="APPROVED"),
    ]
    bundle_conflict = v1_bundle.model_copy(
        update={
            "documents": list(v1_bundle.documents) + [doc_hi],
            "fields": fields_conflict,
            "ic_sections": canonical_ic_sections,
        }
    )

    v2_bundle, impact, audit_ev = apply_override_cascade(
        bundle=bundle_conflict,
        field_key="offer_price_upper",
        new_value="99",
        new_source_file="Jansatta_HI_SYNTHETIC.pdf",
        reason="Corrigendum price verified against NSE exchange notice",
        actor="dcm_vp_reviewer",
        actor_role="REVIEWER",
        bid_request=bid_req,
    )

    assert audit_ev.before_value == "102"
    assert audit_ev.after_value == "99"
    assert "policy_compliance" in impact.flagged_ic_sections
    assert "valuation_peers" in impact.flagged_ic_sections
    assert "exec_summary" in impact.flagged_ic_sections
    assert "company_profile" in impact.preserved_approved_sections

    v2_sec = {s.section_key: s for s in v2_bundle.ic_sections}
    assert v2_sec["policy_compliance"].reviewer_status == "NEEDS_RE_REVIEW"
    assert v2_sec["valuation_peers"].reviewer_status == "NEEDS_RE_REVIEW"
    assert v2_sec["exec_summary"].reviewer_status == "NEEDS_RE_REVIEW"
    assert v2_sec["company_profile"].reviewer_status == "APPROVED"
