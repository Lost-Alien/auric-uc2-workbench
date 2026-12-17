"""Shared deterministic helpers for AURIC Committee Deliverables & Exports.

Zero LLM dependencies. Pure Decimal financial handling and schema-aligned lookups.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import re
import shutil
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from app.contracts.schemas import (
    CalculatedMetricRecord,
    ConfidentialityTier,
    DealBundle,
    ExtractedFieldRecord,
    SourceCitation,
)
from app.engine.policy import DEFAULT_POLICY_PATH
from app.engine.policy import load_policy_config as load_engine_policy_config

MASKED_PLACEHOLDER = "[MASKED — RESTRICTED]"
UNAVAILABLE_LABEL = "UNAVAILABLE"
NOT_APPLICABLE_LABEL = "NOT APPLICABLE"

NUMERIC_UNITS = frozenset(
    {"INR", "INR_CR", "INR_LAKH", "INR_MILLION", "SHARES", "PCT", "X", "DAYS", "COUNT"}
)
MONETARY_CR_UNITS = frozenset({"INR_CR", "INR_MILLION", "INR_LAKH"})

# Fallback policy defaults if YAML cannot be located from an unusual working directory.
DEFAULT_BANK_CAPITAL: dict[str, str] = {
    "paid_up_capital_and_reserves_cr": "20000.00",
    "net_worth_cr": "19500.00",
    "capital_funds_tier1_tier2_cr": "22000.00",
    "existing_cme_total_cr": "900.00",
    "existing_cme_pct_net_worth": "4.50",
    "existing_cme_as_on": "2026-09-30",
    "existing_direct_equity_cme_cr": "15.00",
    "existing_mainboard_pipeline_cr": "2300.00",
    "existing_sme_pipeline_cr": "0",
    "rbi_total_cme_pct": "40.0",
    "rbi_direct_equity_cme_pct": "20.0",
    "rbi_single_entity_equity_pct": "10.0",
    "br_act_19_2_max_investee_capital_pct": "30.0",
    "rbi_single_borrower_pct_tier12": "10.0",
    "rbi_group_borrower_pct_tier12": "15.0",
}

FIELD_ALIASES: dict[str, list[str]] = {
    "price_band_lower": [
        "offer_price_lower",
        "price_band_lower",
        "lower_band",
        "issue_price_lower",
        "price_lower",
    ],
    "price_band_upper": [
        "offer_price_upper",
        "price_band_upper",
        "upper_band",
        "issue_price_upper",
        "offer_price",
        "price_upper",
        "issue_price",
    ],
    "face_value": ["face_value", "face_value_inr", "fv"],
    "lot_size": ["lot_size", "min_bid_lot_shares", "bid_lot", "market_lot", "min_lot_size"],
    "total_offer_shares": ["total_offer_shares", "total_issue_shares", "offer_shares"],
    "fresh_issue_shares": ["fresh_issue_shares", "fresh_shares"],
    "ofs_shares": ["ofs_shares", "ofs_issue_shares", "offer_for_sale_shares"],
    "employee_reserved_shares": [
        "employee_reserved_shares",
        "employee_reservation_shares",
        "employee_shares",
        "emp_reserved_shares",
    ],
    "employee_discount": ["employee_discount", "employee_discount_inr", "emp_discount"],
    "pre_issue_shares": ["pre_issue_shares", "pre_issue_equity_shares"],
    "post_issue_shares": [
        "post_issue_shares",
        "post_issue_equity_shares",
        "total_post_issue_shares",
    ],
    "public_non_promoter_post_shares": [
        "public_non_promoter_post_shares",
        "free_float_shares",
        "public_post_issue_shares",
        "public_shares_post",
    ],
    "post_issue_free_float_pct": [
        "post_issue_free_float_pct",
        "free_float_offer_pct",
        "free_float_pct",
        "public_shareholding_post_pct",
    ],
    "promoter_holding_pre_pct": ["promoter_holding_pre_pct", "promoter_pre_pct"],
    "promoter_holding_post_pct": ["promoter_holding_post_pct", "promoter_post_pct"],
    "credit_rating": ["credit_rating", "long_term_credit_rating", "issuer_credit_rating"],
    "credit_rating_outlook": ["credit_rating_outlook", "rating_outlook"],
    "issue_open_date": ["issue_open_date", "bid_open_date", "issue_opening_date"],
    "issue_close_date": ["issue_close_date", "bid_close_date", "issue_closing_date"],
    "allotment_date": ["allotment_date", "basis_of_allotment_date", "refund_date"],
    "listing_date": ["listing_date", "expected_listing_date"],
    "listing_exchanges": ["listing_exchanges", "exchanges", "stock_exchanges", "listing_platform"],
    "brlm": ["brlm", "brlm_names", "book_running_lead_managers", "lead_managers", "lead_manager"],
    "registrar": ["registrar", "registrar_name", "registrar_to_offer"],
    "cin": ["cin", "corporate_identity_number"],
    "sector": ["sector", "industry", "industry_sector"],
    "operating_years": [
        "operating_years",
        "operating_history_years",
        "incorporation_years",
        "track_record_years",
    ],
    "objects_of_issue": ["objects_of_issue", "objects_of_offer", "use_of_proceeds"],
    "promoters": ["promoters", "promoter_names", "promoter_profile"],
    "gmp_inr": ["gmp_inr", "grey_market_premium", "gmp", "gmp_rs"],
    "gmp_pct": ["gmp_pct", "grey_market_premium_pct"],
    "market_maker": ["market_maker", "market_maker_name"],
    "market_maker_shares": ["market_maker_shares", "market_maker_reservation_shares"],
    "lm_track_record": [
        "lm_track_record",
        "lead_manager_track_record",
        "merchant_banker_track_record",
    ],
    "paid_up_capital_and_reserves_cr": [
        "paid_up_capital_and_reserves_cr",
        "bank_paid_up_capital_and_reserves_cr",
        "paid_up_cap_reserves_cr",
    ],
    "net_worth_cr": ["bank_net_worth_cr", "au_net_worth_cr", "net_worth_cr"],
    "capital_funds_tier1_tier2_cr": [
        "capital_funds_tier1_tier2_cr",
        "bank_capital_funds_tier1_tier2_cr",
        "tier1_tier2_capital_cr",
    ],
    "existing_cme_total_cr": [
        "existing_cme_total_cr",
        "cme_existing_exposure_cr",
        "bank_existing_cme_total_cr",
        "existing_cme_cr",
    ],
    "existing_direct_equity_cme_cr": [
        "existing_direct_equity_cme_cr",
        "existing_equity_portfolio_cr",
    ],
    "existing_mainboard_pipeline_cr": ["existing_mainboard_pipeline_cr"],
    "existing_sme_pipeline_cr": ["existing_sme_pipeline_cr"],
    "existing_industry_group_allotment_cr": [
        "existing_industry_group_allotment_cr",
        "existing_group_allotment_cr",
        "group_exposure_existing",
    ],
    "existing_au_shares": ["existing_au_shares"],
    "proposed_application_cr": ["proposed_application_cr", "proposed_bid_cr"],
    "expected_qib_oversubscription_x": [
        "expected_qib_oversubscription_x",
        "expected_oversubscription_x",
    ],
}

FINANCIAL_LINE_ALIASES: dict[str, list[str]] = {
    "revenue_from_ops": ["revenue_from_ops", "revenue_ops", "revenue", "sales", "rev"],
    "total_income": ["total_income", "tot_income"],
    "ebitda": ["ebitda", "operating_ebitda"],
    "pat": ["pat", "profit_after_tax", "net_profit", "restated_pat"],
    "total_assets": ["total_assets"],
    "total_equity": ["total_equity", "net_worth", "shareholders_equity", "equity_total"],
    "total_borrowings": ["total_borrowings", "total_debt", "borrowings"],
    "cash_and_equivalents": ["cash_and_equivalents", "cash_and_bank", "cash_eq", "cash"],
    "cfo": ["cfo", "operating_cash_flow", "cash_flow_from_operations"],
}

_STUB_PATTERN = re.compile(r"^(Q[1-4]|H[1-2]|3M|6M|9M)", re.IGNORECASE)
_FY_PATTERN = re.compile(r"FY\s*(\d{2,4})", re.IGNORECASE)


def load_policy_config() -> dict[str, Any]:
    """Load AU Bank policy rules YAML with safe fallback defaults."""
    if DEFAULT_POLICY_PATH.is_file():
        return load_engine_policy_config()
    return {
        "policy_version": "AU_EQ_POLICY_2026_V1",
        "bank_capital_defaults": dict(DEFAULT_BANK_CAPITAL),
        "segments": {
            "MAINBOARD": {
                "section_ref": "Section vi — Equity IPO/FPO/OFS/QIB",
                "approval_authority": "IPO Committee -> CFO",
                "deviation_authority": "CFO",
            },
            "SME": {
                "section_ref": "Section vii — Equity Primary Issuance SME IPO",
                "approval_authority": "SME IPO Committee -> CFO",
                "deviation_authority": "CFO",
            },
        },
    }


def to_decimal(raw: str | int | float | Decimal | None) -> Decimal | None:
    """Safely parse exact Decimal; returns None for blank, masked, or non-numeric strings."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, Decimal):
        return raw if raw.is_finite() else None
    if isinstance(raw, int):
        return Decimal(raw)
    if isinstance(raw, float):
        return Decimal(str(raw))

    text = str(raw).strip()
    if not text or text.upper() in {
        "NONE",
        "NULL",
        "N/A",
        "NA",
        "UNAVAILABLE",
        "NOT APPLICABLE",
        "N/M",
        "NM",
        "UNSUPPORTED",
    }:
        return None
    if MASKED_PLACEHOLDER in text or text.startswith("[MASKED"):
        return None

    cleaned = text.replace(",", "").replace("₹", "").replace("Rs.", "").replace("Rs", "")
    cleaned = cleaned.replace("%", "").replace("x", "").replace("X", "").strip()
    # Handle accounting parentheses e.g. (12.50) -> -12.50
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1].strip()
    try:
        dec = Decimal(cleaned)
        return dec if dec.is_finite() else None
    except InvalidOperation:
        return None


def cr_conversion_factor(unit: str) -> Decimal:
    """Multiplier converting monetary aggregate units into INR Crores (per-share INR stays 1)."""
    if unit == "INR_MILLION":
        return Decimal("0.1")
    if unit == "INR_LAKH":
        return Decimal("0.01")
    return Decimal("1")


def normalize_to_cr(val: Decimal | None, unit: str) -> Decimal | None:
    if val is None:
        return None
    return val * cr_conversion_factor(unit)


def _quantize(val: Decimal, decimals: int) -> Decimal:
    q = Decimal("1") if decimals <= 0 else Decimal("1." + "0" * decimals)
    return val.quantize(q, rounding=ROUND_HALF_UP)


def format_decimal(val: Decimal | str | None, decimals: int = 2) -> str:
    dec = to_decimal(val)
    if dec is None:
        return UNAVAILABLE_LABEL
    q = _quantize(dec, decimals)
    return f"{q:,.{decimals}f}"


def format_inr_cr(val: Decimal | str | None, decimals: int = 2) -> str:
    dec = to_decimal(val)
    if dec is None:
        return UNAVAILABLE_LABEL
    return f"₹{format_decimal(dec, decimals)} Cr"


def format_inr(val: Decimal | str | None, decimals: int = 2) -> str:
    dec = to_decimal(val)
    if dec is None:
        return UNAVAILABLE_LABEL
    return f"₹{format_decimal(dec, decimals)}"


def format_pct(val: Decimal | str | None, decimals: int = 2) -> str:
    dec = to_decimal(val)
    if dec is None:
        return UNAVAILABLE_LABEL
    return f"{format_decimal(dec, decimals)}%"


def format_mult(val: Decimal | str | None, decimals: int = 2) -> str:
    dec = to_decimal(val)
    if dec is None:
        return UNAVAILABLE_LABEL
    return f"{format_decimal(dec, decimals)}x"


def format_int(val: Decimal | int | str | None) -> str:
    dec = to_decimal(val)
    if dec is None:
        return UNAVAILABLE_LABEL
    return f"{int(_quantize(dec, 0)):,}"


def format_citation(citation: SourceCitation) -> str:
    """Format canonical inline citation `[file_name · p.X]`."""
    if citation.page_number is not None:
        return f"[{citation.file_name} · p.{citation.page_number}]"
    sec = citation.section.strip() if citation.section else "Doc"
    return f"[{citation.file_name} · {sec}]"


def get_doc_confidentiality_map(bundle: DealBundle) -> dict[str, ConfidentialityTier]:
    return {doc.doc_id: doc.confidentiality for doc in bundle.documents}


RESTRICTED_KEY_PREFIXES = ("cme_", "bank_", "existing_")
RESTRICTED_EXACT_KEYS = frozenset(
    {"group_exposure_existing", "paid_up_capital_and_reserves_cr", "net_worth_cr", "capital_funds_tier1_tier2_cr"}
)


def is_restricted_field_key(field_key: str) -> bool:
    lk = (field_key or "").strip().lower()
    return lk.startswith(RESTRICTED_KEY_PREFIXES) or lk in RESTRICTED_EXACT_KEYS


def is_field_restricted(
    field: ExtractedFieldRecord,
    doc_conf: dict[str, ConfidentialityTier],
) -> bool:
    if doc_conf.get(field.citation.doc_id) == "RESTRICTED":
        return True
    if is_restricted_field_key(field.field_key):
        return True
    if field.caveat and "RESTRICTED" in field.caveat.upper():
        return True
    return False


def _field_rank(field: ExtractedFieldRecord) -> tuple[int, int, int]:
    status_rank = {
        "VERIFIED": 0,
        "OVERRIDDEN": 1,
        "EXTRACTED": 2,
        "NEEDS_REVIEW": 3,
        "CONFLICT": 4,
        "MISSING_NON_CRITICAL": 5,
        "MISSING_CRITICAL": 6,
        "NOT_APPLICABLE": 7,
    }.get(field.validation_status, 8)
    active_rank = 0 if field.is_active else 1
    return (active_rank, status_rank, field.source_tier)


def _open_conflict_keys(bundle: DealBundle) -> set[str]:
    return {
        exc.target_key.lower()
        for exc in bundle.exceptions
        if exc.category == "CONFLICTING_VALUE" and exc.status == "OPEN"
    }


def field_evidence_tag(field: ExtractedFieldRecord) -> str:
    return "[CALCULATED]" if (field.caveat or "").startswith("[CALCULATED]") else "[EXTRACTED]"


def resolve_field(
    bundle: DealBundle,
    canonical_or_aliases: str | list[str],
    period: str | None = None,
    include_inactive: bool = False,
    include_conflicts: bool = False,
) -> ExtractedFieldRecord | None:
    """Resolve the authoritative ExtractedFieldRecord by canonical key or alias list."""
    if isinstance(canonical_or_aliases, str):
        aliases = FIELD_ALIASES.get(canonical_or_aliases, [canonical_or_aliases])
    else:
        aliases = canonical_or_aliases
    alias_set = {a.lower() for a in aliases}
    open_conflicts = set() if include_conflicts else _open_conflict_keys(bundle)

    matches: list[ExtractedFieldRecord] = []
    for fld in bundle.fields:
        if not include_inactive and not fld.is_active:
            continue
        if not include_conflicts and (
            fld.validation_status == "CONFLICT" or fld.field_key.lower() in open_conflicts
        ):
            continue
        if period is not None and fld.period.upper() != period.upper():
            continue
        if fld.field_key.lower() in alias_set:
            matches.append(fld)

    if not matches:
        return None
    matches.sort(key=_field_rank)
    return matches[0]


def resolve_metric(
    bundle: DealBundle,
    aliases: str | list[str],
    period: str | None = None,
) -> CalculatedMetricRecord | None:
    alias_list = [aliases] if isinstance(aliases, str) else aliases
    alias_set = {a.lower() for a in alias_list}
    for met in bundle.metrics:
        if period is not None and met.period.upper() != period.upper():
            continue
        if met.metric_key.lower() in alias_set:
            return met
    return None


def has_gmp_data(bundle: DealBundle) -> ExtractedFieldRecord | None:
    """Return active GMP field if any GMP data exists in the deal bundle."""
    for key in ("gmp_inr", "gmp_pct"):
        fld = resolve_field(bundle, key)
        if fld is not None and fld.value is not None and fld.value.strip() != "":
            return fld
    for fld in bundle.fields:
        if fld.is_active and "gmp" in fld.field_key.lower() and fld.value:
            return fld
    return None


def _match_financial_line(field_key: str) -> str | None:
    lk = field_key.lower()
    for canonical, aliases in FINANCIAL_LINE_ALIASES.items():
        for alias in aliases:
            if lk == alias or lk.startswith(f"{alias}_"):
                return canonical
    return None


def _is_stub_period(period: str, period_months: int | None) -> bool:
    if period_months is not None and period_months < 12:
        return True
    return bool(_STUB_PATTERN.match(period.strip()))


def _period_sort_key(period: str, period_months: int | None) -> tuple[int, int, str]:
    is_stub = 1 if _is_stub_period(period, period_months) else 0
    m = _FY_PATTERN.search(period)
    fy_num = int(m.group(1)) if m else 9999
    if fy_num < 100:
        fy_num += 2000
    return (is_stub, fy_num, period.upper())


def stub_label(period: str, period_months: int | None) -> str:
    months = period_months
    if months is None:
        up = period.upper()
        if up.startswith("Q") or up.startswith("3M"):
            months = 3
        elif up.startswith("H") or up.startswith("6M"):
            months = 6
        elif up.startswith("9M"):
            months = 9
    if months is not None and months < 12:
        return f"{months}M STUB — NON-COMPARABLE"
    return "STUB — NON-COMPARABLE"


def extract_financial_matrix(
    bundle: DealBundle,
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], ExtractedFieldRecord]]:
    """Discover ordered financial periods and map (line_key, period) -> ExtractedFieldRecord."""
    period_meta: dict[str, int | None] = {}
    grid: dict[tuple[str, str], ExtractedFieldRecord] = {}

    open_conflicts = _open_conflict_keys(bundle)
    for fld in bundle.fields:
        if not fld.is_active:
            continue
        if fld.validation_status == "CONFLICT" or fld.field_key.lower() in open_conflicts:
            continue
        line_key = _match_financial_line(fld.field_key)
        if line_key is None:
            continue
        if fld.category != "financial" and line_key == "total_equity":
            # Avoid confusing AU Bank net_worth_cr (exposure) with issuer total_equity.
            continue
        period = fld.period.strip() if fld.period else "FY0"
        if period.upper() == "ISSUE":
            continue
        if period not in period_meta or (period_meta[period] is None and fld.period_months is not None):
            period_meta[period] = fld.period_months

        existing = grid.get((line_key, period))
        if existing is None or _field_rank(fld) < _field_rank(existing):
            grid[(line_key, period)] = fld

    periods_sorted = sorted(
        period_meta.items(),
        key=lambda kv: _period_sort_key(kv[0], kv[1]),
    )
    periods_out: list[dict[str, Any]] = []
    for period, months in periods_sorted:
        is_stub = _is_stub_period(period, months)
        periods_out.append(
            {
                "period": period,
                "period_months": months,
                "is_stub": is_stub,
                "label": f"{period}\n({stub_label(period, months)})" if is_stub else period,
                "short_stub_tag": stub_label(period, months) if is_stub else "",
            }
        )
    return periods_out, grid


def locate_soffice() -> Path | None:
    """Locate LibreOffice `soffice` binary on PATH or standard Windows/Linux install paths."""
    for cmd in ("soffice", "libreoffice"):
        found = shutil.which(cmd)
        if found:
            return Path(found)
    candidates = [
        Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
        Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
        Path("/usr/bin/soffice"),
        Path("/usr/local/bin/soffice"),
    ]
    for path in candidates:
        if path.exists():
            return path
    return None
