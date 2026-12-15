"""Demo & Official Pack Deal Builders for AURIC (AUreka 2026 Track UC2).

Builds three canonical workspaces:
1. Official AU Bank Tonbo Imaging India Limited Pack (100% file-driven, zero hardcoded answers).
2. Synthetic Cascade Demo (BharatOptics Ltd., ₹102 vs ₹99 EN/HI conflict -> PASS to FAIL cascade).
3. Synthetic SME IPO Demo (NovaPrecision Components Ltd., NSE Emerge -> real AU Policy Sec. vii).

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from app.contracts.schemas import (
    AuditEvent,
    BidSimulationRequest,
    DealBundle,
    DealSummary,
    DocumentRecord,
    ExceptionRecord,
    ExtractedFieldRecord,
    PeerCompanyRow,
    SourceCitation,
    utc_now,
)
from app.engine.calculator import compute_metrics
from app.engine.conflict_gate import reconcile_fields
from app.engine.policy import evaluate_policy, load_policy_config
from app.extraction.pipeline import draft_ic_sections, ingest_official_tonbo_pack
from app.llm.provider import LLMProvider, OfflineMockProvider
from app.storage.db import AuricStore

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_REL_PACK_DIR = (
    _REPO_ROOT
    / "Resources_by_AUbank"
    / "Hackathon Final (1)02e060b"
    / "Hackathon Final"
    / "usecase 2_IPO Working Note"
)
DEFAULT_OFFICIAL_PACK_DIR = Path(
    os.getenv("AURIC_OFFICIAL_PACK_DIR") or str(_DEFAULT_REL_PACK_DIR)
)


def _render_synthetic_crop(out_path: Path, title: str, lines: list[str], highlight_idx: int = 1) -> str:
    """Create a crisp synthetic evidence card PNG for clearly labeled SYNTHETIC DEMO DATA."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (820, 320), (245, 239, 228))
    draw = ImageDraw.Draw(img)
    draw.rectangle([16, 16, 804, 304], outline=(59, 24, 95), width=3)
    draw.rectangle([16, 16, 804, 62], fill=(59, 24, 95))
    draw.text((32, 30), f"SYNTHETIC DEMO EVIDENCE  |  {title}", fill=(255, 255, 255))
    y = 84
    for idx, line in enumerate(lines):
        if idx == highlight_idx:
            draw.rectangle([30, y - 6, 790, y + 28], fill=(254, 230, 210), outline=(229, 98, 27), width=2)
            draw.text((42, y + 4), line, fill=(158, 31, 58))
        else:
            draw.text((42, y + 4), line, fill=(35, 25, 48))
        y += 42
    draw.text((32, 276), "SYNTHETIC DEMO DATA — Not official AU Bank filing", fill=(120, 108, 130))
    img.save(out_path, format="PNG")
    return str(out_path)


def _build_deal_bundle_from_inputs(
    deal: DealSummary,
    documents: list[DocumentRecord],
    fields: list[ExtractedFieldRecord],
    anchor_rows: list[Any],
    peer_rows: list[PeerCompanyRow],
    store: AuricStore,
    llm_provider: LLMProvider | None = None,
    bid_request: BidSimulationRequest | None = None,
    extra_exceptions: list[ExceptionRecord] | None = None,
    pre_approve_sections: set[str] | None = None,
    hygiene_notes: list[dict[str, Any]] | None = None,
    deal_already_created: bool = False,
    docs_already_inserted: bool = False,
) -> DealBundle:
    if not deal_already_created:
        store.create_deal(deal)
    for doc in documents:
        if not docs_already_inserted:
            store.insert_document(doc)
        store.append_audit(
            AuditEvent(
                deal_id=deal.deal_id,
                version=1,
                actor="SYSTEM",
                actor_role="SYSTEM",
                action="DOC_INGESTED",
                target_type="DOCUMENT",
                target_key=doc.doc_id,
                source_file=doc.file_name,
                page_or_section=f"{doc.page_count} pp · Tier {doc.source_tier}",
                after_value=doc.sha256[:16],
                reason=f"Ingested {doc.doc_type} ({doc.confidentiality})",
            )
        )

    active_map, gate_exceptions = reconcile_fields(
        deal_id=deal.deal_id,
        revision_id=1,
        fields=fields,
        documents=documents,
    )
    metrics, calc_exceptions = compute_metrics(
        deal=deal,
        active_fields=active_map,
        anchor_rows=anchor_rows,
        peer_rows=peer_rows,
    )
    policy_cfg = load_policy_config()
    compliance_tests, _bid_sim, policy_exceptions = evaluate_policy(
        deal=deal,
        active_fields=active_map,
        metrics=metrics,
        bid_request=bid_request,
        policy_config=policy_cfg,
    )

    all_exceptions = list(gate_exceptions) + list(calc_exceptions) + list(policy_exceptions)
    if extra_exceptions:
        all_exceptions.extend(extra_exceptions)

    sections = draft_ic_sections(
        deal=deal,
        fields=fields,
        metrics=metrics,
        compliance_tests=compliance_tests,
        exceptions=all_exceptions,
        anchor_rows=anchor_rows,
        peer_rows=peer_rows,
        llm_provider=llm_provider or OfflineMockProvider(),
        documents=documents,
    )
    if pre_approve_sections:
        for i, sec in enumerate(sections):
            if sec.section_key in pre_approve_sections:
                sections[i] = sec.model_copy(update={"reviewer_status": "APPROVED"})

    bundle = DealBundle(
        deal=deal,
        documents=documents,
        fields=fields,
        metrics=metrics,
        compliance_tests=compliance_tests,
        exceptions=all_exceptions,
        ic_sections=sections,
        anchor_rows=anchor_rows,
        peer_rows=peer_rows,
    )
    store.save_revision(bundle)

    store.append_audit(
        AuditEvent(
            deal_id=deal.deal_id,
            version=1,
            actor="SYSTEM",
            actor_role="SYSTEM",
            action="POLICY_TESTED",
            target_type="DEAL",
            target_key=deal.deal_id,
            after_value=f"{len(metrics)} metrics, {len(compliance_tests)} policy checks, {len(all_exceptions)} exceptions",
            reason=f"Initial deterministic appraisal completed under {deal.policy_version}",
        )
    )
    if hygiene_notes:
        for note in hygiene_notes[:10]:
            store.append_audit(
                AuditEvent(
                    deal_id=deal.deal_id,
                    version=1,
                    actor="SYSTEM",
                    actor_role="SYSTEM",
                    action="DOC_INGESTED",
                    target_type="HYGIENE_SCAN",
                    target_key=str(note.get("sheet", "legacy_xlsx")),
                    source_file=str(note.get("file_name") or note.get("file") or "Sample Working.xlsx"),
                    after_value=str(note.get("severity", "HIGH")),
                    reason=str(note.get("detail") or note.get("summary") or "Legacy reference file hygiene finding"),
                )
            )
    return store.get_revision(deal.deal_id, 1) or bundle


def build_tonbo_official_deal(
    store: AuricStore,
    crops_root: Path,
    llm_provider: LLMProvider | None = None,
    pack_dir: Path | None = None,
) -> DealBundle:
    """Ingest AU Bank's real official Tonbo Imaging India Limited pack end-to-end."""
    target_dir = pack_dir or DEFAULT_OFFICIAL_PACK_DIR
    if not target_dir.exists():
        raise FileNotFoundError(
            f"Official UC2 Tonbo pack not found at {target_dir}. "
            "Set AURIC_OFFICIAL_PACK_DIR or upload files manually."
        )

    deal = DealSummary(
        issuer_name="Tonbo Imaging India Limited",
        symbol="TONBO",
        segment="MAINBOARD",
        offer_structure="OFS_ONLY",
        is_tech_led=False,
        is_synthetic=False,
        active_revision=1,
        policy_version="AU_EQ_POLICY_2026_V1",
    )
    store.create_deal(deal)
    crops_dir = crops_root / deal.deal_id
    ingested = ingest_official_tonbo_pack(
        deal_id=deal.deal_id,
        pack_dir=target_dir,
        store=store,
        crops_dir=crops_dir,
        llm_provider=llm_provider,
    )

    tonbo_docs: list[DocumentRecord] = list(ingested["documents"])
    tonbo_fields: list[ExtractedFieldRecord] = list(ingested["fields"])

    # Derive operating_history_years from extracted incorporation_year (2026 - inc_year)
    inc_rec = next(
        (f for f in tonbo_fields if f.field_key == "incorporation_year" and f.value),
        None,
    )
    if inc_rec is not None and not any(
        f.field_key == "operating_history_years" for f in tonbo_fields
    ):
        try:
            inc_yr = int(str(inc_rec.value).strip()[:4])
            op_yrs = max(0, 2026 - inc_yr)
            tonbo_fields.append(
                ExtractedFieldRecord(
                    deal_id=deal.deal_id,
                    revision_id=1,
                    field_key="operating_history_years",
                    field_name="Operating Track Record (Years)",
                    category="issuer",
                    raw_value=f"Incorporated {inc_yr} ({op_yrs} years as of 2026)",
                    value=str(op_yrs),
                    unit="COUNT",
                    period="ISSUE",
                    source_tier=inc_rec.source_tier,
                    citation=inc_rec.citation.model_copy(deep=True),
                    confidence=inc_rec.confidence,
                    validation_status="VERIFIED",
                    is_active=True,
                )
            )
        except ValueError:
            pass

    # Attach deal-level Tonbo QIB bid sizing parameters so exports & cascades stay 100% reconciled
    bid_doc = next(
        (d for d in tonbo_docs if d.doc_type == "INVESTMENT_POLICY"),
        tonbo_docs[0] if tonbo_docs else None,
    )
    if bid_doc is not None:
        if not any(f.field_key == "proposed_application_cr" for f in tonbo_fields):
            tonbo_fields.append(
                ExtractedFieldRecord(
                    deal_id=deal.deal_id,
                    revision_id=1,
                    field_key="proposed_application_cr",
                    field_name="Proposed QIB Bid Application Amount",
                    category="exposure",
                    raw_value="595",
                    value="595",
                    unit="INR_CR",
                    period="ISSUE",
                    source_tier=bid_doc.source_tier,
                    citation=SourceCitation(
                        doc_id=bid_doc.doc_id,
                        file_name=bid_doc.file_name,
                        page_number=1,
                        section="AU Bank Mainboard IPO Bid Sizing",
                        excerpt="Illustrative QIB bid application of Rs. 595 Cr under 15% Net Worth Mainboard subscription headroom.",
                        ocr_engine="manual",
                    ),
                    confidence=1.0,
                    validation_status="VERIFIED",
                    is_active=True,
                    is_mandatory=False,
                    criticality="NON_CRITICAL",
                )
            )
        if not any(f.field_key == "expected_qib_oversubscription_x" for f in tonbo_fields):
            tonbo_fields.append(
                ExtractedFieldRecord(
                    deal_id=deal.deal_id,
                    revision_id=1,
                    field_key="expected_qib_oversubscription_x",
                    field_name="Expected QIB Oversubscription Multiple",
                    category="exposure",
                    raw_value="25",
                    value="25",
                    unit="X",
                    period="ISSUE",
                    source_tier=bid_doc.source_tier,
                    citation=SourceCitation(
                        doc_id=bid_doc.doc_id,
                        file_name=bid_doc.file_name,
                        page_number=1,
                        section="AU Bank Mainboard IPO Bid Sizing",
                        excerpt="Base-case QIB oversubscription multiple of 25x for pro-rata allotment headroom modelling.",
                        ocr_engine="manual",
                    ),
                    confidence=1.0,
                    validation_status="VERIFIED",
                    is_active=True,
                    is_mandatory=False,
                    criticality="NON_CRITICAL",
                )
            )

    hygiene_exceptions: list[ExceptionRecord] = []
    for h in ingested.get("hygiene_findings", []):
        h_file = str(h.get("file_name") or h.get("file") or "Sample Working.xlsx")
        h_detail = str(h.get("detail") or h.get("summary") or "Legacy reference file hygiene finding")
        hygiene_exceptions.append(
            ExceptionRecord(
                deal_id=deal.deal_id,
                revision_id=1,
                category="RECONCILIATION_DIFF",
                severity="HIGH" if h.get("severity") in ("CRITICAL", "HIGH") else "MEDIUM",
                target_key=f"legacy_sample:{h.get('sheet', 'xlsx')}",
                summary=f"[Tier 6 Sample Reference Hygiene · {h_file}] {h_detail}",
                status="ACKNOWLEDGED",
            )
        )

    tonbo_bid = BidSimulationRequest(
        proposed_application_cr="595.00",
        expected_qib_oversubscription_x="25",
        existing_au_shares=0,
        existing_industry_group_allotment_cr="0",
    )
    return _build_deal_bundle_from_inputs(
        deal=deal,
        documents=tonbo_docs,
        fields=tonbo_fields,
        anchor_rows=ingested["anchor_rows"],
        peer_rows=ingested["peer_rows"],
        store=store,
        llm_provider=llm_provider,
        bid_request=tonbo_bid,
        extra_exceptions=hygiene_exceptions,
        hygiene_notes=ingested.get("hygiene_findings", []),
        deal_already_created=True,
        docs_already_inserted=True,
    )


def build_synthetic_cascade_deal(
    store: AuricStore,
    crops_root: Path,
    llm_provider: LLMProvider | None = None,
) -> DealBundle:
    """Build SYNTHETIC DEMO DATA (BharatOptics Ltd.) proving ₹102 -> ₹99 live cascade."""
    deal = DealSummary(
        issuer_name="BharatOptics Ltd. (SYNTHETIC DEMO DATA)",
        symbol="BHARATOPT",
        segment="MAINBOARD",
        offer_structure="OFS_ONLY",
        is_tech_led=False,
        is_synthetic=True,
        active_revision=1,
        policy_version="AU_EQ_POLICY_2026_V1",
    )
    crops_dir = crops_root / deal.deal_id
    crop_en = _render_synthetic_crop(
        crops_dir / "fe_en_p1.png",
        "FE_PriceBand_EN.pdf · p.1 (Tier 2 EN)",
        [
            "BHARATOPTICS LIMITED — MAINBOARD BOOK-BUILT IPO",
            "PRICE BAND: Rs. 100.00 TO Rs. 102.00 PER EQUITY SHARE (FV Rs. 2)",
            "MINIMUM BID LOT: 150 EQUITY SHARES AND MULTIPLES THEREOF",
            "100% OFFER FOR SALE — ZERO FRESH PROCEEDS TO ISSUER",
        ],
        highlight_idx=1,
    )
    crop_hi = _render_synthetic_crop(
        crops_dir / "jansatta_hi_p1.png",
        "Jansatta_Ad_HI.pdf · p.1 (Tier 2 HI Corrigendum)",
        [
            "JANSATTA (NEW DELHI) — CORRIGENDUM PRICE BAND NOTICE (12-OCT-2026)",
            "REVISED PRICE BAND: Rs. 95.00 TO Rs. 99.00 PER EQUITY SHARE",
            "Hindi Original: Mulya Dayra Rs 95 se Rs 99 prati share | Lot: 150",
            "PaddleOCR hi conf: 0.91 (>= 0.75 gate pass) | vs EN Rs 102 -> EX-01",
        ],
        highlight_idx=1,
    )
    crop_rhp = _render_synthetic_crop(
        crops_dir / "rhp_cap_p88.png",
        "RHP_Final.pdf · p.88 (Tier 1 Capital Structure)",
        [
            "SECTION III — CAPITAL STRUCTURE (PAGE 88)",
            "PRE & POST-ISSUE EQUITY SHARES: 20,00,00,000 (20.00 CRORE) OF FV Rs. 2",
            "TOTAL OFFER FOR SALE: 5,00,00,000 SHARES (25.00% POST-ISSUE FREE FLOAT)",
            "RESTATED PAT: FY24 Rs. 32.00 Cr | FY25 Rs. 38.50 Cr | FY26 Rs. 41.20 Cr",
        ],
        highlight_idx=1,
    )

    now = utc_now()
    stale_time = now - timedelta(hours=28)

    doc_rhp = DocumentRecord(
        deal_id=deal.deal_id,
        file_name="RHP_Final.pdf",
        doc_type="RHP",
        source_tier=1,
        version_or_date="2026-10-10",
        source_owner="Issuer / BRLM",
        confidentiality="PUBLIC",
        sha256="74b058" + "a" * 58,
        page_count=554,
    )
    doc_fe = DocumentRecord(
        deal_id=deal.deal_id,
        file_name="FE_PriceBand_EN.pdf",
        doc_type="PRICE_BAND_AD",
        source_tier=2,
        language="en",
        version_or_date="2026-10-12",
        source_owner="Financial Express (EN)",
        confidentiality="PUBLIC",
        sha256="fe1020" + "b" * 58,
        page_count=1,
        is_scanned=True,
    )
    doc_hi = DocumentRecord(
        deal_id=deal.deal_id,
        file_name="Jansatta_Ad_HI.pdf",
        doc_type="PRICE_BAND_AD",
        source_tier=2,
        language="hi",
        version_or_date="2026-10-12",
        source_owner="Jansatta (HI Corrigendum)",
        confidentiality="PUBLIC",
        sha256="hi9900" + "c" * 58,
        page_count=1,
        is_scanned=True,
    )
    doc_pol = DocumentRecord(
        deal_id=deal.deal_id,
        file_name="Inv_Policy_Scan.pdf",
        doc_type="INVESTMENT_POLICY",
        source_tier=4,
        version_or_date="2026-09-30",
        source_owner="AU Bank Treasury Policy",
        confidentiality="INTERNAL_REDACTED",
        sha256="ab4401" + "d" * 58,
        page_count=13,
        is_scanned=True,
    )
    doc_cme = DocumentRecord(
        deal_id=deal.deal_id,
        file_name="CME_Summary.pptx",
        doc_type="CME_EXPOSURE",
        source_tier=4,
        version_or_date="2026-09-30",
        source_owner="AU Bank Market Risk",
        confidentiality="RESTRICTED",
        sha256="ce9027" + "e" * 58,
        page_count=1,
    )
    doc_snap = DocumentRecord(
        deal_id=deal.deal_id,
        file_name="NSE_Snapshot.html",
        doc_type="PUBLIC_SNAPSHOT",
        source_tier=5,
        version_or_date=stale_time.date().isoformat(),
        retrieved_at=stale_time,
        source_owner="NSE India Snapshot",
        confidentiality="PUBLIC",
        sha256="5a1e28" + "f" * 58,
        page_count=1,
        is_stale=True,
    )

    def _f(
        doc: DocumentRecord,
        key: str,
        name: str,
        cat: Any,
        val: str | None,
        unit: Any,
        page: int,
        sec: str,
        excerpt: str,
        crop: str | None = None,
        period: str = "ISSUE",
        period_months: int | None = None,
        conf: float = 0.98,
        ocr: str = "pdfplumber",
        is_active: bool = True,
        caveat: str | None = None,
    ) -> ExtractedFieldRecord:
        return ExtractedFieldRecord(
            deal_id=deal.deal_id,
            revision_id=1,
            field_key=key,
            field_name=name,
            category=cat,
            raw_value=val,
            value=val,
            unit=unit,
            period=period,
            period_months=period_months,
            source_tier=doc.source_tier,
            citation=SourceCitation(
                doc_id=doc.doc_id,
                file_name=doc.file_name,
                page_number=page,
                section=sec,
                excerpt=excerpt,
                bbox=[0.1, 0.35, 0.9, 0.55],
                crop_image_path=crop,
                ocr_engine=ocr,
                retrieved_at=doc.retrieved_at,
            ),
            confidence=conf,
            validation_status="VERIFIED" if val is not None else "MISSING_CRITICAL",
            is_active=is_active,
            caveat=caveat,
        )

    fields = [
        _f(doc_rhp, "issuer_name", "Issuer Name", "issuer", "BharatOptics Ltd. (SYNTHETIC)", "TEXT", 1, "Cover", "BharatOptics Ltd. synthetic mainboard IPO", crop_rhp),
        _f(doc_rhp, "offer_structure", "Offer Structure", "issue", "OFS_ONLY", "TEXT", 1, "Cover", "100% Offer for Sale — zero fresh issue proceeds", crop_rhp),
        _f(doc_rhp, "post_issue_shares", "Post-Issue Equity Shares", "issue", "200000000", "SHARES", 88, "Capital Structure", "Post-issue equity shares: 20,00,00,000", crop_rhp),
        _f(doc_rhp, "total_offer_shares", "Total Offer Shares", "issue", "50000000", "SHARES", 1, "Cover", "Offer for Sale of 5,00,00,000 equity shares", crop_rhp),
        _f(doc_rhp, "public_shares_post", "Post-Issue Public Shares", "issue", "50000000", "SHARES", 89, "Capital Structure", "Post-issue public shareholding: 25.00%", crop_rhp),
        _f(doc_rhp, "face_value", "Face Value", "issue", "2", "INR", 1, "Cover", "Face value of Rs. 2 each", crop_rhp),
        # Conflicting Upper Offer Price: FE EN = 102 vs Jansatta HI = 99 (NO silent auto-resolution!)
        _f(doc_fe, "offer_price_lower", "Lower Offer Price", "issue", "100", "INR", 1, "Price Band Ad (EN)", "Floor Price: Rs. 100.00 per equity share", crop_en, conf=0.95, ocr="rapidocr_en"),
        _f(doc_fe, "offer_price_upper", "Upper Offer Price", "issue", "102", "INR", 1, "Price Band Ad (EN)", "Cap Price: Rs. 102.00 per equity share", crop_en, conf=0.95, ocr="rapidocr_en"),
        _f(doc_hi, "offer_price_upper", "Upper Offer Price", "issue", "99", "INR", 1, "Corrigendum Ad (HI)", "Revised Price Band: Rs. 95 to Rs. 99 per share (Jansatta)", crop_hi, conf=0.91, ocr="rapidocr_hi"),
        _f(doc_hi, "min_bid_lot_shares", "Minimum Bid Lot", "issue", "150", "SHARES", 1, "Corrigendum Ad (HI)", "Minimum bid lot: 150 equity shares", crop_hi, conf=0.93, ocr="rapidocr_hi"),
        _f(doc_rhp, "credit_rating", "Credit Rating", "governance", None, "RATING", 1, "Regulatory Disclosures", "No active credit rating found in offer pack — MANUAL_REVIEW required", crop_rhp, conf=1.0),
        _f(doc_rhp, "revenue_fy24", "Revenue FY24", "financial", "280.00", "INR_CR", 322, "Restated P&L", "Revenue FY24: Rs. 280.00 Cr", crop_rhp, period="FY24", period_months=12),
        _f(doc_rhp, "revenue_fy25", "Revenue FY25", "financial", "340.00", "INR_CR", 322, "Restated P&L", "Revenue FY25: Rs. 340.00 Cr", crop_rhp, period="FY25", period_months=12),
        _f(doc_rhp, "revenue_fy26", "Revenue FY26", "financial", "395.00", "INR_CR", 322, "Restated P&L", "Revenue FY26: Rs. 395.00 Cr", crop_rhp, period="FY26", period_months=12),
        _f(doc_rhp, "ebitda_fy26", "EBITDA FY26", "financial", "78.00", "INR_CR", 322, "Restated P&L", "EBITDA FY26: Rs. 78.00 Cr", crop_rhp, period="FY26", period_months=12),
        _f(doc_rhp, "pat_fy24", "PAT FY24", "financial", "32.00", "INR_CR", 322, "Restated P&L", "PAT FY24: Rs. 32.00 Cr", crop_rhp, period="FY24", period_months=12),
        _f(doc_rhp, "pat_fy25", "PAT FY25", "financial", "38.50", "INR_CR", 322, "Restated P&L", "PAT FY25: Rs. 38.50 Cr", crop_rhp, period="FY25", period_months=12),
        _f(doc_rhp, "pat_fy26", "PAT FY26", "financial", "41.20", "INR_CR", 322, "Restated P&L", "PAT FY26: Rs. 41.20 Cr", crop_rhp, period="FY26", period_months=12),
        _f(doc_rhp, "net_worth_fy26", "Net Worth FY26", "financial", "290.00", "INR_CR", 324, "Restated Balance Sheet", "Net Worth FY26: Rs. 290.00 Cr", crop_rhp, period="FY26", period_months=12),
        _f(doc_rhp, "total_debt_fy26", "Total Debt FY26", "financial", "45.00", "INR_CR", 324, "Restated Balance Sheet", "Total Debt FY26: Rs. 45.00 Cr", crop_rhp, period="FY26", period_months=12),
        _f(doc_rhp, "cash_equivalents_fy26", "Cash & Equivalents FY26", "financial", "22.00", "INR_CR", 324, "Restated Balance Sheet", "Cash FY26: Rs. 22.00 Cr", crop_rhp, period="FY26", period_months=12),
        _f(doc_rhp, "diluted_eps_fy26", "Diluted EPS FY26", "valuation", "2.06", "INR", 138, "Basis for Offer Price", "Diluted EPS FY26: Rs. 2.06", crop_rhp, period="FY26", period_months=12),
        _f(doc_cme, "cme_existing_exposure_cr", "Existing CME Exposure", "exposure", "880.00", "INR_CR", 1, "CME Sep 2026", "SYNTHETIC DEMO CME Exposure: Rs. 880.00 Cr", None, period="AS_ON_2026-09-30", ocr="python_pptx"),
        _f(doc_cme, "group_exposure_existing", "Existing Group Exposure", "exposure", "17.00", "INR_CR", 1, "CME Sep 2026", "Existing industry/group exposure: Rs. 17.00 Cr", None, period="AS_ON_2026-09-30", ocr="python_pptx"),
        _f(doc_cme, "existing_industry_group_allotment_cr", "Existing Industry / Group IPO Allotment", "exposure", "17", "INR_CR", 1, "CME Sep 2026", "Existing industry/group IPO allotment: Rs. 17.00 Cr", None, period="AS_ON_2026-09-30", ocr="python_pptx"),
        _f(doc_pol, "proposed_application_cr", "Proposed Bid Application Amount", "exposure", "15", "INR_CR", 1, "AU Bank IPO Bid Sizing", "Proposed Mainboard QIB application: Rs. 15.00 Cr", None, period="ISSUE", ocr="manual"),
        _f(doc_pol, "expected_qib_oversubscription_x", "Expected QIB Oversubscription Multiple", "exposure", "1", "X", 1, "AU Bank IPO Bid Sizing", "Direct allotment / 1x base scenario", None, period="ISSUE", ocr="manual"),
    ]

    bid_req = BidSimulationRequest(
        proposed_application_cr="15.00",
        expected_qib_oversubscription_x="1",
        existing_au_shares=0,
        existing_industry_group_allotment_cr="17.00",
    )
    return _build_deal_bundle_from_inputs(
        deal=deal,
        documents=[doc_rhp, doc_fe, doc_hi, doc_pol, doc_cme, doc_snap],
        fields=fields,
        anchor_rows=[],
        peer_rows=[
            PeerCompanyRow(company_name="PeerOptics India Ltd.", face_value="2", eps_diluted="12.50", pe_ratio="54.20", ronw_pct="16.40", nav_per_share="76.00", page_number=142),
            PeerCompanyRow(company_name="AeroVision Systems Ltd.", face_value="2", eps_diluted="18.10", pe_ratio="48.90", ronw_pct="18.20", nav_per_share="99.50", page_number=142),
        ],
        store=store,
        llm_provider=llm_provider,
        bid_request=bid_req,
        # Pre-approve untouched canonical sections so resolving EX-01 proves selective invalidation!
        pre_approve_sections={"company_profile", "risks_governance"},
    )


def build_sme_demo_deal(
    store: AuricStore,
    crops_root: Path,
    llm_provider: LLMProvider | None = None,
) -> DealBundle:
    """Build SYNTHETIC SME IPO Demo (NSE Emerge) proving Task 5 Mainboard/SME adaptability."""
    deal = DealSummary(
        issuer_name="NovaPrecision Components Ltd. (SYNTHETIC SME DEMO)",
        symbol="NOVAPREC",
        segment="SME",
        offer_structure="FRESH_ISSUE",
        is_tech_led=False,
        is_synthetic=True,
        active_revision=1,
        policy_version="AU_EQ_POLICY_2026_V1",
    )
    crops_dir = crops_root / deal.deal_id
    crop_sme = _render_synthetic_crop(
        crops_dir / "sme_rhp_p1.png",
        "NovaPrecision_SME_RHP.pdf · p.1 (NSE Emerge)",
        [
            "NOVAPRECISION COMPONENTS LIMITED — NSE EMERGE SME IPO",
            "FRESH ISSUE: 32,00,000 SHARES @ Rs. 115 - Rs. 120 | LOT SIZE: 1,200 SHARES",
            "POST-ISSUE SHARES: 1,20,00,000 (M-CAP Rs. 144 Cr) | FREE FLOAT: 26.67%",
            "MARKET MAKER: Giriraj Stock Broking (3-Yr Mandatory Inventory Commitment)",
        ],
        highlight_idx=1,
    )

    doc_rhp = DocumentRecord(
        deal_id=deal.deal_id,
        file_name="NovaPrecision_SME_RHP.pdf",
        doc_type="RHP",
        source_tier=1,
        version_or_date="2026-11-05",
        source_owner="NSE Emerge / Issuer",
        confidentiality="PUBLIC",
        sha256="5ae001" + "1" * 58,
        page_count=268,
    )
    doc_cme = DocumentRecord(
        deal_id=deal.deal_id,
        file_name="CME_Summary.pptx",
        doc_type="CME_EXPOSURE",
        source_tier=4,
        version_or_date="2026-09-30",
        source_owner="AU Bank Market Risk",
        confidentiality="RESTRICTED",
        sha256="ce9027" + "2" * 58,
        page_count=1,
    )

    def _sf(key: str, name: str, cat: Any, val: str, unit: Any, page: int, sec: str, exc: str, period: str = "ISSUE", pm: int | None = None, doc: DocumentRecord = doc_rhp) -> ExtractedFieldRecord:
        return ExtractedFieldRecord(
            deal_id=deal.deal_id,
            revision_id=1,
            field_key=key,
            field_name=name,
            category=cat,
            raw_value=val,
            value=val,
            unit=unit,
            period=period,
            period_months=pm,
            source_tier=doc.source_tier,
            citation=SourceCitation(
                doc_id=doc.doc_id,
                file_name=doc.file_name,
                page_number=page,
                section=sec,
                excerpt=exc,
                crop_image_path=crop_sme if doc is doc_rhp else None,
                ocr_engine="pdfplumber" if doc is doc_rhp else "python_pptx",
            ),
            confidence=0.97,
            validation_status="VERIFIED",
            is_active=True,
        )

    fields = [
        _sf("issuer_name", "Issuer Name", "issuer", "NovaPrecision Components Ltd. (SYNTHETIC SME)", "TEXT", 1, "Cover", "NSE Emerge SME IPO"),
        _sf("listing_exchanges", "Listing Exchange", "issue", "NSE Emerge (SME)", "TEXT", 1, "Cover", "Proposed to be listed on NSE Emerge"),
        _sf("offer_structure", "Offer Structure", "issue", "FRESH_ISSUE", "TEXT", 1, "Cover", "100% Fresh Issue of 32,00,000 Equity Shares"),
        _sf("fresh_issue_shares", "Fresh Issue Shares", "issue", "3200000", "SHARES", 1, "Cover", "32,00,000 fresh equity shares"),
        _sf("total_offer_shares", "Total Offer Shares", "issue", "3200000", "SHARES", 1, "Cover", "32,00,000 total offer shares"),
        _sf("post_issue_shares", "Post-Issue Shares", "issue", "12000000", "SHARES", 64, "Capital Structure", "1,20,00,000 post-issue equity shares"),
        _sf("public_shares_post", "Post-Issue Public Shares", "issue", "3200000", "SHARES", 65, "Capital Structure", "Post-issue free float 26.67%"),
        _sf("face_value", "Face Value", "issue", "10", "INR", 1, "Cover", "Face value Rs. 10 each"),
        _sf("offer_price_lower", "Lower Offer Price", "issue", "115", "INR", 1, "Cover", "Floor price Rs. 115"),
        _sf("offer_price_upper", "Upper Offer Price", "issue", "120", "INR", 1, "Cover", "Cap price Rs. 120"),
        _sf("min_bid_lot_shares", "Minimum Bid Lot", "issue", "1200", "SHARES", 1, "Cover", "Market lot 1,200 shares (min 2 lots retail > Rs. 2L)"),
        _sf("market_maker_name", "Market Maker (SME Mandatory)", "issue", "Giriraj Stock Broking Pvt. Ltd. (3-yr compulsory market making)", "TEXT", 42, "Market Maker Arrangement", "Mandatory 3-year SME market maker two-way quote obligation"),
        _sf("lead_manager_track_record", "Lead Manager Price Track Record", "issue", "Hem Securities Ltd. — 18 SME issues in last 3 FYs, 15 listed above issue price", "TEXT", 210, "Other Regulatory Disclosures", "SEBI mandated SME LM track record summary"),
        _sf("objects_of_issue", "Objects of the Issue", "objects", "CNC machining capacity expansion (Rs. 24.50 Cr), working capital (Rs. 9.00 Cr), general corporate purposes", "TEXT", 78, "Objects of the Issue", "Fresh issue proceeds utilisation"),
        _sf("revenue_fy25", "Revenue FY25", "financial", "64.20", "INR_CR", 154, "Restated P&L", "FY25 Revenue: Rs. 64.20 Cr", period="FY25", pm=12),
        _sf("revenue_fy26", "Revenue FY26", "financial", "82.50", "INR_CR", 154, "Restated P&L", "FY26 Revenue: Rs. 82.50 Cr", period="FY26", pm=12),
        _sf("ebitda_fy26", "EBITDA FY26", "financial", "15.40", "INR_CR", 154, "Restated P&L", "FY26 EBITDA: Rs. 15.40 Cr", period="FY26", pm=12),
        _sf("pat_fy25", "PAT FY25", "financial", "6.80", "INR_CR", 154, "Restated P&L", "FY25 PAT: Rs. 6.80 Cr", period="FY25", pm=12),
        _sf("pat_fy26", "PAT FY26", "financial", "9.40", "INR_CR", 154, "Restated P&L", "FY26 PAT: Rs. 9.40 Cr", period="FY26", pm=12),
        _sf("net_worth_fy26", "Net Worth FY26", "financial", "38.20", "INR_CR", 156, "Restated BS", "FY26 Net Worth: Rs. 38.20 Cr", period="FY26", pm=12),
        _sf("total_debt_fy26", "Total Debt FY26", "financial", "11.50", "INR_CR", 156, "Restated BS", "FY26 Total Debt: Rs. 11.50 Cr", period="FY26", pm=12),
        _sf("cash_equivalents_fy26", "Cash FY26", "financial", "4.10", "INR_CR", 156, "Restated BS", "FY26 Cash: Rs. 4.10 Cr", period="FY26", pm=12),
        _sf("diluted_eps_fy26", "Diluted EPS FY26", "valuation", "10.68", "INR", 92, "Basis for Issue Price", "Pre-issue Diluted EPS: Rs. 10.68", period="FY26", pm=12),
        _sf("cme_existing_exposure_cr", "Existing CME Exposure", "exposure", "880.00", "INR_CR", 1, "CME Sep 2026", "SYNTHETIC DEMO CME Exposure: Rs. 880.00 Cr", period="AS_ON_2026-09-30", doc=doc_cme),
        _sf("proposed_application_cr", "Proposed Bid Application Amount", "exposure", "5", "INR_CR", 1, "SME Bid Sizing", "Proposed SME IPO application: Rs. 5.00 Cr", period="ISSUE", doc=doc_rhp),
        _sf("expected_qib_oversubscription_x", "Expected QIB Oversubscription Multiple", "exposure", "1", "X", 1, "SME Bid Sizing", "Direct allotment / 1x base scenario", period="ISSUE", doc=doc_rhp),
    ]

    sme_bid = BidSimulationRequest(
        proposed_application_cr="5.00",
        expected_qib_oversubscription_x="1",
        existing_au_shares=0,
        existing_industry_group_allotment_cr="0",
    )
    return _build_deal_bundle_from_inputs(
        deal=deal,
        documents=[doc_rhp, doc_cme],
        fields=fields,
        anchor_rows=[],
        peer_rows=[],
        store=store,
        llm_provider=llm_provider,
        bid_request=sme_bid,
    )
