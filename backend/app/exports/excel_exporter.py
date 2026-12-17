"""Banking-Grade Excel (.xlsx) IPO Working Exporter & LibreOffice Formula Verifier.

Generates a 9-sheet openpyxl workbook styled in AU Small Finance Bank branding
(Plum #3B185F, Amber #E5621B, Warm Ivory #FDF8F3) where every calculated cell uses
live Excel `=` formulas referencing `Inputs` or `Financials` — zero `#REF!` errors,
zero hardcoded calculated values, zero AGPL dependencies.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.contracts.schemas import (
    BidSimulationResult,
    DealBundle,
    UserRole,
)
from app.engine.policy import BID_CONFLICT_NOTICE, bid_sizing_conflicts
from app.exports._helpers import (
    DEFAULT_BANK_CAPITAL,
    FIELD_ALIASES,
    MASKED_PLACEHOLDER,
    MONETARY_CR_UNITS,
    NOT_APPLICABLE_LABEL,
    NUMERIC_UNITS,
    UNAVAILABLE_LABEL,
    cr_conversion_factor,
    extract_financial_matrix,
    field_evidence_tag,
    format_citation,
    get_doc_confidentiality_map,
    has_gmp_data,
    is_field_restricted,
    is_restricted_field_key,
    load_policy_config,
    locate_soffice,
    resolve_field,
    to_decimal,
)
from app.exports.audit_exporter import mask_bundle_for_role

SHEET_NAMES = [
    "Summary",
    "Inputs",
    "Financials",
    "Valuation",
    "Anchor",
    "Limits",
    "Policy",
    "Exceptions",
    "Lineage",
]

# AU Bank & UC2 Evidence Color Palette
HEX_PLUM = "3B185F"
HEX_PLUM_SUB = "5B2C82"
HEX_AMBER = "E5621B"
HEX_IVORY = "FDF8F3"
HEX_LAVENDER = "F3EFF8"
HEX_BORDER = "CBD5E1"
HEX_WHITE = "FFFFFF"
HEX_TEXT = "1E293B"
HEX_MUTED = "475569"

# Evidence & Status Fills
FILL_PLUM = PatternFill("solid", fgColor=HEX_PLUM)
FILL_PLUM_SUB = PatternFill("solid", fgColor=HEX_PLUM_SUB)
FILL_AMBER = PatternFill("solid", fgColor=HEX_AMBER)
FILL_IVORY = PatternFill("solid", fgColor=HEX_IVORY)
FILL_LAVENDER = PatternFill("solid", fgColor=HEX_LAVENDER)
FILL_EXTRACTED = PatternFill("solid", fgColor="EBF3FE")
FILL_OVERRIDDEN = PatternFill("solid", fgColor="FFF3E0")
FILL_ERROR = PatternFill("solid", fgColor="FEE2E2")
FILL_PASS = PatternFill("solid", fgColor="DCFCE7")
FILL_CONDITIONAL = PatternFill("solid", fgColor="FEF3C7")
FILL_MANUAL = PatternFill("solid", fgColor="F3E8FF")
FILL_SLATE = PatternFill("solid", fgColor="F1F5F9")
FILL_WHITE = PatternFill("solid", fgColor=HEX_WHITE)

# Typography
FONT_BANNER = Font(name="Calibri", size=14, bold=True, color=HEX_WHITE)
FONT_SUBBANNER = Font(name="Calibri", size=10, bold=True, color=HEX_WHITE)
FONT_SECTION = Font(name="Calibri", size=11, bold=True, color=HEX_PLUM)
FONT_HEADER = Font(name="Calibri", size=10, bold=True, color=HEX_WHITE)
FONT_BODY = Font(name="Calibri", size=10, color=HEX_TEXT)
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color=HEX_TEXT)
FONT_MUTED = Font(name="Calibri", size=9, italic=True, color=HEX_MUTED)
FONT_EXTRACTED = Font(name="Calibri", size=10, color="1E3A8A")
FONT_OVERRIDDEN = Font(name="Calibri", size=10, bold=True, color="9A3412")
FONT_ERROR = Font(name="Calibri", size=10, bold=True, color="991B1B")
FONT_PASS = Font(name="Calibri", size=10, bold=True, color="166534")
FONT_CONDITIONAL = Font(name="Calibri", size=10, bold=True, color="92400E")
FONT_MANUAL = Font(name="Calibri", size=10, bold=True, color="6B21A8")

THIN_SIDE = Side(style="thin", color=HEX_BORDER)
MED_PLUM = Side(style="medium", color=HEX_PLUM)
BORDER_CELL = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
BORDER_TOTAL = Border(left=THIN_SIDE, right=THIN_SIDE, top=MED_PLUM, bottom=MED_PLUM)

ALIGN_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
ALIGN_RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=True)
ALIGN_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)

FMT_CR = "#,##0.00"
FMT_INR = '₹#,##0.00'
FMT_INT = "#,##0"
FMT_PCT = "0.00%"
FMT_MULT = '0.00"x"'
FMT_RAW_PCT = '0.00'

EXCEL_ERROR_TOKENS = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "Err:")


def _style_banner(ws: Worksheet, title: str, subtitle: str, max_col: int) -> None:
    last_col = get_column_letter(max_col)
    ws.merge_cells(f"A1:{last_col}1")
    ws["A1"] = title
    ws["A1"].font = FONT_BANNER
    ws["A1"].fill = FILL_PLUM
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws.merge_cells(f"A2:{last_col}2")
    ws["A2"] = subtitle
    ws["A2"].font = FONT_SUBBANNER
    ws["A2"].fill = FILL_AMBER
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20


def _style_section_bar(ws: Worksheet, row: int, title: str, max_col: int) -> None:
    last_col = get_column_letter(max_col)
    ws.merge_cells(f"A{row}:{last_col}{row}")
    cell = ws.cell(row, 1, title)
    cell.font = FONT_SECTION
    cell.fill = FILL_LAVENDER
    cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for c in range(1, max_col + 1):
        ws.cell(row, c).fill = FILL_LAVENDER
        ws.cell(row, c).border = Border(bottom=MED_PLUM, top=THIN_SIDE)
    ws.row_dimensions[row].height = 22


def _style_table_headers(ws: Worksheet, row: int, headers: list[str]) -> None:
    for idx, label in enumerate(headers, start=1):
        cell = ws.cell(row, idx, label)
        cell.font = FONT_HEADER
        cell.fill = FILL_PLUM_SUB
        cell.alignment = ALIGN_CENTER
        cell.border = BORDER_CELL
    ws.row_dimensions[row].height = 24


def _apply_status_style(cell: Any, status: str) -> None:
    st = (status or "").upper()
    if st in {"PASS", "VERIFIED", "RESOLVED", "APPROVED"}:
        cell.fill = FILL_PASS
        cell.font = FONT_PASS
    elif st in {"FAIL", "CONFLICT", "MISSING_CRITICAL", "CRITICAL", "REJECTED"}:
        cell.fill = FILL_ERROR
        cell.font = FONT_ERROR
    elif st in {"OVERRIDDEN"}:
        cell.fill = FILL_OVERRIDDEN
        cell.font = FONT_OVERRIDDEN
    elif st in {"CONDITIONAL", "NEEDS_REVIEW", "HIGH", "ACKNOWLEDGED", "NEEDS_RE_REVIEW"}:
        cell.fill = FILL_CONDITIONAL
        cell.font = FONT_CONDITIONAL
    elif st in {"MANUAL_REVIEW"}:
        cell.fill = FILL_MANUAL
        cell.font = FONT_MANUAL
    elif st in {"EXTRACTED"}:
        cell.fill = FILL_EXTRACTED
        cell.font = FONT_EXTRACTED
    elif st in {"MISSING_NON_CRITICAL", "MEDIUM"}:
        cell.fill = FILL_ERROR
        cell.font = FONT_ERROR
    else:
        cell.fill = FILL_SLATE
        cell.font = FONT_MUTED


def _finalize_sheet(ws: Worksheet, freeze_cell: str = "A6", max_width: int = 44) -> None:
    ws.freeze_panes = freeze_cell
    ws.views.sheetView[0].showGridLines = True
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        longest = 10
        for cell in col_cells:
            if cell.row <= 2:
                continue
            val = cell.value
            if val is None:
                continue
            text = str(val)
            if text.startswith("="):
                longest = max(longest, 14)
            else:
                first_line = max((len(part) for part in text.splitlines()), default=0)
                longest = max(longest, min(first_line, max_width))
        ws.column_dimensions[col_letter].width = min(longest + 4, max_width + 2)


def _reverse_alias_map() -> dict[str, str]:
    rev: dict[str, str] = {}
    for canonical, aliases in FIELD_ALIASES.items():
        rev[canonical.lower()] = canonical
        for a in aliases:
            rev[a.lower()] = canonical
    return rev


def _write_inputs_sheet(
    ws: Worksheet,
    bundle: DealBundle,
    policy_cfg: dict[str, Any],
    bid_sim: BidSimulationResult | None,
    role: UserRole,
) -> dict[str, Any]:
    """Populate `Inputs` sheet and return cell coordinate registry for live formulas."""
    max_col = 19
    subtitle = (
        f"Issuer: {bundle.deal.issuer_name} ({bundle.deal.symbol or 'TBD'}) | "
        f"Segment: {bundle.deal.segment} | Rev v{bundle.deal.active_revision} | "
        f"Role: {role}"
    )
    if bundle.deal.is_synthetic:
        subtitle += " | SYNTHETIC DEMO DATA"
    _style_banner(ws, "AURIC — EXTRACTED & VERIFIED INPUT PARAMETERS (SOURCE-TRACED)", subtitle, max_col)

    ws.merge_cells("A3:S3")
    ws["A3"] = (
        "Color Legend:  Blue (#EBF3FE) = Extracted / Verified   |   "
        "Amber (#FFF3E0) = Human Overridden   |   Red (#FEE2E2) = Missing / Conflict   |   "
        "Slate (#F1F5F9) = N/A or Masked (REQ-18).  Hover over Column H cells for verbatim [Doc · p.X] citations."
    )
    ws["A3"].font = FONT_MUTED
    ws["A3"].fill = FILL_IVORY
    ws["A3"].alignment = ALIGN_LEFT
    ws.row_dimensions[3].height = 19

    headers = [
        "Field ID",
        "Field Key",
        "Field Name",
        "Category",
        "Period",
        "Months",
        "Raw Source Text",
        "Extracted Value",
        "Unit",
        "Scale to Cr",
        "Normalized Value",
        "Source Tier",
        "Source File",
        "Page",
        "Section",
        "Confidence",
        "Validation Status",
        "Confidentiality",
        "Active",
    ]
    _style_table_headers(ws, 5, headers)

    doc_conf = get_doc_confidentiality_map(bundle)
    rev_alias = _reverse_alias_map()
    key_refs: dict[str, str] = {}
    key_ranks: dict[str, tuple[int, int]] = {}
    field_id_refs: dict[str, str] = {}
    field_id_rows: dict[str, int] = {}

    row = 6
    first_field_row = row
    for fld in bundle.fields:
        restricted = is_field_restricted(fld, doc_conf)
        is_masked = restricted and role != "REVIEWER"
        is_value_masked = restricted and (
            role == "AUDITOR" or fld.unit in {"TEXT", "RATING", "DATE"}
        )
        conf_tier = doc_conf.get(fld.citation.doc_id, "PUBLIC")

        ws.cell(row, 1, fld.field_id).alignment = ALIGN_LEFT
        ws.cell(row, 2, fld.field_key).alignment = ALIGN_LEFT
        ws.cell(row, 3, fld.field_name).alignment = ALIGN_LEFT
        ws.cell(row, 4, fld.category).alignment = ALIGN_CENTER
        ws.cell(row, 5, fld.period).alignment = ALIGN_CENTER
        ws.cell(row, 6, fld.period_months if fld.period_months is not None else "").alignment = ALIGN_CENTER
        ws.cell(row, 7, MASKED_PLACEHOLDER if is_masked else (fld.raw_value or UNAVAILABLE_LABEL)).alignment = ALIGN_LEFT

        val_cell = ws.cell(row, 8)
        scale = cr_conversion_factor(fld.unit)
        scale_cell = ws.cell(row, 10, scale)
        scale_cell.number_format = "0.00"
        scale_cell.alignment = ALIGN_RIGHT

        norm_cell = ws.cell(row, 11)
        if is_value_masked:
            val_cell.value = MASKED_PLACEHOLDER
            val_cell.alignment = ALIGN_CENTER
            norm_cell.value = f"=H{row}"
            norm_cell.alignment = ALIGN_CENTER
        elif fld.value is None or fld.value == "":
            val_cell.value = (
                NOT_APPLICABLE_LABEL
                if fld.validation_status == "NOT_APPLICABLE"
                else UNAVAILABLE_LABEL
            )
            val_cell.alignment = ALIGN_CENTER
            norm_cell.value = f"=H{row}"
            norm_cell.alignment = ALIGN_CENTER
        else:
            dec_val = to_decimal(fld.value) if fld.unit in NUMERIC_UNITS else None
            if dec_val is not None:
                val_cell.value = dec_val
                val_cell.alignment = ALIGN_RIGHT
                if fld.unit == "SHARES" or fld.unit in {"DAYS", "COUNT"}:
                    val_cell.number_format = FMT_INT
                elif fld.unit == "INR":
                    val_cell.number_format = FMT_INR
                elif fld.unit == "PCT":
                    val_cell.number_format = FMT_RAW_PCT
                else:
                    val_cell.number_format = FMT_CR
                if fld.unit in MONETARY_CR_UNITS:
                    norm_cell.value = f'=IF(ISNUMBER(H{row}),H{row}*J{row},"{UNAVAILABLE_LABEL}")'
                    norm_cell.number_format = FMT_CR
                else:
                    norm_cell.value = f'=IF(ISNUMBER(H{row}),H{row},"{UNAVAILABLE_LABEL}")'
                    norm_cell.number_format = val_cell.number_format
                norm_cell.alignment = ALIGN_RIGHT
            else:
                val_cell.value = fld.value
                val_cell.alignment = ALIGN_LEFT
                norm_cell.value = f"=H{row}"
                norm_cell.alignment = ALIGN_LEFT

        # Verbatim source citation comment on every Extracted Value cell
        if is_masked:
            comment_text = f"{format_citation(fld.citation)}\n{MASKED_PLACEHOLDER} (REQ-18 Role: {role})"
        else:
            excerpt = (fld.citation.excerpt or "").strip()[:260]
            comment_text = (
                f"{format_citation(fld.citation)}\n"
                f"Section: {fld.citation.section or 'N/A'}\n"
                f"Excerpt: {excerpt or 'Verbatim excerpt in Lineage sheet'}"
            )
            if field_evidence_tag(fld) == "[CALCULATED]":
                comment_text += f"\n{fld.caveat}"
        val_cell.comment = Comment(comment_text, "AURIC")
        val_cell.comment.width = 340
        val_cell.comment.height = 110

        ws.cell(row, 9, fld.unit).alignment = ALIGN_CENTER
        ws.cell(row, 12, f"Tier {fld.source_tier}").alignment = ALIGN_CENTER
        ws.cell(row, 13, fld.citation.file_name).alignment = ALIGN_LEFT
        ws.cell(row, 14, fld.citation.page_number if fld.citation.page_number is not None else "N/A").alignment = ALIGN_CENTER
        ws.cell(row, 15, fld.citation.section or "").alignment = ALIGN_LEFT

        conf_cell = ws.cell(row, 16, Decimal(str(round(fld.confidence, 4))))
        conf_cell.number_format = FMT_PCT
        conf_cell.alignment = ALIGN_RIGHT

        status_cell = ws.cell(row, 17, fld.validation_status)
        status_cell.alignment = ALIGN_CENTER
        ws.cell(row, 18, conf_tier).alignment = ALIGN_CENTER
        ws.cell(row, 19, "YES" if fld.is_active else "NO").alignment = ALIGN_CENTER

        # Row border + evidence shading
        row_fill = FILL_WHITE if row % 2 == 0 else FILL_IVORY
        for c in range(1, max_col + 1):
            c_obj = ws.cell(row, c)
            c_obj.border = BORDER_CELL
            c_obj.font = FONT_BODY
            c_obj.fill = row_fill

        if is_value_masked:
            val_cell.fill = FILL_SLATE
            val_cell.font = FONT_MUTED
            norm_cell.fill = FILL_SLATE
            norm_cell.font = FONT_MUTED
        elif fld.validation_status == "OVERRIDDEN":
            val_cell.fill = FILL_OVERRIDDEN
            val_cell.font = FONT_OVERRIDDEN
        elif fld.validation_status in {"CONFLICT", "MISSING_CRITICAL", "MISSING_NON_CRITICAL"}:
            val_cell.fill = FILL_ERROR
            val_cell.font = FONT_ERROR
        elif fld.validation_status == "NOT_APPLICABLE":
            val_cell.fill = FILL_SLATE
            val_cell.font = FONT_MUTED
        else:
            val_cell.fill = FILL_EXTRACTED
            val_cell.font = FONT_EXTRACTED

        _apply_status_style(status_cell, fld.validation_status)
        ws.row_dimensions[row].height = 20

        cell_ref = f"Inputs!K{row}"
        field_id_refs[fld.field_id] = cell_ref
        field_id_rows[fld.field_id] = row

        if fld.is_active:
            rank = (
                0 if fld.validation_status in {"VERIFIED", "OVERRIDDEN"} else 1,
                fld.source_tier,
            )
            lk = fld.field_key.lower()
            canonical = rev_alias.get(lk, lk)
            for k in {lk, canonical}:
                if k not in key_ranks or rank < key_ranks[k]:
                    key_ranks[k] = rank
                    key_refs[k] = cell_ref
        row += 1

    last_field_row = max(first_field_row, row - 1)
    row += 1

    # Section B: AU Bank Capital Baseline & Bid Simulation Assumptions
    _style_section_bar(
        ws,
        row,
        "AU BANK CAPITAL BASELINE & BID SIMULATION PARAMETERS (POLICY YAML / SIMULATOR)",
        max_col,
    )
    row += 1

    bank_defaults = policy_cfg.get("bank_capital_defaults", DEFAULT_BANK_CAPITAL)

    def bank_default(key: str) -> str:
        return str(bank_defaults.get(key, DEFAULT_BANK_CAPITAL[key]))

    prop_fld = resolve_field(bundle, "proposed_application_cr")
    proposed_app = (
        bid_sim.proposed_application_cr
        if bid_sim is not None
        else (prop_fld.value if prop_fld and prop_fld.value else "0")
    )
    oversub_fld = resolve_field(bundle, "expected_qib_oversubscription_x")
    oversub_x = (
        bid_sim.expected_oversubscription_x
        if bid_sim is not None
        else (oversub_fld.value if oversub_fld and oversub_fld.value else "25")
    )
    baseline_rows: list[tuple[str, str, str, str, str]] = [
        (
            "paid_up_capital_and_reserves_cr",
            "AU Bank Paid-up Capital & Reserves",
            bank_default("paid_up_capital_and_reserves_cr"),
            "INR_CR",
            "AU Bank CME Baseline (policy configuration)",
        ),
        (
            "net_worth_cr",
            "AU Bank Net Worth",
            bank_default("net_worth_cr"),
            "INR_CR",
            "AU Bank CME Baseline (policy configuration)",
        ),
        (
            "capital_funds_tier1_tier2_cr",
            "AU Bank Capital Funds (Tier I + Tier II)",
            bank_default("capital_funds_tier1_tier2_cr"),
            "INR_CR",
            "AU Bank CME Baseline (policy configuration)",
        ),
        (
            "existing_cme_total_cr",
            "AU Bank Existing Aggregate CME",
            bank_default("existing_cme_total_cr"),
            "INR_CR",
            f"As on {bank_defaults.get('existing_cme_as_on', '2026-09-30')}",
        ),
        (
            "existing_direct_equity_cme_cr",
            "AU Bank Existing Direct Equity Portfolio",
            bank_default("existing_direct_equity_cme_cr"),
            "INR_CR",
            "AU Bank CME Baseline",
        ),
        (
            "existing_mainboard_pipeline_cr",
            "AU Bank Existing Mainboard IPO Pipeline",
            bank_default("existing_mainboard_pipeline_cr"),
            "INR_CR",
            "AU Bank DCM Pipeline Baseline",
        ),
        (
            "existing_sme_pipeline_cr",
            "AU Bank Existing SME IPO Pipeline",
            bank_default("existing_sme_pipeline_cr"),
            "INR_CR",
            "AU Bank DCM SME Pipeline Baseline",
        ),
        (
            "existing_industry_group_allotment_cr",
            "Existing Industry / Group IPO Allotment",
            "0.00",
            "INR_CR",
            "AU Bank Group Concentration Baseline",
        ),
        (
            "existing_au_shares",
            "Existing AU Bank Shares in Issuer",
            "0",
            "SHARES",
            "Pre-IPO Bank Shareholding Baseline",
        ),
        (
            "proposed_application_cr",
            "Proposed Bid Application Amount",
            str(proposed_app),
            "INR_CR",
            "Bid Simulation / Proposed Application Input",
        ),
        (
            "expected_qib_oversubscription_x",
            "Expected QIB Oversubscription Multiple",
            str(oversub_x),
            "X",
            "Bid Simulation Base Case Multiple",
        ),
        (
            "employee_reserved_shares",
            "Employee Reservation Shares",
            "0",
            "SHARES",
            "Default zero if no employee reservation",
        ),
        (
            "employee_discount",
            "Employee Discount per Share",
            "0",
            "INR",
            "Default zero if no employee discount",
        ),
    ]
    if bundle.deal.offer_structure == "OFS_ONLY":
        baseline_rows.append(
            (
                "fresh_issue_shares",
                "Fresh Issue Shares (100% OFS)",
                "0",
                "SHARES",
                "100% OFS — Zero Fresh Issue Proceeds",
            )
        )
    if bundle.deal.offer_structure == "FRESH_ISSUE":
        baseline_rows.append(
            (
                "ofs_shares",
                "Offer for Sale Shares (100% Fresh Issue)",
                "0",
                "SHARES",
                "100% Fresh Issue — Zero OFS Shares",
            )
        )
    if bid_sim is not None and "lot_size" not in key_refs:
        baseline_rows.append(
            (
                "lot_size",
                "Bid Lot Size (from Bid Simulator)",
                str(bid_sim.lot_size),
                "SHARES",
                "Bid Simulation Parameter",
            )
        )

    for b_key, b_name, b_val, b_unit, b_source in baseline_rows:
        # Always write simulation override for proposed_application_cr if bid_sim was explicitly passed
        force_override = bid_sim is not None and b_key in {
            "proposed_application_cr",
            "expected_qib_oversubscription_x",
        }
        if b_key in key_refs and not force_override:
            field = resolve_field(bundle, b_key)
            if b_key not in DEFAULT_BANK_CAPITAL or (
                field is not None
                and (to_decimal(field.value) is not None or field.value == MASKED_PLACEHOLDER)
            ):
                continue

        mask_base = role == "AUDITOR" and is_restricted_field_key(b_key)
        ws.cell(row, 1, f"base_{b_key}").alignment = ALIGN_LEFT
        ws.cell(row, 2, b_key).alignment = ALIGN_LEFT
        ws.cell(row, 3, b_name).alignment = ALIGN_LEFT
        ws.cell(row, 4, "exposure" if "cr" in b_key or "au_" in b_key else "issue").alignment = ALIGN_CENTER
        ws.cell(row, 5, "BASELINE").alignment = ALIGN_CENTER
        ws.cell(row, 6, "").alignment = ALIGN_CENTER
        ws.cell(row, 7, MASKED_PLACEHOLDER if mask_base else b_val).alignment = ALIGN_LEFT

        dec_v = None if mask_base else to_decimal(b_val)
        v_cell = ws.cell(row, 8, MASKED_PLACEHOLDER if mask_base else (dec_v if dec_v is not None else b_val))
        v_cell.alignment = ALIGN_CENTER if mask_base else ALIGN_RIGHT
        v_cell.number_format = FMT_INT if b_unit == "SHARES" else (FMT_INR if b_unit == "INR" else FMT_CR)
        ws.cell(row, 9, b_unit).alignment = ALIGN_CENTER
        s_cell = ws.cell(row, 10, Decimal("1"))
        s_cell.number_format = "0.00"
        s_cell.alignment = ALIGN_RIGHT
        n_cell = ws.cell(
            row,
            11,
            f"=H{row}" if mask_base else f'=IF(ISNUMBER(H{row}),H{row}*J{row},"{UNAVAILABLE_LABEL}")',
        )
        n_cell.alignment = ALIGN_CENTER if mask_base else ALIGN_RIGHT
        n_cell.number_format = v_cell.number_format

        ws.cell(row, 12, "Tier 4").alignment = ALIGN_CENTER
        ws.cell(row, 13, b_source).alignment = ALIGN_LEFT
        ws.cell(row, 14, "Policy").alignment = ALIGN_CENTER
        ws.cell(row, 15, "Configured baseline (may be illustrative)").alignment = ALIGN_LEFT
        c_cell = ws.cell(row, 16, Decimal("1.0"))
        c_cell.number_format = FMT_PCT
        c_cell.alignment = ALIGN_RIGHT
        st_cell = ws.cell(row, 17, "CONFIGURED")
        st_cell.alignment = ALIGN_CENTER
        ws.cell(row, 18, "INTERNAL_REDACTED").alignment = ALIGN_CENTER
        ws.cell(row, 19, "YES").alignment = ALIGN_CENTER

        for c in range(1, max_col + 1):
            c_obj = ws.cell(row, c)
            c_obj.border = BORDER_CELL
            c_obj.font = FONT_BODY
            c_obj.fill = FILL_IVORY
        v_cell.fill = FILL_EXTRACTED
        v_cell.font = FONT_EXTRACTED
        _apply_status_style(st_cell, "CONFIGURED")
        ws.row_dimensions[row].height = 20

        key_refs[b_key] = f"Inputs!K{row}"
        row += 1

    _finalize_sheet(ws, freeze_cell="D6")
    return {
        "key_refs": key_refs,
        "field_id_refs": field_id_refs,
        "field_id_rows": field_id_rows,
        "first_field_row": first_field_row,
        "last_field_row": last_field_row,
        "last_row": row - 1,
    }


def _write_financials_sheet(
    ws: Worksheet,
    bundle: DealBundle,
    input_meta: dict[str, Any],
) -> dict[str, Any]:
    """Populate `Financials` sheet with multi-period P&L/BS and live ratio/growth formulas."""
    periods, grid = extract_financial_matrix(bundle)
    field_id_refs: dict[str, str] = input_meta["field_id_refs"]

    full_fy_indices = [i for i, p in enumerate(periods) if not p["is_stub"]]
    has_yoy = len(full_fy_indices) >= 2
    has_cagr = len(full_fy_indices) >= 2

    # Columns: A=Particulars, B=Evidence Tag, C..=Periods, then YoY %, 2-Yr CAGR
    period_start_col = 3
    yoy_col = period_start_col + len(periods) if has_yoy else None
    cagr_col = (yoy_col + 1) if (has_cagr and yoy_col is not None) else None
    max_col = max(6, (cagr_col or (period_start_col + len(periods) - 1)))

    subtitle = (
        f"{bundle.deal.issuer_name} | Restated Consolidated Financials (INR Cr) | "
        "All Margins, Growth, CAGR, D/E & RoNW computed via live Excel formulas"
    )
    _style_banner(ws, "RESTATED CONSOLIDATED FINANCIAL SUMMARY & RATIOS", subtitle, max_col)

    if not periods:
        ws.merge_cells(f"A4:{get_column_letter(max_col)}4")
        ws["A4"] = f"{UNAVAILABLE_LABEL} — No financial statement periods extracted in active revision."
        ws["A4"].font = FONT_MUTED
        ws["A4"].fill = FILL_SLATE
        ws["A4"].alignment = ALIGN_CENTER
        _finalize_sheet(ws, freeze_cell="C5")
        return {"latest_cells": {}, "periods": []}

    headers = ["Particulars (INR Cr unless stated)", "Evidence Tag"]
    for p in periods:
        headers.append(p["label"])
    if yoy_col is not None:
        p_prev = periods[full_fy_indices[-2]]["period"]
        p_curr = periods[full_fy_indices[-1]]["period"]
        headers.append(f"YoY Growth\n({p_prev} -> {p_curr})")
    if cagr_col is not None:
        span = len(full_fy_indices) - 1
        p_first = periods[full_fy_indices[0]]["period"]
        p_last = periods[full_fy_indices[-1]]["period"]
        headers.append(f"{span}-Yr CAGR\n({p_first} -> {p_last})")

    _style_table_headers(ws, 4, headers)
    ws.row_dimensions[4].height = 30
    # Highlight stub period column header in Amber warning
    for idx, p in enumerate(periods):
        if p["is_stub"]:
            h_cell = ws.cell(4, period_start_col + idx)
            h_cell.fill = FILL_AMBER
            h_cell.font = FONT_HEADER

    line_items = [
        ("revenue_from_ops", "Revenue from Operations"),
        ("total_income", "Total Income"),
        ("ebitda", "EBITDA"),
        ("pat", "Profit After Tax (PAT)"),
        ("total_assets", "Total Assets"),
        ("total_equity", "Total Equity / Net Worth"),
        ("total_borrowings", "Total Borrowings (Debt)"),
        ("cash_and_equivalents", "Cash & Cash Equivalents"),
        ("cfo", "Cash Flow from Operations (CFO)"),
    ]

    line_rows: dict[str, int] = {}
    row = 5
    for line_key, label in line_items:
        line_rows[line_key] = row
        ws.cell(row, 1, label).alignment = ALIGN_LEFT
        ws.cell(row, 1).font = FONT_BOLD if line_key in {"revenue_from_ops", "ebitda", "pat", "total_equity"} else FONT_BODY
        tags = {field_evidence_tag(fld) for p in periods if (fld := grid.get((line_key, p["period"])))}
        tag_cell = ws.cell(row, 2, " / ".join(sorted(tags)) if tags else "[EXTRACTED]")
        tag_cell.alignment = ALIGN_CENTER
        tag_cell.fill = FILL_EXTRACTED
        tag_cell.font = FONT_EXTRACTED

        for idx, p in enumerate(periods):
            col = period_start_col + idx
            c_obj = ws.cell(row, col)
            fld = grid.get((line_key, p["period"]))
            if fld is not None and fld.field_id in field_id_refs:
                c_obj.value = f"={field_id_refs[fld.field_id]}"
                c_obj.number_format = FMT_CR
                c_obj.alignment = ALIGN_RIGHT
                c_obj.fill = FILL_CONDITIONAL if p["is_stub"] else FILL_WHITE
                c_obj.font = FONT_BODY
            else:
                c_obj.value = UNAVAILABLE_LABEL
                c_obj.alignment = ALIGN_CENTER
                c_obj.fill = FILL_SLATE
                c_obj.font = FONT_MUTED

        if yoy_col is not None:
            prev_let = get_column_letter(period_start_col + full_fy_indices[-2])
            curr_let = get_column_letter(period_start_col + full_fy_indices[-1])
            y_cell = ws.cell(
                row,
                yoy_col,
                f'=IF(OR(NOT(ISNUMBER({prev_let}{row})),NOT(ISNUMBER({curr_let}{row})),{prev_let}{row}<=0),"N/M",({curr_let}{row}-{prev_let}{row})/{prev_let}{row})',
            )
            y_cell.number_format = FMT_PCT
            y_cell.alignment = ALIGN_RIGHT
            y_cell.fill = FILL_PASS
            y_cell.font = FONT_PASS

        if cagr_col is not None:
            span = len(full_fy_indices) - 1
            first_let = get_column_letter(period_start_col + full_fy_indices[0])
            last_let = get_column_letter(period_start_col + full_fy_indices[-1])
            g_cell = ws.cell(
                row,
                cagr_col,
                f'=IF(OR(NOT(ISNUMBER({first_let}{row})),NOT(ISNUMBER({last_let}{row})),{first_let}{row}<=0,{last_let}{row}<=0),"N/M",({last_let}{row}/{first_let}{row})^(1/{span})-1)',
            )
            g_cell.number_format = FMT_PCT
            g_cell.alignment = ALIGN_RIGHT
            g_cell.fill = FILL_PASS
            g_cell.font = FONT_PASS

        for c in range(1, max_col + 1):
            ws.cell(row, c).border = BORDER_CELL
        ws.row_dimensions[row].height = 20
        row += 1

    row += 1
    _style_section_bar(
        ws,
        row,
        "KEY FINANCIAL RATIOS & MARGINS [CALCULATED — LIVE EXCEL FORMULAS]",
        max_col,
    )
    row += 1

    r_rev = line_rows["revenue_from_ops"]
    r_inc = line_rows["total_income"]
    r_ebitda = line_rows["ebitda"]
    r_pat = line_rows["pat"]
    r_eq = line_rows["total_equity"]
    r_debt = line_rows["total_borrowings"]
    r_cash = line_rows["cash_and_equivalents"]
    r_cfo = line_rows["cfo"]

    ratio_specs = [
        (
            "ebitda_margin",
            "EBITDA Margin (% of Revenue)",
            FMT_PCT,
            lambda col_l, _is_stub: f'=IF(OR(NOT(ISNUMBER({col_l}{r_rev})),NOT(ISNUMBER({col_l}{r_ebitda})),{col_l}{r_rev}<=0),"N/M",{col_l}{r_ebitda}/{col_l}{r_rev})',
        ),
        (
            "pat_margin_rev",
            "PAT Margin (% of Revenue)",
            FMT_PCT,
            lambda col_l, _is_stub: f'=IF(OR(NOT(ISNUMBER({col_l}{r_rev})),NOT(ISNUMBER({col_l}{r_pat})),{col_l}{r_rev}<=0),"N/M",{col_l}{r_pat}/{col_l}{r_rev})',
        ),
        (
            "pat_margin_inc",
            "PAT Margin (% of Total Income)",
            FMT_PCT,
            lambda col_l, _is_stub: f'=IF(OR(NOT(ISNUMBER({col_l}{r_inc})),NOT(ISNUMBER({col_l}{r_pat})),{col_l}{r_inc}<=0),"N/M",{col_l}{r_pat}/{col_l}{r_inc})',
        ),
        (
            "debt_equity",
            "Debt / Equity Ratio (x)",
            FMT_MULT,
            lambda col_l, _is_stub: f'=IF(OR(NOT(ISNUMBER({col_l}{r_eq})),NOT(ISNUMBER({col_l}{r_debt})),{col_l}{r_eq}<=0),"NEG/NM",{col_l}{r_debt}/{col_l}{r_eq})',
        ),
        (
            "ronw",
            "Return on Net Worth — RoNW (%)",
            FMT_PCT,
            lambda col_l, is_stub: (
                '="NON-COMPARABLE (STUB)"'
                if is_stub
                else f'=IF(OR(NOT(ISNUMBER({col_l}{r_eq})),NOT(ISNUMBER({col_l}{r_pat})),{col_l}{r_eq}<=0),"NEG/NM",{col_l}{r_pat}/{col_l}{r_eq})'
            ),
        ),
        (
            "net_debt",
            "Net Debt (INR Cr)",
            FMT_CR,
            lambda col_l, _is_stub: f'=IF(AND(ISNUMBER({col_l}{r_debt}),ISNUMBER({col_l}{r_cash})),{col_l}{r_debt}-{col_l}{r_cash},"{UNAVAILABLE_LABEL}")',
        ),
        (
            "cfo_ebitda",
            "CFO / EBITDA Conversion (%)",
            FMT_PCT,
            lambda col_l, _is_stub: f'=IF(OR(NOT(ISNUMBER({col_l}{r_ebitda})),NOT(ISNUMBER({col_l}{r_cfo})),{col_l}{r_ebitda}<=0),"N/M",{col_l}{r_cfo}/{col_l}{r_ebitda})',
        ),
    ]

    ratio_rows: dict[str, int] = {}
    for r_key, r_label, num_fmt, formula_fn in ratio_specs:
        ratio_rows[r_key] = row
        ws.cell(row, 1, r_label).alignment = ALIGN_LEFT
        ws.cell(row, 1).font = FONT_BOLD
        t_cell = ws.cell(row, 2, "[CALCULATED]")
        t_cell.alignment = ALIGN_CENTER
        t_cell.fill = FILL_PASS
        t_cell.font = FONT_PASS

        for idx, p in enumerate(periods):
            col = period_start_col + idx
            col_l = get_column_letter(col)
            c_obj = ws.cell(row, col, formula_fn(col_l, p["is_stub"]))
            c_obj.number_format = num_fmt
            c_obj.alignment = ALIGN_CENTER if (r_key == "ronw" and p["is_stub"]) else ALIGN_RIGHT
            c_obj.fill = FILL_CONDITIONAL if p["is_stub"] else FILL_IVORY
            c_obj.font = FONT_CONDITIONAL if (r_key == "ronw" and p["is_stub"]) else FONT_BOLD

        if yoy_col is not None:
            ws.cell(row, yoy_col, "—").alignment = ALIGN_CENTER
            ws.cell(row, yoy_col).fill = FILL_SLATE
        if cagr_col is not None:
            ws.cell(row, cagr_col, "—").alignment = ALIGN_CENTER
            ws.cell(row, cagr_col).fill = FILL_SLATE

        for c in range(1, max_col + 1):
            ws.cell(row, c).border = BORDER_CELL
        ws.row_dimensions[row].height = 20
        row += 1

    # Stub period explicit comparability note
    stub_periods = [p for p in periods if p["is_stub"]]
    if stub_periods:
        row += 1
        ws.merge_cells(f"A{row}:{get_column_letter(max_col)}{row}")
        labels = ", ".join(f"{p['period']} ({p['short_stub_tag']})" for p in stub_periods)
        note = ws.cell(
            row,
            1,
            f"STUB-PERIOD COMPARABILITY GUARD (REQ-12): {labels} excluded from YoY Growth, CAGR, and annualised RoNW formulas.",
        )
        note.font = FONT_CONDITIONAL
        note.fill = FILL_CONDITIONAL
        note.alignment = ALIGN_LEFT
        ws.row_dimensions[row].height = 22

    # Export cell references for the latest full FY ONLY (never fall back to a stub period!)
    if full_fy_indices:
        latest_idx = full_fy_indices[-1]
        latest_col_l = get_column_letter(period_start_col + latest_idx)
        latest_cells = {
            "period": periods[latest_idx]["period"],
            "revenue_from_ops": f"Financials!{latest_col_l}{r_rev}",
            "ebitda": f"Financials!{latest_col_l}{r_ebitda}",
            "pat": f"Financials!{latest_col_l}{r_pat}",
            "total_equity": f"Financials!{latest_col_l}{r_eq}",
            "total_borrowings": f"Financials!{latest_col_l}{r_debt}",
            "cash_and_equivalents": f"Financials!{latest_col_l}{r_cash}",
            "ebitda_margin": f"Financials!{latest_col_l}{ratio_rows['ebitda_margin']}",
            "pat_margin_rev": f"Financials!{latest_col_l}{ratio_rows['pat_margin_rev']}",
            "ronw": f"Financials!{latest_col_l}{ratio_rows['ronw']}",
            "debt_equity": f"Financials!{latest_col_l}{ratio_rows['debt_equity']}",
        }
    else:
        latest_cells = {}

    _finalize_sheet(ws, freeze_cell="C5")
    return {"latest_cells": latest_cells, "periods": periods}


def _write_valuation_sheet(
    ws: Worksheet,
    bundle: DealBundle,
    input_meta: dict[str, Any],
    fin_meta: dict[str, Any],
) -> dict[str, Any]:
    """Populate `Valuation` sheet with dual price-band live Excel formulas & peer comparison."""
    max_col = 7
    key_refs: dict[str, str] = input_meta["key_refs"]
    latest_fin: dict[str, str] = fin_meta.get("latest_cells", {})

    subtitle = (
        f"{bundle.deal.issuer_name} | Segment: {bundle.deal.segment} | "
        f"Structure: {bundle.deal.offer_structure} | Every calculated metric uses live Excel `=` formulas"
    )
    _style_banner(ws, "DUAL PRICE-BAND VALUATION & LISTED PEER COMPARISON", subtitle, max_col)

    _style_section_bar(ws, 4, "SECTION A — DUAL PRICE-BAND ISSUE & VALUATION METRICS", max_col)
    _style_table_headers(
        ws,
        5,
        ["Valuation Metric", "Evidence Tag", "Lower Band", "Upper Band", "Unit", "Formula / Audit Basis", "Notes"],
    )

    p_lower_ref = key_refs.get("price_band_lower")
    p_upper_ref = key_refs.get("price_band_upper")
    # For SME fixed price where only one price is extracted, mirror upper into lower cleanly
    if p_lower_ref is None and p_upper_ref is not None and bundle.deal.segment == "SME":
        p_lower_ref = p_upper_ref

    tot_sh_ref = key_refs.get("total_offer_shares")
    fresh_sh_ref = key_refs.get("fresh_issue_shares")
    ofs_sh_ref = key_refs.get("ofs_shares")
    emp_sh_ref = key_refs.get("employee_reserved_shares")
    emp_disc_ref = key_refs.get("employee_discount")
    post_sh_ref = key_refs.get("post_issue_shares")

    pat_ref = latest_fin.get("pat")
    rev_ref = latest_fin.get("revenue_from_ops")
    ebitda_ref = latest_fin.get("ebitda")
    eq_ref = latest_fin.get("total_equity")
    debt_ref = latest_fin.get("total_borrowings")
    cash_ref = latest_fin.get("cash_and_equivalents")
    ronw_ref = latest_fin.get("ronw")

    def _ref_or_unavail(ref: str | None) -> str:
        return f"={ref}" if ref else f'="{UNAVAILABLE_LABEL}"'

    # Rows 6..24 fixed deterministic structure for transparent auditing
    val_rows: list[tuple[str, str, str, str, str, str, str, str]] = [
        (
            "offer_price",
            "Offer Price per Equity Share",
            "[EXTRACTED]",
            _ref_or_unavail(p_lower_ref),
            _ref_or_unavail(p_upper_ref),
            "INR",
            FMT_INR,
            "Linked directly to Inputs!",
        ),
        (
            "total_offer_shares",
            "Total Offer Shares",
            "[EXTRACTED]",
            _ref_or_unavail(tot_sh_ref) if tot_sh_ref else "=IF(AND(ISNUMBER(C8),ISNUMBER(C9)),C8+C9,\"UNAVAILABLE\")",
            _ref_or_unavail(tot_sh_ref) if tot_sh_ref else "=IF(AND(ISNUMBER(D8),ISNUMBER(D9)),D8+D9,\"UNAVAILABLE\")",
            "SHARES",
            FMT_INT,
            "Fresh Issue Shares + OFS Shares",
        ),
        (
            "fresh_issue_shares",
            "Fresh Issue Shares",
            "[EXTRACTED]",
            _ref_or_unavail(fresh_sh_ref),
            _ref_or_unavail(fresh_sh_ref),
            "SHARES",
            FMT_INT,
            "Zero on 100% OFS offers" if bundle.deal.offer_structure == "OFS_ONLY" else "Linked to Inputs!",
        ),
        (
            "ofs_shares",
            "Offer for Sale (OFS) Shares",
            "[EXTRACTED]",
            _ref_or_unavail(ofs_sh_ref),
            _ref_or_unavail(ofs_sh_ref),
            "SHARES",
            FMT_INT,
            "Selling Shareholder shares",
        ),
        (
            "offer_size_gross",
            "Offer Size — Gross (INR Cr)",
            "[CALCULATED]",
            '=IF(AND(ISNUMBER(C6),ISNUMBER(C7)),(C6*C7)/10000000,"UNAVAILABLE")',
            '=IF(AND(ISNUMBER(D6),ISNUMBER(D7)),(D6*D7)/10000000,"UNAVAILABLE")',
            "INR_CR",
            FMT_CR,
            "(Total Offer Shares * Offer Price) / 1e7",
        ),
        (
            "fresh_issue_size",
            "Fresh Issue Size (INR Cr)",
            "[CALCULATED]",
            '=IF(AND(ISNUMBER(C6),ISNUMBER(C8)),(C6*C8)/10000000,"UNAVAILABLE")',
            '=IF(AND(ISNUMBER(D6),ISNUMBER(D8)),(D6*D8)/10000000,"UNAVAILABLE")',
            "INR_CR",
            FMT_CR,
            "(Fresh Shares * Offer Price) / 1e7",
        ),
        (
            "ofs_issue_size",
            "OFS Issue Size (INR Cr)",
            "[CALCULATED]",
            '=IF(AND(ISNUMBER(C6),ISNUMBER(C9)),(C6*C9)/10000000,"UNAVAILABLE")',
            '=IF(AND(ISNUMBER(D6),ISNUMBER(D9)),(D6*D9)/10000000,"UNAVAILABLE")',
            "INR_CR",
            FMT_CR,
            "(OFS Shares * Offer Price) / 1e7",
        ),
        (
            "employee_discount_cr",
            "Employee Discount (INR Cr)",
            "[CALCULATED]",
            (
                f"=IF(AND(ISNUMBER({emp_sh_ref}),ISNUMBER({emp_disc_ref})),({emp_sh_ref}*{emp_disc_ref})/10000000,0)"
                if (emp_sh_ref and emp_disc_ref)
                else "=0"
            ),
            (
                f"=IF(AND(ISNUMBER({emp_sh_ref}),ISNUMBER({emp_disc_ref})),({emp_sh_ref}*{emp_disc_ref})/10000000,0)"
                if (emp_sh_ref and emp_disc_ref)
                else "=0"
            ),
            "INR_CR",
            FMT_CR,
            "(Employee Shares * Employee Discount) / 1e7",
        ),
        (
            "offer_size_net",
            "Offer Size — Net of Employee Discount (INR Cr)",
            "[CALCULATED]",
            '=IF(ISNUMBER(C10),C10-C13,"UNAVAILABLE")',
            '=IF(ISNUMBER(D10),D10-D13,"UNAVAILABLE")',
            "INR_CR",
            FMT_CR,
            "Gross Offer Size - Employee Discount",
        ),
        (
            "post_issue_shares",
            "Post-Issue Total Equity Shares",
            "[EXTRACTED]",
            _ref_or_unavail(post_sh_ref),
            _ref_or_unavail(post_sh_ref),
            "SHARES",
            FMT_INT,
            "Linked directly to Inputs!",
        ),
        (
            "post_issue_mcap",
            "Post-Issue Market Capitalisation (INR Cr)",
            "[CALCULATED]",
            '=IF(AND(ISNUMBER(C15),ISNUMBER(C6)),(C15*C6)/10000000,"UNAVAILABLE")',
            '=IF(AND(ISNUMBER(D15),ISNUMBER(D6)),(D15*D6)/10000000,"UNAVAILABLE")',
            "INR_CR",
            FMT_CR,
            "(Post-Issue Shares * Offer Price) / 1e7",
        ),
        (
            "latest_pat",
            f"Latest Full-FY Restated PAT ({latest_fin.get('period', 'FY0')})",
            "[EXTRACTED]",
            _ref_or_unavail(pat_ref),
            _ref_or_unavail(pat_ref),
            "INR_CR",
            FMT_CR,
            "Linked directly to Financials!",
        ),
        (
            "unrounded_eps",
            "Post-Issue Unrounded EPS (INR)",
            "[CALCULATED]",
            '=IF(AND(ISNUMBER(C17),ISNUMBER(C15),C15>0),(C17*10000000)/C15,"UNAVAILABLE")',
            '=IF(AND(ISNUMBER(D17),ISNUMBER(D15),D15>0),(D17*10000000)/D15,"UNAVAILABLE")',
            "INR",
            FMT_INR,
            "(Restated PAT * 1e7) / Post-Issue Shares",
        ),
        (
            "pe_multiple",
            "Post-Issue P/E Multiple (x)",
            "[CALCULATED]",
            '=IF(AND(ISNUMBER(C6),ISNUMBER(C18),C18>0),C6/C18,"NEG/NM")',
            '=IF(AND(ISNUMBER(D6),ISNUMBER(D18),D18>0),D6/D18,"NEG/NM")',
            "X",
            FMT_MULT,
            "Offer Price / Unrounded Post-Issue EPS",
        ),
        (
            "enterprise_value",
            "Enterprise Value — EV (INR Cr)",
            "[CALCULATED]",
            (
                f'=IF(AND(ISNUMBER(C16),ISNUMBER({debt_ref}),ISNUMBER({cash_ref})),C16+{debt_ref}-{cash_ref},"UNAVAILABLE")'
                if (debt_ref and cash_ref)
                else '="UNAVAILABLE"'
            ),
            (
                f'=IF(AND(ISNUMBER(D16),ISNUMBER({debt_ref}),ISNUMBER({cash_ref})),D16+{debt_ref}-{cash_ref},"UNAVAILABLE")'
                if (debt_ref and cash_ref)
                else '="UNAVAILABLE"'
            ),
            "INR_CR",
            FMT_CR,
            "Market Cap + Total Borrowings - Cash & Eq",
        ),
        (
            "ev_ebitda",
            "EV / EBITDA Multiple (x)",
            "[CALCULATED]",
            (
                f'=IF(AND(ISNUMBER(C20),ISNUMBER({ebitda_ref}),{ebitda_ref}>0),C20/{ebitda_ref},"NEG/NM")'
                if ebitda_ref
                else '="UNAVAILABLE"'
            ),
            (
                f'=IF(AND(ISNUMBER(D20),ISNUMBER({ebitda_ref}),{ebitda_ref}>0),D20/{ebitda_ref},"NEG/NM")'
                if ebitda_ref
                else '="UNAVAILABLE"'
            ),
            "X",
            FMT_MULT,
            "Enterprise Value / Latest Full-FY EBITDA",
        ),
        (
            "mcap_sales",
            "Market Cap / Sales Multiple (x)",
            "[CALCULATED]",
            (
                f'=IF(AND(ISNUMBER(C16),ISNUMBER({rev_ref}),{rev_ref}>0),C16/{rev_ref},"NEG/NM")'
                if rev_ref
                else '="UNAVAILABLE"'
            ),
            (
                f'=IF(AND(ISNUMBER(D16),ISNUMBER({rev_ref}),{rev_ref}>0),D16/{rev_ref},"NEG/NM")'
                if rev_ref
                else '="UNAVAILABLE"'
            ),
            "X",
            FMT_MULT,
            "Post-Issue Market Cap / Latest Revenue",
        ),
        (
            "pb_ratio",
            "Price / Book (P/B) Ratio (x)",
            "[CALCULATED]",
            (
                f'=IF(AND(ISNUMBER(C16),ISNUMBER({eq_ref}),{eq_ref}>0),C16/{eq_ref},"NEG/NM")'
                if eq_ref
                else '="UNAVAILABLE"'
            ),
            (
                f'=IF(AND(ISNUMBER(D16),ISNUMBER({eq_ref}),{eq_ref}>0),D16/{eq_ref},"NEG/NM")'
                if eq_ref
                else '="UNAVAILABLE"'
            ),
            "X",
            FMT_MULT,
            "Post-Issue Market Cap / Latest Net Worth",
        ),
        (
            "stop_loss_trigger",
            "5% Stop-Loss Trigger Price (INR)",
            "[CALCULATED]",
            '=IF(ISNUMBER(C6),C6*0.95,"UNAVAILABLE")',
            '=IF(ISNUMBER(D6),D6*0.95,"UNAVAILABLE")',
            "INR",
            FMT_INR,
            "Offer Price * 0.95 (AU Bank Sec. VI Covenant)",
        ),
    ]

    val_cell_map: dict[str, int] = {}
    row = 6
    for v_key, label, tag, f_low, f_high, unit, num_fmt, basis in val_rows:
        val_cell_map[v_key] = row
        ws.cell(row, 1, label).alignment = ALIGN_LEFT
        ws.cell(row, 1).font = FONT_BOLD if tag == "[CALCULATED]" else FONT_BODY

        t_cell = ws.cell(row, 2, tag)
        t_cell.alignment = ALIGN_CENTER
        t_cell.fill = FILL_PASS if tag == "[CALCULATED]" else FILL_EXTRACTED
        t_cell.font = FONT_PASS if tag == "[CALCULATED]" else FONT_EXTRACTED

        c_low = ws.cell(row, 3, f_low)
        c_low.number_format = num_fmt
        c_low.alignment = ALIGN_RIGHT
        c_low.font = FONT_BOLD if v_key in {"offer_size_net", "post_issue_mcap", "pe_multiple", "stop_loss_trigger"} else FONT_BODY

        c_high = ws.cell(row, 4, f_high)
        c_high.number_format = num_fmt
        c_high.alignment = ALIGN_RIGHT
        c_high.font = FONT_BOLD if v_key in {"offer_size_net", "post_issue_mcap", "pe_multiple", "stop_loss_trigger"} else FONT_BODY

        ws.cell(row, 5, unit).alignment = ALIGN_CENTER
        ws.cell(row, 6, basis).alignment = ALIGN_LEFT
        note_text = (
            "100% OFS — Zero Fresh Proceeds"
            if v_key == "fresh_issue_size" and bundle.deal.offer_structure == "OFS_ONLY"
            else ("Post-allotment monitoring covenant" if v_key == "stop_loss_trigger" else "")
        )
        ws.cell(row, 7, note_text).alignment = ALIGN_LEFT

        bg = FILL_IVORY if tag == "[CALCULATED]" else FILL_WHITE
        for col_i in range(1, max_col + 1):
            cell_obj = ws.cell(row, col_i)
            cell_obj.border = BORDER_CELL
            if col_i != 2:
                cell_obj.fill = bg
        ws.row_dimensions[row].height = 20
        row += 1

    # Section B: Peer Comparison Table
    row += 1
    _style_section_bar(ws, row, "SECTION B — LISTED PEER COMPARISON (LIVE MEDIAN & PREMIUM / DISCOUNT)", max_col)
    row += 1
    _style_table_headers(
        ws,
        row,
        [
            "Company Name",
            "Face Value (INR)",
            "Diluted EPS (INR)",
            "P/E Ratio (x)",
            "RoNW (%)",
            "NAV / Share (INR)",
            "RHP Page",
        ],
    )
    row += 1

    peer_med_pe_ref: str | None = None
    peer_prem_ref: str | None = None

    if not bundle.peer_rows:
        ws.merge_cells(f"A{row}:G{row}")
        c_na = ws.cell(row, 1, f"{NOT_APPLICABLE_LABEL} — No listed industry peers identified in offer document.")
        c_na.alignment = ALIGN_CENTER
        c_na.fill = FILL_SLATE
        c_na.font = FONT_MUTED
        for col_i in range(1, max_col + 1):
            ws.cell(row, col_i).border = BORDER_CELL
        row += 1
    else:
        peer_start = row
        pos_pe_coords: list[str] = []
        for pr in bundle.peer_rows:
            ws.cell(row, 1, pr.company_name).alignment = ALIGN_LEFT
            for col_i, (raw_v, n_fmt) in enumerate(
                [
                    (pr.face_value, FMT_INR),
                    (pr.eps_diluted, FMT_INR),
                    (pr.pe_ratio, FMT_MULT),
                    (pr.ronw_pct, FMT_RAW_PCT),
                    (pr.nav_per_share, FMT_INR),
                ],
                start=2,
            ):
                dec_v = to_decimal(raw_v)
                if col_i == 4 and dec_v is not None and dec_v > 0:
                    pos_pe_coords.append(f"D{row}")
                cell_p = ws.cell(row, col_i, dec_v if dec_v is not None else UNAVAILABLE_LABEL)
                if dec_v is not None:
                    cell_p.number_format = n_fmt
                    cell_p.alignment = ALIGN_RIGHT
                else:
                    cell_p.alignment = ALIGN_CENTER
            ws.cell(row, 7, f"p.{pr.page_number}" if pr.page_number is not None else "RHP").alignment = ALIGN_CENTER
            for col_i in range(1, max_col + 1):
                ws.cell(row, col_i).border = BORDER_CELL
                ws.cell(row, col_i).font = FONT_BODY
                ws.cell(row, col_i).fill = FILL_WHITE if row % 2 == 0 else FILL_IVORY
            ws.row_dimensions[row].height = 20
            row += 1
        peer_end = row - 1

        # Peer Median row (strictly excludes negative/zero P/E peers)
        med_row = row
        ws.cell(med_row, 1, "Peer Median [CALCULATED]").font = FONT_BOLD
        ws.cell(med_row, 2, "—").alignment = ALIGN_CENTER
        for col_i, n_fmt in [(3, FMT_INR), (4, FMT_MULT), (5, FMT_RAW_PCT), (6, FMT_INR)]:
            cl = get_column_letter(col_i)
            if col_i == 4:
                med_formula = (
                    f"=MEDIAN({','.join(pos_pe_coords)})" if pos_pe_coords else '="N/A"'
                )
            else:
                med_formula = f'=IF(COUNT({cl}{peer_start}:{cl}{peer_end})>0,MEDIAN({cl}{peer_start}:{cl}{peer_end}),"N/A")'
            m_cell = ws.cell(med_row, col_i, med_formula)
            m_cell.number_format = n_fmt
            m_cell.alignment = ALIGN_RIGHT
            m_cell.font = FONT_BOLD
        ws.cell(med_row, 7, "Live Formula (PE > 0)").alignment = ALIGN_CENTER
        for col_i in range(1, max_col + 1):
            ws.cell(med_row, col_i).fill = FILL_LAVENDER
            ws.cell(med_row, col_i).border = BORDER_TOTAL
        peer_med_pe_ref = f"Valuation!D{med_row}"
        row += 1

        # Peer Average row (strictly excludes negative/zero P/E peers via AVERAGEIF > 0)
        avg_row = row
        ws.cell(avg_row, 1, "Peer Average [CALCULATED]").font = FONT_BOLD
        ws.cell(avg_row, 2, "—").alignment = ALIGN_CENTER
        for col_i, n_fmt in [(3, FMT_INR), (4, FMT_MULT), (5, FMT_RAW_PCT), (6, FMT_INR)]:
            cl = get_column_letter(col_i)
            if col_i == 4:
                avg_formula = f'=IF(COUNTIF(D{peer_start}:D{peer_end},">0")>0,AVERAGEIF(D{peer_start}:D{peer_end},">0"),"N/A")'
            else:
                avg_formula = f'=IF(COUNT({cl}{peer_start}:{cl}{peer_end})>0,AVERAGE({cl}{peer_start}:{cl}{peer_end}),"N/A")'
            a_cell = ws.cell(avg_row, col_i, avg_formula)
            a_cell.number_format = n_fmt
            a_cell.alignment = ALIGN_RIGHT
            a_cell.font = FONT_BODY
        ws.cell(avg_row, 7, "Live Formula (PE > 0)").alignment = ALIGN_CENTER
        for col_i in range(1, max_col + 1):
            ws.cell(avg_row, col_i).fill = FILL_IVORY
            ws.cell(avg_row, col_i).border = BORDER_CELL
        row += 1

        # Issuer row (at Upper Band)
        iss_row = row
        fv_ref = key_refs.get("face_value")
        ws.cell(iss_row, 1, f"{bundle.deal.issuer_name} (Upper Band)").font = FONT_BOLD
        ws.cell(iss_row, 2, _ref_or_unavail(fv_ref)).number_format = FMT_INR
        ws.cell(iss_row, 2).alignment = ALIGN_RIGHT
        ws.cell(iss_row, 3, f"=D{val_cell_map['unrounded_eps']}").number_format = FMT_INR
        ws.cell(iss_row, 3).alignment = ALIGN_RIGHT
        ws.cell(iss_row, 4, f"=D{val_cell_map['pe_multiple']}").number_format = FMT_MULT
        ws.cell(iss_row, 4).alignment = ALIGN_RIGHT
        ws.cell(
            iss_row,
            5,
            f'=IF(ISNUMBER({ronw_ref}),{ronw_ref}*100,"N/A")' if ronw_ref else '="UNAVAILABLE"',
        ).number_format = FMT_RAW_PCT
        ws.cell(iss_row, 5).alignment = ALIGN_RIGHT
        ws.cell(
            iss_row,
            6,
            (
                f'=IF(AND(ISNUMBER({eq_ref}),ISNUMBER(D{val_cell_map["post_issue_shares"]}),D{val_cell_map["post_issue_shares"]}>0),({eq_ref}*10000000)/D{val_cell_map["post_issue_shares"]},"UNAVAILABLE")'
                if eq_ref
                else '="UNAVAILABLE"'
            ),
        ).number_format = FMT_INR
        ws.cell(iss_row, 6).alignment = ALIGN_RIGHT
        ws.cell(iss_row, 7, "Upper Band").alignment = ALIGN_CENTER
        for col_i in range(1, max_col + 1):
            ws.cell(iss_row, col_i).fill = FILL_EXTRACTED
            ws.cell(iss_row, col_i).border = BORDER_CELL
        row += 1

        # Premium / Discount vs Peer Median row
        prem_row = row
        ws.cell(prem_row, 1, "Issuer Premium / (Discount) vs Peer Median [CALCULATED]").font = FONT_BOLD
        ws.cell(prem_row, 2, "—").alignment = ALIGN_CENTER
        ws.cell(prem_row, 3, "—").alignment = ALIGN_CENTER
        p_cell = ws.cell(
            prem_row,
            4,
            f'=IF(AND(ISNUMBER(D{iss_row}),ISNUMBER(D{med_row}),D{med_row}>0),(D{iss_row}-D{med_row})/D{med_row},"N/A")',
        )
        p_cell.number_format = FMT_PCT
        p_cell.alignment = ALIGN_RIGHT
        p_cell.font = FONT_BOLD
        ws.cell(prem_row, 5, "—").alignment = ALIGN_CENTER
        ws.cell(prem_row, 6, "—").alignment = ALIGN_CENTER
        ws.cell(prem_row, 7, "(Issuer P/E - Median) / Median").alignment = ALIGN_LEFT
        for col_i in range(1, max_col + 1):
            ws.cell(prem_row, col_i).fill = FILL_PASS
            ws.cell(prem_row, col_i).border = BORDER_TOTAL
        peer_prem_ref = f"Valuation!D{prem_row}"
        row += 1

    # Section C: GMP Non-Reliance Caveat (if present)
    gmp_fld = has_gmp_data(bundle)
    if gmp_fld is not None:
        row += 1
        ws.merge_cells(f"A{row}:G{row}")
        c_gmp = ws.cell(
            row,
            1,
            (
                f"GMP NON-RELIANCE CAVEAT: Unregulated Grey Market Premium ({gmp_fld.raw_value or gmp_fld.value}) "
                f"noted from {format_citation(gmp_fld.citation)} for ancillary market context ONLY. "
                "GMP is NOT an approved AU Bank data source and is excluded from valuation multiples and policy eligibility."
            ),
        )
        c_gmp.font = FONT_CONDITIONAL
        c_gmp.fill = FILL_CONDITIONAL
        c_gmp.alignment = ALIGN_LEFT
        for col_i in range(1, max_col + 1):
            ws.cell(row, col_i).border = BORDER_CELL
            ws.cell(row, col_i).fill = FILL_CONDITIONAL
        ws.row_dimensions[row].height = 34

    _finalize_sheet(ws, freeze_cell="C6")
    return {
        "rows": val_cell_map,
        "peer_med_pe_ref": peer_med_pe_ref,
        "peer_prem_ref": peer_prem_ref,
    }


def _write_anchor_sheet(ws: Worksheet, bundle: DealBundle) -> dict[str, Any]:
    """Populate `Anchor` sheet with live SUM, % of Anchor, MF Share, Top 5 & Top 10 concentration."""
    max_col = 9
    subtitle = (
        f"{bundle.deal.issuer_name} | Segment: {bundle.deal.segment} | "
        "SEBI ICDR Lock-in: 50% for 30 days & 50% for 90 days from allotment"
    )
    _style_banner(ws, "ANCHOR INVESTOR BOOK & CONCENTRATION ANALYSIS", subtitle, max_col)

    if not bundle.anchor_rows:
        ws.merge_cells("A4:I6")
        cell = ws["A4"]
        cell.value = (
            f"{NOT_APPLICABLE_LABEL} (SME / Fixed Price / No Anchor Book Disclosed)\n"
            "No anchor investor allocation rows were extracted for this offering. "
            "Model links remain intact with zero formula errors."
        )
        cell.font = FONT_SECTION
        cell.fill = FILL_SLATE
        cell.alignment = ALIGN_CENTER
        for r in range(4, 7):
            for c in range(1, max_col + 1):
                ws.cell(r, c).border = BORDER_CELL
                ws.cell(r, c).fill = FILL_SLATE
        _finalize_sheet(ws, freeze_cell="A4")
        return {"has_anchor": False}

    headers = [
        "Sr No",
        "Anchor Investor Name",
        "Category",
        "Shares Allocated",
        "Allocation Price (INR)",
        "Allocation Amount (INR)",
        "Allocation Amount (INR Cr)",
        "% of Anchor Book",
        "Source Page",
    ]
    _style_table_headers(ws, 4, headers)

    start_row = 5
    row = start_row
    total_row = start_row + len(bundle.anchor_rows)

    for ar in bundle.anchor_rows:
        ws.cell(row, 1, ar.sr_no).alignment = ALIGN_CENTER
        ws.cell(row, 2, ar.investor_name).alignment = ALIGN_LEFT
        ws.cell(row, 3, ar.category).alignment = ALIGN_CENTER

        sh_cell = ws.cell(row, 4, ar.shares_allocated)
        sh_cell.number_format = FMT_INT
        sh_cell.alignment = ALIGN_RIGHT

        pr_dec = to_decimal(ar.allocation_price) or Decimal("0")
        pr_cell = ws.cell(row, 5, pr_dec)
        pr_cell.number_format = FMT_INR
        pr_cell.alignment = ALIGN_RIGHT

        amt_cell = ws.cell(row, 6, f"=D{row}*E{row}")
        amt_cell.number_format = FMT_CR
        amt_cell.alignment = ALIGN_RIGHT

        cr_cell = ws.cell(row, 7, f"=F{row}/10000000")
        cr_cell.number_format = FMT_CR
        cr_cell.alignment = ALIGN_RIGHT

        pct_cell = ws.cell(row, 8, f"=IF($D${total_row}>0,D{row}/$D${total_row},0)")
        pct_cell.number_format = FMT_PCT
        pct_cell.alignment = ALIGN_RIGHT

        ws.cell(row, 9, f"p.{ar.page_number}").alignment = ALIGN_CENTER

        fill_bg = FILL_WHITE if row % 2 == 0 else FILL_IVORY
        for c in range(1, max_col + 1):
            ws.cell(row, c).border = BORDER_CELL
            ws.cell(row, c).font = FONT_BODY
            ws.cell(row, c).fill = fill_bg
        ws.row_dimensions[row].height = 20
        row += 1

    end_row = row - 1
    # Totals row
    ws.cell(total_row, 1, "").alignment = ALIGN_CENTER
    ws.cell(total_row, 2, "TOTAL ANCHOR BOOK [CALCULATED]").alignment = ALIGN_LEFT
    ws.cell(total_row, 3, f'=COUNTA(B{start_row}:B{end_row})&" Allottees"').alignment = ALIGN_CENTER

    tot_sh = ws.cell(total_row, 4, f"=SUM(D{start_row}:D{end_row})")
    tot_sh.number_format = FMT_INT
    tot_sh.alignment = ALIGN_RIGHT

    ws.cell(total_row, 5, f"=IF(D{total_row}>0,F{total_row}/D{total_row},0)").number_format = FMT_INR
    ws.cell(total_row, 5).alignment = ALIGN_RIGHT

    tot_amt = ws.cell(total_row, 6, f"=SUM(F{start_row}:F{end_row})")
    tot_amt.number_format = FMT_CR
    tot_amt.alignment = ALIGN_RIGHT

    tot_cr = ws.cell(total_row, 7, f"=SUM(G{start_row}:G{end_row})")
    tot_cr.number_format = FMT_CR
    tot_cr.alignment = ALIGN_RIGHT

    tot_pct = ws.cell(total_row, 8, f"=SUM(H{start_row}:H{end_row})")
    tot_pct.number_format = FMT_PCT
    tot_pct.alignment = ALIGN_RIGHT
    ws.cell(total_row, 9, "Live SUM").alignment = ALIGN_CENTER

    for c in range(1, max_col + 1):
        ws.cell(total_row, c).border = BORDER_TOTAL
        ws.cell(total_row, c).font = FONT_BOLD
        ws.cell(total_row, c).fill = FILL_LAVENDER
    ws.row_dimensions[total_row].height = 22

    # Concentration & Category Summary (non-CSE universal Excel formulas!)
    row = total_row + 2
    _style_section_bar(ws, row, "ANCHOR QUALITY & CONCENTRATION METRICS [CALCULATED — LIVE FORMULAS]", max_col)
    row += 1
    _style_table_headers(ws, row, ["Metric", "Value", "Unit / Benchmark", "Formula Basis"])
    row += 1

    n_rows = len(bundle.anchor_rows)
    top5_terms = "+".join(f"LARGE(D{start_row}:D{end_row},{k})" for k in range(1, min(5, n_rows) + 1))
    top10_terms = "+".join(f"LARGE(D{start_row}:D{end_row},{k})" for k in range(1, min(10, n_rows) + 1))

    mf_cr_row = row + 1
    fpi_cr_row = row + 3
    summary_specs = [
        ("Total Anchor Allottees", f"=COUNTA(B{start_row}:B{end_row})", "Count", FMT_INT, "COUNTA of allottees"),
        (
            "Domestic Mutual Fund Allocation (INR Cr)",
            f'=SUMIF(C{start_row}:C{end_row},"MUTUAL_FUND",G{start_row}:G{end_row})',
            "INR Cr",
            FMT_CR,
            "SUMIF category = MUTUAL_FUND",
        ),
        (
            "Domestic Mutual Fund Share (%)",
            f"=IF(G{total_row}>0,B{mf_cr_row}/G{total_row},0)",
            "SEBI >= 33.33% benchmark",
            FMT_PCT,
            "Domestic MF Cr / Total Anchor Cr",
        ),
        (
            "FPI Allocation (INR Cr)",
            f'=SUMIF(C{start_row}:C{end_row},"FPI",G{start_row}:G{end_row})',
            "INR Cr",
            FMT_CR,
            "SUMIF category = FPI",
        ),
        (
            "Insurance / AIF / Other Allocation (INR Cr)",
            f"=G{total_row}-B{mf_cr_row}-B{fpi_cr_row}",
            "INR Cr",
            FMT_CR,
            "Residual anchor allocation",
        ),
        (
            "Top 5 Anchor Concentration (%)",
            f"=IF(D{total_row}>0,({top5_terms})/D{total_row},0)",
            "% of Anchor Shares",
            FMT_PCT,
            "Sum of Top-5 LARGE() shares / Total",
        ),
        (
            "Top 10 Anchor Concentration (%)",
            f"=IF(D{total_row}>0,({top10_terms})/D{total_row},0)",
            "% of Anchor Shares",
            FMT_PCT,
            "Sum of Top-10 LARGE() shares / Total",
        ),
    ]

    anchor_meta: dict[str, Any] = {
        "has_anchor": True,
        "total_cr_ref": f"Anchor!G{total_row}",
        "total_shares_ref": f"Anchor!D{total_row}",
    }
    for m_label, m_formula, m_bench, m_fmt, m_basis in summary_specs:
        ws.cell(row, 1, m_label).font = FONT_BOLD
        ws.cell(row, 1).alignment = ALIGN_LEFT
        v_c = ws.cell(row, 2, m_formula)
        v_c.number_format = m_fmt
        v_c.alignment = ALIGN_RIGHT
        v_c.font = FONT_BOLD
        ws.cell(row, 3, m_bench).alignment = ALIGN_CENTER
        ws.cell(row, 4, m_basis).alignment = ALIGN_LEFT
        for c in range(1, 5):
            ws.cell(row, c).border = BORDER_CELL
            ws.cell(row, c).fill = FILL_PASS if "%" in m_label else FILL_IVORY
        if "Mutual Fund Share" in m_label:
            anchor_meta["mf_share_ref"] = f"Anchor!B{row}"
        elif "Top 5" in m_label:
            anchor_meta["top5_ref"] = f"Anchor!B{row}"
        ws.row_dimensions[row].height = 20
        row += 1

    _finalize_sheet(ws, freeze_cell="C5")
    return anchor_meta


def _apply_status_conditional_formatting(ws: Worksheet, cell_range: str) -> None:
    """Apply live Excel conditional formatting so PASS=green, FAIL=red, CONDITIONAL/MANUAL_REVIEW=amber."""
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(operator="equal", formula=['"PASS"'], fill=FILL_PASS, font=FONT_PASS),
    )
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(operator="equal", formula=['"FAIL"'], fill=FILL_ERROR, font=FONT_ERROR),
    )
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(
            operator="equal",
            formula=['"CONDITIONAL"'],
            fill=FILL_CONDITIONAL,
            font=FONT_CONDITIONAL,
        ),
    )
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(
            operator="equal",
            formula=['"MANUAL_REVIEW"'],
            fill=FILL_CONDITIONAL,
            font=FONT_CONDITIONAL,
        ),
    )


def _write_limits_sheet(
    ws: Worksheet,
    bundle: DealBundle,
    input_meta: dict[str, Any],
    val_meta: dict[str, Any],
    bid_sim: BidSimulationResult | None,
    role: UserRole = "REVIEWER",
) -> dict[str, Any]:
    """Populate `Limits` sheet with AU Bank headroom table & QIB pro-rata lot-rounding sensitivity."""
    max_col = 12
    key_refs: dict[str, str] = input_meta["key_refs"]
    val_rows: dict[str, int] = val_meta["rows"]
    is_sme = bundle.deal.segment == "SME"
    limits_active_fields = {
        f.field_key: f for f in bundle.fields if f.is_active or f.validation_status == "CONFLICT"
    }
    conflict_blocked = bool(bid_sizing_conflicts(limits_active_fields, bundle.exceptions)) or (
        bid_sim is not None and any(
            reason.startswith(BID_CONFLICT_NOTICE) for reason in bid_sim.blocking_reasons
        )
    )

    subtitle = (
        f"{bundle.deal.issuer_name} | Segment: {bundle.deal.segment} | "
        f"Policy: {bundle.deal.policy_version} | Every headroom & lot-rounded cell uses live Excel `=` formulas"
    )
    _style_banner(ws, "AU BANK REGULATORY & INTERNAL EXPOSURE HEADROOM + QIB ALLOTMENT SENSITIVITY", subtitle, max_col)

    _style_section_bar(ws, 4, "SECTION A — REGULATORY & INTERNAL EXPOSURE HEADROOM (INR CRORE)", max_col)
    _style_table_headers(
        ws,
        5,
        [
            "Exposure / Statutory Limit",
            "AU Bank Policy / RBI Clause",
            "Capital / Base (Cr)",
            "Limit %",
            "Limit Amount (Cr)",
            "Current Utilization (Cr)",
            "Available Headroom (Cr)",
            "Proposed Addition (Cr)",
            "Post-Bid Utilization (Cr)",
            "Remaining Headroom (Cr)",
            "Utilization %",
            "Status",
        ],
    )

    paidup_ref = key_refs["paid_up_capital_and_reserves_cr"]
    nw_ref = key_refs["net_worth_cr"]
    cap_t12_ref = key_refs["capital_funds_tier1_tier2_cr"]
    cme_tot_ref = key_refs["existing_cme_total_cr"]
    dir_eq_ref = key_refs["existing_direct_equity_cme_cr"]
    mb_pipe_ref = key_refs["existing_mainboard_pipeline_cr"]
    sme_pipe_ref = key_refs["existing_sme_pipeline_cr"]
    grp_allot_ref = key_refs["existing_industry_group_allotment_cr"]
    au_sh_ref = key_refs["existing_au_shares"]
    prop_app_ref = key_refs["proposed_application_cr"]
    oversub_ref = key_refs["expected_qib_oversubscription_x"]
    lot_ref = key_refs.get("lot_size")

    mcap_upper_ref = f"Valuation!D{val_rows['post_issue_mcap']}"
    price_upper_ref = f"Valuation!D{val_rows['offer_price']}"
    post_sh_ref = f"Valuation!D{val_rows['post_issue_shares']}"

    # Expected pro-rata allotment formula (INR Cr) used for post-allotment concentration checks
    expected_allot_formula = (
        f'=IF(AND(ISNUMBER({prop_app_ref}),ISNUMBER({oversub_ref}),{oversub_ref}>0),'
        f'{prop_app_ref}/{oversub_ref},IF(ISNUMBER({prop_app_ref}),{prop_app_ref},"UNAVAILABLE"))'
    )
    existing_holding_cr_formula = (
        f"=IF(AND(ISNUMBER({au_sh_ref}),ISNUMBER({price_upper_ref})),({au_sh_ref}*{price_upper_ref})/10000000,0)"
    )

    limit_defs = [
        (
            "cme_total_40",
            "RBI Aggregate Capital Market Exposure (40% Total CME)",
            "Sec. 8.6 & CME Summary, Policy p.25",
            f"={paidup_ref}",
            Decimal("0.40"),
            f'=IF(AND(ISNUMBER({cme_tot_ref}),ISNUMBER({mb_pipe_ref}),ISNUMBER({sme_pipe_ref})),{cme_tot_ref}+{mb_pipe_ref}+{sme_pipe_ref},"{UNAVAILABLE_LABEL}")',
            f"={prop_app_ref}",
            False,
        ),
        (
            "cme_direct_20",
            "RBI Direct Equity CME Sub-Limit (20% Paid-up Cap & Reserves)",
            "Sec. vi (Regulatory Limit, b.2), Policy p.39",
            f"={paidup_ref}",
            Decimal("0.20"),
            f'=IF(AND(ISNUMBER({dir_eq_ref}),ISNUMBER({mb_pipe_ref}),ISNUMBER({sme_pipe_ref})),{dir_eq_ref}+{mb_pipe_ref}+{sme_pipe_ref},"{UNAVAILABLE_LABEL}")',
            f"={prop_app_ref}",
            False,
        ),
        (
            "internal_segment_total",
            (
                "AU Bank Internal Total SME IPO Limit (1.5% Net Worth)"
                if is_sme
                else "AU Bank Internal Total Mainboard IPO Limit (15% Net Worth)"
            ),
            (
                "Sec. vii (Internal Limit), Policy p.42"
                if is_sme
                else "Sec. vi & Sec. V Item 6, Policy pp.40, 45"
            ),
            f"={nw_ref}",
            Decimal("0.015") if is_sme else Decimal("0.15"),
            f"={sme_pipe_ref}" if is_sme else f"={mb_pipe_ref}",
            f"={prop_app_ref}",
            False,
        ),
        (
            "internal_single_scrip",
            (
                "AU Bank Internal Single SME Scrip Limit (1.5% Net Worth)"
                if is_sme
                else "AU Bank Internal Single Mainboard Scrip Limit (10% Net Worth)"
            ),
            "Sec. vii (Internal Limit), Policy p.42" if is_sme else "Sec. vi (Internal Limit), Policy p.40",
            f"={nw_ref}",
            Decimal("0.015") if is_sme else Decimal("0.10"),
            "=0",
            f"={prop_app_ref}",
            False,
        ),
        (
            "single_borrower_10",
            "RBI Single Borrower Exposure Limit (10% Tier I+II Capital)",
            "Sec. iv / RBI LEF, Policy p.38",
            f"={cap_t12_ref}",
            Decimal("0.10"),
            "=0",
            f"={prop_app_ref}",
            False,
        ),
        (
            "group_borrower_15",
            "RBI Group Borrower Exposure Limit (15% Tier I+II Capital)",
            "Sec. iv / RBI LEF, Policy p.38",
            f"={cap_t12_ref}",
            Decimal("0.15"),
            f"={grp_allot_ref}",
            f"={prop_app_ref}",
            False,
        ),
        (
            "br_act_30",
            "BR Act Sec. 19(2) Statutory Shareholding Cap (30% Investee Capital)",
            "Sec. 8.6 & Sec. vi, Policy pp.25, 39",
            f"={mcap_upper_ref}",
            Decimal("0.30"),
            existing_holding_cr_formula,
            expected_allot_formula,
            False,
        ),
        (
            "bank_holding_cap",
            (
                "AU Bank SME Post-IPO Shareholding Cap (< 5.0%)"
                if is_sme
                else "AU Bank Mainboard Post-IPO Shareholding Cap (< 1.0%)"
            ),
            "Sec. vii (Other limits, b.3), Policy p.42" if is_sme else "Sec. vi (Other limits, b.3), Policy p.40",
            f"={mcap_upper_ref}",
            Decimal("0.05") if is_sme else Decimal("0.01"),
            existing_holding_cr_formula,
            expected_allot_formula,
            True,  # Strict inequality `<`
        ),
    ]
    if not is_sme:
        limit_defs.append(
            (
                "industry_group_50cr",
                "Industry / Group Allotment Concentration (<= Rs 50 Cr)",
                "Sec. vi (Other limits, b.4), Policy p.40",
                "=50",
                Decimal("1.00"),
                f"={grp_allot_ref}",
                expected_allot_formula,
                False,
            )
        )

    row = 6
    limit_row_map: dict[str, int] = {}
    for l_key, l_name, l_clause, base_f, pct_dec, cur_f, prop_f, strict_lt in limit_defs:
        limit_row_map[l_key] = row
        ws.cell(row, 1, l_name).alignment = ALIGN_LEFT
        ws.cell(row, 1).font = FONT_BOLD
        ws.cell(row, 2, l_clause).alignment = ALIGN_LEFT

        c_base = ws.cell(row, 3, base_f)
        c_base.number_format = FMT_CR
        c_base.alignment = ALIGN_RIGHT

        c_pct = ws.cell(row, 4, pct_dec)
        c_pct.number_format = FMT_PCT
        c_pct.alignment = ALIGN_RIGHT

        c_lim = ws.cell(row, 5, f'=IF(ISNUMBER(C{row}),C{row}*D{row},"UNAVAILABLE")')
        c_lim.number_format = FMT_CR
        c_lim.alignment = ALIGN_RIGHT

        c_cur = ws.cell(row, 6, cur_f)
        c_cur.number_format = FMT_CR
        c_cur.alignment = ALIGN_RIGHT

        c_avail = ws.cell(row, 7, f'=IF(AND(ISNUMBER(E{row}),ISNUMBER(F{row})),E{row}-F{row},"UNAVAILABLE")')
        c_avail.number_format = FMT_CR
        c_avail.alignment = ALIGN_RIGHT

        c_prop = ws.cell(row, 8, f'="{BID_CONFLICT_NOTICE}"' if conflict_blocked else prop_f)
        c_prop.number_format = FMT_CR
        c_prop.alignment = ALIGN_RIGHT

        c_post = ws.cell(row, 9, f'=IF(AND(ISNUMBER(F{row}),ISNUMBER(H{row})),F{row}+H{row},"UNAVAILABLE")')
        c_post.number_format = FMT_CR
        c_post.alignment = ALIGN_RIGHT

        c_rem = ws.cell(row, 10, f'=IF(AND(ISNUMBER(E{row}),ISNUMBER(I{row})),E{row}-I{row},"UNAVAILABLE")')
        c_rem.number_format = FMT_CR
        c_rem.alignment = ALIGN_RIGHT
        c_rem.font = FONT_BOLD

        c_util = ws.cell(row, 11, f'=IF(AND(ISNUMBER(E{row}),ISNUMBER(I{row}),E{row}>0),I{row}/E{row},"N/A")')
        c_util.number_format = FMT_PCT
        c_util.alignment = ALIGN_RIGHT

        cmp_op = ">" if strict_lt else ">="
        c_stat = ws.cell(
            row,
            12,
            f'=IF(NOT(ISNUMBER(J{row})),"MANUAL_REVIEW",IF(J{row}{cmp_op}0,"PASS","FAIL"))',
        )
        c_stat.alignment = ALIGN_CENTER
        c_stat.font = FONT_BOLD

        bg = FILL_WHITE if row % 2 == 0 else FILL_IVORY
        for col_i in range(1, max_col + 1):
            ws.cell(row, col_i).border = BORDER_CELL
            if col_i != 12:
                ws.cell(row, col_i).fill = bg
            else:
                ws.cell(row, col_i).fill = FILL_SLATE
        ws.row_dimensions[row].height = 22
        row += 1

    limit_end_row = row - 1
    _apply_status_conditional_formatting(ws, f"L6:L{limit_end_row}")

    # Section B: QIB Oversubscription Pro-Rata Allotment Sensitivity Table
    row += 1
    _style_section_bar(
        ws,
        row,
        "SECTION B — QIB OVERSUBSCRIPTION PRO-RATA ALLOTMENT SENSITIVITY (LIVE LOT-ROUNDING FORMULAS)",
        max_col,
    )
    row += 1

    # Parameter reference strip (all linked via live `=` formulas)
    p_bid_row = row
    p_price_row = row + 1
    p_lot_row = row + 2
    p_postsh_row = row + 3
    p_existsh_row = row + 4
    p_cap_row = row + 5
    bid_input_ref = f'="{BID_CONFLICT_NOTICE}"' if conflict_blocked else f"={prop_app_ref}"
    bid_price_ref = f'="{BID_CONFLICT_NOTICE}"' if conflict_blocked else f"={price_upper_ref}"

    param_specs = [
        ("Proposed Application Amount (INR Cr)", bid_input_ref, FMT_CR),
        ("Bid / Offer Price Used (Upper Band, INR)", bid_price_ref, FMT_INR),
        ("Bid Lot Size (Shares)", f"={lot_ref}" if lot_ref else '="UNAVAILABLE"', FMT_INT),
        ("Post-Issue Total Equity Shares", f"={post_sh_ref}", FMT_INT),
        ("Existing AU Bank Shareholding (Shares)", f"={au_sh_ref}", FMT_INT),
        (
            "AU Bank Shareholding Cap (< 5% SME / < 1% Mainboard)",
            Decimal("0.05") if is_sme else Decimal("0.01"),
            FMT_PCT,
        ),
    ]
    for p_label, p_val, p_fmt in param_specs:
        ws.merge_cells(f"A{row}:B{row}")
        ws.cell(row, 1, p_label).font = FONT_BOLD
        ws.cell(row, 1).alignment = ALIGN_LEFT
        vc = ws.cell(row, 3, p_val)
        vc.number_format = p_fmt
        vc.alignment = ALIGN_RIGHT
        vc.font = FONT_BOLD
        for col_i in range(1, 4):
            ws.cell(row, col_i).fill = FILL_LAVENDER
            ws.cell(row, col_i).border = BORDER_CELL
        ws.row_dimensions[row].height = 19
        row += 1

    # Optional Bid Simulator reconciliation block on right side of parameter strip
    if bid_sim is not None:
        def _sim_num_or_masked(raw_s: str, *, mask_for_auditor: bool = False) -> Decimal | str:
            if (mask_for_auditor and role == "AUDITOR") or MASKED_PLACEHOLDER in raw_s:
                return MASKED_PLACEHOLDER
            parsed = to_decimal(raw_s)
            return parsed if parsed is not None else Decimal("0")

        sim_r = p_bid_row
        sim_items: list[tuple[str, Decimal | str]] = [
            ("Simulator Eligible", BID_CONFLICT_NOTICE if conflict_blocked else ("YES" if bid_sim.is_deal_eligible else "NO (BLOCKED)")),
            ("Max Compliant Allotment (Cr)", _sim_num_or_masked(bid_sim.max_valid_allotment_cr)),
            (
                "Max Compliant Application (Cr)",
                _sim_num_or_masked(bid_sim.max_valid_application_cr, mask_for_auditor=True),
            ),
            ("5% Stop-Loss Trigger (INR)", _sim_num_or_masked(bid_sim.stop_loss_trigger_price)),
            (
                "Blocking Reasons",
                "\n".join(bid_sim.blocking_reasons) if bid_sim.blocking_reasons else "None",
            ),
        ]
        for s_lbl, s_val in sim_items:
            ws.merge_cells(f"E{sim_r}:G{sim_r}")
            ws.merge_cells(f"H{sim_r}:L{sim_r}")
            ws.cell(sim_r, 5, s_lbl).font = FONT_BOLD
            ws.cell(sim_r, 5).fill = FILL_IVORY
            sc = ws.cell(sim_r, 8, s_val)
            if isinstance(s_val, Decimal):
                sc.number_format = FMT_INR if "INR" in s_lbl else FMT_CR
                sc.alignment = ALIGN_RIGHT
            else:
                sc.alignment = ALIGN_LEFT
            if s_lbl == "Blocking Reasons" and bid_sim.blocking_reasons:
                line_count = sum(1 + len(reason) // 100 for reason in bid_sim.blocking_reasons)
                ws.row_dimensions[sim_r].height = min(390, 18 * line_count)
            sc.fill = FILL_ERROR if (s_lbl == "Simulator Eligible" and not bid_sim.is_deal_eligible) else FILL_WHITE
            sc.font = FONT_ERROR if (s_lbl == "Simulator Eligible" and not bid_sim.is_deal_eligible) else FONT_BODY
            for col_i in range(5, 13):
                ws.cell(sim_r, col_i).border = BORDER_CELL
            sim_r += 1

    row += 1
    _style_table_headers(
        ws,
        row,
        [
            "QIB Oversubscription",
            "Pro-Rata Allotment (Cr)",
            "Lot-Floored Allotted Shares",
            "Lot-Floored Allotment (Cr)",
            "Post-Allotment Bank Holding %",
            "Bank Holding Cap Status",
            "5% Stop-Loss Price (INR)",
            "Max Loss @ 5% Stop-Loss (Cr)",
            "Lots Allotted",
            "Post-Allotment MCap Share (Cr)",
            "Residual Unallotted Bid (Cr)",
            "Scenario Note",
        ],
    )
    row += 1

    sens_start_row = row
    multiples = [1, 10, 25, 50, 75, 100]
    for mult in multiples:
        m_cell = ws.cell(row, 1, mult)
        m_cell.number_format = '0"x"'
        m_cell.alignment = ALIGN_CENTER
        m_cell.font = FONT_BOLD

        # Pro-rata expected allotment (INR Cr)
        b_c = ws.cell(row, 2, f'=IF(AND(ISNUMBER($C${p_bid_row}),A{row}>0),$C${p_bid_row}/A{row},"UNAVAILABLE")')
        b_c.number_format = FMT_CR
        b_c.alignment = ALIGN_RIGHT

        # Exact required live Excel lot-rounding formula:
        # =ROUNDDOWN((Bid/Mult/Price)/LotSize,0)*LotSize (with INR Cr -> INR *10000000)
        c_c = ws.cell(
            row,
            3,
            f'=IF(AND(ISNUMBER($C${p_bid_row}),ISNUMBER($C${p_price_row}),ISNUMBER($C${p_lot_row}),'
            f'$C${p_price_row}>0,$C${p_lot_row}>0,A{row}>0),'
            f'ROUNDDOWN((($C${p_bid_row}*10000000)/A{row}/$C${p_price_row})/$C${p_lot_row},0)*$C${p_lot_row},'
            f'"UNAVAILABLE")',
        )
        c_c.number_format = FMT_INT
        c_c.alignment = ALIGN_RIGHT
        c_c.font = FONT_BOLD

        d_c = ws.cell(
            row,
            4,
            f'=IF(AND(ISNUMBER(C{row}),ISNUMBER($C${p_price_row})),(C{row}*$C${p_price_row})/10000000,"UNAVAILABLE")',
        )
        d_c.number_format = FMT_CR
        d_c.alignment = ALIGN_RIGHT
        d_c.font = FONT_BOLD

        e_c = ws.cell(
            row,
            5,
            f'=IF(AND(ISNUMBER(C{row}),ISNUMBER($C${p_postsh_row}),ISNUMBER($C${p_existsh_row}),$C${p_postsh_row}>0),($C${p_existsh_row}+C{row})/$C${p_postsh_row},"UNAVAILABLE")',
        )
        e_c.number_format = FMT_PCT
        e_c.alignment = ALIGN_RIGHT

        f_c = ws.cell(
            row,
            6,
            f'=IF(NOT(ISNUMBER(E{row})),"MANUAL_REVIEW",IF(E{row}<$C${p_cap_row},"PASS","FAIL"))',
        )
        f_c.alignment = ALIGN_CENTER
        f_c.font = FONT_BOLD

        g_c = ws.cell(row, 7, f'=IF(ISNUMBER($C${p_price_row}),$C${p_price_row}*0.95,"UNAVAILABLE")')
        g_c.number_format = FMT_INR
        g_c.alignment = ALIGN_RIGHT

        h_c = ws.cell(row, 8, f'=IF(ISNUMBER(D{row}),D{row}*0.05,"UNAVAILABLE")')
        h_c.number_format = FMT_CR
        h_c.alignment = ALIGN_RIGHT

        i_c = ws.cell(
            row,
            9,
            f'=IF(AND(ISNUMBER(C{row}),ISNUMBER($C${p_lot_row}),$C${p_lot_row}>0),C{row}/$C${p_lot_row},"UNAVAILABLE")',
        )
        i_c.number_format = FMT_INT
        i_c.alignment = ALIGN_RIGHT

        j_c = ws.cell(
            row,
            10,
            f'=IF(AND(ISNUMBER(E{row}),ISNUMBER({mcap_upper_ref})),E{row}*{mcap_upper_ref},"UNAVAILABLE")',
        )
        j_c.number_format = FMT_CR
        j_c.alignment = ALIGN_RIGHT

        k_c = ws.cell(
            row,
            11,
            f'=IF(AND(ISNUMBER($C${p_bid_row}),ISNUMBER(D{row})),$C${p_bid_row}-D{row},"UNAVAILABLE")',
        )
        k_c.number_format = FMT_CR
        k_c.alignment = ALIGN_RIGHT

        ws.cell(
            row,
            12,
            "Direct / 100% Allotment" if mult == 1 else f"Pro-rata @ {mult}x QIB book",
        ).alignment = ALIGN_LEFT

        bg = FILL_WHITE if row % 2 == 0 else FILL_IVORY
        for col_i in range(1, max_col + 1):
            ws.cell(row, col_i).border = BORDER_CELL
            if col_i != 6:
                ws.cell(row, col_i).fill = bg
            else:
                ws.cell(row, col_i).fill = FILL_SLATE
        ws.row_dimensions[row].height = 20
        row += 1

    sens_end_row = row - 1
    _apply_status_conditional_formatting(ws, f"F{sens_start_row}:F{sens_end_row}")

    _finalize_sheet(ws, freeze_cell="C6")
    return {
        "limit_rows": limit_row_map,
        "sens_start_row": sens_start_row,
        "sens_end_row": sens_end_row,
    }


def _write_policy_sheet(
    ws: Worksheet,
    bundle: DealBundle,
    policy_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Populate `Policy` sheet with every ComplianceTestRecord & live COUNTIF status KPIs."""
    max_col = 15
    seg_cfg = policy_cfg.get("segments", {}).get(bundle.deal.segment, {})
    approval = seg_cfg.get("approval_authority", "IPO Committee -> CFO")
    subtitle = (
        f"Policy Version: {bundle.deal.policy_version} | Segment: {bundle.deal.segment} | "
        f"Approval Authority: {approval}"
    )
    _style_banner(ws, "AU BANK INVESTMENT POLICY COMPLIANCE MATRIX (4-STATE VERDICT)", subtitle, max_col)

    # KPI summary strip (Row 4) — live COUNTIF formulas over compliance table (Rows 7..end)
    start_row = 7
    end_row = max(start_row, start_row + len(bundle.compliance_tests) - 1)

    kpi_items = [
        (1, "PASS", f'=COUNTIF(M{start_row}:M{end_row},"PASS")', FILL_PASS, FONT_PASS),
        (3, "FAIL", f'=COUNTIF(M{start_row}:M{end_row},"FAIL")', FILL_ERROR, FONT_ERROR),
        (5, "CONDITIONAL", f'=COUNTIF(M{start_row}:M{end_row},"CONDITIONAL")', FILL_CONDITIONAL, FONT_CONDITIONAL),
        (7, "MANUAL_REVIEW", f'=COUNTIF(M{start_row}:M{end_row},"MANUAL_REVIEW")', FILL_MANUAL, FONT_MANUAL),
        (9, "TOTAL RULES", f"=COUNTA(A{start_row}:A{end_row})" if bundle.compliance_tests else "=0", FILL_LAVENDER, FONT_BOLD),
    ]
    for col_idx, lbl, formula_str, fill_obj, font_obj in kpi_items:
        lc = ws.cell(4, col_idx, lbl)
        lc.font = FONT_BOLD
        lc.fill = FILL_IVORY
        lc.alignment = ALIGN_CENTER
        lc.border = BORDER_CELL

        vc = ws.cell(4, col_idx + 1, formula_str)
        vc.font = font_obj
        vc.fill = fill_obj
        vc.alignment = ALIGN_CENTER
        vc.number_format = FMT_INT
        vc.border = BORDER_CELL
    ws.row_dimensions[4].height = 22

    headers = [
        "Rule Key",
        "Rule Name",
        "Policy Clause Reference",
        "Policy Version",
        "Operator",
        "Threshold",
        "Actual Value",
        "Limit Amount (Cr)",
        "Current Utilization (Cr)",
        "Proposed Addition (Cr)",
        "Post-Bid Utilization (Cr)",
        "Remaining Headroom (Cr)",
        "Status",
        "Auto-Blocked Reason",
        "Reviewer Note",
    ]
    _style_table_headers(ws, 6, headers)

    if not bundle.compliance_tests:
        ws.merge_cells(f"A{start_row}:O{start_row}")
        c_empty = ws.cell(start_row, 1, "No compliance tests recorded for this revision.")
        c_empty.alignment = ALIGN_CENTER
        c_empty.fill = FILL_SLATE
        c_empty.font = FONT_MUTED
    else:
        row = start_row
        for test in bundle.compliance_tests:
            ws.cell(row, 1, test.rule_key).alignment = ALIGN_LEFT
            ws.cell(row, 2, test.rule_name).alignment = ALIGN_LEFT
            ws.cell(row, 2).font = FONT_BOLD
            ws.cell(row, 3, test.policy_clause).alignment = ALIGN_LEFT
            ws.cell(row, 4, test.policy_version).alignment = ALIGN_CENTER
            ws.cell(row, 5, test.operator).alignment = ALIGN_CENTER
            ws.cell(row, 6, test.threshold).alignment = ALIGN_CENTER

            for col_i, raw_v in [
                (7, test.actual_value),
                (8, test.limit_amount),
                (9, test.current_utilisation),
                (10, test.proposed_addition),
                (11, test.post_bid_utilisation),
                (12, test.headroom),
            ]:
                cell_v = ws.cell(row, col_i)
                if raw_v is None or raw_v == "":
                    cell_v.value = UNAVAILABLE_LABEL if col_i == 7 else "—"
                    cell_v.alignment = ALIGN_CENTER
                else:
                    dec_v = to_decimal(raw_v)
                    if dec_v is not None and str(raw_v).strip().lstrip("-").replace(".", "", 1).isdigit():
                        cell_v.value = dec_v
                        cell_v.number_format = FMT_CR
                        cell_v.alignment = ALIGN_RIGHT
                    else:
                        cell_v.value = raw_v
                        cell_v.alignment = ALIGN_RIGHT if dec_v is not None else ALIGN_CENTER

            st_cell = ws.cell(row, 13, test.status)
            st_cell.alignment = ALIGN_CENTER
            ws.cell(row, 14, test.auto_blocked_reason or "").alignment = ALIGN_LEFT
            ws.cell(row, 15, test.reviewer_note or "").alignment = ALIGN_LEFT

            bg = FILL_WHITE if row % 2 == 0 else FILL_IVORY
            for c in range(1, max_col + 1):
                ws.cell(row, c).border = BORDER_CELL
                if c != 13:
                    ws.cell(row, c).fill = bg
                    if c != 2:
                        ws.cell(row, c).font = FONT_BODY
            _apply_status_style(st_cell, test.status)
            ws.row_dimensions[row].height = 22
            row += 1

    _finalize_sheet(ws, freeze_cell="C7")
    return {
        "pass_kpi_ref": "Policy!B4",
        "fail_kpi_ref": "Policy!D4",
        "cond_kpi_ref": "Policy!F4",
        "manual_kpi_ref": "Policy!H4",
        "total_kpi_ref": "Policy!J4",
    }


def _write_exceptions_sheet(ws: Worksheet, bundle: DealBundle) -> dict[str, Any]:
    """Populate `Exceptions` sheet covering all exception categories & live KPI counters."""
    max_col = 12
    subtitle = (
        f"{bundle.deal.issuer_name} | Rev v{bundle.deal.active_revision} | "
        "No Silent Conflict Resolution: Human reviewer selection + mandatory rationale required"
    )
    _style_banner(ws, "EXCEPTION & CONFLICT RESOLUTION REGISTER (ALL CATEGORIES)", subtitle, max_col)

    start_row = 7
    end_row = max(start_row, start_row + len(bundle.exceptions) - 1)
    has_exc = len(bundle.exceptions) > 0

    kpis = [
        (1, "Total Exceptions", f"=COUNTA(A{start_row}:A{end_row})" if has_exc else "=0", FILL_LAVENDER, FONT_BOLD),
        (3, "OPEN", f'=COUNTIF(F{start_row}:F{end_row},"OPEN")' if has_exc else "=0", FILL_ERROR, FONT_ERROR),
        (5, "RESOLVED", f'=COUNTIF(F{start_row}:F{end_row},"RESOLVED")' if has_exc else "=0", FILL_PASS, FONT_PASS),
        (7, "ACKNOWLEDGED", f'=COUNTIF(F{start_row}:F{end_row},"ACKNOWLEDGED")' if has_exc else "=0", FILL_CONDITIONAL, FONT_CONDITIONAL),
        (
            9,
            "CRITICAL / HIGH OPEN",
            (
                f'=COUNTIFS(F{start_row}:F{end_row},"OPEN",C{start_row}:C{end_row},"CRITICAL")'
                f'+COUNTIFS(F{start_row}:F{end_row},"OPEN",C{start_row}:C{end_row},"HIGH")'
                if has_exc
                else "=0"
            ),
            FILL_ERROR,
            FONT_ERROR,
        ),
    ]
    for col_i, lbl, f_str, fill_obj, font_obj in kpis:
        lc = ws.cell(4, col_i, lbl)
        lc.font = FONT_BOLD
        lc.fill = FILL_IVORY
        lc.alignment = ALIGN_CENTER
        lc.border = BORDER_CELL
        vc = ws.cell(4, col_i + 1, f_str)
        vc.font = font_obj
        vc.fill = fill_obj
        vc.alignment = ALIGN_CENTER
        vc.number_format = FMT_INT
        vc.border = BORDER_CELL
    ws.row_dimensions[4].height = 22

    headers = [
        "Exception ID",
        "Category",
        "Severity",
        "Target Key",
        "Summary",
        "Status",
        "Candidates (Source Hierarchy)",
        "Selected Value",
        "Selected Source",
        "Resolved By",
        "Resolution Rationale",
        "Resolved At (UTC)",
    ]
    _style_table_headers(ws, 6, headers)

    if not has_exc:
        ws.merge_cells(f"A{start_row}:L{start_row}")
        c_none = ws.cell(start_row, 1, f"No exceptions logged for Revision v{bundle.deal.active_revision}.")
        c_none.alignment = ALIGN_CENTER
        c_none.fill = FILL_PASS
        c_none.font = FONT_PASS
    else:
        row = start_row
        for exc in bundle.exceptions:
            cand_lines = []
            for cand in exc.candidates:
                src = cand.get("file") or cand.get("file_name") or cand.get("source") or "Doc"
                pg = cand.get("page") or cand.get("page_number")
                tier = cand.get("source_tier")
                val = cand.get("value")
                loc = f"{src} p.{pg}" if pg is not None else str(src)
                t_pfx = f"T{tier} " if tier is not None else ""
                cand_lines.append(f"{t_pfx}[{loc}] = {val}")

            ws.cell(row, 1, exc.exception_id).alignment = ALIGN_LEFT
            ws.cell(row, 2, exc.category).alignment = ALIGN_CENTER
            sev_cell = ws.cell(row, 3, exc.severity)
            sev_cell.alignment = ALIGN_CENTER
            ws.cell(row, 4, exc.target_key).alignment = ALIGN_LEFT
            ws.cell(row, 5, exc.summary).alignment = ALIGN_LEFT
            st_cell = ws.cell(row, 6, exc.status)
            st_cell.alignment = ALIGN_CENTER
            ws.cell(row, 7, "\n".join(cand_lines) if cand_lines else "—").alignment = ALIGN_LEFT
            ws.cell(row, 8, exc.selected_value or "—").alignment = ALIGN_CENTER
            ws.cell(row, 9, exc.selected_source or "—").alignment = ALIGN_LEFT
            ws.cell(row, 10, exc.resolved_by or "—").alignment = ALIGN_CENTER
            ws.cell(row, 11, exc.resolution_rationale or "—").alignment = ALIGN_LEFT
            ws.cell(row, 12, exc.resolved_at.isoformat() if exc.resolved_at else "—").alignment = ALIGN_CENTER

            bg = FILL_WHITE if row % 2 == 0 else FILL_IVORY
            for c in range(1, max_col + 1):
                ws.cell(row, c).border = BORDER_CELL
                if c not in {3, 6}:
                    ws.cell(row, c).fill = bg
                    ws.cell(row, c).font = FONT_BODY
            _apply_status_style(sev_cell, exc.severity)
            _apply_status_style(st_cell, exc.status if exc.status != "OPEN" else "FAIL")
            ws.row_dimensions[row].height = max(22, 16 * max(1, len(cand_lines)))
            row += 1

    _finalize_sheet(ws, freeze_cell="D7")
    return {
        "total_exc_ref": "Exceptions!B4",
        "open_exc_ref": "Exceptions!D4",
        "resolved_exc_ref": "Exceptions!F4",
        "crit_open_ref": "Exceptions!J4",
    }


def _write_lineage_sheet(
    ws: Worksheet,
    bundle: DealBundle,
    input_meta: dict[str, Any],
    role: UserRole,
) -> None:
    """Populate `Lineage` sheet with revision metadata, SHA-256 doc inventory & field citations."""
    max_col = 13
    subtitle = (
        f"Immutable Source Traceability | Deal: {bundle.deal.deal_id} | "
        f"Rev v{bundle.deal.active_revision} | Role: {role}"
    )
    _style_banner(ws, "SOURCE TRACEABILITY LEDGER, SHA-256 DOCUMENT INVENTORY & REVISION METADATA", subtitle, max_col)

    _style_section_bar(ws, 4, "SECTION A — REVISION & EXPORT GOVERNANCE METADATA", max_col)
    first_f = input_meta["first_field_row"]
    last_f = input_meta["last_field_row"]
    doc_start = 14
    doc_end = max(doc_start, doc_start + len(bundle.documents) - 1)

    meta_pairs = [
        ("Deal ID", bundle.deal.deal_id, "Active Revision", f"v{bundle.deal.active_revision}"),
        ("Issuer Name", bundle.deal.issuer_name, "Segment / Structure", f"{bundle.deal.segment} · {bundle.deal.offer_structure}"),
        ("Policy Version", bundle.deal.policy_version, "Export Role", role),
        (
            "Synthetic Flag",
            "SYNTHETIC DEMO DATA" if bundle.deal.is_synthetic else "STANDARD DEAL DATA",
            "Exported At (UTC)",
            datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        ),
        (
            "Ingested Documents",
            f"=COUNTA(A{doc_start}:A{doc_end})" if bundle.documents else "=0",
            "Active Extracted Fields",
            f'=COUNTIF(Inputs!S{first_f}:S{last_f},"YES")' if bundle.fields else "=0",
        ),
        (
            "Audit Events Logged",
            len(bundle.audit_events),
            "Cited Input Fields",
            f'=COUNTIF(Inputs!M{first_f}:M{last_f},"<>")' if bundle.fields else "=0",
        ),
    ]
    r = 5
    for k1, v1, k2, v2 in meta_pairs:
        ws.cell(r, 1, k1).font = FONT_BOLD
        ws.cell(r, 1).fill = FILL_IVORY
        ws.merge_cells(f"B{r}:E{r}")
        ws.cell(r, 2, v1).font = FONT_BODY
        ws.cell(r, 6, k2).font = FONT_BOLD
        ws.cell(r, 6).fill = FILL_IVORY
        ws.merge_cells(f"G{r}:M{r}")
        ws.cell(r, 7, v2).font = FONT_BODY
        for c in range(1, max_col + 1):
            ws.cell(r, c).border = BORDER_CELL
        ws.row_dimensions[r].height = 19
        r += 1

    # Section B: Document Inventory (Row 12 section bar, Row 13 header, Row 14+ data)
    _style_section_bar(ws, 12, "SECTION B — IMMUTABLE DOCUMENT INVENTORY (SHA-256 INTEGRITY)", max_col)
    _style_table_headers(
        ws,
        13,
        [
            "Doc ID",
            "File Name",
            "Doc Type",
            "Source Tier",
            "Language",
            "Version / Date",
            "Retrieved At (UTC)",
            "Source Owner",
            "Confidentiality",
            "Pages",
            "Scanned OCR",
            "Stale Flag",
            "SHA-256 Checksum",
        ],
    )
    row = doc_start
    if not bundle.documents:
        ws.merge_cells(f"A{row}:M{row}")
        ws.cell(row, 1, "No documents registered.").alignment = ALIGN_CENTER
        row += 1
    else:
        for doc in bundle.documents:
            ws.cell(row, 1, doc.doc_id).alignment = ALIGN_LEFT
            ws.cell(row, 2, doc.file_name).alignment = ALIGN_LEFT
            ws.cell(row, 2).font = FONT_BOLD
            ws.cell(row, 3, doc.doc_type).alignment = ALIGN_CENTER
            ws.cell(row, 4, f"Tier {doc.source_tier}").alignment = ALIGN_CENTER
            ws.cell(row, 5, doc.language.upper()).alignment = ALIGN_CENTER
            ws.cell(row, 6, doc.version_or_date).alignment = ALIGN_CENTER
            ws.cell(row, 7, doc.retrieved_at.isoformat() if doc.retrieved_at else "—").alignment = ALIGN_CENTER
            ws.cell(row, 8, doc.source_owner).alignment = ALIGN_LEFT
            ws.cell(row, 9, doc.confidentiality).alignment = ALIGN_CENTER
            ws.cell(row, 10, doc.page_count).alignment = ALIGN_RIGHT
            ws.cell(row, 11, "YES" if doc.is_scanned else "NO").alignment = ALIGN_CENTER
            ws.cell(row, 12, "STALE" if doc.is_stale else "FRESH").alignment = ALIGN_CENTER
            ws.cell(row, 13, doc.sha256).alignment = ALIGN_LEFT

            bg = FILL_WHITE if row % 2 == 0 else FILL_IVORY
            for c in range(1, max_col + 1):
                ws.cell(row, c).border = BORDER_CELL
                ws.cell(row, c).fill = bg
                if c != 2:
                    ws.cell(row, c).font = FONT_BODY
            if doc.is_stale:
                ws.cell(row, 12).fill = FILL_CONDITIONAL
                ws.cell(row, 12).font = FONT_CONDITIONAL
            ws.row_dimensions[row].height = 20
            row += 1

    # Section C: Field-to-Document-to-Page Traceability Ledger
    row += 1
    _style_section_bar(ws, row, "SECTION C — FIELD-TO-DOCUMENT-TO-PAGE TRACEABILITY LEDGER", max_col)
    row += 1
    _style_table_headers(
        ws,
        row,
        [
            "Field ID",
            "Field Key",
            "Field Name",
            "Period",
            "Active Value",
            "Inline Citation",
            "Doc ID",
            "File Name",
            "Page",
            "Section",
            "OCR Engine",
            "Status",
            "Verbatim Excerpt",
        ],
    )
    row += 1
    doc_conf = get_doc_confidentiality_map(bundle)
    for fld in bundle.fields:
        restricted = is_field_restricted(fld, doc_conf)
        masked = restricted and role != "REVIEWER"
        val_display = (
            MASKED_PLACEHOLDER
            if (restricted and role == "AUDITOR")
            else (fld.value if fld.value is not None else UNAVAILABLE_LABEL)
        )
        ws.cell(row, 1, fld.field_id).alignment = ALIGN_LEFT
        ws.cell(row, 2, fld.field_key).alignment = ALIGN_LEFT
        ws.cell(row, 3, fld.field_name).alignment = ALIGN_LEFT
        ws.cell(row, 4, fld.period).alignment = ALIGN_CENTER
        ws.cell(row, 5, val_display).alignment = ALIGN_RIGHT
        ws.cell(row, 6, format_citation(fld.citation)).alignment = ALIGN_LEFT
        ws.cell(row, 7, fld.citation.doc_id).alignment = ALIGN_LEFT
        ws.cell(row, 8, fld.citation.file_name).alignment = ALIGN_LEFT
        ws.cell(row, 9, fld.citation.page_number if fld.citation.page_number is not None else "N/A").alignment = ALIGN_CENTER
        ws.cell(row, 10, fld.citation.section or "").alignment = ALIGN_LEFT
        ws.cell(row, 11, fld.citation.ocr_engine or "digital").alignment = ALIGN_CENTER
        st_c = ws.cell(row, 12, fld.validation_status)
        st_c.alignment = ALIGN_CENTER
        ws.cell(row, 13, MASKED_PLACEHOLDER if masked else (fld.citation.excerpt or "")).alignment = ALIGN_LEFT

        bg = FILL_WHITE if row % 2 == 0 else FILL_IVORY
        for c in range(1, max_col + 1):
            ws.cell(row, c).border = BORDER_CELL
            if c != 12:
                ws.cell(row, c).fill = bg
                ws.cell(row, c).font = FONT_BODY
        _apply_status_style(st_c, fld.validation_status)
        ws.row_dimensions[row].height = 20
        row += 1

    _finalize_sheet(ws, freeze_cell="C5")


def _write_summary_sheet(
    ws: Worksheet,
    bundle: DealBundle,
    input_meta: dict[str, Any],
    fin_meta: dict[str, Any],
    val_meta: dict[str, Any],
    anchor_meta: dict[str, Any],
    limits_meta: dict[str, Any],
    policy_meta: dict[str, Any],
    exc_meta: dict[str, Any],
    role: UserRole,
) -> None:
    """Populate `Summary` executive dashboard referencing live cells across all 8 downstream tabs."""
    max_col = 8
    _style_banner(
        ws,
        f"AURIC · IPO INVESTMENT WORKING SUMMARY — {bundle.deal.issuer_name.upper()}",
        "DECISION-SUPPORT ONLY — HUMAN INVESTMENT COMMITTEE APPROVAL REQUIRED · AURIC NEVER MAKES OR EXECUTES DECISIONS",
        max_col,
    )

    row = 3
    if bundle.deal.is_synthetic:
        ws.merge_cells(f"A{row}:H{row}")
        s_cell = ws.cell(row, 1, "SYNTHETIC DEMO DATA — FOR VALIDATION & TESTING ONLY (NOT OFFICIAL AU BANK OR ISSUER PACK)")
        s_cell.font = FONT_CONDITIONAL
        s_cell.fill = FILL_CONDITIONAL
        s_cell.alignment = ALIGN_CENTER
        ws.row_dimensions[row].height = 20
        row += 1

    gmp_fld = has_gmp_data(bundle)
    if gmp_fld is not None:
        ws.merge_cells(f"A{row}:H{row}")
        g_cell = ws.cell(
            row,
            1,
            f"GMP NON-RELIANCE CAVEAT: Unregulated GMP ({gmp_fld.raw_value or gmp_fld.value} {format_citation(gmp_fld.citation)}) "
            "is NOT an approved AU Bank source and is excluded from valuation and policy eligibility.",
        )
        g_cell.font = FONT_CONDITIONAL
        g_cell.fill = FILL_CONDITIONAL
        g_cell.alignment = ALIGN_LEFT
        ws.row_dimensions[row].height = 22
        row += 1

    row += 1
    _style_section_bar(ws, row, "SECTION 1 — EXECUTIVE KPI SNAPSHOT (LIVE CROSS-SHEET EXCEL FORMULAS)", max_col)
    row += 1
    _style_table_headers(ws, row, ["KPI Metric", "Value", "Unit / Context", "Cross-Sheet Reference", "Compliance / Risk KPI", "Value", "Unit / Context", "Cross-Sheet Reference"])
    row += 1

    v_rows = val_meta["rows"]
    l_rows = limits_meta["limit_rows"]
    key_refs = input_meta["key_refs"]
    latest_fin = fin_meta.get("latest_cells", {})

    kpi_pairs = [
        (
            "Net Offer Size (Upper Band)",
            f"=Valuation!D{v_rows['offer_size_net']}",
            FMT_CR,
            "INR Cr",
            f"Valuation!D{v_rows['offer_size_net']}",
            "Policy Rules — PASS",
            f"={policy_meta['pass_kpi_ref']}",
            FMT_INT,
            "Count",
            policy_meta["pass_kpi_ref"],
        ),
        (
            "Post-Issue Market Cap (Upper)",
            f"=Valuation!D{v_rows['post_issue_mcap']}",
            FMT_CR,
            "INR Cr",
            f"Valuation!D{v_rows['post_issue_mcap']}",
            "Policy Rules — FAIL",
            f"={policy_meta['fail_kpi_ref']}",
            FMT_INT,
            "Count",
            policy_meta["fail_kpi_ref"],
        ),
        (
            "Post-Issue P/E Multiple (Upper)",
            f"=Valuation!D{v_rows['pe_multiple']}",
            FMT_MULT,
            "x",
            f"Valuation!D{v_rows['pe_multiple']}",
            "Policy Rules — CONDITIONAL",
            f"={policy_meta['cond_kpi_ref']}",
            FMT_INT,
            "Count",
            policy_meta["cond_kpi_ref"],
        ),
        (
            "EV / EBITDA Multiple (Upper)",
            f"=Valuation!D{v_rows['ev_ebitda']}",
            FMT_MULT,
            "x",
            f"Valuation!D{v_rows['ev_ebitda']}",
            "Policy Rules — MANUAL_REVIEW",
            f"={policy_meta['manual_kpi_ref']}",
            FMT_INT,
            "Count",
            policy_meta["manual_kpi_ref"],
        ),
        (
            "5% Stop-Loss Trigger (Upper)",
            f"=Valuation!D{v_rows['stop_loss_trigger']}",
            FMT_INR,
            "INR / share",
            f"Valuation!D{v_rows['stop_loss_trigger']}",
            "Open Exceptions",
            f"={exc_meta['open_exc_ref']}",
            FMT_INT,
            "Count",
            exc_meta["open_exc_ref"],
        ),
        (
            f"Latest Full-FY PAT ({latest_fin.get('period', 'FY0')})",
            f"={latest_fin['pat']}" if "pat" in latest_fin else f'="{UNAVAILABLE_LABEL}"',
            FMT_CR,
            "INR Cr",
            latest_fin.get("pat", "N/A"),
            "Total CME Remaining Headroom",
            f"=Limits!J{l_rows['cme_total_40']}",
            FMT_CR,
            "INR Cr",
            f"Limits!J{l_rows['cme_total_40']}",
        ),
        (
            "Anchor Book Total",
            f"={anchor_meta['total_cr_ref']}" if anchor_meta.get("has_anchor") else f'="{NOT_APPLICABLE_LABEL}"',
            FMT_CR,
            "INR Cr" if anchor_meta.get("has_anchor") else "N/A",
            anchor_meta.get("total_cr_ref", "Anchor!A4"),
            "Internal IPO Limit Remaining",
            f"=Limits!J{l_rows['internal_segment_total']}",
            FMT_CR,
            "INR Cr",
            f"Limits!J{l_rows['internal_segment_total']}",
        ),
    ]

    for l_lbl, l_f, l_fmt, l_unit, l_ref, r_lbl, r_f, r_fmt, r_unit, r_ref in kpi_pairs:
        ws.cell(row, 1, l_lbl).font = FONT_BOLD
        ws.cell(row, 1).alignment = ALIGN_LEFT
        lv = ws.cell(row, 2, l_f)
        lv.number_format = l_fmt
        lv.alignment = ALIGN_RIGHT
        lv.font = FONT_BOLD
        ws.cell(row, 3, l_unit).alignment = ALIGN_CENTER
        ws.cell(row, 4, l_ref).alignment = ALIGN_CENTER
        ws.cell(row, 4).font = FONT_MUTED

        ws.cell(row, 5, r_lbl).font = FONT_BOLD
        ws.cell(row, 5).alignment = ALIGN_LEFT
        rv = ws.cell(row, 6, r_f)
        rv.number_format = r_fmt
        rv.alignment = ALIGN_RIGHT
        rv.font = FONT_BOLD
        ws.cell(row, 7, r_unit).alignment = ALIGN_CENTER
        ws.cell(row, 8, r_ref).alignment = ALIGN_CENTER
        ws.cell(row, 8).font = FONT_MUTED

        bg = FILL_WHITE if row % 2 == 0 else FILL_IVORY
        for c in range(1, max_col + 1):
            ws.cell(row, c).border = BORDER_CELL
            ws.cell(row, c).fill = bg
        lv.fill = FILL_EXTRACTED
        rv.fill = FILL_LAVENDER
        ws.row_dimensions[row].height = 22
        row += 1

    # Section 2: Issuer & Offer Profile
    row += 1
    _style_section_bar(ws, row, "SECTION 2 — ISSUER & OFFER PROFILE", max_col)
    row += 1

    def _fval_or_formula(canonical: str) -> Any:
        if canonical in key_refs:
            return f"={key_refs[canonical]}"
        fld = resolve_field(bundle, canonical)
        if fld is not None and fld.value is not None:
            return fld.value
        return UNAVAILABLE_LABEL

    structure_label = (
        "100% OFS — Zero Fresh Issue Proceeds"
        if bundle.deal.offer_structure == "OFS_ONLY"
        else bundle.deal.offer_structure.replace("_", " ")
    )
    profile_rows = [
        ("Issuer Name", bundle.deal.issuer_name, "Symbol / Ticker", bundle.deal.symbol or UNAVAILABLE_LABEL),
        ("IPO Segment", bundle.deal.segment, "Offer Structure", structure_label),
        ("Price Band — Lower (INR)", f"=Valuation!C{v_rows['offer_price']}", "Price Band — Upper (INR)", f"=Valuation!D{v_rows['offer_price']}"),
        ("Face Value (INR)", _fval_or_formula("face_value"), "Bid Lot Size (Shares)", _fval_or_formula("lot_size")),
        ("Issue Open Date", _fval_or_formula("issue_open_date"), "Issue Close Date", _fval_or_formula("issue_close_date")),
        ("Allotment Date", _fval_or_formula("allotment_date"), "Expected Listing Date", _fval_or_formula("listing_date")),
        ("Credit Rating", _fval_or_formula("credit_rating"), "Listing Exchanges", _fval_or_formula("listing_exchanges")),
        ("Lead Managers (BRLM)", _fval_or_formula("brlm"), "Registrar", _fval_or_formula("registrar")),
        ("Policy Version", bundle.deal.policy_version, "Revision / Export Role", f"v{bundle.deal.active_revision} ({role})"),
    ]
    if bundle.deal.segment == "SME":
        profile_rows.append(
            ("SME Market Maker", _fval_or_formula("market_maker"), "LM Track Record", _fval_or_formula("lm_track_record"))
        )

    for k1, v1, k2, v2 in profile_rows:
        ws.cell(row, 1, k1).font = FONT_BOLD
        ws.cell(row, 1).fill = FILL_IVORY
        ws.merge_cells(f"B{row}:D{row}")
        ws.cell(row, 2, v1).font = FONT_BODY
        ws.cell(row, 2).alignment = ALIGN_LEFT
        ws.cell(row, 5, k2).font = FONT_BOLD
        ws.cell(row, 5).fill = FILL_IVORY
        ws.merge_cells(f"F{row}:H{row}")
        ws.cell(row, 6, v2).font = FONT_BODY
        ws.cell(row, 6).alignment = ALIGN_LEFT
        for c in range(1, max_col + 1):
            ws.cell(row, c).border = BORDER_CELL
        ws.row_dimensions[row].height = 20
        row += 1

    # Governance Sign-off Reminder Footer
    row += 1
    ws.merge_cells(f"A{row}:H{row}")
    foot = ws.cell(
        row,
        1,
        "HUMAN-ONLY IC APPROVAL MANDATE: Review open exceptions on `Exceptions`, verify source citations on `Inputs` & `Lineage`, "
        "and record final `Bid / Do Not Bid / Defer` authorization on the signed Investment Committee Note.",
    )
    foot.font = FONT_SUBBANNER
    foot.fill = FILL_PLUM
    foot.alignment = ALIGN_CENTER
    ws.row_dimensions[row].height = 24

    _finalize_sheet(ws, freeze_cell="A4")


def export_ipo_working_xlsx(
    bundle: DealBundle,
    out_path: Path,
    bid_sim: BidSimulationResult | None = None,
    role: UserRole = "REVIEWER",
) -> Path:
    """Export a 9-sheet banking-grade IPO Working Excel workbook (.xlsx) with live formulas."""
    safe_bundle = mask_bundle_for_role(bundle, role)
    policy_cfg = load_policy_config()

    wb = openpyxl.Workbook()
    # Create all 9 required tabs in canonical order
    first_ws = wb.active
    first_ws.title = SHEET_NAMES[0]
    for name in SHEET_NAMES[1:]:
        wb.create_sheet(title=name)

    # Populate downstream sheets first so exact cell coordinates exist for cross-sheet formulas
    input_meta = _write_inputs_sheet(wb["Inputs"], safe_bundle, policy_cfg, bid_sim, role)
    fin_meta = _write_financials_sheet(wb["Financials"], safe_bundle, input_meta)
    val_meta = _write_valuation_sheet(wb["Valuation"], safe_bundle, input_meta, fin_meta)
    anchor_meta = _write_anchor_sheet(wb["Anchor"], safe_bundle)
    limits_meta = _write_limits_sheet(wb["Limits"], safe_bundle, input_meta, val_meta, bid_sim, role)
    policy_meta = _write_policy_sheet(wb["Policy"], safe_bundle, policy_cfg)
    exc_meta = _write_exceptions_sheet(wb["Exceptions"], safe_bundle)
    _write_lineage_sheet(wb["Lineage"], safe_bundle, input_meta, role)
    _write_summary_sheet(
        wb["Summary"],
        safe_bundle,
        input_meta,
        fin_meta,
        val_meta,
        anchor_meta,
        limits_meta,
        policy_meta,
        exc_meta,
        role,
    )

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _sanitize_workbook_xml_strings(wb)
    wb.save(out_path)
    return out_path


_XML_ILLEGAL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _sanitize_workbook_xml_strings(wb: openpyxl.Workbook) -> None:
    """Strip XML 1.0 illegal control chars from raw PDF/OCR excerpts before openpyxl XML serialization."""
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and _XML_ILLEGAL_RE.search(cell.value):
                    cell.value = _XML_ILLEGAL_RE.sub(" ", cell.value)
                if cell.comment is not None and isinstance(cell.comment.text, str) and _XML_ILLEGAL_RE.search(cell.comment.text):
                    cell.comment = Comment(
                        _XML_ILLEGAL_RE.sub(" ", cell.comment.text),
                        cell.comment.author,
                        height=cell.comment.height,
                        width=cell.comment.width,
                    )


def _parse_sheet_cell(ref: str) -> tuple[str, str]:
    sheet_part, cell_part = ref.split("!", 1)
    return sheet_part.strip().strip("'"), cell_part.strip().replace("$", "")


def verify_xlsx_with_libreoffice(
    xlsx_path: Path,
    expected_values: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Verify `.xlsx` formulas via headless LibreOffice recalculation when `soffice` is present.

    Always inspects formulas statically for `#REF!` / error literals and counts all live `=`
    formulas. When `soffice` is available on PATH or standard install locations, runs headless
    recalculation, verifies zero Excel evaluation errors across all sheets, and reconciles
    `expected_values` cell-by-cell within `Decimal("0.01")` tolerance.
    """
    xlsx_path = Path(xlsx_path)
    wb_formulas = openpyxl.load_workbook(xlsx_path, data_only=False)
    formula_count = 0
    static_errors: list[str] = []

    exact_err_tokens = frozenset(t for t in EXCEL_ERROR_TOKENS if t != "Err:")
    for sheet_name in wb_formulas.sheetnames:
        ws = wb_formulas[sheet_name]
        for row in ws.iter_rows():
            for cell in row:
                val = cell.value
                if isinstance(val, str):
                    if val.startswith("="):
                        formula_count += 1
                        for tok in EXCEL_ERROR_TOKENS:
                            if tok in val:
                                static_errors.append(f"{sheet_name}!{cell.coordinate}: {val}")
                    elif (
                        cell.data_type == "e"
                        or val.strip() in exact_err_tokens
                        or val.strip().startswith("Err:")
                    ):
                        static_errors.append(f"{sheet_name}!{cell.coordinate}: {val}")
    wb_formulas.close()

    soffice = locate_soffice()
    if soffice is None:
        return {
            "verified": False,
            "libreoffice_available": False,
            "formula_count": formula_count,
            "errors": static_errors,
            "mismatches": [],
        }

    errors = list(static_errors)
    mismatches: list[dict[str, Any]] = []
    tolerance = Decimal("0.01")

    with tempfile.TemporaryDirectory(prefix="auric_lo_") as tmp_str:
        tmp_dir = Path(tmp_str)
        profile_dir = tmp_dir / "lo_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        out_dir = tmp_dir / "out"
        out_dir.mkdir(parents=True, exist_ok=True)

        profile_uri = profile_dir.resolve().as_uri()
        cmd = [
            str(soffice),
            f"-env:UserInstallation={profile_uri}",
            "--headless",
            "--convert-to",
            "xlsx",
            "--outdir",
            str(out_dir),
            str(xlsx_path.resolve()),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        recalc_path = out_dir / xlsx_path.name
        if proc.returncode != 0 or not recalc_path.exists():
            errors.append(f"LibreOffice conversion failed (rc={proc.returncode}): {proc.stderr.strip()}")
            return {
                "verified": False,
                "libreoffice_available": True,
                "formula_count": formula_count,
                "errors": errors,
                "mismatches": mismatches,
            }

        wb_eval = openpyxl.load_workbook(recalc_path, data_only=True)
        for sheet_name in wb_eval.sheetnames:
            ws = wb_eval[sheet_name]
            for row in ws.iter_rows():
                for cell in row:
                    val = cell.value
                    if isinstance(val, str):
                        stripped = val.strip()
                        if (
                            cell.data_type == "e"
                            or stripped in exact_err_tokens
                            or stripped.startswith("Err:")
                        ):
                            errors.append(f"{sheet_name}!{cell.coordinate}: {val}")

        if expected_values:
            for ref, exp_str in expected_values.items():
                try:
                    s_name, coord = _parse_sheet_cell(ref)
                    actual_val = wb_eval[s_name][coord].value
                except (KeyError, ValueError) as exc:
                    mismatches.append({"cell": ref, "expected": exp_str, "actual": f"ERROR: {exc}"})
                    continue

                exp_dec = to_decimal(exp_str)
                act_dec = to_decimal(actual_val)
                if exp_dec is not None and act_dec is not None:
                    if abs(act_dec - exp_dec) > tolerance:
                        mismatches.append(
                            {
                                "cell": ref,
                                "expected": str(exp_dec),
                                "actual": str(act_dec),
                                "diff": str(abs(act_dec - exp_dec)),
                            }
                        )
                elif str(actual_val).strip() != str(exp_str).strip():
                    mismatches.append(
                        {"cell": ref, "expected": exp_str, "actual": str(actual_val)}
                    )
        wb_eval.close()

    # Deduplicate error list while preserving order
    dedup_errors = list(dict.fromkeys(errors))
    return {
        "verified": len(dedup_errors) == 0 and len(mismatches) == 0,
        "libreoffice_available": True,
        "formula_count": formula_count,
        "errors": dedup_errors,
        "mismatches": mismatches,
    }


def extract_formula_sheet_refs(formula: str) -> list[tuple[str, str]]:
    """Utility to parse cross-sheet references (`Sheet!A1`) from an Excel formula string."""
    pattern = re.compile(r"(?:'([^']+)'|([A-Za-z0-9_]+))!\$?([A-Z]+)\$?(\d+)")
    refs: list[tuple[str, str]] = []
    for m in pattern.finditer(formula):
        sheet = m.group(1) or m.group(2)
        coord = f"{m.group(3)}{m.group(4)}"
        refs.append((sheet, coord))
    return refs
