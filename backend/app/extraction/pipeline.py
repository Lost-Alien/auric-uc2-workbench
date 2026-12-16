"""End-to-End Pack Ingestion Orchestrator & Grounded IC Note Section Drafter.

Orchestrates multi-document IPO pack ingestion (RHP, NSE Post-Anchor, scanned
EN/HI Price Band Ads, Anchor Intimation Letter, Rating Rationale, AU Bank CME
PPTX, Redacted Investment Policy metadata, Public Snapshots, and Tier 6 legacy
Excel hygiene checks) and drafts the 10 standard IC Note sections with strict
confidentiality gating and post-generation numeric prose verification.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.contracts.schemas import (
    AnchorInvestorRow,
    CalculatedMetricRecord,
    ComplianceTestRecord,
    ConfidentialityTier,
    DealSummary,
    DocumentRecord,
    ExceptionRecord,
    ExtractedFieldRecord,
    ICNoteSection,
    PeerCompanyRow,
    SourceCitation,
)
from app.ingestion.pack_parsers import (
    ingest_document,
    parse_anchor_letter,
    parse_cme_pptx,
    parse_nse_post_anchor,
    parse_price_band_ad,
    parse_public_snapshot,
    parse_rating_rationale,
    parse_rhp,
    scan_legacy_excel_hygiene,
)
from app.llm.provider import (
    ConfidentialityViolationError,
    LLMProvider,
    OfflineMockProvider,
    verify_prose_numbers,
)
from app.storage.db import AuricStore


def _find_first(folder: Path, patterns: list[str]) -> Path | None:
    if not folder.exists():
        return None
    for pat in patterns:
        matches = sorted(folder.glob(pat))
        if matches:
            return matches[0]
    return None


def ingest_official_tonbo_pack(
    deal_id: str,
    pack_dir: Path | str,
    store: AuricStore | None,
    crops_dir: Path | str,
    llm_provider: LLMProvider | None = None,
    include_hindi_ad: bool = True,
) -> dict[str, Any]:
    """Ingest a complete UC2 IPO pack directory and return documents, fields, rows, hygiene & timing.

    Generalizes across any pack laid out with ``02_Public_Input_Data`` and
    ``03_Redacted_Internal_Data`` (or flat folder layout), never hardcoding issuer values.
    Any prior working ``.xlsx`` in ``04 Expected Output`` is scanned STRICTLY for hygiene
    warnings (``#REF!`` / PII sheets) and NEVER ingested as factual Tier 1-5 evidence.
    """
    t_total = time.perf_counter()
    root = Path(pack_dir)
    pub_dir = root / "02_Public_Input_Data" if (root / "02_Public_Input_Data").exists() else root
    int_dir = root / "03_Redacted_Internal_Data" if (root / "03_Redacted_Internal_Data").exists() else root
    out_dir = root / "04 Expected Output"

    crops = Path(crops_dir)
    crops.mkdir(parents=True, exist_ok=True)

    documents: list[DocumentRecord] = []
    fields: list[ExtractedFieldRecord] = []
    anchor_rows: list[AnchorInvestorRow] = []
    peer_rows: list[PeerCompanyRow] = []
    hygiene_findings: list[dict[str, Any]] = []
    timings: dict[str, float] = {}

    # 1. RHP (Tier 1 — Primary Authoritative Truth)
    rhp_path = _find_first(pub_dir, ["*RHP*.pdf", "*rhp*.pdf", "*Prospectus*.pdf"])
    if rhp_path:
        t0 = time.perf_counter()
        rhp_doc = ingest_document(
            deal_id=deal_id,
            file_path=rhp_path,
            doc_type="RHP",
            source_tier=1,
            confidentiality="PUBLIC",
            store=store,
            crops_dir=crops,
        )
        documents.append(rhp_doc)
        rhp_fields, rhp_peers = parse_rhp(rhp_doc, rhp_path, crops, llm_provider=llm_provider)
        fields.extend(rhp_fields)
        peer_rows.extend(rhp_peers)
        timings["rhp_sec"] = round(time.perf_counter() - t0, 3)

    # 2. NSE Post-Anchor Parameters (Tier 2 — Official Exchange Filing)
    nse_pa_path = _find_first(pub_dir, ["*POSTANCHOR*.pdf", "*PostAnchor*.pdf", "*post_anchor*.pdf"])
    if nse_pa_path:
        t0 = time.perf_counter()
        nse_doc = ingest_document(
            deal_id=deal_id,
            file_path=nse_pa_path,
            doc_type="EXCHANGE_FILING",
            source_tier=2,
            confidentiality="PUBLIC",
            store=store,
            crops_dir=crops,
        )
        documents.append(nse_doc)
        fields.extend(parse_nse_post_anchor(nse_doc, nse_pa_path, crops))
        timings["nse_post_anchor_sec"] = round(time.perf_counter() - t0, 3)

    # 3. NSE Issue Information Web-Print (Tier 2 — Official Exchange Filing)
    nse_info_path = _find_first(pub_dir, ["*Issue Information*NSE*.pdf", "*NSE*Issue*.pdf"])
    if nse_info_path and nse_info_path != nse_pa_path:
        t0 = time.perf_counter()
        nse_info_doc = ingest_document(
            deal_id=deal_id,
            file_path=nse_info_path,
            doc_type="EXCHANGE_FILING",
            source_tier=2,
            confidentiality="PUBLIC",
            store=store,
            crops_dir=crops,
        )
        documents.append(nse_info_doc)
        fields.extend(parse_nse_post_anchor(nse_info_doc, nse_info_path, crops))
        timings["nse_issue_info_sec"] = round(time.perf_counter() - t0, 3)

    # 4. English Price Band Newspaper Ad (Tier 2 — Scanned, Cached RapidOCR p.1)
    fe_ad_path = _find_first(pub_dir, ["*Price Band*FE*.pdf", "*Price_Band*EN*.pdf", "*Financial Express*.pdf"])
    if fe_ad_path:
        t0 = time.perf_counter()
        fe_doc = ingest_document(
            deal_id=deal_id,
            file_path=fe_ad_path,
            doc_type="PRICE_BAND_AD",
            source_tier=2,
            confidentiality="PUBLIC",
            store=store,
            crops_dir=crops,
            language="en",
        )
        documents.append(fe_doc)
        fields.extend(
            parse_price_band_ad(
                fe_doc,
                fe_ad_path,
                crops,
                store=store,
                llm_provider=llm_provider,
                full_doc=False,
            )
        )
        timings["price_band_fe_sec"] = round(time.perf_counter() - t0, 3)

    # 5. Hindi / Bilingual Price Band Newspaper Ad (Tier 2 — Scanned, Cached RapidOCR p.1)
    hi_ad_path = _find_first(pub_dir, ["*Price Band*Jansatta*.pdf", "*Price_Band*HI*.pdf", "*Jansatta*.pdf"])
    if hi_ad_path and include_hindi_ad:
        t0 = time.perf_counter()
        hi_doc = ingest_document(
            deal_id=deal_id,
            file_path=hi_ad_path,
            doc_type="PRICE_BAND_AD",
            source_tier=2,
            confidentiality="PUBLIC",
            store=store,
            crops_dir=crops,
            language="hi",
        )
        documents.append(hi_doc)
        fields.extend(
            parse_price_band_ad(
                hi_doc,
                hi_ad_path,
                crops,
                store=store,
                llm_provider=llm_provider,
                full_doc=False,
            )
        )
        timings["price_band_jansatta_sec"] = round(time.perf_counter() - t0, 3)

    # 6. Credit Rating Rationale (Tier 2 — External Rating Agency Filing)
    rating_path = _find_first(pub_dir, ["*Rating Rationale*.pdf", "*Rating*.pdf", "*CRISIL*.pdf", "*ICRA*.pdf", "*CARE*.pdf"])
    if rating_path:
        t0 = time.perf_counter()
        rating_doc = ingest_document(
            deal_id=deal_id,
            file_path=rating_path,
            doc_type="RATING_RATIONALE",
            source_tier=2,
            confidentiality="PUBLIC",
            store=store,
            crops_dir=crops,
        )
        documents.append(rating_doc)
        fields.extend(parse_rating_rationale(rating_doc, rating_path, crops))
        timings["rating_rationale_sec"] = round(time.perf_counter() - t0, 3)

    # 7. Anchor Intimation Letter (Tier 3 — Anchor Book)
    anchor_path = _find_first(pub_dir, ["*Anchor*Intimation*.pdf", "*Anchor*Letter*.pdf", "*Anchor*.pdf"])
    if anchor_path and anchor_path != nse_pa_path:
        t0 = time.perf_counter()
        anchor_doc = ingest_document(
            deal_id=deal_id,
            file_path=anchor_path,
            doc_type="ANCHOR_FILING",
            source_tier=3,
            confidentiality="PUBLIC",
            store=store,
            crops_dir=crops,
        )
        documents.append(anchor_doc)
        a_fields, a_rows = parse_anchor_letter(anchor_doc, anchor_path, crops)
        fields.extend(a_fields)
        anchor_rows.extend(a_rows)
        timings["anchor_letter_sec"] = round(time.perf_counter() - t0, 3)

    # 8. Internal CME Exposure PPTX (Tier 4 — INTERNAL_REDACTED)
    cme_path = _find_first(int_dir, ["*Capital Market Exposure*.pptx", "*CME*.pptx", "*.pptx"])
    if cme_path:
        t0 = time.perf_counter()
        cme_doc = ingest_document(
            deal_id=deal_id,
            file_path=cme_path,
            doc_type="CME_EXPOSURE",
            source_tier=4,
            confidentiality="INTERNAL_REDACTED",
            store=store,
            crops_dir=crops,
        )
        documents.append(cme_doc)
        fields.extend(parse_cme_pptx(cme_doc, cme_path))
        timings["cme_pptx_sec"] = round(time.perf_counter() - t0, 3)

    # 9. Redacted Investment Policy Extract (Tier 4 — INTERNAL_REDACTED, metadata + SHA-256 registry)
    pol_path = _find_first(int_dir, ["*Equity_Investments*Policy*.pdf", "*Equity_Investments*.pdf", "*Policy*.pdf"])
    if pol_path:
        t0 = time.perf_counter()
        pol_doc = ingest_document(
            deal_id=deal_id,
            file_path=pol_path,
            doc_type="INVESTMENT_POLICY",
            source_tier=4,
            confidentiality="INTERNAL_REDACTED",
            store=store,
            crops_dir=crops,
        )
        documents.append(pol_doc)
        timings["policy_registry_sec"] = round(time.perf_counter() - t0, 3)

    # 10. Public Portal Snapshot (Tier 5 — PUBLIC, with retrieved_at & staleness flag)
    snap_path = _find_first(pub_dir, ["*Chittorgarh*.docx", "*Investor*Gain*.docx", "*snapshot*.json", "*snapshot*.html"])
    if snap_path:
        t0 = time.perf_counter()
        mtime = datetime.fromtimestamp(snap_path.stat().st_mtime, tz=timezone.utc)
        snap_doc = ingest_document(
            deal_id=deal_id,
            file_path=snap_path,
            doc_type="PUBLIC_SNAPSHOT",
            source_tier=5,
            confidentiality="PUBLIC",
            store=store,
            crops_dir=crops,
            retrieved_at=mtime,
        )
        documents.append(snap_doc)
        fields.extend(parse_public_snapshot(snap_doc, snap_path))
        timings["public_snapshot_sec"] = round(time.perf_counter() - t0, 3)

    # 11. Legacy Excel Hygiene Scan (Tier 6 format/hygiene reference ONLY — NEVER factual input!)
    legacy_xlsx = _find_first(out_dir, ["*.xlsx"]) if out_dir.exists() else None
    if legacy_xlsx:
        t0 = time.perf_counter()
        hygiene_findings.extend(scan_legacy_excel_hygiene(legacy_xlsx))
        timings["legacy_hygiene_sec"] = round(time.perf_counter() - t0, 3)

    timings["total_sec"] = round(time.perf_counter() - t_total, 3)

    return {
        "deal_id": deal_id,
        "documents": documents,
        "fields": fields,
        "anchor_rows": anchor_rows,
        "peer_rows": peer_rows,
        "hygiene_findings": hygiene_findings,
        "timing_seconds": timings,
    }


# ---------------------------------------------------------------------------
# 10-Section Institutional IC Note Drafter (Mainboard / SME & OFS Adaptive)
# ---------------------------------------------------------------------------

_SECTION_SPECS: list[dict[str, Any]] = [
    {
        "order": 1,
        "key": "exec_summary",
        "name": "Executive Summary & Deal Snapshot",
        "field_keys": {
            "issuer_name",
            "symbol",
            "offer_structure",
            "offer_price_lower",
            "offer_price_upper",
            "total_offer_shares",
            "min_bid_lot_shares",
            "credit_rating",
            "issue_open_date",
            "issue_close_date",
        },
        "metric_prefixes": ("issue_size", "post_issue_mcap", "pe_", "stop_loss", "max_compliant"),
        "confidentiality": "PUBLIC",
    },
    {
        "order": 2,
        "key": "company_profile",
        "name": "Issuer Profile, Promoters & Business Overview",
        "field_keys": {
            "issuer_name",
            "cin",
            "incorporation_year",
            "registered_office",
            "promoters",
            "business_overview",
        },
        "metric_prefixes": (),
        "confidentiality": "PUBLIC",
    },
    {
        "order": 3,
        "key": "issue_structure",
        "name": "Offer Structure, Programme & Shareholding Pattern",
        "field_keys": {
            "offer_structure",
            "fresh_issue_shares",
            "ofs_shares",
            "total_offer_shares",
            "employee_reservation_shares",
            "employee_discount_inr",
            "face_value",
            "listing_exchanges",
            "designated_exchange",
            "brlm_names",
            "registrar_name",
            "anchor_date",
            "issue_open_date",
            "issue_close_date",
            "pre_issue_shares",
            "post_issue_shares",
            "promoter_shares_pre",
            "promoter_shares_post",
            "public_shares_pre",
            "public_shares_post",
            "qib_shares_ex_anchor",
            "nib_shares",
            "retail_shares",
            "max_qib_bid_shares",
            "max_qib_bid_inr",
        },
        "metric_prefixes": ("post_issue_free_float", "fresh_issue_size", "ofs_issue_size", "issue_size"),
        "confidentiality": "PUBLIC",
    },
    {
        "order": 4,
        "key": "objects_of_issue",
        "name": "Objects of the Offer & Proceeds Utilisation",
        "field_keys": {"offer_structure", "objects_of_issue", "fresh_issue_shares", "ofs_shares"},
        "metric_prefixes": ("fresh_issue_size", "ofs_issue_size"),
        "confidentiality": "PUBLIC",
    },
    {
        "order": 5,
        "key": "financial_performance",
        "name": "Restated Financial Performance & Balance Sheet Summary",
        "field_keys": {
            "revenue_fy24",
            "revenue_fy25",
            "revenue_fy26",
            "revenue_stub",
            "ebitda_fy24",
            "ebitda_fy25",
            "ebitda_fy26",
            "ebitda_stub",
            "pat_fy24",
            "pat_fy25",
            "pat_fy26",
            "pat_stub",
            "net_worth_fy26",
            "total_debt_fy26",
            "cash_equivalents_fy26",
            "ronw_fy26",
            "weighted_avg_ronw_3yr",
        },
        "metric_prefixes": ("revenue_", "ebitda_", "pat_", "debt_to_equity", "roe_", "roce_"),
        "confidentiality": "PUBLIC",
    },
    {
        "order": 6,
        "key": "valuation_peers",
        "name": "Valuation Analysis & Listed Peer Comparison",
        "field_keys": {
            "offer_price_lower",
            "offer_price_upper",
            "diluted_eps_fy26",
            "nav_per_share_fy26",
            "pe_upper_ad",
            "pe_lower_ad",
            "industry_peer_pe_avg",
            "mcap_lower_cr",
            "mcap_upper_cr",
            "ronw_fy26",
            "weighted_avg_ronw_3yr",
        },
        "metric_prefixes": ("post_issue_mcap", "eps_", "pe_", "ev_ebitda", "pb_"),
        "confidentiality": "PUBLIC",
    },
    {
        "order": 7,
        "key": "anchor_demand",
        "name": "Anchor Book Quality & Institutional Demand",
        "field_keys": {
            "anchor_shares",
            "anchor_price",
            "anchor_total_inr",
            "anchor_domestic_mf_shares",
            "anchor_domestic_mf_pct",
            "anchor_mf_count",
            "anchor_mf_scheme_count",
            "qib_subscription_x",
            "nib_subscription_x",
            "retail_subscription_x",
            "total_subscription_x",
            "gmp_inr",
        },
        "metric_prefixes": ("anchor_",),
        "confidentiality": "PUBLIC",
    },
    {
        "order": 8,
        "key": "risks_governance",
        "name": "Key Risk Factors, Contingent Liabilities & Credit Rating",
        "field_keys": {
            "credit_rating",
            "credit_rating_agency",
            "credit_rating_grade",
            "credit_rating_outlook",
            "short_term_rating",
            "rated_facilities_cr",
            "rating_date",
            "rating_drivers_summary",
            "contingent_liabilities_fy26",
            "top_risks",
        },
        "metric_prefixes": (),
        "confidentiality": "PUBLIC",
    },
    {
        "order": 9,
        "key": "policy_compliance",
        "name": "AU Bank Investment Policy & Exposure Compliance",
        "field_keys": {
            "cme_reg_limit_pct",
            "cme_internal_limit_pct",
            "cme_utilisation_pct",
            "cme_existing_exposure_cr",
            "cme_as_on_date",
            "credit_rating_grade",
            "credit_rating_outlook",
        },
        "metric_prefixes": ("bank_holding", "max_compliant", "cme_", "headroom", "proposed_bid"),
        "confidentiality": "INTERNAL_REDACTED",
    },
    {
        "order": 10,
        "key": "market_maker_liquidity",
        "name": "Liquidity, Lock-In & Post-Allotment Stop-Loss Governance",
        "field_keys": {
            "min_bid_lot_shares",
            "listing_exchanges",
            "designated_exchange",
            "offer_price_upper",
        },
        "metric_prefixes": ("stop_loss", "post_issue_free_float"),
        "confidentiality": "INTERNAL_REDACTED",
    },
]


def _collect_allowed_values(
    fields: list[ExtractedFieldRecord],
    metrics: list[CalculatedMetricRecord],
    compliance_tests: list[ComplianceTestRecord],
    anchor_rows: list[AnchorInvestorRow],
    peer_rows: list[PeerCompanyRow],
    exceptions: list[ExceptionRecord],
) -> list[str]:
    """Assemble the complete whitelist of verified numeric tokens for prose hallucination checks."""
    allowed: list[str] = []
    for f in fields:
        if f.value is not None:
            allowed.append(f.value)
        if f.raw_value is not None:
            allowed.append(f.raw_value)
    for m in metrics:
        if m.metric_name:
            allowed.append(m.metric_name)
        if m.result is not None:
            allowed.append(m.result)
        if m.display_value:
            allowed.append(m.display_value)
    for t in compliance_tests:
        for attr in (t.threshold, t.actual_value, t.limit_amount, t.current_utilisation, t.proposed_addition, t.post_bid_utilisation, t.headroom):
            if attr is not None:
                allowed.append(attr)
    if anchor_rows:
        allowed.append(str(len(anchor_rows)))
        for r in anchor_rows:
            allowed.extend([str(r.shares_allocated), r.pct_of_anchor, r.allocation_price, r.amount_inr])
    if peer_rows:
        allowed.append(str(len(peer_rows)))
        for p in peer_rows:
            for attr in (p.face_value, p.eps_diluted, p.pe_ratio, p.ronw_pct, p.nav_per_share):
                if attr is not None:
                    allowed.append(attr)
    if exceptions:
        allowed.append(str(len(exceptions)))
        allowed.append(str(sum(1 for e in exceptions if e.status == "OPEN")))
    return allowed


def _dedupe_citations(citations: list[SourceCitation]) -> list[SourceCitation]:
    seen: set[tuple[str, int | None, str]] = set()
    out: list[SourceCitation] = []
    for c in citations:
        key = (c.doc_id, c.page_number, c.section)
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out


_CONFIDENTIALITY_ORDER: dict[ConfidentialityTier, int] = {
    "PUBLIC": 0,
    "INTERNAL_REDACTED": 1,
    "RESTRICTED": 2,
}


def _truncate_word_boundary(text: str, max_len: int = 160) -> str:
    """Truncate text at a clean word boundary without slicing mid-word or mid-number."""
    cleaned = text.strip()
    if len(cleaned) <= max_len:
        return cleaned
    cutoff = cleaned[:max_len]
    if " " in cutoff:
        cutoff = cutoff.rsplit(" ", 1)[0]
    return cutoff.rstrip(" ,;:") + "..."


def draft_ic_sections(
    deal: DealSummary,
    fields: list[ExtractedFieldRecord],
    metrics: list[CalculatedMetricRecord],
    compliance_tests: list[ComplianceTestRecord],
    exceptions: list[ExceptionRecord],
    anchor_rows: list[AnchorInvestorRow],
    peer_rows: list[PeerCompanyRow],
    llm_provider: LLMProvider | None = None,
    documents: list[DocumentRecord] | None = None,
) -> list[ICNoteSection]:
    """Draft all 10 standard IC Note sections grounded strictly in verified facts and metrics.

    - Dynamically adapts to ``MAINBOARD`` vs ``SME`` and ``OFS_ONLY`` vs ``FRESH_ISSUE``.
    - Enforces confidentiality routing (propagates document-level confidentiality tiers
      PUBLIC < INTERNAL_REDACTED < RESTRICTED; never sends INTERNAL_REDACTED or RESTRICTED
      data to non-airgapped cloud providers; safely falls back to OfflineMockProvider).
    - Runs ``verify_prose_numbers()`` on every section and records ``prose_numeric_verified``
      plus any ``unverified_tokens``.
    """
    provider: LLMProvider = llm_provider or OfflineMockProvider()
    fallback_provider = OfflineMockProvider()

    conflict_keys = {e.target_key for e in exceptions if e.category == "CONFLICTING_VALUE" and e.status == "OPEN"}
    conflict_keys.update(f.field_key for f in fields if f.is_active and f.validation_status == "CONFLICT")
    active_fields = [
        f for f in fields
        if f.is_active
        and f.field_key not in conflict_keys
        and f.value is not None
        and f.value.strip()
        and f.validation_status not in {
            "CONFLICT", "MISSING_CRITICAL", "MISSING_NON_CRITICAL", "NOT_APPLICABLE",
        }
    ]
    # Older callers can supply calculations made from candidates before the conflict was excluded.
    blocked_keys = set(conflict_keys)
    while blocked_keys:
        dependent_keys = {m.metric_key for m in metrics if blocked_keys.intersection(m.upstream_keys)}
        if dependent_keys <= blocked_keys:
            break
        blocked_keys.update(dependent_keys)
    metrics = [m for m in metrics if m.metric_key not in blocked_keys]
    compliance_tests = [t for t in compliance_tests if blocked_keys.isdisjoint(t.upstream_keys)]

    doc_conf: dict[str, ConfidentialityTier] = {
        d.doc_id: d.confidentiality for d in (documents or [])
    }
    field_conf_by_id: dict[str, ConfidentialityTier] = {
        f.field_id: doc_conf.get(f.citation.doc_id, "PUBLIC") for f in active_fields
    }
    # If every document in the pack is non-public, enforce that confidentiality floor across all sections
    all_docs_floor: ConfidentialityTier = "PUBLIC"
    if documents:
        min_rank = min(_CONFIDENTIALITY_ORDER[d.confidentiality] for d in documents)
        all_docs_floor = next(k for k, v in _CONFIDENTIALITY_ORDER.items() if v == min_rank)

    allowed_values = _collect_allowed_values(
        active_fields, metrics, compliance_tests, anchor_rows, peer_rows, exceptions
    )

    sections: list[ICNoteSection] = []
    for spec in _SECTION_SPECS:
        sec_key: str = spec["key"]
        sec_name: str = spec["name"]
        base_conf: ConfidentialityTier = spec["confidentiality"]

        # Dynamic segment / structure adaptations
        is_applicable = True
        adaptation_note = ""
        if sec_key == "objects_of_issue" and deal.offer_structure == "OFS_ONLY":
            adaptation_note = (
                "Offer is a pure Offer for Sale (OFS_ONLY); the Issuer will receive nil proceeds "
                "and full net proceeds accrue to Selling Shareholders."
            )
        elif sec_key == "anchor_demand" and deal.segment == "SME" and not anchor_rows:
            is_applicable = False
            adaptation_note = "NOT APPLICABLE: SME IPO without an Anchor Investor portion."
        elif sec_key == "market_maker_liquidity":
            if deal.segment == "SME":
                sec_name = "SME Market Maker, Lot-Size Liquidity & Stop-Loss Governance"
                adaptation_note = (
                    "SME IPO mandatory Market Maker obligation and fixed lot-size post-listing liquidity "
                    "profile require explicit DCM verification."
                )
            else:
                adaptation_note = (
                    "Mainboard IPO post-listing liquidity assessment, Anchor lock-in overhang, "
                    "and post-allotment stop-loss monitoring covenant."
                )

        # Match relevant active fields (also match any dynamic fiscal year financial keys like revenue_fy23)
        matched_fields: list[ExtractedFieldRecord] = []
        for f in active_fields:
            if f.field_key in spec["field_keys"]:
                matched_fields.append(f)
            elif sec_key == "financial_performance" and f.category == "financial":
                matched_fields.append(f)
        # Deduplicate while preserving order
        seen_fids: set[str] = set()
        unique_fields: list[ExtractedFieldRecord] = []
        for f in matched_fields:
            if f.field_id not in seen_fids:
                seen_fids.add(f.field_id)
                unique_fields.append(f)

        # Match relevant calculated metrics
        prefixes: tuple[str, ...] = spec["metric_prefixes"]
        matched_metrics = [
            m
            for m in metrics
            if any(m.metric_key.startswith(p) for p in prefixes) or sec_key in m.affected_sections
        ]

        # Compute effective confidentiality as strictest tier across section spec, deal doc floor,
        # cited field documents, and metric input field documents (PUBLIC < INTERNAL_REDACTED < RESTRICTED).
        eff_tiers: list[ConfidentialityTier] = [base_conf, all_docs_floor]
        for f in unique_fields:
            eff_tiers.append(doc_conf.get(f.citation.doc_id, "PUBLIC"))
        for m in matched_metrics:
            for meta in m.inputs.values():
                fid = meta.get("field_id") if isinstance(meta, dict) else None
                if fid and fid in field_conf_by_id:
                    eff_tiers.append(field_conf_by_id[fid])
        sec_conf: ConfidentialityTier = max(eff_tiers, key=lambda t: _CONFIDENTIALITY_ORDER[t])

        # Build verified payload strictly from grounded facts/metrics (zero fabrication!)
        highlights: dict[str, Any] = {}
        for f in unique_fields:
            if f.value is not None and f.field_name not in highlights:
                highlights[f.field_name] = (
                    f"{f.value} {f.unit}".strip()
                    if f.unit != "TEXT"
                    else _truncate_word_boundary(f.value, 160)
                )
        for m in matched_metrics:
            if m.display_value and m.metric_name not in highlights:
                highlights[m.metric_name] = m.display_value

        if sec_key == "anchor_demand" and anchor_rows:
            highlights["Anchor Investors Count"] = str(len(anchor_rows))
        if sec_key == "valuation_peers" and peer_rows:
            highlights["Listed Industry Peers Count"] = str(len(peer_rows))
        if sec_key == "policy_compliance" and compliance_tests:
            highlights["Compliance Checks Evaluated"] = ", ".join(
                f"{t.rule_key}={t.status}" for t in compliance_tests[:8]
            )
        if exceptions:
            open_exc = [e for e in exceptions if e.status == "OPEN"]
            if open_exc and sec_key in {"exec_summary", "policy_compliance", "risks_governance"}:
                highlights["Open Exceptions Requiring Human Review"] = str(len(open_exc))

        payload: dict[str, Any] = {
            "issuer_name": deal.issuer_name,
            "symbol": deal.symbol,
            "segment": deal.segment,
            "offer_structure": deal.offer_structure,
            "is_applicable": is_applicable,
            "adaptation_note": adaptation_note,
            "highlights": highlights,
        }

        if not is_applicable:
            narrative = f"{adaptation_note} Marked Not Applicable for {deal.issuer_name} ({deal.segment} IPO)."
        elif not provider.is_local_airgapped and sec_conf in ("INTERNAL_REDACTED", "RESTRICTED"):
            # Strictly block outbound calls to non-airgapped cloud providers on non-public sections
            narrative = fallback_provider.draft_narrative(
                section_name=sec_name,
                verified_facts_payload=payload,
                confidentiality=sec_conf,
            )
        else:
            try:
                narrative = provider.draft_narrative(
                    section_name=sec_name,
                    verified_facts_payload=payload,
                    confidentiality=sec_conf,
                )
            except ConfidentialityViolationError:
                # Confidentiality gate blocked public cloud egress -> fall back to air-gapped deterministic draft!
                narrative = fallback_provider.draft_narrative(
                    section_name=sec_name,
                    verified_facts_payload=payload,
                    confidentiality=sec_conf,
                )
            except Exception:
                narrative = fallback_provider.draft_narrative(
                    section_name=sec_name,
                    verified_facts_payload=payload,
                    confidentiality=sec_conf,
                )

            if adaptation_note and adaptation_note.split(";")[0] not in narrative:
                narrative = f"{adaptation_note} {narrative}"

        is_clean, unverified_tokens = verify_prose_numbers(narrative, allowed_values)
        sources = _dedupe_citations([f.citation for f in unique_fields])

        sections.append(
            ICNoteSection(
                deal_id=deal.deal_id,
                revision_id=deal.active_revision,
                section_key=sec_key,
                section_name=sec_name,
                order_index=spec["order"],
                verified_facts=[f.field_id for f in unique_fields],
                calculated_facts=[m.metric_id for m in matched_metrics],
                narrative=narrative,
                prose_numeric_verified=is_clean,
                unverified_tokens=unverified_tokens,
                sources=sources,
                reviewer_status="DRAFT",
                is_applicable=is_applicable,
            )
        )

    return sections
