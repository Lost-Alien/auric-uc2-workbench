"""Deterministic Decimal Formula DAG Calculator for AURIC (AUreka 2026 Track UC2).

Performs ALL financial, valuation, shareholding, anchor-book, and stop-loss
calculations using strict ``decimal.Decimal`` arithmetic on unrounded inputs.
Rounding (``ROUND_HALF_UP``) is applied ONLY when rendering ``display_value``.

Explicit guards handle:
- ``MISSING_INPUT`` (missing or null upstream fields — never fabricated as 0)
- ``DIV_BY_ZERO`` (zero denominator — never crashes or yields Excel #DIV/0!)
- ``NEG_DENOM`` (loss-making PAT / negative EBITDA / negative Net Worth)
- ``PERIOD_MISMATCH`` (stub period e.g. 3M/6M compared against 12M FY)

Zero LLM or network imports permitted in this module.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from app.contracts.schemas import (
    AnchorInvestorRow,
    CalcExceptionStatus,
    CalculatedMetricRecord,
    DealSummary,
    ExceptionRecord,
    ExtractedFieldRecord,
    PeerCompanyRow,
)

CRORE = Decimal("10000000")
HUNDRED = Decimal("100")
STOP_LOSS_PCT = Decimal("0.05")
STOP_LOSS_FACTOR = Decimal("0.95")

_CRORE_DIVISORS: dict[str, Decimal] = {
    "INR_CR": Decimal("1"),
    "INR_MILLION": Decimal("10"),
    "INR_LAKH": Decimal("100"),
    "INR": CRORE,
}


def to_decimal(raw: str | int | Decimal | None) -> Decimal | None:
    """Parse an exact Decimal from string/int/Decimal, returning None on invalid/missing."""
    if raw is None:
        return None
    if isinstance(raw, Decimal):
        return raw
    if isinstance(raw, int):
        return Decimal(raw)
    cleaned = str(raw).strip().replace(",", "")
    if not cleaned or cleaned.upper() in {"N/A", "NA", "N/M", "NM", "NONE", "NULL", "-"}:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def decimal_to_str(value: Decimal) -> str:
    """Serialize a Decimal exactly without scientific notation or trailing decimal zeros."""
    if value == 0:
        return "0"
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def round_display(value: Decimal, places: int = 2) -> Decimal:
    """Round a Decimal for display ONLY using ROUND_HALF_UP."""
    quant = Decimal("1") if places == 0 else Decimal("1." + "0" * places)
    return value.quantize(quant, rounding=ROUND_HALF_UP)


def field_value_in_cr(field: ExtractedFieldRecord | None) -> Decimal | None:
    """Convert a monetary field record to exact INR Crores using Decimal division."""
    if field is None or field.value is None:
        return None
    val = to_decimal(field.value)
    if val is None:
        return None
    divisor = _CRORE_DIVISORS.get(field.unit)
    if divisor is None:
        return val
    return val / divisor


def _fmt_display(value: Decimal, unit: str, places: int = 2) -> str:
    rounded = round_display(value, places)
    if unit == "INR_CR":
        return f"₹{rounded:,.{places}f} Cr"
    if unit == "INR":
        return f"₹{rounded:,.{places}f}"
    if unit == "PCT":
        return f"{rounded:.{places}f}%"
    if unit == "X":
        return f"{rounded:.{places}f}x"
    if unit == "COUNT":
        return f"{int(round_display(value, 0))}"
    return decimal_to_str(rounded)


def _get_field(
    active_fields: dict[str, ExtractedFieldRecord],
    *keys: str,
) -> ExtractedFieldRecord | None:
    for key in keys:
        rec = active_fields.get(key)
        if rec is not None and rec.value is not None:
            return rec
    return None


def _input_meta(field: ExtractedFieldRecord | None, value: Decimal | None = None) -> dict[str, Any]:
    if field is None:
        return {"value": decimal_to_str(value) if value is not None else None, "source": "DERIVED"}
    return {
        "field_id": field.field_id,
        "value": decimal_to_str(value) if value is not None else field.value,
        "unit": field.unit,
        "period": field.period,
        "period_months": field.period_months,
        "source": f"{field.citation.file_name} p.{field.citation.page_number}",
    }


def compute_metrics(
    deal: DealSummary,
    active_fields: dict[str, ExtractedFieldRecord],
    anchor_rows: list[AnchorInvestorRow],
    peer_rows: list[PeerCompanyRow],
) -> tuple[list[CalculatedMetricRecord], list[ExceptionRecord]]:
    """Evaluate the full deterministic Decimal calculation DAG for an IPO deal.

    Returns:
        Tuple of ``(metrics, exceptions)`` where every metric carries exact
        unrounded ``result`` strings, rounded ``display_value``, explicit
        ``upstream_keys``, ``excel_targets``, and ``affected_sections``.
    """
    deal_id = deal.deal_id
    rev_id = deal.active_revision
    metrics: list[CalculatedMetricRecord] = []
    exceptions: list[ExceptionRecord] = []
    metric_vals: dict[str, Decimal | None] = {}
    metric_status: dict[str, CalcExceptionStatus] = {}

    def add_metric(
        *,
        metric_key: str,
        metric_name: str,
        result: Decimal | None,
        formula: str,
        excel_formula_hint: str,
        inputs: dict[str, dict[str, Any]],
        upstream_keys: list[str],
        unit: str,
        period: str = "ISSUE",
        excel_targets: list[str] | None = None,
        affected_sections: list[str] | None = None,
        exception_status: CalcExceptionStatus = "OK",
        exception_detail: str | None = None,
        display_override: str | None = None,
        display_places: int = 2,
        emit_calc_exception: bool = False,
    ) -> Decimal | None:
        if result is not None and exception_status == "OK":
            res_str: str | None = decimal_to_str(result)
            disp = display_override or _fmt_display(result, unit, places=display_places)
        else:
            res_str = None
            if display_override is not None:
                disp = display_override
            elif exception_status == "MISSING_INPUT":
                disp = "N/A"
            else:
                disp = f"UNSUPPORTED ({exception_status})"

        rec = CalculatedMetricRecord(
            deal_id=deal_id,
            revision_id=rev_id,
            metric_key=metric_key,
            metric_name=metric_name,
            result=res_str,
            display_value=disp,
            formula=formula,
            excel_formula_hint=excel_formula_hint,
            inputs=inputs,
            upstream_keys=upstream_keys,
            period=period,
            unit=unit,
            exception_status=exception_status,
            exception_detail=exception_detail,
            excel_targets=excel_targets or [],
            affected_sections=affected_sections or [],
        )
        metrics.append(rec)
        metric_vals[metric_key] = result if exception_status == "OK" else None
        metric_status[metric_key] = exception_status

        if emit_calc_exception and exception_status in ("DIV_BY_ZERO", "NEG_DENOM", "PERIOD_MISMATCH"):
            exceptions.append(
                ExceptionRecord(
                    deal_id=deal_id,
                    revision_id=rev_id,
                    category="UNSUPPORTED_CALCULATION",
                    severity="HIGH" if exception_status == "PERIOD_MISMATCH" else "MEDIUM",
                    target_key=metric_key,
                    summary=exception_detail or f"{metric_key} blocked due to {exception_status}.",
                    status="OPEN",
                )
            )
        return metric_vals[metric_key]

    # ------------------------------------------------------------------
    # Extract primary fields as exact Decimals
    # ------------------------------------------------------------------
    f_p_up = _get_field(active_fields, "offer_price_upper")
    f_p_lo = _get_field(active_fields, "offer_price_lower")
    f_fv = _get_field(active_fields, "face_value")
    f_post_sh = _get_field(active_fields, "post_issue_shares")
    f_pre_sh = _get_field(active_fields, "pre_issue_shares")
    f_tot_off = _get_field(active_fields, "total_offer_shares")
    f_fresh_sh = _get_field(active_fields, "fresh_issue_shares")
    f_ofs_sh = _get_field(active_fields, "ofs_shares")
    f_emp_sh = _get_field(active_fields, "employee_reservation_shares")
    f_emp_disc = _get_field(active_fields, "employee_discount_inr")
    f_pub_sh = _get_field(active_fields, "public_shares_post")
    f_prom_sh = _get_field(active_fields, "promoter_shares_post")

    p_up = to_decimal(f_p_up.value) if f_p_up else None
    p_lo = to_decimal(f_p_lo.value) if f_p_lo else None
    fv = to_decimal(f_fv.value) if f_fv else None
    post_sh = to_decimal(f_post_sh.value) if f_post_sh else None
    fresh_sh = to_decimal(f_fresh_sh.value) if f_fresh_sh else (
        Decimal("0") if deal.offer_structure == "OFS_ONLY" else None
    )
    ofs_sh = to_decimal(f_ofs_sh.value) if f_ofs_sh else (
        Decimal("0") if deal.offer_structure == "FRESH_ISSUE" else None
    )

    tot_off = to_decimal(f_tot_off.value) if f_tot_off else None
    if tot_off is None and fresh_sh is not None and ofs_sh is not None:
        tot_off = fresh_sh + ofs_sh
    elif tot_off is not None and fresh_sh is not None and ofs_sh is not None:
        if fresh_sh + ofs_sh != tot_off:
            exceptions.append(
                ExceptionRecord(
                    deal_id=deal_id,
                    revision_id=rev_id,
                    category="RECONCILIATION_DIFF",
                    severity="HIGH",
                    target_key="total_offer_shares",
                    summary=(
                        f"fresh_issue_shares ({decimal_to_str(fresh_sh)}) + ofs_shares "
                        f"({decimal_to_str(ofs_sh)}) != total_offer_shares ({decimal_to_str(tot_off)})."
                    ),
                    status="OPEN",
                )
            )

    pre_sh = to_decimal(f_pre_sh.value) if f_pre_sh else None
    if pre_sh is None and post_sh is not None:
        if deal.offer_structure == "OFS_ONLY":
            pre_sh = post_sh
        elif fresh_sh is not None:
            pre_sh = post_sh - fresh_sh

    emp_sh = to_decimal(f_emp_sh.value) if f_emp_sh else Decimal("0")
    emp_disc = to_decimal(f_emp_disc.value) if f_emp_disc else Decimal("0")

    # ------------------------------------------------------------------
    # 1. Issue Size, Employee Discount, Market Cap & Share Capital
    # ------------------------------------------------------------------
    emp_disc_total_cr = emp_sh * emp_disc / CRORE
    add_metric(
        metric_key="employee_discount_total_cr",
        metric_name="Total Employee Reservation Discount",
        result=emp_disc_total_cr,
        formula="employee_reservation_shares * employee_discount_inr / 1e7",
        excel_formula_hint="=Issue_Summary!C10*Issue_Summary!C11/10000000",
        inputs={
            "employee_reservation_shares": _input_meta(f_emp_sh, emp_sh),
            "employee_discount_inr": _input_meta(f_emp_disc, emp_disc),
        },
        upstream_keys=["employee_reservation_shares", "employee_discount_inr"],
        unit="INR_CR",
        excel_targets=["Issue_Summary!C14"],
        affected_sections=["exec_summary", "issue_structure"],
    )

    gross_up: Decimal | None = None
    if tot_off is not None and p_up is not None:
        gross_up = tot_off * p_up / CRORE
        add_metric(
            metric_key="gross_issue_size_upper_cr",
            metric_name="Gross Issue Size (Upper Band)",
            result=gross_up,
            formula="total_offer_shares * offer_price_upper / 1e7",
            excel_formula_hint="=Issue_Summary!C8*Issue_Summary!C6/10000000",
            inputs={
                "total_offer_shares": _input_meta(f_tot_off, tot_off),
                "offer_price_upper": _input_meta(f_p_up, p_up),
            },
            upstream_keys=["total_offer_shares", "offer_price_upper"],
            unit="INR_CR",
            excel_targets=["Issue_Summary!C12", "Summary!D6"],
            affected_sections=["exec_summary", "issue_structure", "valuation_peers"],
        )
    else:
        add_metric(
            metric_key="gross_issue_size_upper_cr",
            metric_name="Gross Issue Size (Upper Band)",
            result=None,
            formula="total_offer_shares * offer_price_upper / 1e7",
            excel_formula_hint="=Issue_Summary!C8*Issue_Summary!C6/10000000",
            inputs={},
            upstream_keys=["total_offer_shares", "offer_price_upper"],
            unit="INR_CR",
            excel_targets=["Issue_Summary!C12", "Summary!D6"],
            affected_sections=["exec_summary", "issue_structure", "valuation_peers"],
            exception_status="MISSING_INPUT",
        )

    net_up: Decimal | None = None
    if gross_up is not None:
        net_up = gross_up - emp_disc_total_cr
        add_metric(
            metric_key="net_issue_size_upper_cr",
            metric_name="Net Issue Size (Upper Band, Net of Employee Discount)",
            result=net_up,
            formula="gross_issue_size_upper_cr - employee_discount_total_cr",
            excel_formula_hint="=Issue_Summary!C12-Issue_Summary!C14",
            inputs={
                "gross_issue_size_upper_cr": {"value": decimal_to_str(gross_up)},
                "employee_discount_total_cr": {"value": decimal_to_str(emp_disc_total_cr)},
            },
            upstream_keys=[
                "total_offer_shares",
                "offer_price_upper",
                "employee_reservation_shares",
                "employee_discount_inr",
                "gross_issue_size_upper_cr",
                "employee_discount_total_cr",
            ],
            unit="INR_CR",
            excel_targets=["Issue_Summary!C15", "Summary!D7"],
            affected_sections=["exec_summary", "issue_structure", "valuation_peers"],
        )
    else:
        add_metric(
            metric_key="net_issue_size_upper_cr",
            metric_name="Net Issue Size (Upper Band, Net of Employee Discount)",
            result=None,
            formula="gross_issue_size_upper_cr - employee_discount_total_cr",
            excel_formula_hint="=Issue_Summary!C12-Issue_Summary!C14",
            inputs={},
            upstream_keys=[
                "total_offer_shares",
                "offer_price_upper",
                "employee_reservation_shares",
                "employee_discount_inr",
                "gross_issue_size_upper_cr",
                "employee_discount_total_cr",
            ],
            unit="INR_CR",
            excel_targets=["Issue_Summary!C15", "Summary!D7"],
            affected_sections=["exec_summary", "issue_structure", "valuation_peers"],
            exception_status="MISSING_INPUT",
        )

    if tot_off is not None and p_lo is not None:
        net_lo = (tot_off * p_lo / CRORE) - emp_disc_total_cr
        add_metric(
            metric_key="net_issue_size_lower_cr",
            metric_name="Net Issue Size (Lower Band, Net of Employee Discount)",
            result=net_lo,
            formula="(total_offer_shares * offer_price_lower / 1e7) - employee_discount_total_cr",
            excel_formula_hint="=(Issue_Summary!C8*Issue_Summary!B6/10000000)-Issue_Summary!C14",
            inputs={
                "total_offer_shares": _input_meta(f_tot_off, tot_off),
                "offer_price_lower": _input_meta(f_p_lo, p_lo),
                "employee_discount_total_cr": {"value": decimal_to_str(emp_disc_total_cr)},
            },
            upstream_keys=[
                "total_offer_shares",
                "offer_price_lower",
                "employee_reservation_shares",
                "employee_discount_inr",
                "employee_discount_total_cr",
            ],
            unit="INR_CR",
            excel_targets=["Issue_Summary!B15"],
            affected_sections=["exec_summary", "issue_structure"],
        )
    else:
        add_metric(
            metric_key="net_issue_size_lower_cr",
            metric_name="Net Issue Size (Lower Band, Net of Employee Discount)",
            result=None,
            formula="(total_offer_shares * offer_price_lower / 1e7) - employee_discount_total_cr",
            excel_formula_hint="=(Issue_Summary!C8*Issue_Summary!B6/10000000)-Issue_Summary!C14",
            inputs={},
            upstream_keys=[
                "total_offer_shares",
                "offer_price_lower",
                "employee_reservation_shares",
                "employee_discount_inr",
                "employee_discount_total_cr",
            ],
            unit="INR_CR",
            excel_targets=["Issue_Summary!B15"],
            affected_sections=["exec_summary", "issue_structure"],
            exception_status="MISSING_INPUT",
        )

    # Fresh issue proceeds (0 is valid on 100% OFS, never flagged missing)
    if fresh_sh is not None and p_up is not None:
        fresh_cr = fresh_sh * p_up / CRORE
        add_metric(
            metric_key="fresh_issue_size_upper_cr",
            metric_name="Fresh Issue Proceeds (Upper Band)",
            result=fresh_cr,
            formula="fresh_issue_shares * offer_price_upper / 1e7",
            excel_formula_hint="=Issue_Summary!C9*Issue_Summary!C6/10000000",
            inputs={
                "fresh_issue_shares": _input_meta(f_fresh_sh, fresh_sh),
                "offer_price_upper": _input_meta(f_p_up, p_up),
            },
            upstream_keys=["fresh_issue_shares", "offer_price_upper"],
            unit="INR_CR",
            excel_targets=["Issue_Summary!C13"],
            affected_sections=["issue_structure", "objects_of_issue"],
        )

    mcap_up: Decimal | None = None
    if post_sh is not None and p_up is not None:
        mcap_up = post_sh * p_up / CRORE
        add_metric(
            metric_key="post_issue_mcap_upper_cr",
            metric_name="Post-Issue Market Capitalisation (Upper Band)",
            result=mcap_up,
            formula="post_issue_shares * offer_price_upper / 1e7",
            excel_formula_hint="=Capital_Structure!C5*Issue_Summary!C6/10000000",
            inputs={
                "post_issue_shares": _input_meta(f_post_sh, post_sh),
                "offer_price_upper": _input_meta(f_p_up, p_up),
            },
            upstream_keys=["post_issue_shares", "offer_price_upper"],
            unit="INR_CR",
            excel_targets=["Valuation!C14", "Summary!D8", "Policy!E4"],
            affected_sections=["exec_summary", "valuation_peers", "policy_compliance"],
        )
    else:
        add_metric(
            metric_key="post_issue_mcap_upper_cr",
            metric_name="Post-Issue Market Capitalisation (Upper Band)",
            result=None,
            formula="post_issue_shares * offer_price_upper / 1e7",
            excel_formula_hint="=Capital_Structure!C5*Issue_Summary!C6/10000000",
            inputs={},
            upstream_keys=["post_issue_shares", "offer_price_upper"],
            unit="INR_CR",
            excel_targets=["Valuation!C14", "Summary!D8", "Policy!E4"],
            affected_sections=["exec_summary", "valuation_peers", "policy_compliance"],
            exception_status="MISSING_INPUT",
        )

    if post_sh is not None and p_lo is not None:
        mcap_lo = post_sh * p_lo / CRORE
        add_metric(
            metric_key="post_issue_mcap_lower_cr",
            metric_name="Post-Issue Market Capitalisation (Lower Band)",
            result=mcap_lo,
            formula="post_issue_shares * offer_price_lower / 1e7",
            excel_formula_hint="=Capital_Structure!C5*Issue_Summary!B6/10000000",
            inputs={
                "post_issue_shares": _input_meta(f_post_sh, post_sh),
                "offer_price_lower": _input_meta(f_p_lo, p_lo),
            },
            upstream_keys=["post_issue_shares", "offer_price_lower"],
            unit="INR_CR",
            excel_targets=["Valuation!B14", "Policy!D4"],
            affected_sections=["exec_summary", "valuation_peers", "policy_compliance"],
        )
    else:
        add_metric(
            metric_key="post_issue_mcap_lower_cr",
            metric_name="Post-Issue Market Capitalisation (Lower Band)",
            result=None,
            formula="post_issue_shares * offer_price_lower / 1e7",
            excel_formula_hint="=Capital_Structure!C5*Issue_Summary!B6/10000000",
            inputs={},
            upstream_keys=["post_issue_shares", "offer_price_lower"],
            unit="INR_CR",
            excel_targets=["Valuation!B14", "Policy!D4"],
            affected_sections=["exec_summary", "valuation_peers", "policy_compliance"],
            exception_status="MISSING_INPUT",
        )

    if pre_sh is not None and fv is not None:
        add_metric(
            metric_key="pre_issue_share_capital_cr",
            metric_name="Pre-Issue Paid-Up Share Capital",
            result=pre_sh * fv / CRORE,
            formula="pre_issue_shares * face_value / 1e7",
            excel_formula_hint="=Capital_Structure!C4*Issue_Summary!C5/10000000",
            inputs={
                "pre_issue_shares": _input_meta(f_pre_sh, pre_sh),
                "face_value": _input_meta(f_fv, fv),
            },
            upstream_keys=["pre_issue_shares", "post_issue_shares", "face_value"],
            unit="INR_CR",
            excel_targets=["Capital_Structure!C6"],
            affected_sections=["issue_structure"],
        )
    else:
        add_metric(
            metric_key="pre_issue_share_capital_cr",
            metric_name="Pre-Issue Paid-Up Share Capital",
            result=None,
            formula="pre_issue_shares * face_value / 1e7",
            excel_formula_hint="=Capital_Structure!C4*Issue_Summary!C5/10000000",
            inputs={},
            upstream_keys=["pre_issue_shares", "post_issue_shares", "face_value"],
            unit="INR_CR",
            excel_targets=["Capital_Structure!C6"],
            affected_sections=["issue_structure"],
            exception_status="MISSING_INPUT",
        )

    if post_sh is not None and fv is not None:
        add_metric(
            metric_key="post_issue_share_capital_cr",
            metric_name="Post-Issue Paid-Up Share Capital",
            result=post_sh * fv / CRORE,
            formula="post_issue_shares * face_value / 1e7",
            excel_formula_hint="=Capital_Structure!C5*Issue_Summary!C5/10000000",
            inputs={
                "post_issue_shares": _input_meta(f_post_sh, post_sh),
                "face_value": _input_meta(f_fv, fv),
            },
            upstream_keys=["post_issue_shares", "face_value"],
            unit="INR_CR",
            excel_targets=["Capital_Structure!C7"],
            affected_sections=["issue_structure"],
        )
    else:
        add_metric(
            metric_key="post_issue_share_capital_cr",
            metric_name="Post-Issue Paid-Up Share Capital",
            result=None,
            formula="post_issue_shares * face_value / 1e7",
            excel_formula_hint="=Capital_Structure!C5*Issue_Summary!C5/10000000",
            inputs={},
            upstream_keys=["post_issue_shares", "face_value"],
            unit="INR_CR",
            excel_targets=["Capital_Structure!C7"],
            affected_sections=["issue_structure"],
            exception_status="MISSING_INPUT",
        )

    # ------------------------------------------------------------------
    # 2. Financial Margins, Growth & Stub Period Comparability Guard
    # ------------------------------------------------------------------
    f_rev26 = _get_field(active_fields, "revenue_fy26")
    f_rev25 = _get_field(active_fields, "revenue_fy25")
    f_rev24 = _get_field(active_fields, "revenue_fy24")
    f_rev_stub = _get_field(active_fields, "revenue_stub")
    f_ebitda26 = _get_field(active_fields, "ebitda_fy26")
    f_ebitda_stub = _get_field(active_fields, "ebitda_stub")
    f_pat26 = _get_field(active_fields, "pat_fy26")
    f_pat25 = _get_field(active_fields, "pat_fy25")
    f_pat_stub = _get_field(active_fields, "pat_stub")
    f_debt26 = _get_field(active_fields, "total_debt_fy26", "total_borrowings_fy26")
    f_cash26 = _get_field(active_fields, "cash_equivalents_fy26", "cash_and_eq_fy26", "cash_and_bank_fy26")
    f_nw26 = _get_field(active_fields, "net_worth_fy26", "total_equity_fy26")
    f_dil_eps26 = _get_field(active_fields, "diluted_eps_fy26", "eps_diluted_fy26", "rhp_diluted_eps_fy26")

    rev26 = field_value_in_cr(f_rev26)
    rev25 = field_value_in_cr(f_rev25)
    rev24 = field_value_in_cr(f_rev24)
    rev_stub = field_value_in_cr(f_rev_stub)
    ebitda26 = field_value_in_cr(f_ebitda26)
    ebitda_stub = field_value_in_cr(f_ebitda_stub)
    pat26 = field_value_in_cr(f_pat26)
    pat25 = field_value_in_cr(f_pat25)
    pat_stub = field_value_in_cr(f_pat_stub)
    debt26 = field_value_in_cr(f_debt26)
    cash26 = field_value_in_cr(f_cash26)
    nw26 = field_value_in_cr(f_nw26)
    dil_eps26 = to_decimal(f_dil_eps26.value) if f_dil_eps26 else None

    def _safe_ratio_pct(
        metric_key: str,
        metric_name: str,
        num: Decimal | None,
        den: Decimal | None,
        num_field: ExtractedFieldRecord | None,
        den_field: ExtractedFieldRecord | None,
        num_key: str,
        den_key: str,
        period: str,
        excel_target: str,
        sections: list[str],
    ) -> None:
        formula = f"({num_key} / {den_key}) * 100"
        if num is None or den is None:
            add_metric(
                metric_key=metric_key,
                metric_name=metric_name,
                result=None,
                formula=formula,
                excel_formula_hint="",
                inputs={},
                upstream_keys=[num_key, den_key],
                unit="PCT",
                period=period,
                excel_targets=[excel_target],
                affected_sections=sections,
                exception_status="MISSING_INPUT",
            )
            return
        if den == 0:
            add_metric(
                metric_key=metric_key,
                metric_name=metric_name,
                result=None,
                formula=formula,
                excel_formula_hint="",
                inputs={num_key: _input_meta(num_field, num), den_key: _input_meta(den_field, den)},
                upstream_keys=[num_key, den_key],
                unit="PCT",
                period=period,
                excel_targets=[excel_target],
                affected_sections=sections,
                exception_status="DIV_BY_ZERO",
                exception_detail=f"Cannot compute {metric_key}: denominator {den_key} is zero.",
                display_override="N/M (DIV_BY_ZERO)",
                emit_calc_exception=True,
            )
            return
        if den < 0:
            add_metric(
                metric_key=metric_key,
                metric_name=metric_name,
                result=None,
                formula=formula,
                excel_formula_hint="",
                inputs={num_key: _input_meta(num_field, num), den_key: _input_meta(den_field, den)},
                upstream_keys=[num_key, den_key],
                unit="PCT",
                period=period,
                excel_targets=[excel_target],
                affected_sections=sections,
                exception_status="NEG_DENOM",
                exception_detail=f"Cannot compute {metric_key}: denominator {den_key} is negative ({decimal_to_str(den)}).",
                display_override="N/M (NEG_DENOM)",
                emit_calc_exception=True,
            )
            return
        add_metric(
            metric_key=metric_key,
            metric_name=metric_name,
            result=(num / den) * HUNDRED,
            formula=formula,
            excel_formula_hint="",
            inputs={num_key: _input_meta(num_field, num), den_key: _input_meta(den_field, den)},
            upstream_keys=[num_key, den_key],
            unit="PCT",
            period=period,
            excel_targets=[excel_target],
            affected_sections=sections,
        )

    _safe_ratio_pct(
        "ebitda_margin_fy26_pct",
        "EBITDA Margin (FY26)",
        ebitda26,
        rev26,
        f_ebitda26,
        f_rev26,
        "ebitda_fy26",
        "revenue_fy26",
        "FY26",
        "Financials!D12",
        ["financial_performance", "exec_summary"],
    )
    _safe_ratio_pct(
        "pat_margin_fy26_pct",
        "PAT Margin (FY26)",
        pat26,
        rev26,
        f_pat26,
        f_rev26,
        "pat_fy26",
        "revenue_fy26",
        "FY26",
        "Financials!D18",
        ["financial_performance", "exec_summary"],
    )
    _safe_ratio_pct(
        "ebitda_margin_stub_pct",
        "EBITDA Margin (Stub Period)",
        ebitda_stub,
        rev_stub,
        f_ebitda_stub,
        f_rev_stub,
        "ebitda_stub",
        "revenue_stub",
        f_rev_stub.period if f_rev_stub else "STUB",
        "Financials!E12",
        ["financial_performance"],
    )
    _safe_ratio_pct(
        "pat_margin_stub_pct",
        "PAT Margin (Stub Period)",
        pat_stub,
        rev_stub,
        f_pat_stub,
        f_rev_stub,
        "pat_stub",
        "revenue_stub",
        f_rev_stub.period if f_rev_stub else "STUB",
        "Financials!E18",
        ["financial_performance"],
    )

    def _safe_yoy_pct(
        metric_key: str,
        metric_name: str,
        curr: Decimal | None,
        prev: Decimal | None,
        curr_field: ExtractedFieldRecord | None,
        prev_field: ExtractedFieldRecord | None,
        curr_key: str,
        prev_key: str,
        excel_target: str,
        sections: list[str],
    ) -> None:
        formula = f"(({curr_key} - {prev_key}) / {prev_key}) * 100"
        if curr is None or prev is None:
            add_metric(
                metric_key=metric_key,
                metric_name=metric_name,
                result=None,
                formula=formula,
                excel_formula_hint="",
                inputs={},
                upstream_keys=[curr_key, prev_key],
                unit="PCT",
                period="FY26",
                excel_targets=[excel_target],
                affected_sections=sections,
                exception_status="MISSING_INPUT",
            )
            return
        m_curr = curr_field.period_months if curr_field else None
        m_prev = prev_field.period_months if prev_field else None
        if m_curr is not None and m_prev is not None and m_curr != m_prev:
            add_metric(
                metric_key=metric_key,
                metric_name=metric_name,
                result=None,
                formula=formula,
                excel_formula_hint="",
                inputs={curr_key: _input_meta(curr_field, curr), prev_key: _input_meta(prev_field, prev)},
                upstream_keys=[curr_key, prev_key],
                unit="PCT",
                period="FY26",
                excel_targets=[excel_target],
                affected_sections=sections,
                exception_status="PERIOD_MISMATCH",
                exception_detail=f"Period mismatch: {curr_key} ({m_curr}M) vs {prev_key} ({m_prev}M).",
                display_override="UNSUPPORTED (PERIOD_MISMATCH)",
                emit_calc_exception=True,
            )
            return
        if prev == 0:
            add_metric(
                metric_key=metric_key,
                metric_name=metric_name,
                result=None,
                formula=formula,
                excel_formula_hint="",
                inputs={curr_key: _input_meta(curr_field, curr), prev_key: _input_meta(prev_field, prev)},
                upstream_keys=[curr_key, prev_key],
                unit="PCT",
                period="FY26",
                excel_targets=[excel_target],
                affected_sections=sections,
                exception_status="DIV_BY_ZERO",
                exception_detail=f"Cannot compute {metric_key}: base period {prev_key} is zero.",
                display_override="N/M (DIV_BY_ZERO)",
                emit_calc_exception=True,
            )
            return
        if prev < 0:
            add_metric(
                metric_key=metric_key,
                metric_name=metric_name,
                result=None,
                formula=formula,
                excel_formula_hint="",
                inputs={curr_key: _input_meta(curr_field, curr), prev_key: _input_meta(prev_field, prev)},
                upstream_keys=[curr_key, prev_key],
                unit="PCT",
                period="FY26",
                excel_targets=[excel_target],
                affected_sections=sections,
                exception_status="NEG_DENOM",
                exception_detail=f"Cannot compute {metric_key}: base period {prev_key} is negative.",
                display_override="N/M (NEG_DENOM)",
                emit_calc_exception=True,
            )
            return
        add_metric(
            metric_key=metric_key,
            metric_name=metric_name,
            result=((curr - prev) / prev) * HUNDRED,
            formula=formula,
            excel_formula_hint="",
            inputs={curr_key: _input_meta(curr_field, curr), prev_key: _input_meta(prev_field, prev)},
            upstream_keys=[curr_key, prev_key],
            unit="PCT",
            period="FY26",
            excel_targets=[excel_target],
            affected_sections=sections,
        )

    _safe_yoy_pct(
        "revenue_yoy_fy26_pct",
        "Revenue YoY Growth (FY26)",
        rev26,
        rev25,
        f_rev26,
        f_rev25,
        "revenue_fy26",
        "revenue_fy25",
        "Financials!D6",
        ["financial_performance", "exec_summary"],
    )
    _safe_yoy_pct(
        "pat_yoy_fy26_pct",
        "PAT YoY Growth (FY26)",
        pat26,
        pat25,
        f_pat26,
        f_pat25,
        "pat_fy26",
        "pat_fy25",
        "Financials!D19",
        ["financial_performance", "exec_summary", "policy_compliance"],
    )

    # 2-Year Revenue CAGR (FY24 -> FY26) using exact Decimal.sqrt()
    if rev26 is None or rev24 is None:
        add_metric(
            metric_key="revenue_cagr_fy24_fy26_pct",
            metric_name="Revenue 2-Year CAGR (FY24-FY26)",
            result=None,
            formula="(sqrt(revenue_fy26 / revenue_fy24) - 1) * 100",
            excel_formula_hint="=((Financials!D5/Financials!B5)^(1/2)-1)*100",
            inputs={},
            upstream_keys=["revenue_fy26", "revenue_fy24"],
            unit="PCT",
            period="FY24-FY26",
            excel_targets=["Financials!F6"],
            affected_sections=["financial_performance", "exec_summary"],
            exception_status="MISSING_INPUT",
        )
    elif rev24 == 0:
        add_metric(
            metric_key="revenue_cagr_fy24_fy26_pct",
            metric_name="Revenue 2-Year CAGR (FY24-FY26)",
            result=None,
            formula="(sqrt(revenue_fy26 / revenue_fy24) - 1) * 100",
            excel_formula_hint="",
            inputs={"revenue_fy26": _input_meta(f_rev26, rev26), "revenue_fy24": _input_meta(f_rev24, rev24)},
            upstream_keys=["revenue_fy26", "revenue_fy24"],
            unit="PCT",
            period="FY24-FY26",
            excel_targets=["Financials!F6"],
            affected_sections=["financial_performance", "exec_summary"],
            exception_status="DIV_BY_ZERO",
            exception_detail="Cannot compute 2Y Revenue CAGR: revenue_fy24 is zero.",
            display_override="N/M (DIV_BY_ZERO)",
            emit_calc_exception=True,
        )
    elif rev24 < 0 or rev26 < 0:
        add_metric(
            metric_key="revenue_cagr_fy24_fy26_pct",
            metric_name="Revenue 2-Year CAGR (FY24-FY26)",
            result=None,
            formula="(sqrt(revenue_fy26 / revenue_fy24) - 1) * 100",
            excel_formula_hint="",
            inputs={"revenue_fy26": _input_meta(f_rev26, rev26), "revenue_fy24": _input_meta(f_rev24, rev24)},
            upstream_keys=["revenue_fy26", "revenue_fy24"],
            unit="PCT",
            period="FY24-FY26",
            excel_targets=["Financials!F6"],
            affected_sections=["financial_performance", "exec_summary"],
            exception_status="NEG_DENOM",
            exception_detail="Cannot compute 2Y Revenue CAGR with negative revenue.",
            display_override="N/M (NEG_DENOM)",
            emit_calc_exception=True,
        )
    else:
        cagr_val = ((rev26 / rev24).sqrt() - Decimal("1")) * HUNDRED
        add_metric(
            metric_key="revenue_cagr_fy24_fy26_pct",
            metric_name="Revenue 2-Year CAGR (FY24-FY26)",
            result=cagr_val,
            formula="(sqrt(revenue_fy26 / revenue_fy24) - 1) * 100",
            excel_formula_hint="=((Financials!D5/Financials!B5)^(1/2)-1)*100",
            inputs={"revenue_fy26": _input_meta(f_rev26, rev26), "revenue_fy24": _input_meta(f_rev24, rev24)},
            upstream_keys=["revenue_fy26", "revenue_fy24"],
            unit="PCT",
            period="FY24-FY26",
            excel_targets=["Financials!F6"],
            affected_sections=["financial_performance", "exec_summary"],
        )

    # Period Comparability Guard: stub period vs 12M FY26
    if rev_stub is None or rev26 is None:
        add_metric(
            metric_key="revenue_stub_vs_fy26_growth",
            metric_name="Stub Period vs FY26 Revenue Growth (Comparability Guard)",
            result=None,
            formula="((revenue_stub - revenue_fy26) / revenue_fy26) * 100 [ONLY if period_months == 12]",
            excel_formula_hint="",
            inputs={},
            upstream_keys=["revenue_stub", "revenue_fy26"],
            unit="PCT",
            period=f_rev_stub.period if f_rev_stub else "STUB",
            excel_targets=["Financials!E6"],
            affected_sections=["financial_performance"],
            exception_status="MISSING_INPUT",
        )
    else:
        stub_months = f_rev_stub.period_months if f_rev_stub else None
        fy26_months = (f_rev26.period_months if f_rev26 and f_rev26.period_months is not None else 12)
        if stub_months != 12 or stub_months != fy26_months:
            add_metric(
                metric_key="revenue_stub_vs_fy26_growth",
                metric_name="Stub Period vs FY26 Revenue Growth (Comparability Guard)",
                result=None,
                formula="((revenue_stub - revenue_fy26) / revenue_fy26) * 100 [BLOCKED: PERIOD_MISMATCH]",
                excel_formula_hint="",
                inputs={
                    "revenue_stub": _input_meta(f_rev_stub, rev_stub),
                    "revenue_fy26": _input_meta(f_rev26, rev26),
                },
                upstream_keys=["revenue_stub", "revenue_fy26"],
                unit="PCT",
                period=f_rev_stub.period if f_rev_stub else "STUB",
                excel_targets=["Financials!E6"],
                affected_sections=["financial_performance"],
                exception_status="PERIOD_MISMATCH",
                exception_detail=(
                    f"Cannot compute growth between {stub_months}M stub period "
                    f"({f_rev_stub.period if f_rev_stub else 'STUB'}) and {fy26_months}M FY26."
                ),
                display_override="UNSUPPORTED (PERIOD_MISMATCH)",
                emit_calc_exception=True,
            )
        elif rev26 == 0:
            add_metric(
                metric_key="revenue_stub_vs_fy26_growth",
                metric_name="Stub Period vs FY26 Revenue Growth (Comparability Guard)",
                result=None,
                formula="((revenue_stub - revenue_fy26) / revenue_fy26) * 100",
                excel_formula_hint="",
                inputs={
                    "revenue_stub": _input_meta(f_rev_stub, rev_stub),
                    "revenue_fy26": _input_meta(f_rev26, rev26),
                },
                upstream_keys=["revenue_stub", "revenue_fy26"],
                unit="PCT",
                period=f_rev_stub.period if f_rev_stub else "STUB",
                excel_targets=["Financials!E6"],
                affected_sections=["financial_performance"],
                exception_status="DIV_BY_ZERO",
                exception_detail="Cannot compute stub growth: revenue_fy26 is zero.",
                display_override="N/M (DIV_BY_ZERO)",
                emit_calc_exception=True,
            )
        elif rev26 < 0:
            add_metric(
                metric_key="revenue_stub_vs_fy26_growth",
                metric_name="Stub Period vs FY26 Revenue Growth (Comparability Guard)",
                result=None,
                formula="((revenue_stub - revenue_fy26) / revenue_fy26) * 100",
                excel_formula_hint="",
                inputs={
                    "revenue_stub": _input_meta(f_rev_stub, rev_stub),
                    "revenue_fy26": _input_meta(f_rev26, rev26),
                },
                upstream_keys=["revenue_stub", "revenue_fy26"],
                unit="PCT",
                period=f_rev_stub.period if f_rev_stub else "STUB",
                excel_targets=["Financials!E6"],
                affected_sections=["financial_performance"],
                exception_status="NEG_DENOM",
                exception_detail="Cannot compute stub growth: revenue_fy26 is negative.",
                display_override="N/M (NEG_DENOM)",
                emit_calc_exception=True,
            )
        else:
            add_metric(
                metric_key="revenue_stub_vs_fy26_growth",
                metric_name="Stub Period vs FY26 Revenue Growth (Comparability Guard)",
                result=((rev_stub - rev26) / rev26) * HUNDRED,
                formula="((revenue_stub - revenue_fy26) / revenue_fy26) * 100",
                excel_formula_hint="",
                inputs={
                    "revenue_stub": _input_meta(f_rev_stub, rev_stub),
                    "revenue_fy26": _input_meta(f_rev26, rev26),
                },
                upstream_keys=["revenue_stub", "revenue_fy26"],
                unit="PCT",
                period=f_rev_stub.period if f_rev_stub else "STUB",
                excel_targets=["Financials!E6"],
                affected_sections=["financial_performance"],
            )

    # ------------------------------------------------------------------
    # 3. Leverage, Return Ratios, EPS & Valuation Multiples
    # ------------------------------------------------------------------
    if debt26 is None or nw26 is None:
        add_metric(
            metric_key="debt_to_equity_fy26",
            metric_name="Debt-to-Equity Ratio (FY26)",
            result=None,
            formula="total_debt_fy26 / net_worth_fy26",
            excel_formula_hint="=Financials!D25/Financials!D26",
            inputs={},
            upstream_keys=["total_debt_fy26", "net_worth_fy26"],
            unit="X",
            period="FY26",
            excel_targets=["Financials!D28"],
            affected_sections=["financial_performance", "risks_governance"],
            exception_status="MISSING_INPUT",
        )
    elif nw26 == 0:
        add_metric(
            metric_key="debt_to_equity_fy26",
            metric_name="Debt-to-Equity Ratio (FY26)",
            result=None,
            formula="total_debt_fy26 / net_worth_fy26",
            excel_formula_hint="",
            inputs={"total_debt_fy26": _input_meta(f_debt26, debt26), "net_worth_fy26": _input_meta(f_nw26, nw26)},
            upstream_keys=["total_debt_fy26", "net_worth_fy26"],
            unit="X",
            period="FY26",
            excel_targets=["Financials!D28"],
            affected_sections=["financial_performance", "risks_governance"],
            exception_status="DIV_BY_ZERO",
            exception_detail="Cannot compute Debt/Equity: net_worth_fy26 is zero.",
            display_override="N/M (DIV_BY_ZERO)",
            emit_calc_exception=True,
        )
    elif nw26 < 0:
        add_metric(
            metric_key="debt_to_equity_fy26",
            metric_name="Debt-to-Equity Ratio (FY26)",
            result=None,
            formula="total_debt_fy26 / net_worth_fy26",
            excel_formula_hint="",
            inputs={"total_debt_fy26": _input_meta(f_debt26, debt26), "net_worth_fy26": _input_meta(f_nw26, nw26)},
            upstream_keys=["total_debt_fy26", "net_worth_fy26"],
            unit="X",
            period="FY26",
            excel_targets=["Financials!D28"],
            affected_sections=["financial_performance", "risks_governance"],
            exception_status="NEG_DENOM",
            exception_detail=f"Cannot compute Debt/Equity: net_worth_fy26 is negative ({decimal_to_str(nw26)} Cr).",
            display_override="N/M (NEG_DENOM)",
            emit_calc_exception=True,
        )
    else:
        add_metric(
            metric_key="debt_to_equity_fy26",
            metric_name="Debt-to-Equity Ratio (FY26)",
            result=debt26 / nw26,
            formula="total_debt_fy26 / net_worth_fy26",
            excel_formula_hint="=Financials!D25/Financials!D26",
            inputs={"total_debt_fy26": _input_meta(f_debt26, debt26), "net_worth_fy26": _input_meta(f_nw26, nw26)},
            upstream_keys=["total_debt_fy26", "net_worth_fy26"],
            unit="X",
            period="FY26",
            excel_targets=["Financials!D28"],
            affected_sections=["financial_performance", "risks_governance"],
        )

    _safe_ratio_pct(
        "ronw_fy26_pct",
        "Return on Net Worth (FY26)",
        pat26,
        nw26,
        f_pat26,
        f_nw26,
        "pat_fy26",
        "net_worth_fy26",
        "FY26",
        "Financials!D30",
        ["financial_performance", "valuation_peers"],
    )

    # EPS (Unrounded Post-Issue FY26)
    eps_unrounded: Decimal | None = None
    eps_status: CalcExceptionStatus = "OK"
    if pat26 is None or post_sh is None:
        eps_status = "MISSING_INPUT"
        add_metric(
            metric_key="eps_unrounded_fy26",
            metric_name="Post-Issue EPS (Unrounded, FY26)",
            result=None,
            formula="pat_fy26 * 1e7 / post_issue_shares",
            excel_formula_hint="=Financials!D17*10000000/Capital_Structure!C5",
            inputs={},
            upstream_keys=["pat_fy26", "post_issue_shares"],
            unit="INR",
            period="FY26",
            excel_targets=["Valuation!C10"],
            affected_sections=["valuation_peers", "financial_performance"],
            exception_status="MISSING_INPUT",
        )
    elif f_pat26 is not None and f_pat26.period_months is not None and f_pat26.period_months != 12:
        eps_status = "PERIOD_MISMATCH"
        add_metric(
            metric_key="eps_unrounded_fy26",
            metric_name="Post-Issue EPS (Unrounded, FY26)",
            result=None,
            formula="pat_fy26 * 1e7 / post_issue_shares",
            excel_formula_hint="",
            inputs={"pat_fy26": _input_meta(f_pat26, pat26), "post_issue_shares": _input_meta(f_post_sh, post_sh)},
            upstream_keys=["pat_fy26", "post_issue_shares"],
            unit="INR",
            period="FY26",
            excel_targets=["Valuation!C10"],
            affected_sections=["valuation_peers", "financial_performance"],
            exception_status="PERIOD_MISMATCH",
            exception_detail=f"Cannot compute full-year EPS from {f_pat26.period_months}M PAT.",
            display_override="UNSUPPORTED (PERIOD_MISMATCH)",
            emit_calc_exception=True,
        )
    elif post_sh == 0:
        eps_status = "DIV_BY_ZERO"
        add_metric(
            metric_key="eps_unrounded_fy26",
            metric_name="Post-Issue EPS (Unrounded, FY26)",
            result=None,
            formula="pat_fy26 * 1e7 / post_issue_shares",
            excel_formula_hint="",
            inputs={"pat_fy26": _input_meta(f_pat26, pat26), "post_issue_shares": _input_meta(f_post_sh, post_sh)},
            upstream_keys=["pat_fy26", "post_issue_shares"],
            unit="INR",
            period="FY26",
            excel_targets=["Valuation!C10"],
            affected_sections=["valuation_peers", "financial_performance"],
            exception_status="DIV_BY_ZERO",
            exception_detail="Cannot compute EPS: post_issue_shares is zero.",
            display_override="N/M (DIV_BY_ZERO)",
            emit_calc_exception=True,
        )
    elif post_sh < 0:
        eps_status = "NEG_DENOM"
        add_metric(
            metric_key="eps_unrounded_fy26",
            metric_name="Post-Issue EPS (Unrounded, FY26)",
            result=None,
            formula="pat_fy26 * 1e7 / post_issue_shares",
            excel_formula_hint="",
            inputs={"pat_fy26": _input_meta(f_pat26, pat26), "post_issue_shares": _input_meta(f_post_sh, post_sh)},
            upstream_keys=["pat_fy26", "post_issue_shares"],
            unit="INR",
            period="FY26",
            excel_targets=["Valuation!C10"],
            affected_sections=["valuation_peers", "financial_performance"],
            exception_status="NEG_DENOM",
            exception_detail="Cannot compute EPS: post_issue_shares is negative.",
            display_override="N/M (NEG_DENOM)",
            emit_calc_exception=True,
        )
    else:
        eps_unrounded = (pat26 * CRORE) / post_sh
        add_metric(
            metric_key="eps_unrounded_fy26",
            metric_name="Post-Issue EPS (Unrounded, FY26)",
            result=eps_unrounded,
            formula="pat_fy26 * 1e7 / post_issue_shares",
            excel_formula_hint="=Financials!D17*10000000/Capital_Structure!C5",
            inputs={"pat_fy26": _input_meta(f_pat26, pat26), "post_issue_shares": _input_meta(f_post_sh, post_sh)},
            upstream_keys=["pat_fy26", "post_issue_shares"],
            unit="INR",
            period="FY26",
            excel_targets=["Valuation!C10"],
            affected_sections=["valuation_peers", "financial_performance"],
        )

    def _compute_pe(
        metric_key: str,
        metric_name: str,
        price: Decimal | None,
        price_field: ExtractedFieldRecord | None,
        price_key: str,
        eps_val: Decimal | None,
        eps_key: str,
        eps_upstream: list[str],
        excel_targets: list[str],
        sections: list[str],
        eps_field_meta: dict[str, Any] | None = None,
    ) -> Decimal | None:
        formula = f"{price_key} / {eps_key}"
        upstream = [price_key] + eps_upstream
        if price is None or eps_val is None:
            st: CalcExceptionStatus = eps_status if (eps_key == "eps_unrounded_fy26" and eps_status != "OK") else "MISSING_INPUT"
            return add_metric(
                metric_key=metric_key,
                metric_name=metric_name,
                result=None,
                formula=formula,
                excel_formula_hint="",
                inputs={},
                upstream_keys=upstream,
                unit="X",
                period="FY26",
                excel_targets=excel_targets,
                affected_sections=sections,
                exception_status=st,
            )
        if eps_val == 0:
            return add_metric(
                metric_key=metric_key,
                metric_name=metric_name,
                result=None,
                formula=formula,
                excel_formula_hint="",
                inputs={price_key: _input_meta(price_field, price), eps_key: eps_field_meta or {"value": "0"}},
                upstream_keys=upstream,
                unit="X",
                period="FY26",
                excel_targets=excel_targets,
                affected_sections=sections,
                exception_status="DIV_BY_ZERO",
                exception_detail=f"Cannot compute {metric_key}: {eps_key} is zero.",
                display_override="N/M (DIV_BY_ZERO)",
                emit_calc_exception=True,
            )
        if eps_val < 0:
            return add_metric(
                metric_key=metric_key,
                metric_name=metric_name,
                result=None,
                formula=formula,
                excel_formula_hint="",
                inputs={price_key: _input_meta(price_field, price), eps_key: eps_field_meta or {"value": decimal_to_str(eps_val)}},
                upstream_keys=upstream,
                unit="X",
                period="FY26",
                excel_targets=excel_targets,
                affected_sections=sections,
                exception_status="NEG_DENOM",
                exception_detail=f"Cannot compute {metric_key}: loss-making denominator ({eps_key} = {decimal_to_str(eps_val)}).",
                display_override="N/M (Negative PAT)",
                emit_calc_exception=True,
            )
        return add_metric(
            metric_key=metric_key,
            metric_name=metric_name,
            result=price / eps_val,
            formula=formula,
            excel_formula_hint="",
            inputs={price_key: _input_meta(price_field, price), eps_key: eps_field_meta or {"value": decimal_to_str(eps_val)}},
            upstream_keys=upstream,
            unit="X",
            period="FY26",
            excel_targets=excel_targets,
            affected_sections=sections,
        )

    pe_up = _compute_pe(
        metric_key="pe_upper_unrounded",
        metric_name="P/E Multiple (Upper Band, Unrounded Post-Issue EPS)",
        price=p_up,
        price_field=f_p_up,
        price_key="offer_price_upper",
        eps_val=eps_unrounded,
        eps_key="eps_unrounded_fy26",
        eps_upstream=["pat_fy26", "post_issue_shares", "eps_unrounded_fy26"],
        excel_targets=["Valuation!C16", "Summary!D10"],
        sections=["exec_summary", "valuation_peers"],
    )
    _compute_pe(
        metric_key="pe_lower_unrounded",
        metric_name="P/E Multiple (Lower Band, Unrounded Post-Issue EPS)",
        price=p_lo,
        price_field=f_p_lo,
        price_key="offer_price_lower",
        eps_val=eps_unrounded,
        eps_key="eps_unrounded_fy26",
        eps_upstream=["pat_fy26", "post_issue_shares", "eps_unrounded_fy26"],
        excel_targets=["Valuation!B16"],
        sections=["valuation_peers"],
    )
    _compute_pe(
        metric_key="pe_upper_rhp_diluted",
        metric_name="P/E Multiple (Upper Band, RHP Reported Diluted EPS)",
        price=p_up,
        price_field=f_p_up,
        price_key="offer_price_upper",
        eps_val=dil_eps26,
        eps_key="diluted_eps_fy26",
        eps_upstream=["diluted_eps_fy26"],
        excel_targets=["Valuation!C17"],
        sections=["valuation_peers"],
        eps_field_meta=_input_meta(f_dil_eps26, dil_eps26) if f_dil_eps26 else None,
    )

    # Stub P/E Annualized Guard (pat_stub <= 0 -> NEG_DENOM + ExceptionRecord)
    if pat_stub is None:
        add_metric(
            metric_key="pe_stub_annualized_guard",
            metric_name="Annualized Stub P/E (Loss Guard)",
            result=None,
            formula="post_issue_mcap_upper_cr / (pat_stub * 12 / stub_months)",
            excel_formula_hint="",
            inputs={},
            upstream_keys=["pat_stub", "post_issue_shares", "offer_price_upper", "post_issue_mcap_upper_cr"],
            unit="X",
            period="STUB",
            excel_targets=["Valuation!D16"],
            affected_sections=["valuation_peers"],
            exception_status="MISSING_INPUT",
        )
    elif pat_stub <= 0:
        add_metric(
            metric_key="pe_stub_annualized_guard",
            metric_name="Annualized Stub P/E (Loss Guard)",
            result=None,
            formula="post_issue_mcap_upper_cr / (pat_stub * 12 / stub_months)",
            excel_formula_hint="",
            inputs={"pat_stub": _input_meta(f_pat_stub, pat_stub)},
            upstream_keys=["pat_stub", "post_issue_shares", "offer_price_upper", "post_issue_mcap_upper_cr"],
            unit="X",
            period=f_pat_stub.period if f_pat_stub else "STUB",
            excel_targets=["Valuation!D16"],
            affected_sections=["valuation_peers"],
            exception_status="NEG_DENOM",
            exception_detail=f"Cannot compute stub P/E: pat_stub is non-positive ({decimal_to_str(pat_stub)} Cr).",
            display_override="N/M (Negative Stub PAT)",
            emit_calc_exception=True,
        )
    elif mcap_up is None:
        add_metric(
            metric_key="pe_stub_annualized_guard",
            metric_name="Annualized Stub P/E (Loss Guard)",
            result=None,
            formula="post_issue_mcap_upper_cr / (pat_stub * 12 / stub_months)",
            excel_formula_hint="",
            inputs={"pat_stub": _input_meta(f_pat_stub, pat_stub)},
            upstream_keys=["pat_stub", "post_issue_shares", "offer_price_upper", "post_issue_mcap_upper_cr"],
            unit="X",
            period=f_pat_stub.period if f_pat_stub else "STUB",
            excel_targets=["Valuation!D16"],
            affected_sections=["valuation_peers"],
            exception_status="MISSING_INPUT",
        )
    else:
        p_months = f_pat_stub.period_months if f_pat_stub else None
        if p_months is None or p_months <= 0 or p_months > 12:
            add_metric(
                metric_key="pe_stub_annualized_guard",
                metric_name="Annualized Stub P/E (Loss Guard)",
                result=None,
                formula="post_issue_mcap_upper_cr / (pat_stub * 12 / stub_months)",
                excel_formula_hint="",
                inputs={"pat_stub": _input_meta(f_pat_stub, pat_stub)},
                upstream_keys=["pat_stub", "post_issue_shares", "offer_price_upper", "post_issue_mcap_upper_cr"],
                unit="X",
                period=f_pat_stub.period if f_pat_stub else "STUB",
                excel_targets=["Valuation!D16"],
                affected_sections=["valuation_peers"],
                exception_status="PERIOD_MISMATCH",
                exception_detail="Missing valid period_months for stub P/E annualization.",
                display_override="UNSUPPORTED (PERIOD_MISMATCH)",
                emit_calc_exception=True,
            )
        else:
            ann_pat = pat_stub * Decimal(12) / Decimal(p_months)
            pe_stub_val = mcap_up / ann_pat
            add_metric(
                metric_key="pe_stub_annualized_guard",
                metric_name="Annualized Stub P/E (Loss Guard)",
                result=pe_stub_val,
                formula="post_issue_mcap_upper_cr / (pat_stub * 12 / stub_months)",
                excel_formula_hint="",
                inputs={
                    "post_issue_mcap_upper_cr": {"value": decimal_to_str(mcap_up)},
                    "pat_stub": _input_meta(f_pat_stub, pat_stub),
                },
                upstream_keys=["pat_stub", "post_issue_shares", "offer_price_upper", "post_issue_mcap_upper_cr"],
                unit="X",
                period=f_pat_stub.period if f_pat_stub else "STUB",
                excel_targets=["Valuation!D16"],
                affected_sections=["valuation_peers"],
                display_override=f"{round_display(pe_stub_val, 2):.2f}x (Annualized {p_months}M)",
            )

    # Enterprise Value & EV/EBITDA
    ev_up: Decimal | None = None
    if mcap_up is not None and debt26 is not None and cash26 is not None:
        ev_up = mcap_up + debt26 - cash26
        add_metric(
            metric_key="ev_upper_cr",
            metric_name="Enterprise Value (Upper Band)",
            result=ev_up,
            formula="post_issue_mcap_upper_cr + total_debt_fy26 - cash_and_eq_fy26",
            excel_formula_hint="=Valuation!C14+Financials!D25-Financials!D24",
            inputs={
                "post_issue_mcap_upper_cr": {"value": decimal_to_str(mcap_up)},
                "total_debt_fy26": _input_meta(f_debt26, debt26),
                "cash_and_eq_fy26": _input_meta(f_cash26, cash26),
            },
            upstream_keys=[
                "post_issue_mcap_upper_cr",
                "post_issue_shares",
                "offer_price_upper",
                "total_debt_fy26",
                "cash_equivalents_fy26",
                "cash_and_eq_fy26",
            ],
            unit="INR_CR",
            period="FY26",
            excel_targets=["Valuation!C19"],
            affected_sections=["valuation_peers"],
        )
    else:
        add_metric(
            metric_key="ev_upper_cr",
            metric_name="Enterprise Value (Upper Band)",
            result=None,
            formula="post_issue_mcap_upper_cr + total_debt_fy26 - cash_and_eq_fy26",
            excel_formula_hint="",
            inputs={},
            upstream_keys=[
                "post_issue_mcap_upper_cr",
                "post_issue_shares",
                "offer_price_upper",
                "total_debt_fy26",
                "cash_equivalents_fy26",
                "cash_and_eq_fy26",
            ],
            unit="INR_CR",
            period="FY26",
            excel_targets=["Valuation!C19"],
            affected_sections=["valuation_peers"],
            exception_status="MISSING_INPUT",
        )

    if ev_up is None or ebitda26 is None:
        add_metric(
            metric_key="ev_ebitda_upper",
            metric_name="EV / EBITDA (Upper Band, FY26)",
            result=None,
            formula="ev_upper_cr / ebitda_fy26",
            excel_formula_hint="=Valuation!C19/Financials!D11",
            inputs={},
            upstream_keys=[
                "ev_upper_cr",
                "post_issue_mcap_upper_cr",
                "post_issue_shares",
                "offer_price_upper",
                "total_debt_fy26",
                "cash_equivalents_fy26",
                "cash_and_eq_fy26",
                "ebitda_fy26",
            ],
            unit="X",
            period="FY26",
            excel_targets=["Valuation!C20"],
            affected_sections=["valuation_peers"],
            exception_status="MISSING_INPUT",
        )
    elif ebitda26 <= 0:
        add_metric(
            metric_key="ev_ebitda_upper",
            metric_name="EV / EBITDA (Upper Band, FY26)",
            result=None,
            formula="ev_upper_cr / ebitda_fy26",
            excel_formula_hint="",
            inputs={"ev_upper_cr": {"value": decimal_to_str(ev_up)}, "ebitda_fy26": _input_meta(f_ebitda26, ebitda26)},
            upstream_keys=[
                "ev_upper_cr",
                "post_issue_mcap_upper_cr",
                "post_issue_shares",
                "offer_price_upper",
                "total_debt_fy26",
                "cash_equivalents_fy26",
                "cash_and_eq_fy26",
                "ebitda_fy26",
            ],
            unit="X",
            period="FY26",
            excel_targets=["Valuation!C20"],
            affected_sections=["valuation_peers"],
            exception_status="NEG_DENOM",
            exception_detail=f"Cannot compute EV/EBITDA: ebitda_fy26 is non-positive ({decimal_to_str(ebitda26)} Cr).",
            display_override="N/M (Non-positive EBITDA)",
            emit_calc_exception=True,
        )
    else:
        add_metric(
            metric_key="ev_ebitda_upper",
            metric_name="EV / EBITDA (Upper Band, FY26)",
            result=ev_up / ebitda26,
            formula="ev_upper_cr / ebitda_fy26",
            excel_formula_hint="=Valuation!C19/Financials!D11",
            inputs={"ev_upper_cr": {"value": decimal_to_str(ev_up)}, "ebitda_fy26": _input_meta(f_ebitda26, ebitda26)},
            upstream_keys=[
                "ev_upper_cr",
                "post_issue_mcap_upper_cr",
                "post_issue_shares",
                "offer_price_upper",
                "total_debt_fy26",
                "cash_equivalents_fy26",
                "cash_and_eq_fy26",
                "ebitda_fy26",
            ],
            unit="X",
            period="FY26",
            excel_targets=["Valuation!C20"],
            affected_sections=["valuation_peers"],
        )

    # P/B Ratio (note: on 100% OFS does NOT add OFS proceeds to net worth!)
    pb_formula = (
        "post_issue_mcap_upper_cr / net_worth_fy26 (100% OFS: zero proceeds added to net worth)"
        if deal.offer_structure == "OFS_ONLY"
        else "post_issue_mcap_upper_cr / net_worth_fy26"
    )
    if mcap_up is None or nw26 is None:
        add_metric(
            metric_key="pb_ratio_upper",
            metric_name="Price-to-Book Ratio (Upper Band)",
            result=None,
            formula=pb_formula,
            excel_formula_hint="=Valuation!C14/Financials!D26",
            inputs={},
            upstream_keys=["post_issue_mcap_upper_cr", "post_issue_shares", "offer_price_upper", "net_worth_fy26"],
            unit="X",
            period="FY26",
            excel_targets=["Valuation!C21"],
            affected_sections=["valuation_peers"],
            exception_status="MISSING_INPUT",
        )
    elif nw26 == 0:
        add_metric(
            metric_key="pb_ratio_upper",
            metric_name="Price-to-Book Ratio (Upper Band)",
            result=None,
            formula=pb_formula,
            excel_formula_hint="",
            inputs={"post_issue_mcap_upper_cr": {"value": decimal_to_str(mcap_up)}, "net_worth_fy26": _input_meta(f_nw26, nw26)},
            upstream_keys=["post_issue_mcap_upper_cr", "post_issue_shares", "offer_price_upper", "net_worth_fy26"],
            unit="X",
            period="FY26",
            excel_targets=["Valuation!C21"],
            affected_sections=["valuation_peers"],
            exception_status="DIV_BY_ZERO",
            exception_detail="Cannot compute P/B ratio: net_worth_fy26 is zero.",
            display_override="N/M (DIV_BY_ZERO)",
            emit_calc_exception=True,
        )
    elif nw26 < 0:
        add_metric(
            metric_key="pb_ratio_upper",
            metric_name="Price-to-Book Ratio (Upper Band)",
            result=None,
            formula=pb_formula,
            excel_formula_hint="",
            inputs={"post_issue_mcap_upper_cr": {"value": decimal_to_str(mcap_up)}, "net_worth_fy26": _input_meta(f_nw26, nw26)},
            upstream_keys=["post_issue_mcap_upper_cr", "post_issue_shares", "offer_price_upper", "net_worth_fy26"],
            unit="X",
            period="FY26",
            excel_targets=["Valuation!C21"],
            affected_sections=["valuation_peers"],
            exception_status="NEG_DENOM",
            exception_detail=f"Cannot compute P/B ratio: net_worth_fy26 is negative ({decimal_to_str(nw26)} Cr).",
            display_override="N/M (NEG_DENOM)",
            emit_calc_exception=True,
        )
    else:
        add_metric(
            metric_key="pb_ratio_upper",
            metric_name="Price-to-Book Ratio (Upper Band)",
            result=mcap_up / nw26,
            formula=pb_formula,
            excel_formula_hint="=Valuation!C14/Financials!D26",
            inputs={"post_issue_mcap_upper_cr": {"value": decimal_to_str(mcap_up)}, "net_worth_fy26": _input_meta(f_nw26, nw26)},
            upstream_keys=["post_issue_mcap_upper_cr", "post_issue_shares", "offer_price_upper", "net_worth_fy26"],
            unit="X",
            period="FY26",
            excel_targets=["Valuation!C21"],
            affected_sections=["valuation_peers"],
        )

    # ------------------------------------------------------------------
    # 4. Peer Valuation Comparison
    # ------------------------------------------------------------------
    peer_pes = sorted(
        val for row in peer_rows if (val := to_decimal(row.pe_ratio)) is not None and val > 0
    )
    peer_med_pe: Decimal | None = None
    if peer_pes:
        n_peers = len(peer_pes)
        mid = n_peers // 2
        if n_peers % 2 == 1:
            peer_med_pe = peer_pes[mid]
        else:
            peer_med_pe = (peer_pes[mid - 1] + peer_pes[mid]) / Decimal("2")
        add_metric(
            metric_key="peer_median_pe",
            metric_name="Listed Peer Median P/E",
            result=peer_med_pe,
            formula="median(positive peer_rows.pe_ratio)",
            excel_formula_hint="=MEDIAN(Peers!D4:D10)",
            inputs={"peer_count": {"value": str(n_peers)}},
            upstream_keys=["peer_rows"],
            unit="X",
            period="FY26",
            excel_targets=["Peers!D12"],
            affected_sections=["valuation_peers"],
        )
    else:
        add_metric(
            metric_key="peer_median_pe",
            metric_name="Listed Peer Median P/E",
            result=None,
            formula="median(positive peer_rows.pe_ratio)",
            excel_formula_hint="",
            inputs={},
            upstream_keys=["peer_rows"],
            unit="X",
            period="FY26",
            excel_targets=["Peers!D12"],
            affected_sections=["valuation_peers"],
            exception_status="MISSING_INPUT",
        )

    if pe_up is not None and peer_med_pe is not None and peer_med_pe > 0:
        add_metric(
            metric_key="pe_vs_peer_median_pct",
            metric_name="Issuer P/E Premium / (Discount) vs Peer Median",
            result=((pe_up - peer_med_pe) / peer_med_pe) * HUNDRED,
            formula="((pe_upper_unrounded - peer_median_pe) / peer_median_pe) * 100",
            excel_formula_hint="=(Valuation!C16-Peers!D12)/Peers!D12*100",
            inputs={
                "pe_upper_unrounded": {"value": decimal_to_str(pe_up)},
                "peer_median_pe": {"value": decimal_to_str(peer_med_pe)},
            },
            upstream_keys=[
                "pe_upper_unrounded",
                "peer_median_pe",
                "offer_price_upper",
                "pat_fy26",
                "post_issue_shares",
            ],
            unit="PCT",
            period="FY26",
            excel_targets=["Peers!D13", "Valuation!C22"],
            affected_sections=["valuation_peers", "exec_summary"],
        )
    else:
        add_metric(
            metric_key="pe_vs_peer_median_pct",
            metric_name="Issuer P/E Premium / (Discount) vs Peer Median",
            result=None,
            formula="((pe_upper_unrounded - peer_median_pe) / peer_median_pe) * 100",
            excel_formula_hint="",
            inputs={},
            upstream_keys=[
                "pe_upper_unrounded",
                "peer_median_pe",
                "offer_price_upper",
                "pat_fy26",
                "post_issue_shares",
            ],
            unit="PCT",
            period="FY26",
            excel_targets=["Peers!D13", "Valuation!C22"],
            affected_sections=["valuation_peers", "exec_summary"],
            exception_status="MISSING_INPUT",
        )

    # ------------------------------------------------------------------
    # 5. Free Float & Public Shareholding
    # ------------------------------------------------------------------
    _safe_ratio_pct(
        "free_float_offer_pct",
        "Offer Free Float (% of Post-Issue Shares)",
        tot_off,
        post_sh,
        f_tot_off,
        f_post_sh,
        "total_offer_shares",
        "post_issue_shares",
        "ISSUE",
        "Capital_Structure!C14",
        ["issue_structure", "policy_compliance", "exec_summary", "market_maker_liquidity"],
    )

    pub_sh = to_decimal(f_pub_sh.value) if f_pub_sh else None
    if pub_sh is None and f_prom_sh is not None and post_sh is not None:
        prom_sh = to_decimal(f_prom_sh.value)
        if prom_sh is not None:
            pub_sh = post_sh - prom_sh

    _safe_ratio_pct(
        "public_shareholding_post_pct",
        "Total Post-Issue Public Shareholding (%)",
        pub_sh,
        post_sh,
        f_pub_sh,
        f_post_sh,
        "public_shares_post",
        "post_issue_shares",
        "ISSUE",
        "Capital_Structure!C15",
        ["issue_structure", "policy_compliance"],
    )

    # ------------------------------------------------------------------
    # 6. Anchor Book & Ex-Anchor Full Book Size
    # ------------------------------------------------------------------
    f_anc_sh = _get_field(active_fields, "anchor_shares")
    f_anc_px = _get_field(active_fields, "anchor_price")
    anc_rows_shares = Decimal(sum(r.shares_allocated for r in anchor_rows)) if anchor_rows else None
    anc_sh = to_decimal(f_anc_sh.value) if f_anc_sh else anc_rows_shares

    if f_anc_sh is not None and anc_rows_shares is not None and anc_sh is not None and anc_sh != anc_rows_shares:
        exceptions.append(
            ExceptionRecord(
                deal_id=deal_id,
                revision_id=rev_id,
                category="RECONCILIATION_DIFF",
                severity="MEDIUM",
                target_key="anchor_total_cr",
                summary=(
                    f"Extracted anchor_shares ({decimal_to_str(anc_sh)}) disagrees with "
                    f"sum of anchor_rows ({decimal_to_str(anc_rows_shares)})."
                ),
                status="OPEN",
            )
        )

    anc_px = to_decimal(f_anc_px.value) if f_anc_px else (
        to_decimal(anchor_rows[0].allocation_price) if anchor_rows else p_up
    )

    anc_total_cr: Decimal | None = None
    if anc_sh is not None and anc_px is not None:
        anc_total_cr = anc_sh * anc_px / CRORE
        add_metric(
            metric_key="anchor_total_cr",
            metric_name="Anchor Book Allocation Size",
            result=anc_total_cr,
            formula="anchor_shares * anchor_price / 1e7",
            excel_formula_hint="=Anchor_Book!C3*Anchor_Book!D3/10000000",
            inputs={
                "anchor_shares": _input_meta(f_anc_sh, anc_sh),
                "anchor_price": _input_meta(f_anc_px, anc_px),
            },
            upstream_keys=["anchor_shares", "anchor_price", "offer_price_upper", "anchor_rows"],
            unit="INR_CR",
            excel_targets=["Anchor_Book!E4", "Issue_Summary!C18"],
            affected_sections=["anchor_demand", "issue_structure"],
        )
    else:
        add_metric(
            metric_key="anchor_total_cr",
            metric_name="Anchor Book Allocation Size",
            result=None,
            formula="anchor_shares * anchor_price / 1e7",
            excel_formula_hint="",
            inputs={},
            upstream_keys=["anchor_shares", "anchor_price", "offer_price_upper", "anchor_rows"],
            unit="INR_CR",
            excel_targets=["Anchor_Book!E4", "Issue_Summary!C18"],
            affected_sections=["anchor_demand", "issue_structure"],
            exception_status="MISSING_INPUT",
            display_override="N/A (No Anchor Book)",
        )

    if anchor_rows and anc_rows_shares is not None and anc_rows_shares > 0:
        mf_shares = Decimal(sum(r.shares_allocated for r in anchor_rows if r.category == "MUTUAL_FUND"))
        sorted_shares = sorted((r.shares_allocated for r in anchor_rows), reverse=True)
        top5_shares = Decimal(sum(sorted_shares[:5]))
        top10_shares = Decimal(sum(sorted_shares[:10]))

        add_metric(
            metric_key="anchor_domestic_mf_pct",
            metric_name="Anchor Book Domestic Mutual Fund Share",
            result=(mf_shares / anc_rows_shares) * HUNDRED,
            formula="(domestic_mf_anchor_shares / total_anchor_shares) * 100",
            excel_formula_hint="",
            inputs={"mf_shares": {"value": decimal_to_str(mf_shares)}, "total_anchor_shares": {"value": decimal_to_str(anc_rows_shares)}},
            upstream_keys=["anchor_rows"],
            unit="PCT",
            excel_targets=["Anchor_Book!E6"],
            affected_sections=["anchor_demand"],
        )
        add_metric(
            metric_key="anchor_top5_pct",
            metric_name="Anchor Book Top-5 Investor Concentration",
            result=(top5_shares / anc_rows_shares) * HUNDRED,
            formula="(sum(top5_anchor_shares) / total_anchor_shares) * 100",
            excel_formula_hint="",
            inputs={"top5_shares": {"value": decimal_to_str(top5_shares)}},
            upstream_keys=["anchor_rows"],
            unit="PCT",
            excel_targets=["Anchor_Book!E7"],
            affected_sections=["anchor_demand"],
        )
        add_metric(
            metric_key="anchor_top10_pct",
            metric_name="Anchor Book Top-10 Investor Concentration",
            result=(top10_shares / anc_rows_shares) * HUNDRED,
            formula="(sum(top10_anchor_shares) / total_anchor_shares) * 100",
            excel_formula_hint="",
            inputs={"top10_shares": {"value": decimal_to_str(top10_shares)}},
            upstream_keys=["anchor_rows"],
            unit="PCT",
            excel_targets=["Anchor_Book!E8"],
            affected_sections=["anchor_demand"],
        )
        add_metric(
            metric_key="anchor_investor_count",
            metric_name="Anchor Investor Count",
            result=Decimal(len(anchor_rows)),
            formula="count(anchor_rows)",
            excel_formula_hint="",
            inputs={"anchor_rows": {"value": str(len(anchor_rows))}},
            upstream_keys=["anchor_rows"],
            unit="COUNT",
            excel_targets=["Anchor_Book!E5"],
            affected_sections=["anchor_demand"],
            display_places=0,
        )
    else:
        for mk, mn, tgt, unit in [
            ("anchor_domestic_mf_pct", "Anchor Book Domestic Mutual Fund Share", "Anchor_Book!E6", "PCT"),
            ("anchor_top5_pct", "Anchor Book Top-5 Investor Concentration", "Anchor_Book!E7", "PCT"),
            ("anchor_top10_pct", "Anchor Book Top-10 Investor Concentration", "Anchor_Book!E8", "PCT"),
            ("anchor_investor_count", "Anchor Investor Count", "Anchor_Book!E5", "COUNT"),
        ]:
            add_metric(
                metric_key=mk,
                metric_name=mn,
                result=None,
                formula=f"derived from anchor_rows ({mk})",
                excel_formula_hint="",
                inputs={},
                upstream_keys=["anchor_rows"],
                unit=unit,
                excel_targets=[tgt],
                affected_sections=["anchor_demand"],
                exception_status="MISSING_INPUT",
                display_override="N/A (No Anchor Book)",
            )

    # Full book ex-anchor (net_issue_size_upper_cr - anchor_total_cr - emp_portion_cr)
    if net_up is not None and p_up is not None:
        emp_portion_cr = emp_sh * (p_up - emp_disc) / CRORE
        if anc_total_cr is not None:
            full_ex_anc = net_up - anc_total_cr - emp_portion_cr
            add_metric(
                metric_key="full_book_ex_anchor_cr",
                metric_name="Net Offer Book Excluding Anchor & Employee Reservation",
                result=full_ex_anc,
                formula="net_issue_size_upper_cr - anchor_total_cr - employee_portion_cr",
                excel_formula_hint="=Issue_Summary!C15-Issue_Summary!C18-Issue_Summary!C17",
                inputs={
                    "net_issue_size_upper_cr": {"value": decimal_to_str(net_up)},
                    "anchor_total_cr": {"value": decimal_to_str(anc_total_cr)},
                    "employee_portion_cr": {"value": decimal_to_str(emp_portion_cr)},
                },
                upstream_keys=[
                    "net_issue_size_upper_cr",
                    "anchor_total_cr",
                    "total_offer_shares",
                    "offer_price_upper",
                    "employee_reservation_shares",
                    "employee_discount_inr",
                    "anchor_shares",
                    "anchor_price",
                ],
                unit="INR_CR",
                excel_targets=["Issue_Summary!C19", "Bid_Sizing!C5"],
                affected_sections=["issue_structure", "anchor_demand", "policy_compliance"],
            )
        elif deal.segment == "SME":
            full_ex_anc = net_up - emp_portion_cr
            add_metric(
                metric_key="full_book_ex_anchor_cr",
                metric_name="Net Offer Book Excluding Anchor & Employee Reservation",
                result=full_ex_anc,
                formula="net_issue_size_upper_cr - employee_portion_cr (SME: no anchor book)",
                excel_formula_hint="=Issue_Summary!C15-Issue_Summary!C17",
                inputs={
                    "net_issue_size_upper_cr": {"value": decimal_to_str(net_up)},
                    "employee_portion_cr": {"value": decimal_to_str(emp_portion_cr)},
                },
                upstream_keys=[
                    "net_issue_size_upper_cr",
                    "total_offer_shares",
                    "offer_price_upper",
                    "employee_reservation_shares",
                    "employee_discount_inr",
                ],
                unit="INR_CR",
                excel_targets=["Issue_Summary!C19", "Bid_Sizing!C5"],
                affected_sections=["issue_structure", "policy_compliance", "market_maker_liquidity"],
            )
        else:
            add_metric(
                metric_key="full_book_ex_anchor_cr",
                metric_name="Net Offer Book Excluding Anchor & Employee Reservation",
                result=None,
                formula="net_issue_size_upper_cr - anchor_total_cr - employee_portion_cr",
                excel_formula_hint="",
                inputs={},
                upstream_keys=[
                    "net_issue_size_upper_cr",
                    "anchor_total_cr",
                    "total_offer_shares",
                    "offer_price_upper",
                    "employee_reservation_shares",
                    "employee_discount_inr",
                    "anchor_shares",
                    "anchor_price",
                ],
                unit="INR_CR",
                excel_targets=["Issue_Summary!C19", "Bid_Sizing!C5"],
                affected_sections=["issue_structure", "anchor_demand", "policy_compliance"],
                exception_status="MISSING_INPUT",
            )
    else:
        add_metric(
            metric_key="full_book_ex_anchor_cr",
            metric_name="Net Offer Book Excluding Anchor & Employee Reservation",
            result=None,
            formula="net_issue_size_upper_cr - anchor_total_cr - employee_portion_cr",
            excel_formula_hint="",
            inputs={},
            upstream_keys=[
                "net_issue_size_upper_cr",
                "anchor_total_cr",
                "total_offer_shares",
                "offer_price_upper",
                "employee_reservation_shares",
                "employee_discount_inr",
                "anchor_shares",
                "anchor_price",
            ],
            unit="INR_CR",
            excel_targets=["Issue_Summary!C19", "Bid_Sizing!C5"],
            affected_sections=["issue_structure", "anchor_demand", "policy_compliance"],
            exception_status="MISSING_INPUT",
        )

    # ------------------------------------------------------------------
    # 7. Stop-Loss Covenant Levels (5% from Upper Band Offer Price)
    # ------------------------------------------------------------------
    if p_up is not None:
        add_metric(
            metric_key="stop_loss_drop_inr",
            metric_name="Stop-Loss Drop Amount (5% of Offer Price)",
            result=p_up * STOP_LOSS_PCT,
            formula="offer_price_upper * 0.05",
            excel_formula_hint="=Issue_Summary!C6*0.05",
            inputs={"offer_price_upper": _input_meta(f_p_up, p_up)},
            upstream_keys=["offer_price_upper"],
            unit="INR",
            excel_targets=["Policy!E10"],
            affected_sections=["policy_compliance", "market_maker_liquidity", "exec_summary"],
        )
        add_metric(
            metric_key="stop_loss_trigger_price",
            metric_name="Stop-Loss Trigger Price (95% of Offer Price)",
            result=p_up * STOP_LOSS_FACTOR,
            formula="offer_price_upper * 0.95",
            excel_formula_hint="=Issue_Summary!C6*0.95",
            inputs={"offer_price_upper": _input_meta(f_p_up, p_up)},
            upstream_keys=["offer_price_upper"],
            unit="INR",
            excel_targets=["Policy!E11", "Summary!D12"],
            affected_sections=["policy_compliance", "market_maker_liquidity", "exec_summary"],
        )
    else:
        for mk, mn, tgt in [
            ("stop_loss_drop_inr", "Stop-Loss Drop Amount (5% of Offer Price)", ["Policy!E10"]),
            ("stop_loss_trigger_price", "Stop-Loss Trigger Price (95% of Offer Price)", ["Policy!E11", "Summary!D12"]),
        ]:
            add_metric(
                metric_key=mk,
                metric_name=mn,
                result=None,
                formula="offer_price_upper * 0.05" if "drop" in mk else "offer_price_upper * 0.95",
                excel_formula_hint="",
                inputs={},
                upstream_keys=["offer_price_upper"],
                unit="INR",
                excel_targets=tgt,
                affected_sections=["policy_compliance", "market_maker_liquidity", "exec_summary"],
                exception_status="MISSING_INPUT",
            )

    return metrics, exceptions
