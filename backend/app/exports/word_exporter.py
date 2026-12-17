"""Institutional Word (.docx) Draft Investment Committee Note Exporter & PDF Converter.

Modeled on AU Small Finance Bank's institutional IPO IC Note structure with strict
evidence separation (`[EXTRACTED]`, `[CALCULATED]`, `[AI NARRATIVE]`, `[UNAVAILABLE]`,
`[NOT APPLICABLE]`), inline `[Doc · p.X]` source citations, dynamic Mainboard vs SME
adaptation, 100% OFS handling, GMP non-reliance caveat, and mandatory Human-Only
Investment Committee Sign-Off block.

Zero AGPL dependencies (`python-docx`, MIT license).

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor

from app.contracts.schemas import (
    BidSimulationResult,
    DealBundle,
    ExtractedFieldRecord,
    ICNoteSection,
    UserRole,
)
from app.engine.policy import BID_CONFLICT_NOTICE, bid_sizing_conflicts
from app.exports._helpers import (
    DEFAULT_BANK_CAPITAL,
    MASKED_PLACEHOLDER,
    NOT_APPLICABLE_LABEL,
    UNAVAILABLE_LABEL,
    extract_financial_matrix,
    field_evidence_tag,
    format_citation,
    format_decimal,
    format_inr,
    format_inr_cr,
    format_int,
    format_mult,
    format_pct,
    has_gmp_data,
    is_restricted_field_key,
    load_policy_config,
    locate_soffice,
    normalize_to_cr,
    resolve_field,
    resolve_metric,
    to_decimal,
)
from app.exports.audit_exporter import mask_bundle_for_role


class ProseVerificationError(ValueError):
    def __init__(self, blocked_sections: list[dict[str, Any]]) -> None:
        self.blocked_sections = blocked_sections
        sections = "; ".join(
            f"{section['section_key']} ({', '.join(section['unverified_tokens'])})"
            for section in blocked_sections
        )
        super().__init__(
            f"Word/PDF export blocked by unverified numeric prose in {sections}. "
            "A REVIEWER can acknowledge the flagged prose in the IC Note."
        )


def find_unacknowledged_prose_blocks(bundle: DealBundle) -> list[dict[str, Any]]:
    return [
        {
            "section_key": sec.section_key,
            "section_name": sec.section_name,
            "unverified_tokens": sec.unverified_tokens.copy(),
        }
        for sec in bundle.ic_sections
        if sec.is_applicable
        and not sec.prose_numeric_verified
        and sec.unverified_tokens
        and not sec.prose_override_acknowledged
    ]


def mask_ic_note_bundle_for_role(bundle: DealBundle, role: UserRole) -> DealBundle:
    safe_bundle = mask_bundle_for_role(bundle, role)
    if role != "REVIEWER":
        # Free-form reviewer rationale may contain details outside the bundle's source fields.
        for section in safe_bundle.ic_sections:
            if section.prose_override_rationale is not None:
                section.prose_override_rationale = MASKED_PLACEHOLDER
            if role == "AUDITOR":
                section.unverified_tokens = [MASKED_PLACEHOLDER] * len(section.unverified_tokens)
        for event in safe_bundle.audit_events:
            if event.action == "PROSE_OVERRIDE_ACKNOWLEDGED":
                event.reason = MASKED_PLACEHOLDER
    return safe_bundle

# Brand Colors
HEX_PLUM = "3B185F"
HEX_PLUM_SUB = "5B2C82"
HEX_AMBER = "E5621B"
HEX_IVORY = "FDF8F3"
HEX_LAVENDER = "F3EFF8"
HEX_BORDER = "CBD5E1"

RGB_PLUM = RGBColor(0x3B, 0x18, 0x5F)
RGB_AMBER = RGBColor(0xE5, 0x62, 0x1B)
RGB_TEXT = RGBColor(0x1E, 0x29, 0x3B)
RGB_MUTED = RGBColor(0x47, 0x55, 0x69)
RGB_WHITE = RGBColor(0xFF, 0xFF, 0xFF)

# Inline Evidence Badge Styles: (bg_hex, RGBColor)
BADGE_STYLES: dict[str, tuple[str, RGBColor]] = {
    "[EXTRACTED]": ("EBF3FE", RGBColor(0x1E, 0x3A, 0x8A)),
    "[CALCULATED]": ("DCFCE7", RGBColor(0x16, 0x65, 0x34)),
    "[AI NARRATIVE]": ("F3E8FF", RGBColor(0x6B, 0x21, 0xA8)),
    "[UNAVAILABLE]": ("F1F5F9", RGBColor(0x47, 0x55, 0x69)),
    "[NOT APPLICABLE]": ("F1F5F9", RGBColor(0x47, 0x55, 0x69)),
    "[PASS]": ("DCFCE7", RGBColor(0x16, 0x65, 0x34)),
    "[FAIL]": ("FEE2E2", RGBColor(0x99, 0x1B, 0x1B)),
    "[CONDITIONAL]": ("FEF3C7", RGBColor(0x92, 0x40, 0x0E)),
    "[MANUAL_REVIEW]": ("F3E8FF", RGBColor(0x6B, 0x21, 0xA8)),
}

STATUS_CELL_STYLE: dict[str, tuple[str, RGBColor]] = {
    "PASS": ("DCFCE7", RGBColor(0x16, 0x65, 0x34)),
    "FAIL": ("FEE2E2", RGBColor(0x99, 0x1B, 0x1B)),
    "CONDITIONAL": ("FEF3C7", RGBColor(0x92, 0x40, 0x0E)),
    "MANUAL_REVIEW": ("F3E8FF", RGBColor(0x6B, 0x21, 0xA8)),
    "RESOLVED": ("DCFCE7", RGBColor(0x16, 0x65, 0x34)),
    "OPEN": ("FEE2E2", RGBColor(0x99, 0x1B, 0x1B)),
    "ACKNOWLEDGED": ("FEF3C7", RGBColor(0x92, 0x40, 0x0E)),
}


# ---------------------------------------------------------------------------
# Low-level OpenXML Styling Helpers
# ---------------------------------------------------------------------------


def _set_cell_shading(cell: Any, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(old)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def _set_cell_margins(cell: Any, top: int = 70, bottom: int = 70, left: int = 100, right: int = 100) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:tcMar")):
        tc_pr.remove(old)
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_table_borders(table: Any, color: str = HEX_BORDER) -> None:
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'  <w:left w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="{HEX_PLUM}"/>'
        f'  <w:right w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _set_row_cant_split(row: Any, is_header: bool = False) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))
    if is_header:
        tr_pr.append(OxmlElement("w:tblHeader"))


def _add_run_shading(run: Any, fill_hex: str) -> None:
    r_pr = run._r.get_or_add_rPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill_hex}"/>')
    r_pr.append(shd)


def _add_badge(paragraph: Any, tag: str, size_pt: float = 8.0) -> None:
    """Append a color-shaded inline evidence badge (`[EXTRACTED]`, `[CALCULATED]`, etc.)."""
    bg_hex, color = BADGE_STYLES.get(tag, ("F1F5F9", RGB_MUTED))
    run = paragraph.add_run(f" {tag} ")
    run.bold = True
    run.font.name = "Calibri"
    run.font.size = Pt(size_pt)
    run.font.color.rgb = color
    _add_run_shading(run, bg_hex)
    spacer = paragraph.add_run(" ")
    spacer.font.size = Pt(size_pt)


def _add_paragraph_bottom_border(paragraph: Any, color_hex: str = HEX_PLUM, size: str = "12") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{size}" w:space="3" w:color="{color_hex}"/>'
        "</w:pBdr>"
    )
    p_pr.append(p_bdr)


def _add_callout_box(
    doc: Document,
    title: str,
    body: str,
    fill_hex: str = "FEF3C7",
    border_hex: str = HEX_AMBER,
    title_color: RGBColor = RGBColor(0x92, 0x40, 0x0E),
    badge: str | None = None,
) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = True
    cell = tbl.cell(0, 0)
    _set_cell_shading(cell, fill_hex)
    _set_cell_margins(cell, top=90, bottom=90, left=140, right=140)
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_pr.append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
            f'  <w:left w:val="single" w:sz="24" w:space="0" w:color="{border_hex}"/>'
            f'  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
            f'  <w:right w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
            "</w:tcBorders>"
        )
    )
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    if badge:
        _add_badge(p, badge, size_pt=8.0)
    rt = p.add_run(title)
    rt.bold = True
    rt.font.name = "Calibri"
    rt.font.size = Pt(9.5)
    rt.font.color.rgb = title_color

    p2 = cell.add_paragraph()
    p2.paragraph_format.space_before = Pt(1)
    p2.paragraph_format.space_after = Pt(0)
    rb = p2.add_run(body)
    rb.font.name = "Calibri"
    rb.font.size = Pt(9.0)
    rb.font.color.rgb = RGB_TEXT

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def _add_section_heading(doc: Document, number: int, title: str, section_rec: ICNoteSection | None = None) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    _add_paragraph_bottom_border(p, HEX_PLUM, "10")

    r = p.add_run(f"{number}. {title}")
    r.bold = True
    r.font.name = "Calibri"
    r.font.size = Pt(12.0)
    r.font.color.rgb = RGB_PLUM

    if section_rec is not None:
        r_st = p.add_run(f"   [{section_rec.reviewer_status}]")
        r_st.bold = True
        r_st.font.name = "Calibri"
        r_st.font.size = Pt(8.5)
        r_st.font.color.rgb = (
            RGBColor(0x16, 0x65, 0x34)
            if section_rec.reviewer_status == "APPROVED"
            else (RGB_AMBER if section_rec.reviewer_status == "NEEDS_RE_REVIEW" else RGB_MUTED)
        )
        if section_rec.reviewer_status == "NEEDS_RE_REVIEW" and section_rec.stale_reason:
            _add_callout_box(
                doc,
                "SECTION FLAGGED FOR RE-REVIEW",
                section_rec.stale_reason,
                fill_hex="FEF3C7",
                border_hex=HEX_AMBER,
            )


def _add_styled_table(
    doc: Document,
    headers: list[str],
    rows: list[list[tuple[str, str | None]]],
    right_align_cols: set[int] | None = None,
    status_col: int | None = None,
) -> Any:
    """Create a styled institutional table.

    Each row cell is `(text, optional_inline_badge)`.
    """
    right_align_cols = right_align_cols or set()
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = True
    _set_table_borders(tbl)

    # Header row
    hdr_row = tbl.rows[0]
    _set_row_cant_split(hdr_row, is_header=True)
    for idx, h_text in enumerate(headers):
        cell = hdr_row.cells[idx]
        _set_cell_shading(cell, HEX_PLUM)
        _set_cell_margins(cell, top=75, bottom=75, left=80, right=80)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h_text)
        r.bold = True
        r.font.name = "Calibri"
        r.font.size = Pt(8.5)
        r.font.color.rgb = RGB_WHITE

    for r_idx, r_data in enumerate(rows, start=1):
        row_obj = tbl.rows[r_idx]
        _set_row_cant_split(row_obj)
        bg_hex = "FFFFFF" if r_idx % 2 == 1 else HEX_IVORY
        for c_idx, (text, badge) in enumerate(r_data):
            cell = row_obj.cells[c_idx]
            _set_cell_margins(cell, top=55, bottom=55, left=80, right=80)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            if c_idx in right_align_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif status_col is not None and c_idx == status_col:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT

            if status_col is not None and c_idx == status_col and text.upper() in STATUS_CELL_STYLE:
                st_bg, st_rgb = STATUS_CELL_STYLE[text.upper()]
                _set_cell_shading(cell, st_bg)
                run = p.add_run(text)
                run.bold = True
                run.font.name = "Calibri"
                run.font.size = Pt(8.5)
                run.font.color.rgb = st_rgb
            else:
                _set_cell_shading(cell, bg_hex)
                if badge:
                    _add_badge(p, badge, size_pt=7.5)
                run = p.add_run(text)
                run.font.name = "Calibri"
                run.font.size = Pt(8.5)
                if c_idx == 0:
                    run.bold = True
                if text in {UNAVAILABLE_LABEL, NOT_APPLICABLE_LABEL, MASKED_PLACEHOLDER}:
                    run.font.color.rgb = RGB_MUTED
                    run.italic = True
                else:
                    run.font.color.rgb = RGB_TEXT

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)
    return tbl


def _add_tagged_paragraph(doc: Document, badge: str, text: str, citation: str | None = None) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4)
    _add_badge(p, badge, size_pt=8.0)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(9.5)
    r.font.color.rgb = RGB_TEXT
    if citation:
        rc = p.add_run(f" {citation}")
        rc.font.name = "Calibri"
        rc.font.size = Pt(8.5)
        rc.font.color.rgb = RGB_MUTED
        rc.italic = True


_ALL_CANONICAL_SECTION_KEYS = {
    "exec_summary",
    "executive_summary",
    "company_profile",
    "company_industry",
    "promoter_profile",
    "issue_structure",
    "objects_of_issue",
    "objects_of_offer",
    "objects",
    "financial_performance",
    "financials",
    "financial_analysis",
    "restated_financials",
    "strengths",
    "key_strengths",
    "competitive_strengths",
    "risks_governance",
    "risks",
    "key_risks",
    "risk_factors",
    "valuation_peers",
    "valuation",
    "anchor_demand",
    "anchor",
    "anchor_book",
    "anchor_assessment",
    "policy_compliance",
    "compliance",
    "policy_limits",
    "market_maker_liquidity",
    "exceptions_signoff",
    "exceptions",
    "sign_off",
}


def _find_ic_section(bundle: DealBundle, keys: list[str], order_index: int) -> ICNoteSection | None:
    key_set = {k.lower() for k in keys}
    for sec in bundle.ic_sections:
        if sec.section_key.lower() in key_set:
            return sec
    for sec in bundle.ic_sections:
        if sec.order_index == order_index and sec.section_key.lower() not in _ALL_CANONICAL_SECTION_KEYS:
            return sec
    return None


def _render_section_narrative(
    doc: Document,
    section_rec: ICNoteSection | None,
    fallback_narrative: str,
    fallback_citations: list[str] | None = None,
) -> None:
    if section_rec is not None and not section_rec.is_applicable:
        _add_callout_box(
            doc,
            f"{section_rec.section_name}: {NOT_APPLICABLE_LABEL}",
            "Marked non-applicable for this IPO segment / offer structure.",
            fill_hex="F1F5F9",
            border_hex="94A3B8",
            title_color=RGB_MUTED,
            badge="[NOT APPLICABLE]",
        )
        return

    if section_rec is not None and section_rec.narrative.strip():
        cites = " ".join(dict.fromkeys(format_citation(s) for s in section_rec.sources))
        _add_tagged_paragraph(doc, "[AI NARRATIVE]", section_rec.narrative.strip(), cites or None)
    elif fallback_narrative:
        cites = " ".join(dict.fromkeys(fallback_citations or []))
        _add_tagged_paragraph(doc, "[AI NARRATIVE]", fallback_narrative, cites or None)

    if section_rec is not None:
        _add_prose_verification_callout(doc, section_rec)


def _add_prose_verification_callout(doc: Document, section: ICNoteSection) -> None:
    if not section.is_applicable or section.prose_numeric_verified or not section.unverified_tokens:
        return
    tokens = f"Flagged numeric tokens: {', '.join(section.unverified_tokens)}"
    if section.prose_override_acknowledged:
        _add_callout_box(
            doc,
            "REVIEWER-ACKNOWLEDGED PROSE OVERRIDE",
            f"{section.section_name}. {tokens}\nReviewer rationale: {section.prose_override_rationale or 'Unavailable'}",
            fill_hex="FEF3C7",
            border_hex=HEX_AMBER,
            title_color=RGBColor(0x92, 0x40, 0x0E),
        )
    else:
        _add_callout_box(
            doc,
            "PROSE NUMERIC VERIFICATION WARNING",
            f"{section.section_name}. {tokens}",
            fill_hex="FEE2E2",
            border_hex="DC2626",
            title_color=RGBColor(0x99, 0x1B, 0x1B),
        )


def _field_display(fld: ExtractedFieldRecord | None) -> tuple[str, str]:
    """Return `(formatted_value_with_citation, badge_tag)` for a resolved field."""
    if fld is None or fld.value is None or fld.value == "":
        return UNAVAILABLE_LABEL, "[UNAVAILABLE]"
    if fld.value == MASKED_PLACEHOLDER:
        return f"{MASKED_PLACEHOLDER} {format_citation(fld.citation)}", field_evidence_tag(fld)
    if fld.validation_status == "NOT_APPLICABLE":
        return NOT_APPLICABLE_LABEL, "[NOT APPLICABLE]"

    val_str = fld.value
    dec = to_decimal(fld.value)
    if dec is not None:
        if fld.unit == "INR":
            val_str = format_inr(dec)
        elif fld.unit in {"INR_CR", "INR_MILLION", "INR_LAKH"}:
            val_str = format_inr_cr(normalize_to_cr(dec, fld.unit))
        elif fld.unit == "SHARES":
            val_str = f"{format_int(dec)} shares"
        elif fld.unit == "PCT":
            val_str = format_pct(dec)
        elif fld.unit == "X":
            val_str = format_mult(dec)
    return f"{val_str} {format_citation(fld.citation)}", field_evidence_tag(fld)


def _compute_valuation_snapshot(bundle: DealBundle) -> dict[str, Decimal | None]:
    """Pure Decimal valuation summary for Word tables (mirrors Valuation Excel formulas)."""
    p_low = to_decimal(resolve_field(bundle, "price_band_lower").value) if resolve_field(bundle, "price_band_lower") else None
    p_high = to_decimal(resolve_field(bundle, "price_band_upper").value) if resolve_field(bundle, "price_band_upper") else None
    if p_low is None and p_high is not None and bundle.deal.segment == "SME":
        p_low = p_high

    tot_sh = to_decimal(resolve_field(bundle, "total_offer_shares").value) if resolve_field(bundle, "total_offer_shares") else None
    fresh_sh = to_decimal(resolve_field(bundle, "fresh_issue_shares").value) if resolve_field(bundle, "fresh_issue_shares") else None
    ofs_sh = to_decimal(resolve_field(bundle, "ofs_shares").value) if resolve_field(bundle, "ofs_shares") else None
    if fresh_sh is None and bundle.deal.offer_structure == "OFS_ONLY":
        fresh_sh = Decimal("0")
    if ofs_sh is None and bundle.deal.offer_structure == "FRESH_ISSUE":
        ofs_sh = Decimal("0")
    if tot_sh is None and fresh_sh is not None and ofs_sh is not None:
        tot_sh = fresh_sh + ofs_sh

    emp_sh_fld = resolve_field(bundle, "employee_reserved_shares")
    emp_disc_fld = resolve_field(bundle, "employee_discount")
    emp_sh_parsed = to_decimal(emp_sh_fld.value) if emp_sh_fld is not None else None
    emp_disc_parsed = to_decimal(emp_disc_fld.value) if emp_disc_fld is not None else None
    emp_sh = emp_sh_parsed if emp_sh_parsed is not None else Decimal("0")
    emp_disc = emp_disc_parsed if emp_disc_parsed is not None else Decimal("0")
    emp_disc_cr = (emp_sh * emp_disc) / Decimal("10000000")

    post_sh = to_decimal(resolve_field(bundle, "post_issue_shares").value) if resolve_field(bundle, "post_issue_shares") else None

    periods, grid = extract_financial_matrix(bundle)
    full_fys = [p for p in periods if not p["is_stub"]]
    # Never fall back to a partial-year stub period for annualised valuation multiples
    latest_p = full_fys[-1]["period"] if full_fys else None

    def _fin_cr(line: str) -> Decimal | None:
        if latest_p is None:
            return None
        fld = grid.get((line, latest_p))
        if fld is None or fld.value is None:
            return None
        return normalize_to_cr(to_decimal(fld.value), fld.unit)

    pat = _fin_cr("pat")
    rev = _fin_cr("revenue_from_ops")
    ebitda = _fin_cr("ebitda")
    eq = _fin_cr("total_equity")
    debt = _fin_cr("total_borrowings")
    cash = _fin_cr("cash_and_equivalents")

    def _band_metrics(price: Decimal | None) -> dict[str, Decimal | None]:
        gross = (tot_sh * price / Decimal("10000000")) if (tot_sh is not None and price is not None) else None
        fresh_cr = (fresh_sh * price / Decimal("10000000")) if (fresh_sh is not None and price is not None) else None
        ofs_cr = (ofs_sh * price / Decimal("10000000")) if (ofs_sh is not None and price is not None) else None
        net = (gross - emp_disc_cr) if gross is not None else None
        mcap = (post_sh * price / Decimal("10000000")) if (post_sh is not None and price is not None) else None
        eps = (pat * Decimal("10000000") / post_sh) if (pat is not None and post_sh is not None and post_sh > 0) else None
        pe = (price / eps) if (price is not None and eps is not None and eps > 0) else None
        ev = (mcap + debt - cash) if (mcap is not None and debt is not None and cash is not None) else None
        ev_ebitda = (ev / ebitda) if (ev is not None and ebitda is not None and ebitda > 0) else None
        mcap_sales = (mcap / rev) if (mcap is not None and rev is not None and rev > 0) else None
        pb = (mcap / eq) if (mcap is not None and eq is not None and eq > 0) else None
        sl = (price * Decimal("0.95")) if price is not None else None
        return {
            "price": price,
            "gross": gross,
            "fresh_cr": fresh_cr,
            "ofs_cr": ofs_cr,
            "emp_disc_cr": emp_disc_cr,
            "net": net,
            "mcap": mcap,
            "eps": eps,
            "pe": pe,
            "ev": ev,
            "ev_ebitda": ev_ebitda,
            "mcap_sales": mcap_sales,
            "pb": pb,
            "sl": sl,
        }

    low = _band_metrics(p_low)
    high = _band_metrics(p_high)
    out: dict[str, Any] = {
        "lower": low,
        "upper": high,
        "tot_sh": tot_sh,
        "fresh_sh": fresh_sh,
        "ofs_sh": ofs_sh,
        "post_sh": post_sh,
        "latest_period": latest_p,
        "pat": pat,
        "rev": rev,
        "ebitda": ebitda,
        "eq": eq,
    }
    return out


def export_ic_note_docx(
    bundle: DealBundle,
    out_path: Path,
    bid_sim: BidSimulationResult | None = None,
    role: UserRole = "REVIEWER",
    enforce_prose_gate: bool = True,
) -> Path:
    """Export an institutional AU Bank Draft Investment Committee Note (.docx)."""
    safe_bundle = mask_ic_note_bundle_for_role(bundle, role)
    if enforce_prose_gate:
        blocked_sections = find_unacknowledged_prose_blocks(safe_bundle)
        if blocked_sections:
            raise ProseVerificationError(blocked_sections)
    policy_cfg = load_policy_config()
    val_snap = _compute_valuation_snapshot(safe_bundle)
    is_sme = safe_bundle.deal.segment == "SME"
    is_ofs_only = safe_bundle.deal.offer_structure == "OFS_ONLY"

    doc = Document()
    rendered_sections: set[str] = set()

    def render_section_narrative(
        section: ICNoteSection | None,
        fallback_narrative: str,
        fallback_citations: list[str] | None = None,
    ) -> None:
        _render_section_narrative(doc, section, fallback_narrative, fallback_citations)
        if section is not None:
            rendered_sections.add(section.section_id)

    # Page setup — A4 with crisp executive margins
    section = doc.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.65)
    section.right_margin = Inches(0.65)

    # Running Header & Footer
    hdr_p = section.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hdr_r = hdr_p.add_run("CONFIDENTIAL — DRAFT INVESTMENT COMMITTEE NOTE · DECISION SUPPORT ONLY")
    hdr_r.font.name = "Calibri"
    hdr_r.font.size = Pt(8.0)
    hdr_r.font.color.rgb = RGB_PLUM
    hdr_r.bold = True

    ftr_p = section.footer.paragraphs[0]
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ftr_r = ftr_p.add_run(
        f"AURIC · AU Small Finance Bank DCM Workbench | {safe_bundle.deal.issuer_name} | "
        f"Revision v{safe_bundle.deal.active_revision} | Policy {safe_bundle.deal.policy_version} | "
        "Human IC Approval Mandatory"
    )
    ftr_r.font.name = "Calibri"
    ftr_r.font.size = Pt(8.0)
    ftr_r.font.color.rgb = RGB_MUTED

    # Top Title Banner
    banner_tbl = doc.add_table(rows=1, cols=1)
    banner_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    b_cell = banner_tbl.cell(0, 0)
    _set_cell_shading(b_cell, HEX_PLUM)
    _set_cell_margins(b_cell, top=120, bottom=120, left=150, right=150)
    bp1 = b_cell.paragraphs[0]
    bp1.paragraph_format.space_before = Pt(0)
    bp1.paragraph_format.space_after = Pt(2)
    br1 = bp1.add_run("CONFIDENTIAL — DRAFT INVESTMENT COMMITTEE NOTE · DECISION SUPPORT ONLY")
    br1.bold = True
    br1.font.name = "Calibri"
    br1.font.size = Pt(9.5)
    br1.font.color.rgb = RGBColor(0xFD, 0xBA, 0x74)

    bp2 = b_cell.add_paragraph()
    bp2.paragraph_format.space_before = Pt(0)
    bp2.paragraph_format.space_after = Pt(0)
    br2 = bp2.add_run(
        f"{safe_bundle.deal.issuer_name}"
        f"{f' ({safe_bundle.deal.symbol})' if safe_bundle.deal.symbol else ''} — "
        f"{safe_bundle.deal.segment} IPO APPRAISAL NOTE"
    )
    br2.bold = True
    br2.font.name = "Calibri"
    br2.font.size = Pt(14.5)
    br2.font.color.rgb = RGB_WHITE

    sp0 = doc.add_paragraph()
    sp0.paragraph_format.space_before = Pt(0)
    sp0.paragraph_format.space_after = Pt(4)

    if safe_bundle.deal.is_synthetic:
        _add_callout_box(
            doc,
            "SYNTHETIC DEMO DATA — VALIDATION FIXTURE ONLY",
            "This draft note was generated from synthetic demonstration data and does NOT represent official AU Bank or issuer filings.",
            fill_hex="FEF3C7",
            border_hex=HEX_AMBER,
        )

    # Metadata Block Table (AU Bank institutional memo header)
    struct_label = (
        "100% OFS — Zero Fresh Issue Proceeds"
        if is_ofs_only
        else safe_bundle.deal.offer_structure.replace("_", " ")
    )
    meta_rows = [
        [("Date", None), (datetime.now(timezone.utc).strftime("%d %B %Y (UTC)"), None), ("Revision", None), (f"v{safe_bundle.deal.active_revision}", None)],
        [("To", None), ("Investment Committee / IPO Committee", None), ("Segment", None), (f"{safe_bundle.deal.segment} ({'NSE Emerge / BSE SME' if is_sme else 'NSE / BSE Mainboard'})", None)],
        [("From", None), ("Treasury Front Office / DCM", None), ("Policy Version", None), (safe_bundle.deal.policy_version, None)],
        [("Subject", None), (f"IPO Appraisal Note — {safe_bundle.deal.issuer_name} ({struct_label})", None), ("Access Role", None), (f"{role}{' (RESTRICTED masked)' if role != 'REVIEWER' else ''}", None)],
    ]
    _add_styled_table(doc, ["Memo Field", "Detail", "Governance Field", "Value"], meta_rows)

    # Evidence Separation Legend Bar
    leg_p = doc.add_paragraph()
    leg_p.paragraph_format.space_before = Pt(2)
    leg_p.paragraph_format.space_after = Pt(6)
    lr = leg_p.add_run("Evidence Separation Legend:  ")
    lr.bold = True
    lr.font.name = "Calibri"
    lr.font.size = Pt(8.5)
    lr.font.color.rgb = RGB_PLUM
    _add_badge(leg_p, "[EXTRACTED]", 8.0)
    leg_p.add_run("Source-verified filing data   ").font.size = Pt(8.0)
    _add_badge(leg_p, "[CALCULATED]", 8.0)
    leg_p.add_run("Deterministic Decimal formula   ").font.size = Pt(8.0)
    _add_badge(leg_p, "[AI NARRATIVE]", 8.0)
    leg_p.add_run("Fact-grounded synthesis   ").font.size = Pt(8.0)
    _add_badge(leg_p, "[UNAVAILABLE]", 8.0)
    _add_badge(leg_p, "[NOT APPLICABLE]", 8.0)

    # =====================================================================
    # SECTION 1: Executive Summary & Issuer Snapshot
    # =====================================================================
    sec1 = _find_ic_section(safe_bundle, ["exec_summary", "executive_summary"], 1)
    _add_section_heading(doc, 1, "Executive Summary & Issuer Snapshot", sec1)

    if is_ofs_only:
        _add_callout_box(
            doc,
            "100% OFFER FOR SALE (OFS) — ZERO FRESH PROCEEDS TO COMPANY",
            "This offering is structured strictly as a 100% Offer for Sale (OFS). The issuer company will receive zero fresh issue proceeds; "
            "all net offer proceeds accrue exclusively to the Selling Shareholders.",
            fill_hex=HEX_LAVENDER,
            border_hex=HEX_PLUM,
            title_color=RGB_PLUM,
            badge="[EXTRACTED]",
        )

    p_low_fld = resolve_field(safe_bundle, "price_band_lower")
    p_high_fld = resolve_field(safe_bundle, "price_band_upper")
    price_band_str = (
        f"{format_inr(val_snap['lower']['price'])} – {format_inr(val_snap['upper']['price'])}"
        if (val_snap["lower"]["price"] is not None and val_snap["upper"]["price"] is not None)
        else (format_inr(val_snap["upper"]["price"]) if val_snap["upper"]["price"] is not None else UNAVAILABLE_LABEL)
    )
    pb_cite = format_citation(p_high_fld.citation) if p_high_fld else (format_citation(p_low_fld.citation) if p_low_fld else "")
    price_band_detail = f"{price_band_str} {pb_cite}".strip()
    if p_low_fld and p_high_fld and p_low_fld.citation.doc_id != p_high_fld.citation.doc_id:
        price_band_detail = f"Lower: {_field_display(p_low_fld)[0]} | Upper: {_field_display(p_high_fld)[0]}"

    rating_fld = resolve_field(safe_bundle, "credit_rating")
    rating_disp, rating_badge = _field_display(rating_fld)
    outlook_fld = resolve_field(safe_bundle, "credit_rating_outlook")
    if rating_fld and rating_fld.value and outlook_fld and outlook_fld.value and outlook_fld.value not in rating_disp:
        rating_disp = f"{rating_fld.value} ({outlook_fld.value}) {format_citation(rating_fld.citation)}"

    snap_rows = [
        [("Issuer Name", None), (safe_bundle.deal.issuer_name, "[EXTRACTED]")],
        [("Segment & Offer Structure", None), (f"{safe_bundle.deal.segment} · {struct_label}", "[EXTRACTED]")],
        [("Price Band (per Equity Share)", None), (price_band_detail, "[EXTRACTED]" if price_band_str != UNAVAILABLE_LABEL else "[UNAVAILABLE]")],
        [("Face Value & Bid Lot Size", None), (f"{_field_display(resolve_field(safe_bundle, 'face_value'))[0]} | Lot: {_field_display(resolve_field(safe_bundle, 'lot_size'))[0]}", "[EXTRACTED]")],
        [("Gross Offer Size (Lower / Upper)", None), (f"{format_inr_cr(val_snap['lower']['gross'])} / {format_inr_cr(val_snap['upper']['gross'])}", "[CALCULATED]")],
        [("Net Offer Size (Upper Band, net of Emp. Disc.)", None), (format_inr_cr(val_snap["upper"]["net"]), "[CALCULATED]")],
        [("Post-Issue Market Capitalisation (Lower / Upper)", None), (f"{format_inr_cr(val_snap['lower']['mcap'])} / {format_inr_cr(val_snap['upper']['mcap'])}", "[CALCULATED]")],
        [("Post-Issue P/E Multiple (Upper Band)", None), (format_mult(val_snap["upper"]["pe"]), "[CALCULATED]")],
        [("5% Stop-Loss Trigger Price (Upper Band)", None), (format_inr(val_snap["upper"]["sl"]), "[CALCULATED]")],
        [("Long-Term Credit Rating", None), (rating_disp, rating_badge)],
        [("Listing Exchanges", None), _field_display(resolve_field(safe_bundle, "listing_exchanges"))],
        [("Issue Window (Open / Close / Listing)", None), (
            f"Open: {_field_display(resolve_field(safe_bundle, 'issue_open_date'))[0]} | "
            f"Close: {_field_display(resolve_field(safe_bundle, 'issue_close_date'))[0]} | "
            f"Listing: {_field_display(resolve_field(safe_bundle, 'listing_date'))[0]}",
            "[EXTRACTED]",
        )],
        [("Book Running Lead Managers (BRLM)", None), _field_display(resolve_field(safe_bundle, "brlm"))],
        [("Registrar to the Offer", None), _field_display(resolve_field(safe_bundle, "registrar"))],
    ]
    _add_styled_table(doc, ["Issuer / Issue Parameter", "Verified Detail & Source Citation"], snap_rows)
    if p_high_fld and p_high_fld.validation_status == "OVERRIDDEN" and p_high_fld.citation.excerpt:
        citation = p_high_fld.citation
        doc.add_paragraph(f"Upper offer price source {pb_cite} · {citation.section}\n{citation.excerpt}")

    fallback_s1 = (
        f"{safe_bundle.deal.issuer_name} is launching a {safe_bundle.deal.segment} IPO structured as {struct_label}. "
        f"At the upper price band of {format_inr(val_snap['upper']['price'])}, net offer size stands at "
        f"{format_inr_cr(val_snap['upper']['net'])} and implied post-issue market capitalisation is "
        f"{format_inr_cr(val_snap['upper']['mcap'])} (P/E {format_mult(val_snap['upper']['pe'])} on latest full-year PAT). "
        "All eligibility rules, exposure limits, and open exceptions are summarized below for human IC deliberation."
    )
    render_section_narrative(sec1, fallback_s1, [pb_cite] if pb_cite else [])

    # =====================================================================
    # SECTION 2: Company, Industry & Promoter Profile
    # =====================================================================
    sec2 = _find_ic_section(safe_bundle, ["company_profile", "company_industry", "promoter_profile"], 2)
    _add_section_heading(doc, 2, "Company, Industry & Promoter Profile", sec2)

    prom_pre_fld = resolve_field(safe_bundle, "promoter_holding_pre_pct")
    prom_post_fld = resolve_field(safe_bundle, "promoter_holding_post_pct")
    prom_badge = "[EXTRACTED]"

    if prom_pre_fld is not None and prom_pre_fld.value:
        prom_pre_str = _field_display(prom_pre_fld)[0]
    else:
        ps_pre_fld = resolve_field(safe_bundle, ["promoter_shares_pre"])
        tot_pre_fld = resolve_field(safe_bundle, "pre_issue_shares")
        ps_pre_d = to_decimal(ps_pre_fld.value) if ps_pre_fld is not None else None
        tot_pre_d = to_decimal(tot_pre_fld.value) if tot_pre_fld is not None else None
        if ps_pre_d is not None and tot_pre_d is not None and tot_pre_d > 0:
            prom_pre_pct = (ps_pre_d / tot_pre_d) * Decimal("100")
            cite_pre = format_citation(ps_pre_fld.citation) if ps_pre_fld is not None else ""
            prom_pre_str = f"{format_pct(prom_pre_pct)} {cite_pre}".strip()
            prom_badge = "[CALCULATED]"
        else:
            prom_pre_str = UNAVAILABLE_LABEL

    if prom_post_fld is not None and prom_post_fld.value:
        prom_post_str = _field_display(prom_post_fld)[0]
    else:
        ps_post_fld = resolve_field(safe_bundle, ["promoter_shares_post"])
        tot_post_fld = resolve_field(safe_bundle, "post_issue_shares")
        ps_post_d = to_decimal(ps_post_fld.value) if ps_post_fld is not None else None
        tot_post_d = to_decimal(tot_post_fld.value) if tot_post_fld is not None else None
        if ps_post_d is not None and tot_post_d is not None and tot_post_d > 0:
            prom_post_pct = (ps_post_d / tot_post_d) * Decimal("100")
            cite_post = format_citation(ps_post_fld.citation) if ps_post_fld is not None else ""
            prom_post_str = f"{format_pct(prom_post_pct)} {cite_post}".strip()
            prom_badge = "[CALCULATED]"
        else:
            prom_post_str = UNAVAILABLE_LABEL

    ff_fld = resolve_field(safe_bundle, "post_issue_free_float_pct")
    if ff_fld is not None and ff_fld.value:
        ff_cell = _field_display(ff_fld)
    else:
        ff_met = resolve_metric(safe_bundle, ["free_float_offer_pct", "public_shareholding_post_pct"])
        pub_met = resolve_metric(safe_bundle, "public_shareholding_post_pct")
        if ff_met is not None and ff_met.result is not None:
            ff_text = f"{format_pct(ff_met.result)} (Offer Free Float)"
            if pub_met is not None and pub_met.result is not None and pub_met.metric_key != ff_met.metric_key:
                ff_text += f" | {format_pct(pub_met.result)} (Total Post-Issue Public)"
            ff_cell = (ff_text, "[CALCULATED]")
        else:
            ff_cell = (UNAVAILABLE_LABEL, "[UNAVAILABLE]")

    prof_rows = [
        [("CIN", None), _field_display(resolve_field(safe_bundle, "cin"))],
        [("Sector / Industry", None), _field_display(resolve_field(safe_bundle, "sector"))],
        [("Operating Track Record", None), _field_display(resolve_field(safe_bundle, "operating_years"))],
        [("Promoters", None), _field_display(resolve_field(safe_bundle, "promoters"))],
        [("Promoter Shareholding (Pre -> Post Issue)", None), (
            f"{prom_pre_str} -> {prom_post_str}",
            prom_badge if (prom_pre_str != UNAVAILABLE_LABEL or prom_post_str != UNAVAILABLE_LABEL) else "[UNAVAILABLE]",
        )],
        [("Post-Issue Public / Free Float (%)", None), ff_cell],
    ]
    _add_styled_table(doc, ["Profile Attribute", "Verified Disclosure & Citation"], prof_rows)
    _render_section_narrative(
        doc,
        sec2,
        f"Issuer profile and promoter shareholding disclosures for {safe_bundle.deal.issuer_name} are sourced directly from the offer document and governance filings.",
    )

    # =====================================================================
    # SECTION 3: Issue Structure & Objects of the Offer (with SME adaptation!)
    # =====================================================================
    sec3 = _find_ic_section(safe_bundle, ["issue_structure"], 3)
    sec3_obj = _find_ic_section(safe_bundle, ["objects_of_issue", "objects_of_offer", "objects"], 3)
    _add_section_heading(doc, 3, "Issue Structure & Objects of the Offer", sec3)

    struct_rows = [
        [("Fresh Issue Shares", None), (f"{format_int(val_snap['fresh_sh'])} shares" if val_snap["fresh_sh"] is not None else UNAVAILABLE_LABEL, "[EXTRACTED]")],
        [("Fresh Issue Proceeds (Upper Band)", None), (f"{format_inr_cr(val_snap['upper']['fresh_cr'])}{' (Zero — 100% OFS)' if is_ofs_only else ''}", "[CALCULATED]")],
        [("Offer for Sale (OFS) Shares", None), (f"{format_int(val_snap['ofs_sh'])} shares" if val_snap["ofs_sh"] is not None else UNAVAILABLE_LABEL, "[EXTRACTED]")],
        [("OFS Issue Size (Upper Band)", None), (format_inr_cr(val_snap["upper"]["ofs_cr"]), "[CALCULATED]")],
        [("Total Offer Shares", None), (f"{format_int(val_snap['tot_sh'])} shares" if val_snap["tot_sh"] is not None else UNAVAILABLE_LABEL, "[EXTRACTED]")],
        [("Employee Discount Deduction", None), (format_inr_cr(val_snap["upper"]["emp_disc_cr"]), "[CALCULATED]")],
        [("Net Offer Size (Upper Band)", None), (format_inr_cr(val_snap["upper"]["net"]), "[CALCULATED]")],
        [("Pre-Issue Equity Shares", None), _field_display(resolve_field(safe_bundle, "pre_issue_shares"))],
        [("Post-Issue Equity Shares", None), _field_display(resolve_field(safe_bundle, "post_issue_shares"))],
    ]
    _add_styled_table(doc, ["Component", "Shares / Value (INR Cr)"], struct_rows)

    # 3.1 Objects of the Offer
    obj_fields = [f for f in safe_bundle.fields if f.is_active and f.category == "objects"]
    if is_ofs_only:
        _add_tagged_paragraph(
            doc,
            "[NOT APPLICABLE]",
            "Objects of the Fresh Issue: NOT APPLICABLE — 100% Offer for Sale (OFS). "
            "The Company will not receive any proceeds from the Offer; proceeds accrue entirely to Selling Shareholders.",
            format_citation(obj_fields[0].citation) if obj_fields else None,
        )
    elif obj_fields:
        obj_rows = [[(f.field_name, None), _field_display(f)] for f in obj_fields]
        _add_styled_table(doc, ["Object of the Fresh Issue", "Allocated Amount / Description & Citation"], obj_rows)
    else:
        _add_tagged_paragraph(doc, "[UNAVAILABLE]", "Objects of the Fresh Issue table not extracted in active revision.")

    # 3.2 Dynamic SME Market Maker & Lead Manager Track Record Subsection
    if is_sme:
        sub_p = doc.add_paragraph()
        sub_p.paragraph_format.space_before = Pt(6)
        sub_p.paragraph_format.space_after = Pt(3)
        sub_r = sub_p.add_run("3.2 Market Maker & Lead Manager Track Record (SME Mandatory Disclosure)")
        sub_r.bold = True
        sub_r.font.name = "Calibri"
        sub_r.font.size = Pt(10.5)
        sub_r.font.color.rgb = RGB_PLUM

        sme_rows = [
            [("Designated Market Maker", None), _field_display(resolve_field(safe_bundle, "market_maker"))],
            [("Market Maker Reservation Portion", None), _field_display(resolve_field(safe_bundle, "market_maker_shares"))],
            [("Mandatory Market Making Obligation", None), ("Minimum 3 years compulsory two-way quote obligation under SEBI ICDR SME Regulations.", "[EXTRACTED]")],
            [("Lead Manager (Merchant Banker) Track Record", None), _field_display(resolve_field(safe_bundle, "lm_track_record"))],
            [("SME Liquidity & Lot-Size Covenant", None), ("Post-listing trading occurs strictly in fixed market lots (min 2 lots > ₹2 lakh application); elevated liquidity risk.", "[EXTRACTED]")],
        ]
        _add_styled_table(doc, ["SME Governance Requirement", "Disclosure & Citation"], sme_rows)
    else:
        _add_tagged_paragraph(
            doc,
            "[NOT APPLICABLE]",
            "SME Market Maker & Underwriting Track Record: NOT APPLICABLE (Mainboard IPO cleared under SEBI ICDR Schedule VI).",
        )

    render_section_narrative(sec3, "")
    if sec3_obj is not None and (sec3 is None or sec3_obj.section_key != sec3.section_key):
        render_section_narrative(sec3_obj, "")

    # =====================================================================
    # SECTION 4: Restated Financial Analysis
    # =====================================================================
    sec4 = _find_ic_section(safe_bundle, ["financial_performance", "financials", "financial_analysis", "restated_financials"], 4)
    _add_section_heading(doc, 4, "Restated Financial Analysis", sec4)

    periods, grid = extract_financial_matrix(safe_bundle)
    if not periods:
        _add_callout_box(
            doc,
            f"Restated Financials: {UNAVAILABLE_LABEL}",
            "No multi-period restated financial statements were found in the active deal revision.",
            fill_hex="F1F5F9",
            border_hex="94A3B8",
            title_color=RGB_MUTED,
            badge="[UNAVAILABLE]",
        )
    else:
        fin_headers = ["Particulars (INR Cr)", "Tag"] + [
            f"{p['period']} ({p['short_stub_tag']})" if p["is_stub"] else p["period"]
            for p in periods
        ]
        fin_lines = [
            ("revenue_from_ops", "Revenue from Operations"),
            ("total_income", "Total Income"),
            ("ebitda", "EBITDA"),
            ("pat", "Profit After Tax (PAT)"),
            ("total_assets", "Total Assets"),
            ("total_equity", "Total Equity / Net Worth"),
            ("total_borrowings", "Total Borrowings (Debt)"),
            ("cash_and_equivalents", "Cash & Cash Equivalents"),
            ("cfo", "Operating Cash Flow (CFO)"),
        ]

        fin_vals: dict[tuple[str, str], Decimal | None] = {}
        fin_table_rows: list[list[tuple[str, str | None]]] = []
        fin_cites: list[str] = []

        for l_key, l_lbl in fin_lines:
            tags = {field_evidence_tag(fld) for p in periods if (fld := grid.get((l_key, p["period"])))}
            row_cells: list[tuple[str, str | None]] = [(l_lbl, None), ("", next(iter(tags)) if len(tags) == 1 else None)]
            for p in periods:
                fld = grid.get((l_key, p["period"]))
                if fld is not None and fld.value is not None:
                    dec_cr = normalize_to_cr(to_decimal(fld.value), fld.unit)
                    fin_vals[(l_key, p["period"])] = dec_cr
                    tag = field_evidence_tag(fld)
                    citation = format_citation(fld.citation)
                    fin_cites.append(f"{citation} {fld.caveat}" if tag == "[CALCULATED]" else citation)
                    row_cells.append((format_decimal(dec_cr), tag if len(tags) > 1 else None))
                else:
                    fin_vals[(l_key, p["period"])] = None
                    row_cells.append((UNAVAILABLE_LABEL, None))
            fin_table_rows.append(row_cells)

        # Calculated ratios appended directly in table
        def _ratio_row(label: str, fn: Any) -> list[tuple[str, str | None]]:
            rc: list[tuple[str, str | None]] = [(label, None), ("", "[CALCULATED]")]
            for p in periods:
                rc.append((fn(p), None))
            return rc

        fin_table_rows.append(
            _ratio_row(
                "EBITDA Margin (%)",
                lambda p: format_pct(
                    (fin_vals[("ebitda", p["period"])] / fin_vals[("revenue_from_ops", p["period"])]) * Decimal("100")
                )
                if (
                    fin_vals.get(("ebitda", p["period"])) is not None
                    and fin_vals.get(("revenue_from_ops", p["period"])) is not None
                    and fin_vals[("revenue_from_ops", p["period"])] > 0
                )
                else "N/M",
            )
        )
        fin_table_rows.append(
            _ratio_row(
                "PAT Margin (% of Revenue)",
                lambda p: format_pct(
                    (fin_vals[("pat", p["period"])] / fin_vals[("revenue_from_ops", p["period"])]) * Decimal("100")
                )
                if (
                    fin_vals.get(("pat", p["period"])) is not None
                    and fin_vals.get(("revenue_from_ops", p["period"])) is not None
                    and fin_vals[("revenue_from_ops", p["period"])] > 0
                )
                else "N/M",
            )
        )
        fin_table_rows.append(
            _ratio_row(
                "Debt / Equity (x)",
                lambda p: format_mult(
                    fin_vals[("total_borrowings", p["period"])] / fin_vals[("total_equity", p["period"])]
                )
                if (
                    fin_vals.get(("total_borrowings", p["period"])) is not None
                    and fin_vals.get(("total_equity", p["period"])) is not None
                    and fin_vals[("total_equity", p["period"])] > 0
                )
                else "NEG/NM",
            )
        )
        fin_table_rows.append(
            _ratio_row(
                "Return on Net Worth — RoNW (%)",
                lambda p: "NON-COMPARABLE (STUB)"
                if p["is_stub"]
                else (
                    format_pct((fin_vals[("pat", p["period"])] / fin_vals[("total_equity", p["period"])]) * Decimal("100"))
                    if (
                        fin_vals.get(("pat", p["period"])) is not None
                        and fin_vals.get(("total_equity", p["period"])) is not None
                        and fin_vals[("total_equity", p["period"])] > 0
                    )
                    else "NEG/NM"
                ),
            )
        )

        _add_styled_table(
            doc,
            fin_headers,
            fin_table_rows,
            right_align_cols=set(range(2, len(fin_headers))),
        )

        # Footnote clarifying deterministic closing-equity RoNW vs RHP weighted/average equity RoNW
        rhp_ronw_fld = resolve_field(safe_bundle, ["ronw_fy26", "ronw"])
        rhp_ronw_detail = (
            f" (RHP reported weighted/average equity RoNW: {format_pct(rhp_ronw_fld.value)} "
            f"{format_citation(rhp_ronw_fld.citation)})."
            if rhp_ronw_fld is not None and rhp_ronw_fld.value
            else "."
        )
        ronw_fn = doc.add_paragraph()
        ronw_fn.paragraph_format.space_before = Pt(0)
        ronw_fn.paragraph_format.space_after = Pt(4)
        ronw_r = ronw_fn.add_run(
            "Note: Deterministic RoNW in the table above uses closing Net Worth "
            "(PAT / Closing Total Equity) for cross-issuer comparability, whereas RHP Basis-for-Offer-Price "
            f"tables may disclose RoNW on weighted/average Net Worth{rhp_ronw_detail}"
        )
        ronw_r.italic = True
        ronw_r.font.name = "Calibri"
        ronw_r.font.size = Pt(8.0)
        ronw_r.font.color.rgb = RGB_MUTED

        # Stub period comparability alert
        stubs = [p for p in periods if p["is_stub"]]
        if stubs:
            stub_desc = ", ".join(f"{p['period']} ({p['short_stub_tag']})" for p in stubs)
            _add_callout_box(
                doc,
                "INTERIM STUB-PERIOD COMPARABILITY NOTICE (REQ-12)",
                f"{stub_desc} represents a partial-year reporting period and is NOT directly comparable to 12-month full financial years. "
                "Annualised RoNW, YoY growth, and CAGR exclude stub periods to avoid distortion.",
                fill_hex="FEF3C7",
                border_hex=HEX_AMBER,
                badge="[CALCULATED]",
            )

        # YoY decline qualitative flag (AU Bank Policy Sec. vi)
        full_fys = [p for p in periods if not p["is_stub"]]
        if len(full_fys) >= 2:
            p_prev, p_curr = full_fys[-2]["period"], full_fys[-1]["period"]
            rev_prev, rev_curr = fin_vals.get(("revenue_from_ops", p_prev)), fin_vals.get(("revenue_from_ops", p_curr))
            pat_prev, pat_curr = fin_vals.get(("pat", p_prev)), fin_vals.get(("pat", p_curr))
            decline_notes = []
            if rev_prev is not None and rev_curr is not None and rev_prev > 0 and rev_curr < rev_prev:
                chg = ((rev_curr - rev_prev) / rev_prev) * Decimal("100")
                decline_notes.append(f"Revenue contracted {format_pct(chg)} YoY ({p_prev} -> {p_curr})")
            if pat_prev is not None and pat_curr is not None and pat_prev > 0 and pat_curr < pat_prev:
                chg = ((pat_curr - pat_prev) / pat_prev) * Decimal("100")
                decline_notes.append(f"PAT contracted {format_pct(chg)} YoY ({p_prev} -> {p_curr})")
            if decline_notes:
                _add_callout_box(
                    doc,
                    "QUALITATIVE EARNINGS CONTRACTION NOTE",
                    "; ".join(decline_notes) + ". Even where positive profitability thresholds pass, reviewers must assess sustainability of margins and order-book conversion.",
                    fill_hex="FEF3C7",
                    border_hex=HEX_AMBER,
                    badge="[CALCULATED]",
                )

        _render_section_narrative(
            doc,
            sec4,
            f"Multi-period restated financial figures extracted across {', '.join(p['period'] for p in periods)} with deterministic ratio calculations.",
            fin_cites[:4],
        )

    # =====================================================================
    # SECTION 5: Key Strengths & Growth Drivers
    # =====================================================================
    sec5 = _find_ic_section(safe_bundle, ["strengths", "key_strengths", "competitive_strengths"], 5)
    _add_section_heading(doc, 5, "Key Strengths & Growth Drivers", sec5)

    strength_fields = [
        f
        for f in safe_bundle.fields
        if f.is_active and ("strength" in f.field_key.lower() or "driver" in f.field_key.lower() or "strategy" in f.field_key.lower())
    ]
    if strength_fields:
        for sf in strength_fields:
            _add_tagged_paragraph(
                doc,
                "[EXTRACTED]",
                f"{sf.field_name}: {sf.value or UNAVAILABLE_LABEL}",
                format_citation(sf.citation),
            )
    _render_section_narrative(
        doc,
        sec5,
        "" if strength_fields else f"Key competitive strengths for {safe_bundle.deal.issuer_name} are pending analyst narrative approval from the RHP Business chapter.",
    )

    # =====================================================================
    # SECTION 6: Key Risks & Contingent Liabilities
    # =====================================================================
    sec6 = _find_ic_section(safe_bundle, ["risks_governance", "risks", "key_risks", "risk_factors"], 6)
    _add_section_heading(doc, 6, "Key Risks & Contingent Liabilities", sec6)

    risk_fields = [f for f in safe_bundle.fields if f.is_active and f.category == "risk"]
    if risk_fields:
        r_rows = [[(rf.field_name, None), _field_display(rf)] for rf in risk_fields]
        _add_styled_table(doc, ["Risk Factor / Contingent Liability", "Extracted Disclosure & Source Citation"], r_rows)
    else:
        _add_tagged_paragraph(
            doc,
            "[UNAVAILABLE]",
            "No structured risk/contingent liability fields extracted; reviewer must verify RHP Risk Factors & Outstanding Litigation chapters.",
        )
    render_section_narrative(sec6, "")

    # =====================================================================
    # SECTION 7: Valuation & Peer Comparison (+ GMP Non-Reliance Caveat)
    # =====================================================================
    sec7 = _find_ic_section(safe_bundle, ["valuation_peers", "valuation"], 7)
    _add_section_heading(doc, 7, "Valuation & Peer Comparison", sec7)

    v_low, v_high = val_snap["lower"], val_snap["upper"]
    val_tbl_rows = [
        [("Offer Price per Equity Share", None), (format_inr(v_low["price"]), "[EXTRACTED]"), (format_inr(v_high["price"]), "[EXTRACTED]")],
        [("Offer Size — Gross (INR Cr)", None), (format_inr_cr(v_low["gross"]), "[CALCULATED]"), (format_inr_cr(v_high["gross"]), "[CALCULATED]")],
        [("Employee Discount (INR Cr)", None), (format_inr_cr(v_low["emp_disc_cr"]), "[CALCULATED]"), (format_inr_cr(v_high["emp_disc_cr"]), "[CALCULATED]")],
        [("Offer Size — Net (INR Cr)", None), (format_inr_cr(v_low["net"]), "[CALCULATED]"), (format_inr_cr(v_high["net"]), "[CALCULATED]")],
        [("Post-Issue Market Cap (INR Cr)", None), (format_inr_cr(v_low["mcap"]), "[CALCULATED]"), (format_inr_cr(v_high["mcap"]), "[CALCULATED]")],
        [("Post-Issue Unrounded EPS (INR)", None), (format_inr(v_low["eps"]), "[CALCULATED]"), (format_inr(v_high["eps"]), "[CALCULATED]")],
        [("Post-Issue P/E Multiple", None), (format_mult(v_low["pe"]), "[CALCULATED]"), (format_mult(v_high["pe"]), "[CALCULATED]")],
        [("Enterprise Value — EV (INR Cr)", None), (format_inr_cr(v_low["ev"]), "[CALCULATED]"), (format_inr_cr(v_high["ev"]), "[CALCULATED]")],
        [("EV / EBITDA Multiple", None), (format_mult(v_low["ev_ebitda"]), "[CALCULATED]"), (format_mult(v_high["ev_ebitda"]), "[CALCULATED]")],
        [("Market Cap / Sales Multiple", None), (format_mult(v_low["mcap_sales"]), "[CALCULATED]"), (format_mult(v_high["mcap_sales"]), "[CALCULATED]")],
        [("Price / Book (P/B) Ratio", None), (format_mult(v_low["pb"]), "[CALCULATED]"), (format_mult(v_high["pb"]), "[CALCULATED]")],
        [("5% Stop-Loss Trigger Price", None), (format_inr(v_low["sl"]), "[CALCULATED]"), (format_inr(v_high["sl"]), "[CALCULATED]")],
    ]
    _add_styled_table(
        doc,
        ["Valuation Metric", "Lower Band", "Upper Band"],
        val_tbl_rows,
        right_align_cols={1, 2},
    )

    if safe_bundle.peer_rows:
        p_rows_data: list[list[tuple[str, str | None]]] = []
        pe_vals: list[Decimal] = []
        for pr in safe_bundle.peer_rows:
            pe_d = to_decimal(pr.pe_ratio)
            if pe_d is not None and pe_d > 0:
                pe_vals.append(pe_d)
            p_rows_data.append(
                [
                    (pr.company_name, None),
                    (format_inr(pr.face_value), None),
                    (format_inr(pr.eps_diluted), None),
                    (format_mult(pr.pe_ratio), None),
                    (format_pct(pr.ronw_pct), None),
                    (format_inr(pr.nav_per_share), None),
                    (f"[RHP · p.{pr.page_number}]" if pr.page_number is not None else "[RHP]", None),
                ]
            )
        if pe_vals:
            pe_sorted = sorted(pe_vals)
            mid = len(pe_sorted) // 2
            med_pe = pe_sorted[mid] if len(pe_sorted) % 2 == 1 else (pe_sorted[mid - 1] + pe_sorted[mid]) / Decimal("2")
            p_rows_data.append(
                [
                    ("Peer Median P/E", "[CALCULATED]"),
                    ("—", None),
                    ("—", None),
                    (format_mult(med_pe), None),
                    ("—", None),
                    ("—", None),
                    ("Median", None),
                ]
            )
            if v_high["pe"] is not None and med_pe > 0:
                prem_pct = ((v_high["pe"] - med_pe) / med_pe) * Decimal("100")
                p_rows_data.append(
                    [
                        ("Issuer Premium / (Discount) vs Median", "[CALCULATED]"),
                        ("—", None),
                        ("—", None),
                        (format_pct(prem_pct), None),
                        ("—", None),
                        ("—", None),
                        ("Upper Band", None),
                    ]
                )
        _add_styled_table(
            doc,
            ["Peer Company", "FV", "Diluted EPS", "P/E (x)", "RoNW (%)", "NAV/Sh", "Citation"],
            p_rows_data,
            right_align_cols={1, 2, 3, 4, 5},
        )
    else:
        _add_tagged_paragraph(doc, "[NOT APPLICABLE]", "Listed Peer Comparison: NOT APPLICABLE — No listed peers disclosed in offer document.")

    # Mandatory GMP Non-Reliance Caveat when GMP is present
    gmp_fld = has_gmp_data(safe_bundle)
    if gmp_fld is not None:
        ts = gmp_fld.citation.retrieved_at.isoformat() if gmp_fld.citation.retrieved_at else "timestamp not recorded"
        _add_callout_box(
            doc,
            "GMP NON-RELIANCE CAVEAT (UNREGULATED / NON-APPROVED DATA SOURCE)",
            f"Grey Market Premium (GMP) of {gmp_fld.raw_value or gmp_fld.value} noted from "
            f"{format_citation(gmp_fld.citation)} (retrieved: {ts}). "
            "GMP is unregulated, unofficial, and NOT an approved data source under AU Small Finance Bank Investment Policy. "
            "It is displayed solely for ancillary market awareness and is strictly EXCLUDED from valuation multiples, "
            "policy eligibility tests, and risk headroom calculations.",
            fill_hex="FEF3C7",
            border_hex=HEX_AMBER,
            badge="[EXTRACTED]",
        )

    render_section_narrative(sec7, "")

    # =====================================================================
    # SECTION 8: Anchor Book Assessment
    # =====================================================================
    sec8 = _find_ic_section(safe_bundle, ["anchor_demand", "anchor", "anchor_book", "anchor_assessment"], 8)
    _add_section_heading(doc, 8, "Anchor Book Assessment", sec8)

    if not safe_bundle.anchor_rows:
        _add_callout_box(
            doc,
            f"Anchor Book Assessment: {NOT_APPLICABLE_LABEL}",
            "No anchor investor book is applicable or disclosed for this offering (SME / Fixed Price / Pre-Anchor stage). "
            "Section rendered cleanly without impacting downstream policy or valuation calculations.",
            fill_hex="F1F5F9",
            border_hex="94A3B8",
            title_color=RGB_MUTED,
            badge="[NOT APPLICABLE]",
        )
    else:
        tot_shares = sum(r.shares_allocated for r in safe_bundle.anchor_rows)
        tot_amt_inr = sum(
            Decimal(r.shares_allocated) * (to_decimal(r.allocation_price) or Decimal("0"))
            for r in safe_bundle.anchor_rows
        )
        tot_amt_cr = tot_amt_inr / Decimal("10000000")
        mf_shares = sum(r.shares_allocated for r in safe_bundle.anchor_rows if r.category == "MUTUAL_FUND")
        mf_pct = (Decimal(mf_shares) / Decimal(tot_shares) * Decimal("100")) if tot_shares > 0 else Decimal("0")
        sorted_sh = sorted((r.shares_allocated for r in safe_bundle.anchor_rows), reverse=True)
        top5_pct = (Decimal(sum(sorted_sh[:5])) / Decimal(tot_shares) * Decimal("100")) if tot_shares > 0 else Decimal("0")
        top10_pct = (Decimal(sum(sorted_sh[:10])) / Decimal(tot_shares) * Decimal("100")) if tot_shares > 0 else Decimal("0")

        anc_summary = [
            [("Total Anchor Allottees", None), (str(len(safe_bundle.anchor_rows)), "[CALCULATED]")],
            [("Total Anchor Shares Allocated", None), (f"{tot_shares:,} shares", "[CALCULATED]")],
            [("Total Anchor Book Size (Unrounded)", None), (format_inr_cr(tot_amt_cr), "[CALCULATED]")],
            [("Domestic Mutual Fund Share (SEBI >= 33.33% benchmark)", None), (format_pct(mf_pct), "[CALCULATED]")],
            [("Top 5 / Top 10 Anchor Concentration", None), (f"{format_pct(top5_pct)} / {format_pct(top10_pct)}", "[CALCULATED]")],
            [("SEBI ICDR Anchor Lock-In", None), ("50% locked in for 30 days; 50% locked in for 90 days from allotment.", "[EXTRACTED]")],
        ]
        _add_styled_table(doc, ["Anchor Metric", "Computed Value"], anc_summary)

        top_rows_sorted = sorted(safe_bundle.anchor_rows, key=lambda x: x.shares_allocated, reverse=True)[:10]
        anc_tbl = []
        for ar in top_rows_sorted:
            amt_cr = (Decimal(ar.shares_allocated) * (to_decimal(ar.allocation_price) or Decimal("0"))) / Decimal("10000000")
            share_pct = (Decimal(ar.shares_allocated) / Decimal(tot_shares) * Decimal("100")) if tot_shares > 0 else Decimal("0")
            anc_tbl.append(
                [
                    (str(ar.sr_no), None),
                    (ar.investor_name, None),
                    (ar.category, None),
                    (f"{ar.shares_allocated:,}", None),
                    (format_decimal(amt_cr), None),
                    (format_pct(share_pct), None),
                    (f"[Anchor · p.{ar.page_number}]", None),
                ]
            )
        _add_styled_table(
            doc,
            ["Sr", "Top Anchor Allottees", "Category", "Shares", "Amt (Cr)", "% Anchor", "Citation"],
            anc_tbl,
            right_align_cols={3, 4, 5},
        )
        render_section_narrative(sec8, "")

    # =====================================================================
    # SECTION 9: Investment Policy Compliance, Regulatory Limits & Bid Headroom
    # =====================================================================
    sec9 = _find_ic_section(safe_bundle, ["compliance", "policy_compliance", "policy_limits"], 9)
    _add_section_heading(doc, 9, "Investment Policy Compliance, Regulatory Limits & Bid Headroom", sec9)

    seg_cfg = policy_cfg.get("segments", {}).get(safe_bundle.deal.segment, {})
    _add_tagged_paragraph(
        doc,
        "[EXTRACTED]",
        f"Applicable Policy Section: {seg_cfg.get('section_ref', safe_bundle.deal.policy_version)} | "
        f"Approval Authority: {seg_cfg.get('approval_authority', 'IPO Committee -> CFO')} | "
        f"Deviation Authority: {seg_cfg.get('deviation_authority', 'CFO')}.",
    )

    if safe_bundle.compliance_tests:
        pol_rows = []
        for ct in safe_bundle.compliance_tests:
            remarks = ct.auto_blocked_reason or ct.reviewer_note or "—"
            pol_rows.append(
                [
                    (ct.rule_name, None),
                    (ct.policy_clause, None),
                    (ct.threshold, None),
                    (ct.actual_value if ct.actual_value is not None else UNAVAILABLE_LABEL, None),
                    (ct.status, None),
                    (remarks, None),
                ]
            )
        _add_styled_table(
            doc,
            ["Policy Rule", "AU Bank Policy Clause", "Threshold", "Actual Value", "Status", "Remarks / Auto-Block"],
            pol_rows,
            status_col=4,
        )
    else:
        _add_tagged_paragraph(doc, "[UNAVAILABLE]", "No policy compliance test records populated in active revision.")

    # Regulatory & Internal Exposure Headroom Table (prefers deal exposure fields over YAML defaults)
    bank_def = policy_cfg.get("bank_capital_defaults", DEFAULT_BANK_CAPITAL)

    def _bank_param(key: str) -> Decimal | None:
        if role == "AUDITOR" and is_restricted_field_key(key):
            return None
        default_str = DEFAULT_BANK_CAPITAL.get(key, "0")
        fld = resolve_field(safe_bundle, key)
        if fld is not None:
            if fld.value == MASKED_PLACEHOLDER:
                return None
            parsed = to_decimal(fld.value)
            if parsed is not None:
                return normalize_to_cr(parsed, fld.unit)
        def_parsed = to_decimal(bank_def.get(key, default_str))
        return def_parsed if def_parsed is not None else Decimal(default_str)

    paidup = _bank_param("paid_up_capital_and_reserves_cr")
    nw = _bank_param("net_worth_cr")
    t12 = _bank_param("capital_funds_tier1_tier2_cr")
    cme_cur = _bank_param("existing_cme_total_cr")
    dir_eq_cur = _bank_param("existing_direct_equity_cme_cr")
    mb_pipe_cur = _bank_param("existing_mainboard_pipeline_cr")
    sme_pipe_cur = _bank_param("existing_sme_pipeline_cr")
    grp_cur = _bank_param("existing_industry_group_allotment_cr")
    if bid_sim is not None:
        sim_prop = to_decimal(bid_sim.proposed_application_cr)
        prop_app: Decimal | None = sim_prop if sim_prop is not None else Decimal("0")
        sim_allot = to_decimal(bid_sim.lot_floored_allotment_cr)
        exp_allot: Decimal | None = sim_allot if sim_allot is not None else Decimal("0")
    else:
        raw_prop = _bank_param("proposed_application_cr")
        prop_app = raw_prop if raw_prop is not None else Decimal("0")
        exp_allot = prop_app

    # Reconcile CME utilization 100% with policy.py (include Mainboard + SME IPO pipelines)
    total_cme_cur = (
        (cme_cur + mb_pipe_cur + sme_pipe_cur)
        if (cme_cur is not None and mb_pipe_cur is not None and sme_pipe_cur is not None)
        else None
    )
    direct_eq_cme_cur = (
        (dir_eq_cur + mb_pipe_cur + sme_pipe_cur)
        if (dir_eq_cur is not None and mb_pipe_cur is not None and sme_pipe_cur is not None)
        else None
    )

    lim_rows: list[tuple[str, Decimal | None, Decimal | None, Decimal | None]] = [
        ("RBI Aggregate CME (40% Paid-up & Reserves)", paidup * Decimal("0.40") if paidup is not None else None, total_cme_cur, prop_app),
        ("RBI Direct Equity CME (20% Paid-up & Reserves)", paidup * Decimal("0.20") if paidup is not None else None, direct_eq_cme_cur, prop_app),
        (
            "Internal Total SME IPO Limit (1.5% Net Worth)" if is_sme else "Internal Total Mainboard IPO Limit (15% Net Worth)",
            nw * (Decimal("0.015") if is_sme else Decimal("0.15")) if nw is not None else None,
            sme_pipe_cur if is_sme else mb_pipe_cur,
            prop_app,
        ),
        (
            "Internal Single SME Scrip Limit (1.5% Net Worth)" if is_sme else "Internal Single Mainboard Scrip Limit (10% Net Worth)",
            nw * (Decimal("0.015") if is_sme else Decimal("0.10")) if nw is not None else None,
            Decimal("0"),
            prop_app,
        ),
        ("RBI Single Borrower Limit (10% Tier I+II)", t12 * Decimal("0.10") if t12 is not None else None, Decimal("0"), prop_app),
        ("RBI Group Borrower Limit (15% Tier I+II)", t12 * Decimal("0.15") if t12 is not None else None, grp_cur, prop_app),
    ]
    if val_snap["upper"]["mcap"] is not None:
        lim_rows.append(
            ("BR Act Sec. 19(2) Cap (30% Investee Capital)", val_snap["upper"]["mcap"] * Decimal("0.30"), Decimal("0"), exp_allot if exp_allot is not None else Decimal("0"))
        )

    word_active_fields = {f.field_key: f for f in safe_bundle.fields if f.is_active or f.validation_status == "CONFLICT"}
    word_conflict_blocked = bool(bid_sizing_conflicts(word_active_fields, safe_bundle.exceptions)) or (
        bid_sim is not None and any(reason.startswith(BID_CONFLICT_NOTICE) for reason in bid_sim.blocking_reasons)
    )
    lim_tbl_data = []
    for l_lbl, l_amt, cur_u, add_u in lim_rows:
        if word_conflict_blocked:
            lim_tbl_data.append(
                [
                    (l_lbl, None),
                    (format_decimal(l_amt) if l_amt is not None else MASKED_PLACEHOLDER, None),
                    (format_decimal(cur_u) if cur_u is not None else MASKED_PLACEHOLDER, None),
                    (UNAVAILABLE_LABEL, None),
                    (UNAVAILABLE_LABEL, None),
                    (UNAVAILABLE_LABEL, None),
                    (BID_CONFLICT_NOTICE, None),
                ]
            )
            continue
        if l_amt is None or cur_u is None or add_u is None:
            lim_tbl_data.append(
                [
                    (l_lbl, None),
                    (format_decimal(l_amt) if l_amt is not None else MASKED_PLACEHOLDER, None),
                    (format_decimal(cur_u) if cur_u is not None else MASKED_PLACEHOLDER, None),
                    (UNAVAILABLE_LABEL, None),
                    (format_decimal(add_u) if add_u is not None else MASKED_PLACEHOLDER, None),
                    (UNAVAILABLE_LABEL, None),
                    ("MANUAL_REVIEW", None),
                ]
            )
            continue
        avail = l_amt - cur_u
        post_u = cur_u + add_u
        rem = l_amt - post_u
        lim_tbl_data.append(
            [
                (l_lbl, None),
                (format_decimal(l_amt), None),
                (format_decimal(cur_u), None),
                (format_decimal(avail), None),
                (format_decimal(add_u), None),
                (format_decimal(rem), None),
                ("PASS" if rem >= 0 else "FAIL", None),
            ]
        )
    _add_styled_table(
        doc,
        ["Regulatory / Internal Limit", "Limit (Cr)", "Current (Cr)", "Avail. (Cr)", "Proposed (Cr)", "Rem. Headroom (Cr)", "Status"],
        lim_tbl_data,
        right_align_cols={1, 2, 3, 4, 5},
        status_col=6,
    )
    if role != "AUDITOR":
        doc.add_paragraph(
            "Exposure limits use deal evidence and configured bank baselines. "
            "Default configuration values are illustrative and require reviewer verification."
        )

    if bid_sim is not None:
        conflict_blocked = word_conflict_blocked
        status = (
            BID_CONFLICT_NOTICE if conflict_blocked
            else "ELIGIBLE (Subject to Human IC Approval)" if bid_sim.is_deal_eligible
            else "BLOCKED"
        )
        max_app_disp = (
            MASKED_PLACEHOLDER
            if (role == "AUDITOR" or MASKED_PLACEHOLDER in bid_sim.max_valid_application_cr)
            else format_inr_cr(bid_sim.max_valid_application_cr)
        )
        sim_rows = [
            [("Deal Policy Eligibility Status", None), (status, "[CALCULATED]")],
            [("Proposed Bid Application / Expected Oversubscription", None), (f"{format_inr_cr(bid_sim.proposed_application_cr)} @ {bid_sim.expected_oversubscription_x}x QIB", "[CALCULATED]")],
            [("Expected Lot-Floored Allotment", None), (f"{bid_sim.lot_floored_allotment_shares:,} shares ({format_inr_cr(bid_sim.lot_floored_allotment_cr)}) | Lot Size: {bid_sim.lot_size}", "[CALCULATED]")],
            [("Post-Allotment Bank Holding vs Cap", None), (UNAVAILABLE_LABEL if conflict_blocked else f"{format_pct(bid_sim.post_allotment_bank_holding_pct)} vs < {format_pct(bid_sim.bank_holding_cap_pct)} ({'PASS' if bid_sim.bank_holding_pass else 'FAIL'})", "[CALCULATED]")],
            [("Max Compliant Allotment / Application Headroom", None), (f"Allotment <= {format_inr_cr(bid_sim.max_valid_allotment_cr)} | Application <= {max_app_disp}", "[CALCULATED]")],
            [("5% Stop-Loss Trigger Price", None), (format_inr(bid_sim.stop_loss_trigger_price), "[CALCULATED]")],
        ]
        _add_styled_table(doc, ["Bid Simulation & Headroom Parameter", "Deterministic Output"], sim_rows)
        for reason in bid_sim.blocking_reasons:
            doc.add_paragraph(reason)

    render_section_narrative(sec9, "")

    # =====================================================================
    # SECTION 10: Open Exceptions, Reviewer Comments & Human-Only IC Sign-Off
    # =====================================================================
    sec10 = _find_ic_section(safe_bundle, ["market_maker_liquidity", "exceptions_signoff", "exceptions", "sign_off"], 10)
    _add_section_heading(doc, 10, "Open Exceptions Summary, Reviewer Comments & Human-Only IC Sign-Off", sec10)
    if sec10 is not None:
        render_section_narrative(sec10, "")

    # Some templates omit narrative blocks when source tables are unavailable.
    for section_rec in safe_bundle.ic_sections:
        if section_rec.section_id not in rendered_sections:
            _add_prose_verification_callout(doc, section_rec)

    # 10.1 Exceptions Table
    if safe_bundle.exceptions:
        exc_rows = []
        for ex in safe_bundle.exceptions:
            res_txt = (
                f"Selected: {ex.selected_value} ({ex.selected_source or 'Verified'}) | Rationale: {ex.resolution_rationale or '—'}"
                if ex.status == "RESOLVED"
                else (ex.resolution_rationale or "Awaiting human reviewer resolution")
            )
            exc_rows.append(
                [
                    (ex.exception_id, None),
                    (ex.category, None),
                    (ex.severity, None),
                    (ex.target_key, None),
                    (ex.status, None),
                    (f"{ex.summary} | {res_txt}", None),
                ]
            )
        _add_styled_table(
            doc,
            ["ID", "Category", "Severity", "Target Key", "Status", "Summary & Reviewer Resolution"],
            exc_rows,
            status_col=4,
        )
    else:
        _add_tagged_paragraph(doc, "[PASS]", f"No exceptions logged for Revision v{safe_bundle.deal.active_revision}.")

    # 10.2 Reviewer Comments
    if safe_bundle.comments:
        cmt_rows = [
            [
                (c.created_at.strftime("%Y-%m-%d %H:%M UTC"), None),
                (f"{c.author} ({c.author_role})", None),
                (f"{c.target_type}:{c.target_key}", None),
                (c.body, None),
            ]
            for c in safe_bundle.comments
        ]
        _add_styled_table(doc, ["Timestamp", "Reviewer", "Target", "Reviewer Comment"], cmt_rows)
    else:
        _add_tagged_paragraph(doc, "[EXTRACTED]", f"No reviewer comments recorded in Revision v{safe_bundle.deal.active_revision}.")

    # 10.3 Human-Only Investment Committee Sign-Off Block (MANDATORY GOVERNANCE BLOCK)
    _add_callout_box(
        doc,
        "HUMAN-ONLY INVESTMENT COMMITTEE DECISION MANDATE",
        "AURIC is strictly a decision-support workbench. AURIC NEVER makes, recommends, or executes an investment decision. "
        "All bid approvals, deviations, pricing caps, and stop-loss authorizations MUST be independently deliberated and signed "
        "by authorized human Investment Committee members below.",
        fill_hex=HEX_LAVENDER,
        border_hex=HEX_PLUM,
        title_color=RGB_PLUM,
    )

    decision_rows = [
        [("Committee Decision (Tick One)", None), ("☐ Bid          ☐ Do Not Bid          ☐ Defer", None)],
        [("Approved Maximum Application (INR Cr)", None), ("₹ _____________________ Cr   |   Max Bid Price: ₹ _______________", None)],
        [("Approved Deviation / Conditions (if any)", None), ("______________________________________________________________________", None)],
    ]
    _add_styled_table(doc, ["Human-Only IC Determination", "Signatory Selection & Authorization"], decision_rows)

    signoff_rows = [
        [("Proposed By (Treasury Front Office / DCM Analyst)", None), ("", None), ("", None), ("", None)],
        [("Checked By (Head of DCM / Chief Dealer FI)", None), ("", None), ("", None), ("", None)],
        [("IPO Committee (Head of Treasury & FM / NCM-EE&FI)", None), ("", None), ("", None), ("", None)],
        [("Final Approval (CFO / Two IC Members in CFO Absence)", None), ("", None), ("", None), ("", None)],
    ]
    _add_styled_table(doc, ["Governance Stage", "Name", "Designation", "Signature & Date"], signoff_rows)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)
    return out_path


def convert_docx_to_pdf(docx_path: Path, out_pdf: Path) -> Path | None:
    """Convert a `.docx` file to `.pdf` using headless LibreOffice if `soffice` is available."""
    soffice = locate_soffice()
    if soffice is None:
        return None

    docx_path = Path(docx_path).resolve()
    out_pdf = Path(out_pdf)
    out_pdf.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="auric_pdf_") as tmp_str:
        tmp_dir = Path(tmp_str)
        profile_dir = tmp_dir / "lo_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        out_dir = tmp_dir / "out"
        out_dir.mkdir(parents=True, exist_ok=True)

        cmd = [
            str(soffice),
            f"-env:UserInstallation={profile_dir.resolve().as_uri()}",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(out_dir),
            str(docx_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        generated = out_dir / f"{docx_path.stem}.pdf"
        if proc.returncode != 0 or not generated.exists():
            return None
        shutil.copy2(generated, out_pdf)
        return out_pdf
