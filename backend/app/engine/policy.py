"""Deterministic AU Bank Equity IPO Policy & Bid-Sizing Engine (AURIC UC2).

Loads ``config/policy_rules.au_v1.yaml`` via PyYAML and evaluates all
Mainboard (Section vi) and SME (Section vii) eligibility, concentration,
covenant, internal exposure, and regulatory CME rules using exact
``decimal.Decimal`` arithmetic.

Key invariants:
- 4-state verdicts: ``PASS``, ``FAIL``, ``CONDITIONAL``, ``MANUAL_REVIEW``.
- Policy uncertainty gate (FAULT-15): ``is_verified_policy=False`` or
  ``UNVERIFIED`` clause blocks automated ``PASS`` and forces ``MANUAL_REVIEW``.
- Strict inequalities for bank shareholding caps: ``< 1.0%`` (Mainboard) and
  ``< 5.0%`` (SME) NEVER pass at exact ``1.00000%`` or ``5.00000%``.
- Hard eligibility gate runs FIRST in ``simulate_bid``: any hard eligibility
  ``FAIL`` zeroes ``max_valid_allotment_cr`` and ``max_valid_application_cr``.

Zero LLM or network imports permitted in this module.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import os
import re
from decimal import ROUND_FLOOR, Decimal, DecimalException, InvalidOperation, getcontext
from pathlib import Path
from typing import Any

import yaml

from app.contracts.schemas import (
    BidSimulationRequest,
    BidSimulationResult,
    CalculatedMetricRecord,
    ComplianceStatus,
    ComplianceTestRecord,
    DealSummary,
    ExceptionRecord,
    ExtractedFieldRecord,
    SourceCitation,
)
from app.engine.calculator import (
    CRORE,
    HUNDRED,
    STOP_LOSS_FACTOR,
    compute_metrics,
    decimal_to_str,
    field_value_in_cr,
    round_display,
    to_decimal,
)

DEFAULT_POLICY_PATH = Path(__file__).resolve().parents[3] / "config" / "policy_rules.au_v1.yaml"

MAINBOARD_HARD_ELIGIBILITY_RULES = frozenset(
    {
        "RULE_CREDIT_RATING",
        "RULE_MIN_MCAP_2000CR",
        "RULE_PROFITABILITY_3YR",
        "RULE_FREE_FLOAT_10PCT",
    }
)

SME_HARD_ELIGIBILITY_RULES = frozenset(
    {
        "RULE_SME_PROFITABILITY_2YR",
        "RULE_SME_FREE_FLOAT_20PCT",
    }
)

BID_CONFLICT_NOTICE = "BLOCKED PENDING REVIEW"

_BID_SIZING_KEYS = frozenset({
    "offer_price_upper", "offer_price_lower", "post_issue_shares", "min_bid_lot_shares", "lot_size",
    "proposed_application_cr", "expected_qib_oversubscription_x",
    "net_worth_cr", "paid_up_capital_and_reserves_cr", "cme_existing_exposure_cr",
    "existing_cme_total_cr", "existing_direct_equity_cme_cr", "existing_mainboard_pipeline_cr",
    "existing_sme_pipeline_cr", "existing_industry_group_allotment_cr", "existing_au_shares",
    "bank_net_worth_cr", "bank_paid_up_capital_and_reserves_cr", "bank_existing_cme_total_cr",
    "bank_capital_funds_tier1_tier2_cr", "capital_funds_tier1_tier2_cr", "existing_equity_portfolio_cr",
    "group_exposure_existing", "existing_issuer_exposure_cr",
})


def bid_sizing_conflicts(
    active_fields: dict[str, ExtractedFieldRecord],
    exceptions: list[ExceptionRecord] | None = None,
) -> list[str]:
    conflicts = {key for key, field in active_fields.items() if field.validation_status == "CONFLICT"}
    conflicts.update(
        exc.target_key for exc in exceptions or ()
        if exc.status == "OPEN" and exc.category == "CONFLICTING_VALUE"
    )
    return sorted(conflicts & _BID_SIZING_KEYS)

_AGENCY_STOPWORDS = frozenset(
    {
        "CARE",
        "CRISIL",
        "ICRA",
        "IND",
        "INDIA",
        "RATINGS",
        "ACUITE",
        "BWR",
        "BRICKWORK",
        "INFOMERICS",
        "FITCH",
        "STABLE",
        "POSITIVE",
        "NEGATIVE",
        "WATCH",
        "DEVELOPING",
        "OUTLOOK",
        "LONG",
        "TERM",
    }
)


def load_policy_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load AU Bank Equity IPO policy YAML configuration."""
    cfg_path = Path(path) if path is not None else DEFAULT_POLICY_PATH
    with cfg_path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid policy YAML at {cfg_path}")

    local_path = os.getenv("AURIC_LOCAL_BASELINES_PATH")
    override_path = Path(local_path) if local_path else cfg_path.resolve().with_name("local_baselines.yaml")
    if override_path.is_file():
        with override_path.open("r", encoding="utf-8") as fh:
            # Preserve decimal precision even when a local YAML scalar is unquoted.
            override = yaml.load(fh, Loader=yaml.BaseLoader)
        if not isinstance(override, dict) or not isinstance(override.get("bank_capital_defaults"), dict):
            raise ValueError(f"Invalid local bank baselines YAML at {override_path}")
        data.setdefault("bank_capital_defaults", {}).update(override["bank_capital_defaults"])
    return data


def _metric_decimal(
    metrics_by_key: dict[str, CalculatedMetricRecord],
    key: str,
) -> Decimal | None:
    rec = metrics_by_key.get(key)
    if rec is None or rec.exception_status != "OK" or rec.result is None:
        return None
    return to_decimal(rec.result)


def _field_decimal(
    active_fields: dict[str, ExtractedFieldRecord],
    *keys: str,
) -> Decimal | None:
    for key in keys:
        rec = active_fields.get(key)
        if rec is not None and rec.value is not None:
            parsed = to_decimal(rec.value)
            if parsed is not None:
                return parsed
    return None


def _field_cr(
    active_fields: dict[str, ExtractedFieldRecord],
    *keys: str,
) -> Decimal | None:
    for key in keys:
        rec = active_fields.get(key)
        if rec is not None and rec.value is not None:
            parsed = field_value_in_cr(rec)
            if parsed is not None:
                return parsed
    return None


def _parse_rating_and_outlook(
    rating_text: str,
    outlook_override: str | None,
    ordinal_scale: dict[str, int],
) -> tuple[str | None, str | None]:
    """Extract normalized credit rating grade and outlook from raw text."""
    grade: str | None = None
    sorted_grades = sorted(ordinal_scale.keys(), key=len, reverse=True)
    # Tokenize keeping + and - attached to letter grades
    tokens = re.findall(r"[A-Za-z]+[+-]?", rating_text)
    for tok in tokens:
        up = tok.upper()
        if up in _AGENCY_STOPWORDS:
            continue
        if up in ordinal_scale:
            grade = up
            break
    if grade is None:
        for candidate in sorted_grades:
            pattern = rf"(?<![A-Za-z0-9]){re.escape(candidate)}(?![A-Za-z0-9+-])"
            if re.search(pattern, rating_text):
                grade = candidate
                break

    outlook_src = outlook_override.strip() if outlook_override and outlook_override.strip() else rating_text
    low = outlook_src.lower()
    outlook: str | None = None
    if "negative" in low:
        outlook = "Negative"
    elif "watch" in low:
        outlook = "Watch"
    elif "developing" in low:
        outlook = "Developing"
    elif "positive" in low:
        outlook = "Positive"
    elif "stable" in low:
        outlook = "Stable"

    return grade, outlook


def _bank_capital_baselines(
    cfg: dict[str, Any],
    active_fields: dict[str, ExtractedFieldRecord],
) -> dict[str, Decimal]:
    defaults = cfg.get("bank_capital_defaults", {})

    def baseline(key: str, fallback: str, *aliases: str) -> Decimal:
        value = _field_cr(active_fields, *aliases, key)
        return value if value is not None else Decimal(str(defaults.get(key, fallback)))

    return {
        "paid_up_and_reserves_cr": baseline(
            "paid_up_capital_and_reserves_cr", "20000.00", "bank_paid_up_capital_and_reserves_cr"
        ),
        "net_worth_cr": baseline("net_worth_cr", "19500.00", "bank_net_worth_cr"),
        "capital_funds_tier1_tier2_cr": baseline(
            "capital_funds_tier1_tier2_cr", "22000.00", "bank_capital_funds_tier1_tier2_cr"
        ),
        "existing_cme_total_cr": baseline(
            "existing_cme_total_cr", "900.00", "bank_existing_cme_total_cr", "cme_existing_exposure_cr"
        ),
        "existing_direct_equity_cme_cr": baseline(
            "existing_direct_equity_cme_cr", "15.00", "existing_equity_portfolio_cr"
        ),
        "existing_mainboard_pipeline_cr": baseline("existing_mainboard_pipeline_cr", "2300.00"),
        "existing_sme_pipeline_cr": baseline("existing_sme_pipeline_cr", "0"),
    }


def _bid_decimal(
    name: str, value: str | None, *, optional: bool = False, positive: bool = True,
) -> Decimal | None:
    if optional and (value is None or (isinstance(value, str) and not value.strip())):
        return None
    requirement = "greater than zero" if positive else "greater than or equal to zero"
    error = f"{name} must be a finite decimal {requirement}."
    if not isinstance(value, str):
        raise ValueError(error)
    try:
        parsed = Decimal(value.strip())
    except InvalidOperation as exc:
        raise ValueError(error) from exc
    if not parsed.is_finite() or parsed < 0 or (positive and parsed == 0):
        raise ValueError(error)
    context = getcontext()
    if parsed and not context.Emin <= parsed.adjusted() <= context.Emax:
        raise ValueError(f"{name} is outside the supported decimal calculation range.")
    return parsed


def _compute_bid_mechanics(
    active_fields: dict[str, ExtractedFieldRecord],
    bid_request: BidSimulationRequest,
    baselines: dict[str, Decimal] | None = None,
    *,
    sizing_blocked: bool = False,
) -> dict[str, Any]:
    """Compute exact lot-floored allotment shares, amounts, and post-allotment holding."""
    offer_price = _bid_decimal("offer_price_override", bid_request.offer_price_override, optional=True)
    if offer_price is None:
        offer_price = _field_decimal(active_fields, "offer_price_upper")
    post_shares = _field_decimal(active_fields, "post_issue_shares")
    if post_shares is not None and not post_shares.is_finite():
        post_shares = None
    if offer_price is not None and not offer_price.is_finite():
        offer_price = None
    lot_field = active_fields.get("lot_size") or active_fields.get("min_bid_lot_shares")
    lot_dec = _field_decimal(active_fields, "lot_size")
    if lot_dec is None:
        lot_dec = _field_decimal(active_fields, "min_bid_lot_shares")
    lot_invalid = False
    if lot_field is not None and lot_field.value is not None and str(lot_field.value).strip() != "":
        if lot_dec is None or not lot_dec.is_finite() or lot_dec < 1 or lot_dec != lot_dec.to_integral_value():
            lot_invalid = True
            lot_size = 1
        else:
            lot_size = int(lot_dec)
    else:
        lot_size = int(lot_dec) if lot_dec is not None and lot_dec.is_finite() and lot_dec >= 1 else 1

    # Policy snapshots may evaluate current utilisation with no proposed bid.
    proposed_app_cr = _bid_decimal("proposed_application_cr", bid_request.proposed_application_cr, positive=False)
    oversub_x = _bid_decimal("expected_qib_oversubscription_x", bid_request.expected_qib_oversubscription_x)
    assert proposed_app_cr is not None and oversub_x is not None
    if type(bid_request.existing_au_shares) is not int or bid_request.existing_au_shares < 0:
        raise ValueError("existing_au_shares must be an integer greater than or equal to zero.")

    expected_allot_cr = Decimal("0") if sizing_blocked else proposed_app_cr / oversub_x
    baselines = baselines if baselines is not None else _bank_capital_baselines({}, active_fields)
    exposure_warnings = []
    existing_group_cr = _bid_decimal(
        "existing_industry_group_allotment_cr",
        bid_request.existing_industry_group_allotment_cr
        if "existing_industry_group_allotment_cr" in bid_request.model_fields_set else None,
        optional=True, positive=False,
    )
    if existing_group_cr is None:
        existing_group_cr = _field_cr(active_fields, "existing_industry_group_allotment_cr", "group_exposure_existing")
    group_unknown = existing_group_cr is None or not existing_group_cr.is_finite() or existing_group_cr < 0
    if group_unknown:
        existing_group_cr = Decimal("0")

    def exposure(request_key: str, baseline_key: str) -> Decimal:
        supplied = getattr(bid_request, request_key) if request_key in bid_request.model_fields_set else None
        value = _bid_decimal(baseline_key, supplied, optional=True, positive=False)
        if value is not None:
            return value
        exposure_warnings.append(
            f"MANUAL_REVIEW: {baseline_key} was not supplied. Verify the exposure used from deal evidence or bank baselines."
        )
        return baselines[baseline_key]

    existing_mb_cr = exposure("existing_mainboard_pipeline_cr", "existing_mainboard_pipeline_cr")
    existing_eq_cr = exposure("existing_equity_portfolio_cr", "existing_direct_equity_cme_cr")
    existing_sme_cr = exposure("existing_sme_pipeline_cr", "existing_sme_pipeline_cr")

    lot_floored_shares = 0
    lot_floored_allot_cr = Decimal("0")
    holding_pct: Decimal | None = None
    if not sizing_blocked and offer_price is not None and offer_price > 0:
        raw_shares = int(
            (expected_allot_cr * CRORE / offer_price).to_integral_value(rounding=ROUND_FLOOR)
        )
        lot_floored_shares = (raw_shares // lot_size) * lot_size
        lot_floored_allot_cr = Decimal(lot_floored_shares) * offer_price / CRORE
        if post_shares is not None and post_shares > 0:
            total_bank_shares = Decimal(bid_request.existing_au_shares + lot_floored_shares)
            holding_pct = (total_bank_shares / post_shares) * HUNDRED

    return {
        "offer_price": offer_price,
        "post_shares": post_shares,
        "lot_size": lot_size,
        "proposed_app_cr": proposed_app_cr,
        "oversub_x": oversub_x,
        "expected_allot_cr": expected_allot_cr,
        "lot_floored_shares": lot_floored_shares,
        "lot_floored_allot_cr": lot_floored_allot_cr,
        "holding_pct": holding_pct,
        "existing_au_shares": bid_request.existing_au_shares,
        "existing_group_cr": existing_group_cr,
        "existing_mb_cr": existing_mb_cr,
        "existing_eq_cr": existing_eq_cr,
        "existing_sme_cr": existing_sme_cr,
        "group_unknown": group_unknown,
        "lot_invalid": lot_invalid,
        "exposure_warnings": exposure_warnings,
    }


def _apply_policy_uncertainty_gate(
    status: ComplianceStatus,
    auto_blocked_reason: str | None,
    *,
    is_verified_policy: bool,
    policy_version: str,
    clause: str,
) -> tuple[ComplianceStatus, str | None]:
    """FAULT-15 guard: unverified policy version or UNVERIFIED clause blocks automated PASS."""
    is_unverified_clause = "UNVERIFIED" in clause.upper()
    if not is_verified_policy or is_unverified_clause:
        reason = (
            f"Automated PASS blocked: policy '{policy_version}' / clause '{clause}' "
            "is unverified pending official policy confirmation."
        )
        if status == "PASS":
            return "MANUAL_REVIEW", reason
        if auto_blocked_reason is None:
            return status, reason
    return status, auto_blocked_reason


def simulate_bid(
    deal: DealSummary,
    active_fields: dict[str, ExtractedFieldRecord],
    metrics: list[CalculatedMetricRecord],
    compliance_tests: list[ComplianceTestRecord] | None,
    bid_request: BidSimulationRequest,
    policy_config: dict[str, Any] | None = None,
    exceptions: list[ExceptionRecord] | None = None,
) -> BidSimulationResult:
    """Validate a proposed bid and calculate what-if headroom."""
    _bid_decimal("proposed_application_cr", bid_request.proposed_application_cr)
    try:
        return _simulate_bid(deal, active_fields, metrics, compliance_tests, bid_request, policy_config, exceptions)
    except DecimalException as exc:
        raise ValueError("Bid sizing inputs are outside the supported decimal calculation range.") from exc


def _simulate_bid(
    deal: DealSummary,
    active_fields: dict[str, ExtractedFieldRecord],
    metrics: list[CalculatedMetricRecord],
    compliance_tests: list[ComplianceTestRecord] | None,
    bid_request: BidSimulationRequest,
    policy_config: dict[str, Any] | None = None,
    exceptions: list[ExceptionRecord] | None = None,
) -> BidSimulationResult:
    """Run deterministic what-if bid sizing with strict hard eligibility gate first.

    Enforces:
    1. If ANY hard eligibility gate (M-Cap, Rating, Profitability, Free Float,
       or SME equivalents) is ``FAIL``, ``is_deal_eligible=False`` and BOTH
       ``max_valid_allotment_cr`` and ``max_valid_application_cr`` are ``"0"``.
    2. Strict ``< 1%`` (Mainboard) or ``< 5%`` (SME) shareholding cap floored
       to integer ``lot_size`` multiples via ``ROUND_FLOOR``.
    3. Bounded by ₹50 Cr industry/group allotment headroom (Mainboard) and
       internal/regulatory subscription & CME limits.
    """
    cfg = policy_config if policy_config is not None else load_policy_config()

    conflicts = bid_sizing_conflicts(active_fields, exceptions)
    eval_active_fields = {key: field for key, field in active_fields.items() if key not in conflicts}
    eval_metrics = metrics
    eval_compliance_tests = compliance_tests
    eval_bid_request = bid_request
    ovr_dec = _bid_decimal("offer_price_override", bid_request.offer_price_override, optional=True)

    if conflicts:
        eval_bid_request = bid_request.model_copy(update={"offer_price_override": None})
    elif ovr_dec is not None:
        ovr_str = decimal_to_str(ovr_dec)
        sim_active = dict(active_fields)
        orig_upper = sim_active.get("offer_price_upper")
        if orig_upper is not None:
            sim_active["offer_price_upper"] = orig_upper.model_copy(
                update={"value": ovr_str, "raw_value": ovr_str, "is_active": True}
            )
        else:
            sim_active["offer_price_upper"] = ExtractedFieldRecord(
                deal_id=deal.deal_id,
                revision_id=deal.active_revision,
                field_key="offer_price_upper",
                field_name="Offer Price (Upper Band Override)",
                category="issue",
                raw_value=ovr_str,
                value=ovr_str,
                unit="INR",
                source_tier=2,
                citation=SourceCitation(
                    doc_id="sim_override",
                    file_name="BidSimulationOverride",
                    section="offer_price_override",
                    excerpt=f"Simulated offer price override: {ovr_str}",
                    ocr_engine="manual",
                ),
                confidence=1.0,
                validation_status="OVERRIDDEN",
                is_active=True,
            )
        # Keep lower band <= simulated upper override so M-Cap reflects the override price cleanly
        orig_lower = sim_active.get("offer_price_lower")
        if orig_lower is not None:
            lo_dec = to_decimal(orig_lower.value)
            if lo_dec is not None and lo_dec > ovr_dec:
                sim_active["offer_price_lower"] = orig_lower.model_copy(
                    update={"value": ovr_str, "raw_value": ovr_str, "is_active": True}
                )
        sim_metrics, _ = compute_metrics(
            deal=deal,
            active_fields=sim_active,
            anchor_rows=[],
            peer_rows=[],
        )
        # Clear offer_price_override on inner call to prevent recursive re-entry
        sim_bid_req = bid_request.model_copy(update={"offer_price_override": None})
        sim_tests, _, _ = evaluate_policy(
            deal=deal,
            active_fields=sim_active,
            metrics=sim_metrics,
            bid_request=sim_bid_req,
            policy_config=cfg,
        )
        eval_active_fields = sim_active
        eval_metrics = sim_metrics
        eval_compliance_tests = sim_tests
        eval_bid_request = sim_bid_req

    baselines = _bank_capital_baselines(cfg, eval_active_fields)
    mech = _compute_bid_mechanics(eval_active_fields, eval_bid_request, baselines, sizing_blocked=bool(conflicts))

    if eval_compliance_tests is None and not conflicts:
        eval_compliance_tests, _, _ = evaluate_policy(
            deal=deal,
            active_fields=eval_active_fields,
            metrics=eval_metrics,
            bid_request=eval_bid_request.model_copy(update={"offer_price_override": None}),
            policy_config=cfg,
        )

    hard_keys = (
        MAINBOARD_HARD_ELIGIBILITY_RULES
        if deal.segment == "MAINBOARD"
        else SME_HARD_ELIGIBILITY_RULES
    )
    hard_blocks = [
        f"{BID_CONFLICT_NOTICE}: Unresolved source conflict on '{key}' must be resolved by a REVIEWER before bid sizing."
        for key in conflicts
    ]
    manual_review_warnings: list[str] = mech["exposure_warnings"]
    if deal.segment == "MAINBOARD" and mech["group_unknown"]:
        manual_review_warnings.append(
            "MANUAL_REVIEW: existing_industry_group_allotment_cr is unknown. Verify group exposure before relying on headroom."
        )
    for test in eval_compliance_tests or ():
        if test.rule_key in hard_keys:
            if test.status == "FAIL":
                hard_blocks.append(
                    f"{test.rule_key}: {test.rule_name} FAILED "
                    f"(actual={test.actual_value}, threshold={test.operator} {test.threshold})"
                )
            elif test.status == "MANUAL_REVIEW":
                detail = test.auto_blocked_reason or "requires human verification"
                manual_review_warnings.append(
                    f"{test.rule_key}: {test.rule_name} MANUAL_REVIEW ({detail})"
                )

    offer_price: Decimal | None = mech["offer_price"]
    post_shares: Decimal | None = mech["post_shares"]
    lot_size: int = mech["lot_size"]
    proposed_app_cr: Decimal = mech["proposed_app_cr"]
    oversub_x: Decimal = mech["oversub_x"]
    expected_allot_cr: Decimal = mech["expected_allot_cr"]
    lot_floored_shares: int = mech["lot_floored_shares"]
    lot_floored_allot_cr: Decimal = mech["lot_floored_allot_cr"]
    holding_pct: Decimal | None = mech["holding_pct"]
    existing_group_cr: Decimal = mech["existing_group_cr"]
    existing_mb_cr: Decimal = mech["existing_mb_cr"]
    existing_eq_cr: Decimal = mech["existing_eq_cr"]
    existing_sme_cr: Decimal = mech["existing_sme_cr"]

    if offer_price is None or not offer_price.is_finite() or offer_price <= 0:
        hard_blocks.append("Missing or non-positive offer price.")
    if post_shares is None or not post_shares.is_finite() or post_shares <= 0:
        hard_blocks.append("Missing or non-positive post-issue share count.")
    if mech.get("lot_invalid"):
        hard_blocks.append("Invalid stored lot size (must be a positive whole integer).")

    is_eligible = len(hard_blocks) == 0
    blocking_reasons = hard_blocks + manual_review_warnings
    cap_pct = Decimal("1.0") if deal.segment == "MAINBOARD" else Decimal("5.0")

    bank_holding_pass = (holding_pct is not None) and (holding_pct < cap_pct)
    post_group_cr = existing_group_cr + expected_allot_cr
    industry_group_pass = deal.segment == "SME" or (not mech["group_unknown"] and post_group_cr <= Decimal("50"))

    nw_cr = baselines["net_worth_cr"]
    paidup_cr = baselines["paid_up_and_reserves_cr"]
    capfunds_cr = baselines["capital_funds_tier1_tier2_cr"]
    cme_total_existing_cr = baselines["existing_cme_total_cr"]

    if deal.segment == "MAINBOARD":
        seg_limit_cr = nw_cr * Decimal("15.0") / HUNDRED
        seg_headroom_before = seg_limit_cr - existing_mb_cr
        seg_headroom_after = seg_headroom_before - proposed_app_cr
        single_ipo_limit_cr = nw_cr * Decimal("10.0") / HUNDRED
    else:
        seg_limit_cr = nw_cr * Decimal("1.5") / HUNDRED
        seg_headroom_before = seg_limit_cr - existing_sme_cr
        seg_headroom_after = seg_headroom_before - proposed_app_cr
        single_ipo_limit_cr = seg_limit_cr

    stop_loss_trigger = (offer_price * STOP_LOSS_FACTOR) if offer_price is not None else Decimal("0")

    if not is_eligible:
        max_valid_allot_cr = Decimal("0")
        max_valid_app_cr = Decimal("0")
    else:
        assert offer_price is not None and post_shares is not None
        # Strict `< cap_pct` max total shares: total_shares * 100 < cap_pct * post_shares
        raw_cap_shares = int(
            (post_shares * cap_pct / HUNDRED).to_integral_value(rounding=ROUND_FLOOR)
        )
        while raw_cap_shares > 0 and (Decimal(raw_cap_shares) * HUNDRED >= cap_pct * post_shares):
            raw_cap_shares -= 1
        max_new_shares_holding = max(0, raw_cap_shares - bid_request.existing_au_shares)
        max_lots_holding = max_new_shares_holding // lot_size
        max_shares_holding = max_lots_holding * lot_size
        max_allot_holding_cr = Decimal(max_shares_holding) * offer_price / CRORE

        if deal.segment == "MAINBOARD":
            group_headroom_cr = max(Decimal("0"), Decimal("50") - existing_group_cr)
            raw_group_shares = int(
                (group_headroom_cr * CRORE / offer_price).to_integral_value(rounding=ROUND_FLOOR)
            )
            max_shares_group = (raw_group_shares // lot_size) * lot_size
            max_allot_group_cr = Decimal(max_shares_group) * offer_price / CRORE
            max_valid_allot_cr = min(max_allot_holding_cr, max_allot_group_cr)
        else:
            max_valid_allot_cr = max_allot_holding_cr

        # Max valid application bounded by subscription limits, CME limits,
        # single-borrower cap, and allotment-implied cap at expected oversubscription.
        direct_cme_limit = paidup_cr * Decimal("20.0") / HUNDRED
        direct_cme_headroom = max(
            Decimal("0"),
            direct_cme_limit - (existing_eq_cr + existing_mb_cr + existing_sme_cr),
        )
        total_cme_limit = paidup_cr * Decimal("40.0") / HUNDRED
        total_cme_headroom = max(
            Decimal("0"),
            total_cme_limit - (cme_total_existing_cr + existing_mb_cr + existing_sme_cr),
        )
        single_borrower_limit = capfunds_cr * Decimal("10.0") / HUNDRED
        raw_issuer_exp = _field_cr(eval_active_fields, "existing_issuer_exposure_cr")
        existing_issuer_exp = raw_issuer_exp if raw_issuer_exp is not None else Decimal("0")
        single_borrower_headroom = max(Decimal("0"), single_borrower_limit - existing_issuer_exp)

        seg_available = max(Decimal("0"), seg_headroom_before)
        allot_implied_app = max_valid_allot_cr * oversub_x

        max_valid_app_cr = min(
            single_ipo_limit_cr,
            seg_available,
            direct_cme_headroom,
            total_cme_headroom,
            single_borrower_headroom,
            allot_implied_app,
        )

    return BidSimulationResult(
        is_deal_eligible=is_eligible,
        blocking_reasons=blocking_reasons,
        offer_price_used=decimal_to_str(offer_price) if offer_price is not None else "0",
        lot_size=lot_size,
        proposed_application_cr=decimal_to_str(proposed_app_cr),
        expected_oversubscription_x=decimal_to_str(oversub_x),
        expected_allotment_cr=decimal_to_str(expected_allot_cr),
        lot_floored_allotment_shares=lot_floored_shares,
        lot_floored_allotment_cr=decimal_to_str(lot_floored_allot_cr),
        post_allotment_bank_holding_pct=decimal_to_str(holding_pct) if holding_pct is not None else "0",
        bank_holding_cap_pct=decimal_to_str(cap_pct),
        bank_holding_pass=bank_holding_pass and not conflicts,
        industry_group_post_allotment_cr="UNAVAILABLE" if mech["group_unknown"] else decimal_to_str(post_group_cr),
        industry_group_pass=industry_group_pass and not conflicts,
        mainboard_or_sme_limit_cr=decimal_to_str(seg_limit_cr),
        mainboard_or_sme_headroom_before_cr=decimal_to_str(seg_headroom_before),
        mainboard_or_sme_headroom_after_cr=decimal_to_str(seg_headroom_after),
        max_valid_allotment_cr=decimal_to_str(max_valid_allot_cr),
        max_valid_application_cr=decimal_to_str(max_valid_app_cr),
        stop_loss_trigger_price=decimal_to_str(stop_loss_trigger),
    )


def evaluate_policy(
    deal: DealSummary,
    active_fields: dict[str, ExtractedFieldRecord],
    metrics: list[CalculatedMetricRecord],
    bid_request: BidSimulationRequest | None = None,
    policy_config: dict[str, Any] | None = None,
    exceptions: list[ExceptionRecord] | None = None,
) -> tuple[list[ComplianceTestRecord], BidSimulationResult, list[ExceptionRecord]]:
    """Evaluate all segment policy rules and compute deterministic bid sizing.

    Returns:
        Tuple of ``(compliance_tests, bid_simulation_result, policy_exceptions)``.
    """
    cfg = policy_config if policy_config is not None else load_policy_config()
    deal_exceptions = exceptions
    deal_id = deal.deal_id
    rev_id = deal.active_revision
    policy_version = str(cfg.get("policy_version", deal.policy_version))
    is_verified_policy = bool(cfg.get("is_verified_policy", False))
    ordinal_scale: dict[str, int] = {
        str(k).upper(): int(v) for k, v in cfg.get("rating_ordinal_scale", {}).items()
    }
    acceptable_outlooks = {str(o) for o in cfg.get("acceptable_outlooks", ["Stable", "Positive"])}
    baselines = _bank_capital_baselines(cfg, active_fields)

    if bid_request is not None:
        eff_bid_req = bid_request
    else:
        fb_prop_app = _field_cr(active_fields, "proposed_application_cr")
        stored_oversub = active_fields.get("expected_qib_oversubscription_x")
        fb_oversub = _field_decimal(active_fields, "expected_qib_oversubscription_x")
        fb_group = _field_cr(
            active_fields,
            "existing_industry_group_allotment_cr",
            "group_exposure_existing",
        )
        if fb_prop_app is not None and (not fb_prop_app.is_finite() or fb_prop_app < 0):
            fb_prop_app = None
        if stored_oversub is not None and stored_oversub.value is not None and (
            fb_oversub is None or not fb_oversub.is_finite() or fb_oversub <= 0
        ):
            # An invalid stored multiple leaves only a zero-addition policy snapshot.
            fb_prop_app = None
            fb_oversub = None

        bid_kwargs: dict[str, Any] = {
            "proposed_application_cr": (
                decimal_to_str(fb_prop_app) if fb_prop_app is not None else "0"
            ),
        }
        if fb_oversub is not None:
            bid_kwargs["expected_qib_oversubscription_x"] = str(fb_oversub)
        if fb_group is not None and fb_group.is_finite() and fb_group >= 0:
            bid_kwargs["existing_industry_group_allotment_cr"] = decimal_to_str(fb_group)
        eff_bid_req = BidSimulationRequest(**bid_kwargs)
    mech = _compute_bid_mechanics(
        active_fields, eff_bid_req, baselines, sizing_blocked=bool(bid_sizing_conflicts(active_fields, deal_exceptions)),
    )
    metrics_by_key = {m.metric_key: m for m in metrics}

    segment_cfg = cfg.get("segments", {}).get(deal.segment)
    if not segment_cfg:
        raise ValueError(f"Unsupported IPO segment '{deal.segment}' in policy config.")

    tests: list[ComplianceTestRecord] = []
    exceptions: list[ExceptionRecord] = []

    if not is_verified_policy:
        exceptions.append(
            ExceptionRecord(
                deal_id=deal_id,
                revision_id=rev_id,
                category="POLICY_UNCERTAIN",
                severity="HIGH",
                target_key=policy_version,
                summary=(
                    f"Policy version '{policy_version}' has is_verified_policy=False; "
                    "all automated PASS verdicts are blocked and downgraded to MANUAL_REVIEW."
                ),
                status="OPEN",
            )
        )

    for rule_cfg in segment_cfg.get("rules", []):
        rule_key: str = rule_cfg["rule_key"]
        rule_name: str = rule_cfg["rule_name"]
        clause: str = str(rule_cfg.get("policy_clause", "UNVERIFIED_CLAUSE"))
        operator: str = str(rule_cfg.get("operator", ""))
        threshold_str: str = str(
            rule_cfg.get(
                "threshold",
                rule_cfg.get(
                    "threshold_pct_net_worth",
                    rule_cfg.get(
                        "threshold_pct_paidup_reserves",
                        rule_cfg.get("threshold_pct_capital_funds", ""),
                    ),
                ),
            )
        )

        status: ComplianceStatus = "MANUAL_REVIEW"
        actual_value: str | None = None
        limit_amount: str | None = None
        current_util: str | None = None
        proposed_add: str | None = None
        post_util: str | None = None
        headroom: str | None = None
        auto_blocked_reason: str | None = None
        reviewer_note: str | None = None
        upstream_keys: list[str] = []

        # --------------------------------------------------------------
        # Rule Dispatch
        # --------------------------------------------------------------
        if rule_key == "RULE_CREDIT_RATING":
            upstream_keys = ["credit_rating", "credit_rating_outlook"]
            f_rating = active_fields.get("credit_rating")
            f_outlook = active_fields.get("credit_rating_outlook")
            if f_rating is None or f_rating.value is None or not f_rating.value.strip():
                status = "MANUAL_REVIEW"
                actual_value = None
                auto_blocked_reason = (
                    "Mandatory issuer credit rating is missing (null); cannot auto-pass or fabricate."
                )
            else:
                raw_r = f_rating.value.strip()
                out_ovr = f_outlook.value if f_outlook and f_outlook.value else None
                grade, outlook = _parse_rating_and_outlook(raw_r, out_ovr, ordinal_scale)
                actual_value = f"{grade} ({outlook})" if grade and outlook else raw_r
                min_grade = str(rule_cfg.get("min_rating", "BBB-")).upper()
                min_ord = ordinal_scale.get(min_grade, 10)
                if grade is None or grade not in ordinal_scale:
                    status = "MANUAL_REVIEW"
                    auto_blocked_reason = f"Could not map credit rating '{raw_r}' to ordinal scale."
                elif ordinal_scale[grade] > min_ord:
                    status = "FAIL"
                    reviewer_note = f"Rating {grade} is below minimum required {min_grade}."
                elif outlook == "Negative":
                    status = "FAIL"
                    reviewer_note = f"Rating {grade} carries unacceptable Negative outlook."
                elif outlook in acceptable_outlooks:
                    status = "PASS"
                else:
                    status = "MANUAL_REVIEW"
                    auto_blocked_reason = (
                        f"Rating {grade} meets floor ({min_grade}) but outlook "
                        f"'{outlook or 'UNSPECIFIED'}' requires manual verification."
                    )

        elif rule_key == "RULE_MIN_MCAP_2000CR":
            upstream_keys = [
                "post_issue_mcap_lower_cr",
                "post_issue_mcap_upper_cr",
                "post_issue_shares",
                "offer_price_lower",
                "offer_price_upper",
            ]
            thresh = Decimal(str(rule_cfg.get("threshold", "2000")))
            limit_amount = decimal_to_str(thresh)
            mcap_lo = _metric_decimal(metrics_by_key, "post_issue_mcap_lower_cr")
            mcap_up = _metric_decimal(metrics_by_key, "post_issue_mcap_upper_cr")
            if mcap_up is None and mcap_lo is None:
                status = "MANUAL_REVIEW"
                auto_blocked_reason = "Post-issue market capitalisation could not be computed."
            elif mcap_lo is not None and mcap_up is not None:
                actual_value = (
                    decimal_to_str(mcap_up)
                    if mcap_lo == mcap_up
                    else f"{decimal_to_str(mcap_lo)} - {decimal_to_str(mcap_up)}"
                )
                headroom = decimal_to_str(mcap_up - thresh)
                if mcap_lo >= thresh and mcap_up >= thresh:
                    status = "PASS"
                elif mcap_lo < thresh and mcap_up >= thresh:
                    status = "CONDITIONAL"
                    reviewer_note = (
                        f"Split price-band eligibility: lower band ₹{decimal_to_str(mcap_lo)} Cr "
                        f"< ₹{decimal_to_str(thresh)} Cr (breach), upper band "
                        f"₹{decimal_to_str(mcap_up)} Cr >= ₹{decimal_to_str(thresh)} Cr (compliant)."
                    )
                else:
                    status = "FAIL"
                    reviewer_note = (
                        f"Post-issue M-Cap ₹{decimal_to_str(mcap_up)} Cr is strictly below "
                        f"₹{decimal_to_str(thresh)} Cr threshold."
                    )
            else:
                single_mcap = mcap_up if mcap_up is not None else mcap_lo
                assert single_mcap is not None
                actual_value = decimal_to_str(single_mcap)
                headroom = decimal_to_str(single_mcap - thresh)
                if single_mcap >= thresh:
                    status = "PASS"
                else:
                    status = "FAIL"
                    reviewer_note = (
                        f"Post-issue M-Cap ₹{decimal_to_str(single_mcap)} Cr is strictly below "
                        f"₹{decimal_to_str(thresh)} Cr threshold."
                    )

        elif rule_key in ("RULE_PROFITABILITY_3YR", "RULE_SME_PROFITABILITY_2YR"):
            req_years = (
                int(rule_cfg.get("tech_led_years", 2))
                if (rule_key == "RULE_PROFITABILITY_3YR" and deal.is_tech_led)
                else int(rule_cfg.get("required_years", 3 if rule_key == "RULE_PROFITABILITY_3YR" else 2))
            )
            pat_keys = ["pat_fy26", "pat_fy25", "pat_fy24"][:req_years]
            upstream_keys = list(pat_keys)
            pats: list[tuple[str, Decimal]] = []
            missing_any = False
            non_full_fy = False
            for pk in pat_keys:
                rec = active_fields.get(pk)
                if rec is None or rec.value is None:
                    missing_any = True
                    continue
                if rec.period_months is not None and rec.period_months != 12:
                    non_full_fy = True
                val = field_value_in_cr(rec)
                if val is None:
                    missing_any = True
                else:
                    pats.append((pk, val))

            if pats:
                actual_value = ", ".join(f"{k}={decimal_to_str(v)}" for k, v in pats)
            if non_full_fy:
                status = "MANUAL_REVIEW"
                auto_blocked_reason = "Stub / non-12M period supplied for full-FY profitability check."
            elif missing_any or len(pats) < req_years:
                status = "MANUAL_REVIEW"
                auto_blocked_reason = (
                    f"Missing PAT data for {req_years}-year profitability requirement ({', '.join(pat_keys)})."
                )
            elif any(v <= 0 for _, v in pats):
                status = "FAIL"
                loss_yrs = [k for k, v in pats if v <= 0]
                reviewer_note = f"Non-positive PAT observed in: {', '.join(loss_yrs)}."
            else:
                status = "PASS"
                if rule_cfg.get("flag_yoy_decline_note") and len(pats) >= 2:
                    pat_map = dict(pats)
                    if pat_map["pat_fy26"] < pat_map["pat_fy25"]:
                        reviewer_note = (
                            f"Qualitative warning: FY26 PAT (₹{decimal_to_str(pat_map['pat_fy26'])} Cr) "
                            f"declined YoY vs FY25 PAT (₹{decimal_to_str(pat_map['pat_fy25'])} Cr) "
                            f"despite positive {req_years}-year profitability."
                        )

        elif rule_key in ("RULE_FREE_FLOAT_10PCT", "RULE_SME_FREE_FLOAT_20PCT"):
            upstream_keys = [
                "free_float_offer_pct",
                "public_shareholding_post_pct",
                "total_offer_shares",
                "post_issue_shares",
            ]
            thresh = Decimal(str(rule_cfg.get("threshold", "10.0")))
            limit_amount = decimal_to_str(thresh)
            ff_pct = _metric_decimal(metrics_by_key, "free_float_offer_pct")
            pub_pct = _metric_decimal(metrics_by_key, "public_shareholding_post_pct")
            if ff_pct is None:
                status = "MANUAL_REVIEW"
                auto_blocked_reason = "Offer free-float percentage could not be computed."
            else:
                actual_value = decimal_to_str(ff_pct)
                headroom = decimal_to_str(ff_pct - thresh)
                status = "PASS" if ff_pct >= thresh else "FAIL"
                if pub_pct is not None:
                    reviewer_note = (
                        f"Offer free float = {round_display(ff_pct, 2):.2f}%; "
                        f"total post-issue public shareholding = {round_display(pub_pct, 2):.2f}%."
                    )

        elif rule_key in ("RULE_BANK_HOLDING_LT_1PCT", "RULE_SME_BANK_HOLDING_LT_5PCT"):
            upstream_keys = ["post_issue_shares", "offer_price_upper", "lot_size", "min_bid_lot_shares"]
            cap_pct = Decimal(str(rule_cfg.get("threshold", "1.0")))
            limit_amount = decimal_to_str(cap_pct)
            holding_pct = mech["holding_pct"]
            if holding_pct is None:
                status = "MANUAL_REVIEW"
                auto_blocked_reason = "Post-allotment bank shareholding could not be computed."
            else:
                actual_value = decimal_to_str(holding_pct)
                post_util = actual_value
                headroom = decimal_to_str(cap_pct - holding_pct)
                # Strict inequality `<`: exact 1.00000% or 5.00000% MUST FAIL
                if holding_pct < cap_pct:
                    status = "PASS"
                else:
                    status = "FAIL"
                    reviewer_note = (
                        f"Strict < {decimal_to_str(cap_pct)}% holding cap breached: "
                        f"post-allotment holding = {decimal_to_str(holding_pct)}%."
                    )

        elif rule_key == "RULE_INDUSTRY_GROUP_50CR":
            upstream_keys = [
                "offer_price_upper",
                "lot_size",
                "min_bid_lot_shares",
                "proposed_application_cr",
                "expected_qib_oversubscription_x",
                "existing_industry_group_allotment_cr",
                "group_exposure_existing",
            ]
            thresh = Decimal(str(rule_cfg.get("threshold", "50.0")))
            limit_amount = decimal_to_str(thresh)
            if mech["group_unknown"]:
                status = "MANUAL_REVIEW"
                reviewer_note = "Existing industry/group exposure is unknown. Verify it before sizing a bid."
            else:
                existing_grp = mech["existing_group_cr"]
                exp_allot = mech["expected_allot_cr"]
                post_grp = existing_grp + exp_allot
                current_util = decimal_to_str(existing_grp)
                proposed_add = decimal_to_str(exp_allot)
                post_util = decimal_to_str(post_grp)
                actual_value = post_util
                headroom = decimal_to_str(thresh - post_grp)
                status = "PASS" if post_grp <= thresh else "FAIL"

        elif rule_key == "RULE_STOP_LOSS_5PCT":
            upstream_keys = ["offer_price_upper", "stop_loss_trigger_price", "stop_loss_drop_inr"]
            offer_price = mech["offer_price"]
            status = "CONDITIONAL"
            if offer_price is not None and offer_price > 0:
                sl_pct = Decimal(str(rule_cfg.get("threshold", "5.0"))) / HUNDRED
                mat_ratio = Decimal(str(rule_cfg.get("mat_trigger_pct", "80.0"))) / HUNDRED
                drop_inr = offer_price * sl_pct
                trigger_px = offer_price - drop_inr
                mat_px = offer_price - (drop_inr * mat_ratio)
                actual_value = decimal_to_str(trigger_px)
                reviewer_note = (
                    f"Post-allotment monitoring covenant (always CONDITIONAL): "
                    f"5% stop-loss trigger at ₹{round_display(trigger_px, 2):.2f} "
                    f"(drop ₹{round_display(drop_inr, 2):.2f}); "
                    f"80% MAT early-warning trigger at ₹{round_display(mat_px, 2):.2f}."
                )
            else:
                reviewer_note = (
                    "Post-allotment monitoring covenant (always CONDITIONAL): "
                    "5% stop-loss and 80% MAT apply upon allotment."
                )

        elif rule_key == "RULE_INTERNAL_SINGLE_IPO_10PCT_NW":
            upstream_keys = ["bank_net_worth_cr", "offer_price_upper"]
            pct = Decimal(str(rule_cfg.get("threshold_pct_net_worth", "10.0")))
            lim = baselines["net_worth_cr"] * pct / HUNDRED
            prop = mech["proposed_app_cr"]
            threshold_str = f"{decimal_to_str(pct)}% of Net Worth (₹{round_display(lim, 2)} Cr)"
            limit_amount = decimal_to_str(lim)
            current_util = "0"
            proposed_add = decimal_to_str(prop)
            post_util = decimal_to_str(prop)
            actual_value = post_util
            headroom = decimal_to_str(lim - prop)
            status = "PASS" if prop <= lim else "FAIL"

        elif rule_key == "RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW":
            upstream_keys = ["bank_net_worth_cr", "offer_price_upper"]
            pct = Decimal(str(rule_cfg.get("threshold_pct_net_worth", "15.0")))
            lim = baselines["net_worth_cr"] * pct / HUNDRED
            curr = mech["existing_mb_cr"]
            prop = mech["proposed_app_cr"]
            post = curr + prop
            threshold_str = f"{decimal_to_str(pct)}% of Net Worth (₹{round_display(lim, 2)} Cr)"
            limit_amount = decimal_to_str(lim)
            current_util = decimal_to_str(curr)
            proposed_add = decimal_to_str(prop)
            post_util = decimal_to_str(post)
            actual_value = post_util
            headroom = decimal_to_str(lim - post)
            status = "PASS" if post <= lim else "FAIL"

        elif rule_key == "RULE_SME_INTERNAL_LIMIT_1_5PCT_NW":
            upstream_keys = ["bank_net_worth_cr", "offer_price_upper"]
            pct = Decimal(str(rule_cfg.get("threshold_pct_net_worth", "1.5")))
            lim = baselines["net_worth_cr"] * pct / HUNDRED
            curr = mech["existing_sme_cr"]
            prop = mech["proposed_app_cr"]
            post = curr + prop
            threshold_str = f"{decimal_to_str(pct)}% of Net Worth (₹{round_display(lim, 2)} Cr)"
            limit_amount = decimal_to_str(lim)
            current_util = decimal_to_str(curr)
            proposed_add = decimal_to_str(prop)
            post_util = decimal_to_str(post)
            actual_value = post_util
            headroom = decimal_to_str(lim - post)
            status = "PASS" if post <= lim else "FAIL"

        elif rule_key == "RULE_REG_DIRECT_EQUITY_CME_20PCT":
            upstream_keys = ["bank_paid_up_capital_and_reserves_cr", "offer_price_upper"]
            pct = Decimal(str(rule_cfg.get("threshold_pct_paidup_reserves", "20.0")))
            lim = baselines["paid_up_and_reserves_cr"] * pct / HUNDRED
            curr = mech["existing_eq_cr"] + mech["existing_mb_cr"] + mech["existing_sme_cr"]
            prop = mech["proposed_app_cr"]
            post = curr + prop
            threshold_str = f"{decimal_to_str(pct)}% of Paid-up+Reserves (₹{round_display(lim, 2)} Cr)"
            limit_amount = decimal_to_str(lim)
            current_util = decimal_to_str(curr)
            proposed_add = decimal_to_str(prop)
            post_util = decimal_to_str(post)
            actual_value = post_util
            headroom = decimal_to_str(lim - post)
            status = "PASS" if post <= lim else "FAIL"

        elif rule_key == "RULE_REG_TOTAL_CME_40PCT":
            upstream_keys = [
                "bank_paid_up_capital_and_reserves_cr",
                "bank_existing_cme_total_cr",
                "cme_existing_exposure_cr",
                "existing_cme_total_cr",
                "offer_price_upper",
            ]
            pct = Decimal(str(rule_cfg.get("threshold_pct_paidup_reserves", "40.0")))
            lim = baselines["paid_up_and_reserves_cr"] * pct / HUNDRED
            curr = baselines["existing_cme_total_cr"] + mech["existing_mb_cr"] + mech["existing_sme_cr"]
            prop = mech["proposed_app_cr"]
            post = curr + prop
            threshold_str = f"{decimal_to_str(pct)}% of Paid-up+Reserves (₹{round_display(lim, 2)} Cr)"
            limit_amount = decimal_to_str(lim)
            current_util = decimal_to_str(curr)
            proposed_add = decimal_to_str(prop)
            post_util = decimal_to_str(post)
            actual_value = post_util
            headroom = decimal_to_str(lim - post)
            status = "PASS" if post <= lim else "FAIL"

        elif rule_key == "RULE_BR_ACT_SEC19_2_30PCT":
            upstream_keys = ["post_issue_shares", "offer_price_upper", "lot_size", "min_bid_lot_shares"]
            thresh = Decimal(str(rule_cfg.get("threshold", "30.0")))
            limit_amount = decimal_to_str(thresh)
            holding_pct = mech["holding_pct"]
            if holding_pct is None:
                status = "MANUAL_REVIEW"
                auto_blocked_reason = "Post-allotment shareholding unavailable for BR Act Sec. 19(2) check."
            else:
                actual_value = decimal_to_str(holding_pct)
                post_util = actual_value
                headroom = decimal_to_str(thresh - holding_pct)
                status = "PASS" if holding_pct <= thresh else "FAIL"

        elif rule_key == "RULE_SINGLE_BORROWER_10PCT_CAPFUNDS":
            upstream_keys = ["bank_capital_funds_tier1_tier2_cr", "existing_issuer_exposure_cr"]
            pct = Decimal(str(rule_cfg.get("threshold_pct_capital_funds", "10.0")))
            lim = baselines["capital_funds_tier1_tier2_cr"] * pct / HUNDRED
            raw_curr = _field_cr(active_fields, "existing_issuer_exposure_cr")
            curr = raw_curr if raw_curr is not None else Decimal("0")
            prop = mech["proposed_app_cr"]
            post = curr + prop
            threshold_str = f"{decimal_to_str(pct)}% of Tier I+II Capital Funds (₹{round_display(lim, 2)} Cr)"
            limit_amount = decimal_to_str(lim)
            current_util = decimal_to_str(curr)
            proposed_add = decimal_to_str(prop)
            post_util = decimal_to_str(post)
            actual_value = post_util
            headroom = decimal_to_str(lim - post)
            status = "PASS" if post <= lim else "FAIL"

        elif rule_key in ("RULE_TRACK_RECORD_5YR_DEFAULTER", "RULE_SME_TRACK_RECORD_2YR"):
            min_yrs = Decimal(str(rule_cfg.get("min_operating_years", 5 if rule_key == "RULE_TRACK_RECORD_5YR_DEFAULTER" else 2)))
            threshold_str = f">= {decimal_to_str(min_yrs)} operating years & clean qualitative checks"
            upstream_keys = ["operating_history_years", "rbi_defaulter_check", "market_maker_name"]
            op_yrs = _field_decimal(active_fields, "operating_history_years")
            defaulter_rec = active_fields.get("rbi_defaulter_check")
            defaulter_val = defaulter_rec.value.strip().upper() if defaulter_rec and defaulter_rec.value else None
            mm_rec = active_fields.get("market_maker_name")
            has_mm = bool(mm_rec and mm_rec.value and mm_rec.value.strip())

            actual_parts: list[str] = []
            if op_yrs is not None:
                actual_parts.append(f"{decimal_to_str(op_yrs)} yrs")
            if defaulter_val is not None:
                actual_parts.append(f"defaulter_check={defaulter_val}")
            if rule_key == "RULE_SME_TRACK_RECORD_2YR" and has_mm and mm_rec and mm_rec.value:
                actual_parts.append(f"market_maker={mm_rec.value.strip()}")
            actual_value = "; ".join(actual_parts) if actual_parts else None

            if op_yrs is not None and op_yrs < min_yrs:
                status = "FAIL"
                reviewer_note = f"Operating track record ({decimal_to_str(op_yrs)} yrs) < {decimal_to_str(min_yrs)} yrs."
            elif defaulter_val in {"FAIL", "DEFAULTER", "YES", "BREACH"}:
                status = "FAIL"
                reviewer_note = "RBI defaulter / material default flag triggered."
            elif (
                op_yrs is not None
                and op_yrs >= min_yrs
                and defaulter_val in {"CLEAR", "PASS", "NO_DEFAULTS", "CLEAN"}
                and (rule_key != "RULE_SME_TRACK_RECORD_2YR" or has_mm)
            ):
                status = "PASS"
            else:
                status = "MANUAL_REVIEW"
                auto_blocked_reason = (
                    "Qualitative track-record, legal/defaulter, or SME market-maker verification "
                    "requires human reviewer confirmation."
                )

        # Apply FAULT-15 policy uncertainty gate
        if rule_key != "RULE_STOP_LOSS_5PCT":
            status, auto_blocked_reason = _apply_policy_uncertainty_gate(
                status,
                auto_blocked_reason,
                is_verified_policy=is_verified_policy,
                policy_version=policy_version,
                clause=clause,
            )
        elif not is_verified_policy or "UNVERIFIED" in clause.upper():
            auto_blocked_reason = (
                f"Policy '{policy_version}' / clause '{clause}' is unverified; confirm stop-loss terms."
            )

        pre_bid_headroom: str | None = None
        if limit_amount is not None and current_util is not None:
            lim_dec = to_decimal(limit_amount)
            cur_dec = to_decimal(current_util)
            if lim_dec is not None and cur_dec is not None and lim_dec.is_finite() and cur_dec.is_finite():
                pre_bid_headroom = decimal_to_str(lim_dec - cur_dec)

        rec = ComplianceTestRecord(
            deal_id=deal_id,
            revision_id=rev_id,
            rule_key=rule_key,
            rule_name=rule_name,
            policy_version=policy_version,
            policy_clause=clause,
            operator=operator,
            threshold=threshold_str,
            actual_value=actual_value,
            limit_amount=limit_amount,
            current_utilisation=current_util,
            proposed_addition=proposed_add,
            post_bid_utilisation=post_util,
            pre_bid_headroom=pre_bid_headroom,
            headroom=headroom,
            status=status,
            auto_blocked_reason=auto_blocked_reason,
            upstream_keys=upstream_keys,
            reviewer_note=reviewer_note,
        )
        tests.append(rec)

        if status == "FAIL":
            exceptions.append(
                ExceptionRecord(
                    deal_id=deal_id,
                    revision_id=rev_id,
                    category="POLICY_BREACH",
                    severity="HIGH",
                    target_key=rule_key,
                    summary=(
                        f"Policy breach on {rule_key} ({clause}): actual={actual_value}, "
                        f"required {operator} {threshold_str}."
                    ),
                    status="OPEN",
                )
            )
        elif "UNVERIFIED" in clause.upper() and is_verified_policy:
            exceptions.append(
                ExceptionRecord(
                    deal_id=deal_id,
                    revision_id=rev_id,
                    category="POLICY_UNCERTAIN",
                    severity="HIGH",
                    target_key=rule_key,
                    summary=f"Rule {rule_key} references unverified clause '{clause}'; automated PASS blocked.",
                    status="OPEN",
                )
            )

    bid_result = _simulate_bid(
        deal=deal,
        active_fields=active_fields,
        metrics=metrics,
        compliance_tests=tests,
        bid_request=eff_bid_req,
        policy_config=cfg,
        exceptions=deal_exceptions,
    )
    return tests, bid_result, exceptions
