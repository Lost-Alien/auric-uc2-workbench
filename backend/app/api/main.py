"""AURIC FastAPI Backend Server (AUreka 2026 Track UC2).

Integrates all 4 lanes:
- Lane 1: Zero-AGPL Ingestion, TOC Router, Cached RapidOCR + Local 27B Vision VLM
- Lane 2: Pure-Python Decimal Engine, Conflict Gate, Real AU Bank Policy & Cascade DAG
- Lane 3: Live '=' Excel (LibreOffice verified), Tagged Word/PDF IC Note & Audit CSV/JSON
- Governance: SQLite Append-Only Triggers, RBAC Role Masking, Mandatory Rationale (HTTP 422)

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import closing, contextmanager
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import pypdfium2 as pdfium
from fastapi import FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import AliasChoices, BaseModel, Field

from app.api.demos import (
    DEFAULT_OFFICIAL_PACK_DIR,
    build_sme_demo_deal,
    build_synthetic_cascade_deal,
    build_tonbo_official_deal,
)
from app.contracts.schemas import (
    AuditEvent,
    BidSimulationRequest,
    BidSimulationResult,
    CascadeImpactSummary,
    DealBundle,
    DealSummary,
    DocumentRecord,
    ExceptionRecord,
    ExtractedFieldRecord,
    IpoSegment,
    OfferStructure,
    ReviewerComment,
    SectionReviewStatus,
    SourceCitation,
    TraceabilityReport,
    UserRole,
    utc_now,
)
from app.engine.calculator import compute_metrics
from app.engine.cascade import apply_override_cascade
from app.engine.conflict_gate import reconcile_fields
from app.engine.policy import bid_sizing_conflicts, evaluate_policy, load_policy_config, simulate_bid
from app.exports._helpers import MASKED_PLACEHOLDER, resolve_field, to_decimal
from app.exports.audit_exporter import (
    export_audit_csv,
    export_audit_json,
    export_exceptions_csv,
)
from app.exports.excel_exporter import export_ipo_working_xlsx
from app.exports.word_exporter import (
    ProseVerificationError,
    convert_docx_to_pdf,
    export_ic_note_docx,
    mask_ic_note_bundle_for_role,
)
from app.extraction.pipeline import draft_ic_sections
from app.ingestion.pack_parsers import (
    ingest_document,
    parse_anchor_letter,
    parse_cme_pptx,
    parse_nse_post_anchor,
    parse_price_band_ad,
    parse_public_snapshot,
    parse_rating_rationale,
    parse_rhp,
)
from app.ingestion.traceability import PDFIUM_LOCK, extract_cited_pdf_page_texts, verify_bundle_traceability
from app.llm.provider import OfflineMockProvider, build_llm_provider
from app.storage.db import AuricStore

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(os.getenv("AURIC_STORAGE_DIR", str(BACKEND_ROOT / "storage_data")))
DB_PATH = DATA_ROOT / "auric.db"
CROPS_ROOT = DATA_ROOT / "crops"
UPLOADS_ROOT = DATA_ROOT / "uploads"
EXPORTS_ROOT = DATA_ROOT / "exports"

for _d in (DATA_ROOT, CROPS_ROOT, UPLOADS_ROOT, EXPORTS_ROOT):
    _d.mkdir(parents=True, exist_ok=True)


def _find_soffice() -> str | None:
    found = shutil.which("soffice")
    if found:
        return found
    for cand in (
        Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
        Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
    ):
        if cand.exists():
            return str(cand)
    return None


_ROLE_RANK: dict[UserRole, int] = {"AUDITOR": 0, "ANALYST": 1, "REVIEWER": 2}
_VALID_DOC_TYPES = frozenset(
    {
        "RHP",
        "EXCHANGE_FILING",
        "PRICE_BAND_AD",
        "ANCHOR_FILING",
        "RATING_RATIONALE",
        "INVESTMENT_POLICY",
        "CME_EXPOSURE",
        "PUBLIC_SNAPSHOT",
        "PREVIOUS_NOTE",
        "TEMPLATE",
    }
)
_VALID_CONFIDENTIALITIES = frozenset({"PUBLIC", "INTERNAL_REDACTED", "RESTRICTED"})
_FIELD_RESOLVABLE_EXC_CATEGORIES = frozenset({"CONFLICTING_VALUE", "MISSING_FIELD", "LOW_CONFIDENCE"})

# Use the parser and calculator's canonical keys. The FY keys match the calculation catalog.
_COMMON_UPLOAD_FIELDS = {
    "issuer_name": ("Issuer Name", "issuer", "TEXT"),
    "cin": ("Corporate Identification Number", "issuer", "TEXT"),
    "promoters": ("Promoters", "governance", "TEXT"),
    "offer_structure": ("Offer Structure", "issue", "TEXT"),
    "face_value": ("Face Value", "issue", "INR"),
    "total_offer_shares": ("Total Offer Shares", "issue", "SHARES"),
    "pre_issue_shares": ("Pre-Issue Paid-Up Equity Shares", "issue", "SHARES"),
    "post_issue_shares": ("Post-Issue Paid-Up Equity Shares", "issue", "SHARES"),
    "issue_open_date": ("Issue Opening Date", "issue", "DATE"),
    "issue_close_date": ("Issue Closing Date", "issue", "DATE"),
    "offer_price_lower": ("Price Band Floor", "issue", "INR"),
    "offer_price_upper": ("Price Band Cap", "issue", "INR"),
    "min_bid_lot_shares": ("Minimum Bid Lot", "issue", "SHARES"),
    "revenue_fy26": ("Revenue FY26", "financial", "INR_CR"),
    "revenue_fy25": ("Revenue FY25", "financial", "INR_CR"),
    "pat_fy26": ("PAT FY26", "financial", "INR_CR"),
    "pat_fy25": ("PAT FY25", "financial", "INR_CR"),
    "ebitda_fy26": ("EBITDA FY26", "financial", "INR_CR"),
    "net_worth_fy26": ("Net Worth FY26", "financial", "INR_CR"),
    "total_debt_fy26": ("Total Debt FY26", "financial", "INR_CR"),
    "cash_equivalents_fy26": ("Cash and Cash Equivalents FY26", "financial", "INR_CR"),
    "credit_rating": ("Credit Rating", "risk", "RATING"),
}
_NON_CRITICAL_UPLOAD_FIELDS = {
    "registered_office": ("Registered Office", "issuer", "TEXT"),
    "brlm_names": ("Lead Managers", "issue", "TEXT"),
    "registrar_name": ("Registrar", "issue", "TEXT"),
}
_COVER_FILING_TITLE = re.compile(
    r"^[ \t]*((?:draft\s+)?red\s+herring\s+prospectus|drhp|rhp|(?:final\s+)?prospectus)"
    r"[ \t]*(?:[:\-–—]?[ \t]*(?:dated?\b|\(?please\s+read\b).*)?$",
    re.IGNORECASE | re.MULTILINE,
)


def _add_required_upload_fields(
    deal: DealSummary,
    fields: list[ExtractedFieldRecord],
    documents: list[DocumentRecord],
) -> list[str]:
    required = _COMMON_UPLOAD_FIELDS | _NON_CRITICAL_UPLOAD_FIELDS
    if deal.segment == "SME":
        required["market_maker_name"] = ("Market Maker", "issue", "TEXT")
    else:
        required["revenue_fy24"] = ("Revenue FY24", "financial", "INR_CR")
        required["pat_fy24"] = ("PAT FY24", "financial", "INR_CR")
    if deal.offer_structure != "OFS_ONLY":
        required["fresh_issue_cr"] = ("Fresh Issue Size", "issue", "INR_CR")
        required["fresh_issue_shares"] = ("Fresh Issue Shares", "issue", "SHARES")
        required["objects_of_issue"] = ("Objects of the Issue", "objects", "TEXT")
    if deal.offer_structure != "FRESH_ISSUE":
        required["ofs_shares"] = ("Offer for Sale Shares", "issue", "SHARES")

    reference_docs = {doc.doc_id for doc in documents if doc.doc_type in {"PREVIOUS_NOTE", "TEMPLATE"}}
    present = {
        field.field_key for field in fields
        if field.is_active and (
            field.validation_status == "OVERRIDDEN"
            or (field.source_tier != 6 and field.citation.doc_id not in reference_docs)
        )
    }
    for key, (name, category, unit) in required.items():
        if key in present:
            continue
        non_critical = key in _NON_CRITICAL_UPLOAD_FIELDS
        period = re.search(r"_fy(\d{2})$", key)
        fields.append(ExtractedFieldRecord.model_validate({
            "deal_id": deal.deal_id,
            "revision_id": deal.active_revision,
            "field_key": key,
            "field_name": name,
            "category": category,
            "unit": unit,
            "period": f"FY{period[1]}" if period else "ISSUE",
            "period_months": 12 if period else None,
            "citation": SourceCitation(doc_id="", file_name=""),
            "confidence": 0.0,
            "validation_status": "MISSING_NON_CRITICAL" if non_critical else "MISSING_CRITICAL",
            "criticality": "NON_CRITICAL" if non_critical else "CRITICAL",
            "caveat": "No source value was captured for this required field.",
        }))
    return list(required)


def _rhp_cover_warning(doc: DocumentRecord, path: Path, revision: int) -> ExceptionRecord | None:
    """Check the first recognizable cover heading while the caller holds PDFIUM_LOCK."""
    try:
        with pdfium.PdfDocument(path) as pdf:
            for index in range(min(3, len(pdf))):
                try:
                    with closing(pdf[index]) as page, closing(page.get_textpage()) as textpage:
                        cover_text = "\n".join(textpage.get_text_bounded().splitlines())
                except pdfium.PdfiumError:
                    continue
                match = _COVER_FILING_TITLE.search(cover_text)
                if match is None:
                    continue
                title = " ".join(match[1].upper().split())
                if title in {"RHP", "RED HERRING PROSPECTUS"}:
                    return None
                detected = "DRHP" if title.startswith("DRAFT") or title == "DRHP" else "PROSPECTUS"
                return ExceptionRecord(
                    deal_id=doc.deal_id,
                    revision_id=revision,
                    category="RECONCILIATION_DIFF",
                    severity="MEDIUM",
                    target_key=doc.doc_id,
                    summary=f"'{doc.file_name}' was uploaded as RHP, but its cover says {title}. Review the filing type.",
                    candidates=[{
                        "doc_id": doc.doc_id,
                        "file_name": doc.file_name,
                        "page_number": index + 1,
                        "declared_doc_type": "RHP",
                        "detected_doc_type": detected,
                    }],
                )
    except (OSError, pdfium.PdfiumError):
        return None
    return None


def _parse_role(raw_role: str | None) -> UserRole:
    val = (raw_role or "REVIEWER").strip().upper()
    if val not in ("ANALYST", "REVIEWER", "AUDITOR"):
        raise HTTPException(status_code=400, detail=f"Invalid X-User-Role '{raw_role}'. Must be ANALYST, REVIEWER, or AUDITOR.")
    return val  # type: ignore[return-value]


def _effective_export_role(role_param: str | None, header_role: str | None) -> UserRole:
    """Never allow a `?role=` query param to escalate above `X-User-Role`."""
    h_role = _parse_role(header_role)
    if not role_param:
        return h_role
    q_role = _parse_role(role_param)
    return h_role if _ROLE_RANK[h_role] <= _ROLE_RANK[q_role] else q_role


def _require_writable_role(role: UserRole, action: str) -> None:
    if role == "AUDITOR":
        raise HTTPException(
            status_code=403,
            detail=f"Role AUDITOR is strictly read-only and cannot perform '{action}'.",
        )


def _require_reviewer_role(role: UserRole, action: str) -> None:
    if role != "REVIEWER":
        raise HTTPException(status_code=403, detail=f"Only REVIEWER may perform '{action}'.")


def _mask_bid_sim_for_auditor(sim: BidSimulationResult) -> BidSimulationResult:
    """Mask AU Bank internal CME / pipeline headroom values for read-only AUDITOR responses."""
    return sim.model_copy(
        update={
            "industry_group_post_allotment_cr": MASKED_PLACEHOLDER,
            "mainboard_or_sme_limit_cr": MASKED_PLACEHOLDER,
            "mainboard_or_sme_headroom_before_cr": MASKED_PLACEHOLDER,
            "mainboard_or_sme_headroom_after_cr": MASKED_PLACEHOLDER,
            "max_valid_application_cr": MASKED_PLACEHOLDER,
        }
    )


def _build_deal_bid_request(bundle: DealBundle) -> BidSimulationRequest | None:
    """Reconstruct the deal's active BidSimulationRequest when `proposed_application_cr` is present."""
    prop_fld = resolve_field(bundle, "proposed_application_cr")
    proposed = to_decimal(prop_fld.value) if prop_fld else None
    if proposed is None or not proposed.is_finite() or proposed <= 0:
        return None
    oversub_fld = resolve_field(bundle, "expected_qib_oversubscription_x")
    grp_fld = resolve_field(bundle, "existing_industry_group_allotment_cr")
    au_sh_fld = resolve_field(bundle, "existing_au_shares")

    kwargs: dict[str, Any] = {"proposed_application_cr": str(proposed)}
    if oversub_fld is not None and oversub_fld.value is not None:
        oversub = to_decimal(oversub_fld.value)
        if oversub is None or not oversub.is_finite() or oversub <= 0:
            return None
        kwargs["expected_qib_oversubscription_x"] = str(oversub)
    group = to_decimal(grp_fld.value) if grp_fld else None
    if group is not None and group.is_finite() and group >= 0:
        kwargs["existing_industry_group_allotment_cr"] = str(group)
    # The engine resolves exposures from the active revision and local configuration.
    if au_sh_fld is not None and au_sh_fld.value is not None:
        shares = to_decimal(au_sh_fld.value)
        if shares is None or not shares.is_finite() or shares < 0 or shares != shares.to_integral_value():
            return None
        kwargs["existing_au_shares"] = int(shares)
    return BidSimulationRequest(**kwargs)


def _compute_export_bid_sim(bundle: DealBundle, role: UserRole) -> BidSimulationResult | None:
    bid_req = _build_deal_bid_request(bundle)
    active_map, _ = reconcile_fields(
        bundle.deal.deal_id,
        bundle.deal.active_revision,
        bundle.fields,
        bundle.documents,
    )
    sim = None
    if bid_req is not None:
        try:
            sim = simulate_bid(
                bundle.deal, active_map, bundle.metrics, bundle.compliance_tests, bid_req,
                exceptions=bundle.exceptions,
            )
        except ValueError:
            # A stored request can predate current validation. Render deal evidence without that scenario.
            pass
    if sim is None and bid_sizing_conflicts(active_map, bundle.exceptions):
        _, sim, _ = evaluate_policy(
            bundle.deal, active_map, bundle.metrics,
            bid_request=BidSimulationRequest(proposed_application_cr="0"),
            exceptions=bundle.exceptions,
        )
    if sim is None:
        return None
    return _mask_bid_sim_for_auditor(sim) if role == "AUDITOR" else sim


# ---------------------------------------------------------------------------
# Request / Response Models
# ---------------------------------------------------------------------------


class CreateDealRequest(BaseModel):
    issuer_name: str = Field(min_length=2)
    symbol: str = ""
    segment: IpoSegment = "MAINBOARD"
    offer_structure: OfferStructure = "MIXED_FRESH_AND_OFS"
    is_tech_led: bool = False


class OverrideRequest(BaseModel):
    field_key: str = Field(min_length=1)
    new_value: str
    new_source_file: str = "Reviewer Override"
    reason: str = ""
    actor: str = "DCM_Reviewer"


class OverrideResponseModel(BaseModel):
    bundle: DealBundle
    impact: CascadeImpactSummary
    audit_event: AuditEvent


class ResolveExceptionRequest(BaseModel):
    selected_value: str
    selected_source: str = "Human Selection"
    selected_field_id: str | None = None
    rationale: str = ""
    actor: str = "DCM_Reviewer"


class ResolveExceptionResponseModel(BaseModel):
    bundle: DealBundle
    impact: CascadeImpactSummary


class UpdateSectionStatusRequest(BaseModel):
    status: SectionReviewStatus
    actor: str = "DCM_Reviewer"
    reason: str = ""


class LiveBidSimulationRequest(BidSimulationRequest):
    expected_qib_oversubscription_x: str
    existing_au_shares: int = Field(default=0, strict=True, ge=0)
    existing_industry_group_allotment_cr: str | None = None
    existing_sme_pipeline_cr: str | None = None
    existing_equity_portfolio_cr: str | None = Field(
        default=None,
        validation_alias=AliasChoices("existing_equity_portfolio_cr", "existing_direct_equity_cme_cr"),
    )


class AcknowledgeProseRequest(BaseModel):
    actor: str = "DCM Reviewer"
    reason: str


class AddCommentRequest(BaseModel):
    target_type: Literal["FIELD", "METRIC", "POLICY", "SECTION", "EXCEPTION", "DEAL"]
    target_key: str
    author: str = "DCM_Reviewer"
    body: str = ""


# ---------------------------------------------------------------------------
# App Factory (Allows Isolated Test Stores & Production Server)
# ---------------------------------------------------------------------------


class _ReviewStore(AuricStore):
    """Group existing store operations in a single SQLite transaction."""

    def __init__(self, db_path: Path) -> None:
        self._transaction: ContextVar[sqlite3.Connection | None] = ContextVar("review_transaction", default=None)
        super().__init__(db_path)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = self._transaction.get()
        if conn is not None:
            yield conn
        else:
            with super()._connect() as conn:
                yield conn

    @contextmanager
    def write_transaction(self) -> Iterator[None]:
        with super()._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            token = self._transaction.set(conn)
            try:
                yield
            finally:
                self._transaction.reset(token)


def create_app(
    db_path: Path | None = None,
    crops_root: Path | None = None,
    uploads_root: Path | None = None,
    exports_root: Path | None = None,
    pack_dir: Path | None = None,
) -> FastAPI:
    store = _ReviewStore(db_path or DB_PATH)
    c_root = crops_root or CROPS_ROOT
    u_root = uploads_root or UPLOADS_ROOT
    e_root = exports_root or EXPORTS_ROOT
    for p in (c_root, u_root, e_root):
        p.mkdir(parents=True, exist_ok=True)

    llm_provider = build_llm_provider()
    # Use fast deterministic grounded drafter for bulk 10-section loads so UI responds in <5s;
    # keep live local Qwen3.8-27B available for VLM OCR fallback & explicit LLM narrative calls.
    bulk_draft_provider = (
        llm_provider if os.getenv("AURIC_USE_LLM_NARRATIVE", "0") == "1" else OfflineMockProvider()
    )
    official_pack = pack_dir or DEFAULT_OFFICIAL_PACK_DIR

    app = FastAPI(
        title="AURIC — IPO Committee Review Workbench API",
        version="1.0.0",
        description="AUreka Hackathon 2026 · Track UC2 · Team The Orchestrators",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3001",
            "http://127.0.0.1:3001",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "llm_provider": llm_provider.provider_name,
            "is_local_airgapped": llm_provider.is_local_airgapped,
            "libreoffice_available": _find_soffice() is not None,
            "official_pack_present": official_pack.exists(),
        }

    @app.get("/api/config/baselines")
    def get_bank_baselines(x_user_role: str | None = Header(default="REVIEWER")) -> JSONResponse:
        role = _parse_role(x_user_role)
        baselines = load_policy_config()["bank_capital_defaults"]
        if role == "AUDITOR":
            baselines = {
                key: value if key == "existing_cme_as_on" else MASKED_PLACEHOLDER
                for key, value in baselines.items()
            }
        return JSONResponse(baselines, headers={"Cache-Control": "no-store"})

    @app.get("/api/deals", response_model=list[DealSummary])
    def list_deals() -> list[DealSummary]:
        return store.list_deals()

    @app.post("/api/deals", response_model=DealBundle)
    def create_deal(
        req: CreateDealRequest,
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> DealBundle:
        role = _parse_role(x_user_role)
        _require_writable_role(role, "create_deal")
        deal = DealSummary(
            issuer_name=req.issuer_name.strip(),
            symbol=req.symbol.strip().upper(),
            segment=req.segment,
            offer_structure=req.offer_structure,
            is_tech_led=req.is_tech_led,
            is_synthetic=False,
            active_revision=1,
            policy_version="AU_EQ_POLICY_2026_V1",
        )
        store.create_deal(deal)
        bundle = DealBundle(deal=deal)
        store.save_revision(bundle)
        store.append_audit(
            AuditEvent(
                deal_id=deal.deal_id,
                version=1,
                actor=role,
                actor_role=role,
                action="DEAL_CREATED",
                target_type="DEAL",
                target_key=deal.deal_id,
                after_value=f"{deal.issuer_name} ({deal.segment})",
                reason="Created new IPO appraisal workspace",
            )
        )
        return mask_ic_note_bundle_for_role(store.get_revision(deal.deal_id, 1) or bundle, role)

    @app.post("/api/deals/demo/tonbo", response_model=DealBundle)
    def load_tonbo_demo(x_user_role: str | None = Header(default="REVIEWER")) -> DealBundle:
        role = _parse_role(x_user_role)
        _require_writable_role(role, "load_tonbo_demo")
        # Reuse existing Tonbo deal if already loaded for instant UX
        for existing in store.list_deals():
            if existing.symbol == "TONBO" and not existing.is_synthetic:
                bundle = store.get_revision(existing.deal_id)
                if bundle:
                    return mask_ic_note_bundle_for_role(bundle, role)
        try:
            with PDFIUM_LOCK:
                bundle = build_tonbo_official_deal(
                    store=store,
                    crops_root=c_root,
                    llm_provider=bulk_draft_provider,
                    pack_dir=official_pack,
                )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return mask_ic_note_bundle_for_role(bundle, role)

    @app.post("/api/deals/demo/synthetic", response_model=DealBundle)
    def load_synthetic_demo(x_user_role: str | None = Header(default="REVIEWER")) -> DealBundle:
        role = _parse_role(x_user_role)
        _require_writable_role(role, "load_synthetic_demo")
        bundle = build_synthetic_cascade_deal(store=store, crops_root=c_root, llm_provider=bulk_draft_provider)
        return mask_ic_note_bundle_for_role(bundle, role)

    @app.post("/api/deals/demo/sme", response_model=DealBundle)
    def load_sme_demo(x_user_role: str | None = Header(default="REVIEWER")) -> DealBundle:
        role = _parse_role(x_user_role)
        _require_writable_role(role, "load_sme_demo")
        bundle = build_sme_demo_deal(store=store, crops_root=c_root, llm_provider=bulk_draft_provider)
        return mask_ic_note_bundle_for_role(bundle, role)

    @app.get("/api/deals/{deal_id}", response_model=DealBundle)
    def get_deal(
        deal_id: str,
        revision: int | None = Query(default=None),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> DealBundle:
        role = _parse_role(x_user_role)
        bundle = store.get_revision(deal_id, revision)
        if not bundle:
            raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' (rev={revision}) not found.")
        return mask_ic_note_bundle_for_role(bundle, role)

    @app.get("/api/deals/{deal_id}/revisions")
    def get_revisions(deal_id: str) -> list[dict[str, Any]]:
        if not store.get_deal(deal_id):
            raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' not found.")
        return store.list_revisions(deal_id)

    @app.get("/api/deals/{deal_id}/traceability", response_model=TraceabilityReport)
    def get_deal_traceability(
        deal_id: str,
        revision: int | None = Query(default=None),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> TraceabilityReport:
        role = _parse_role(x_user_role)
        bundle = store.get_revision(deal_id, revision)
        if bundle is None:
            raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' (rev={revision}) not found.")

        safe_bundle = mask_ic_note_bundle_for_role(bundle, role)
        redacted_field_ids = set()
        for original, masked in zip(bundle.fields, safe_bundle.fields, strict=True):
            if original.value is None:
                masked.value = None
            if original.citation.excerpt != masked.citation.excerpt:
                redacted_field_ids.add(masked.field_id)
        # Masking removes restricted document paths, and altered excerpts get metadata checks only.
        report = verify_bundle_traceability(
            safe_bundle,
            page_texts=extract_cited_pdf_page_texts(safe_bundle),
            redacted_field_ids=redacted_field_ids,
        )
        return TraceabilityReport(**report)

    @app.get("/api/deals/{deal_id}/diff")
    def diff_revisions(
        deal_id: str,
        from_rev: int = Query(default=1),
        to_rev: int = Query(default=2),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> dict[str, Any]:
        role = _parse_role(x_user_role)
        b_from = store.get_revision(deal_id, from_rev)
        b_to = store.get_revision(deal_id, to_rev)
        if not b_from or not b_to:
            raise HTTPException(status_code=404, detail=f"Revisions v{from_rev} / v{to_rev} not found.")
        b_from = mask_ic_note_bundle_for_role(b_from, role)
        b_to = mask_ic_note_bundle_for_role(b_to, role)

        f_from, _ = reconcile_fields(deal_id, from_rev, b_from.fields, b_from.documents)
        f_to, _ = reconcile_fields(deal_id, to_rev, b_to.fields, b_to.documents)
        field_diffs = []
        for k in sorted(set(f_from) | set(f_to)):
            a, b = f_from.get(k), f_to.get(k)
            if (a.value if a else None) != (b.value if b else None) or (
                a.validation_status if a else None
            ) != (b.validation_status if b else None):
                field_diffs.append(
                    {
                        "field_key": k,
                        "field_name": (b or a).field_name if (b or a) else k,
                        "from_value": a.value if a else None,
                        "to_value": b.value if b else None,
                        "from_status": a.validation_status if a else "NONE",
                        "to_status": b.validation_status if b else "NONE",
                    }
                )

        m_from = {m.metric_key: m for m in b_from.metrics}
        m_to = {m.metric_key: m for m in b_to.metrics}
        metric_diffs = []
        for k in sorted(set(m_from) | set(m_to)):
            a, b = m_from.get(k), m_to.get(k)
            if (a.result if a else None) != (b.result if b else None):
                metric_diffs.append(
                    {
                        "metric_key": k,
                        "metric_name": (b or a).metric_name if (b or a) else k,
                        "from_result": a.result if a else None,
                        "to_result": b.result if b else None,
                        "from_display": a.display_value if a else "NONE",
                        "to_display": b.display_value if b else "NONE",
                    }
                )

        p_from = {p.rule_key: p for p in b_from.compliance_tests}
        p_to = {p.rule_key: p for p in b_to.compliance_tests}
        policy_diffs = []
        for k in sorted(set(p_from) | set(p_to)):
            a, b = p_from.get(k), p_to.get(k)
            if (a.status if a else None) != (b.status if b else None) or (
                a.actual_value if a else None
            ) != (b.actual_value if b else None):
                policy_diffs.append(
                    {
                        "rule_key": k,
                        "rule_name": (b or a).rule_name if (b or a) else k,
                        "from_status": a.status if a else "NONE",
                        "to_status": b.status if b else "NONE",
                        "from_actual": a.actual_value if a else None,
                        "to_actual": b.actual_value if b else None,
                    }
                )

        s_from = {s.section_key: s for s in b_from.ic_sections}
        s_to = {s.section_key: s for s in b_to.ic_sections}
        section_diffs = []
        for k in sorted(set(s_from) | set(s_to)):
            a, b = s_from.get(k), s_to.get(k)
            if (a.reviewer_status if a else None) != (b.reviewer_status if b else None) or (
                a.stale_reason if a else None
            ) != (b.stale_reason if b else None):
                section_diffs.append(
                    {
                        "section_key": k,
                        "section_name": (b or a).section_name if (b or a) else k,
                        "from_status": a.reviewer_status if a else "NONE",
                        "to_status": b.reviewer_status if b else "NONE",
                        "stale_reason": b.stale_reason if b else None,
                    }
                )

        return {
            "from_revision": from_rev,
            "to_revision": to_rev,
            "field_diffs": field_diffs,
            "metric_diffs": metric_diffs,
            "policy_diffs": policy_diffs,
            "section_diffs": section_diffs,
        }

    @app.post("/api/deals/{deal_id}/documents", response_model=DealBundle)
    def upload_document(
        deal_id: str,
        file: UploadFile = File(...),
        doc_type: str = Form(...),
        source_tier: int = Form(...),
        confidentiality: str = Form(default="PUBLIC"),
        language: str = Form(default="en"),
        version_or_date: str = Form(default="2026-10-15"),
        source_owner: str = Form(default="Uploaded Source"),
        retrieved_at: str | None = Form(default=None),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> DealBundle:
        role = _parse_role(x_user_role)
        _require_writable_role(role, "upload_document")
        current = store.get_revision(deal_id)
        if not current:
            raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' not found.")

        if doc_type not in _VALID_DOC_TYPES:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid doc_type '{doc_type}'. Allowed values: {sorted(_VALID_DOC_TYPES)}.",
            )
        if confidentiality not in _VALID_CONFIDENTIALITIES:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid confidentiality '{confidentiality}'. Allowed values: {sorted(_VALID_CONFIDENTIALITIES)}.",
            )
        if source_tier not in (1, 2, 3, 4, 5, 6):
            raise HTTPException(status_code=422, detail="source_tier must be an integer between 1 and 6.")

        safe_name = Path(file.filename or "uploaded_doc.pdf").name
        dest_dir = u_root / deal_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        raw_bytes = file.file.read()
        if not raw_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        sha = hashlib.sha256(raw_bytes).hexdigest()
        dest_path = dest_dir / f"{sha[:8]}_{safe_name}"
        if not dest_path.exists():
            dest_path.write_bytes(raw_bytes)

        parsed_ret: datetime | None = None
        if retrieved_at and retrieved_at.strip():
            try:
                parsed_ret = datetime.fromisoformat(retrieved_at.strip().replace("Z", "+00:00"))
            except ValueError:
                parsed_ret = None

        crops_dir = c_root / deal_id
        crops_dir.mkdir(parents=True, exist_ok=True)
        lang_val = language if language in ("en", "hi", "mixed") else "en"
        with PDFIUM_LOCK:
            doc = ingest_document(
                deal_id=deal_id,
                file_path=dest_path,
                doc_type=doc_type,  # type: ignore[arg-type]
                source_tier=source_tier,  # type: ignore[arg-type]
                confidentiality=confidentiality,  # type: ignore[arg-type]
                store=None,
                crops_dir=crops_dir,
                retrieved_at=parsed_ret,
                language=lang_val,  # type: ignore[arg-type]
            )
        doc_updates: dict[str, Any] = {"file_name": safe_name}
        if version_or_date and version_or_date.strip():
            doc_updates["version_or_date"] = version_or_date.strip()
        if source_owner and source_owner.strip() and source_owner.strip() != "Uploaded Source":
            doc_updates["source_owner"] = source_owner.strip()
        elif doc.source_owner == "Unknown" and source_owner and source_owner.strip():
            doc_updates["source_owner"] = source_owner.strip()
        doc = doc.model_copy(update=doc_updates)

        new_rev = current.deal.active_revision + 1
        cover_warning = None
        new_fields = []
        new_anchors = list(current.anchor_rows)
        new_peers = list(current.peer_rows)

        with PDFIUM_LOCK:
            if doc_type == "RHP" and dest_path.suffix.lower() == ".pdf":
                cover_warning = _rhp_cover_warning(doc, dest_path, new_rev)
                nf, peers = parse_rhp(doc, dest_path, crops_dir, llm_provider=llm_provider)
                new_fields.extend(nf)
                if peers:
                    new_peers = peers
            elif doc_type == "PRICE_BAND_AD" and dest_path.suffix.lower() == ".pdf":
                new_fields.extend(parse_price_band_ad(doc, dest_path, crops_dir, store=store, llm_provider=llm_provider))
            elif doc_type == "ANCHOR_FILING" and dest_path.suffix.lower() == ".pdf":
                nf, anchors = parse_anchor_letter(doc, dest_path, crops_dir)
                new_fields.extend(nf)
                if anchors:
                    new_anchors = anchors
            elif doc_type == "EXCHANGE_FILING" and dest_path.suffix.lower() == ".pdf":
                new_fields.extend(parse_nse_post_anchor(doc, dest_path, crops_dir))
            elif doc_type == "RATING_RATIONALE" and dest_path.suffix.lower() == ".pdf":
                new_fields.extend(parse_rating_rationale(doc, dest_path, crops_dir))
            elif doc_type == "CME_EXPOSURE" and dest_path.suffix.lower() == ".pptx":
                new_fields.extend(parse_cme_pptx(doc, dest_path))
            elif doc_type == "PUBLIC_SNAPSHOT":
                new_fields.extend(parse_public_snapshot(doc, dest_path))

        all_docs = list(current.documents) + [doc]
        stamped_new_fields = [f.model_copy(update={"revision_id": new_rev}) for f in new_fields]
        all_fields = list(current.fields) + stamped_new_fields
        updated_deal = current.deal.model_copy(update={"active_revision": new_rev})

        mandatory_keys = _add_required_upload_fields(updated_deal, all_fields, all_docs)
        reconciled, gate_exc = reconcile_fields(
            deal_id, new_rev, [f for f in all_fields if f.is_active], all_docs,
            mandatory_keys=mandatory_keys,
        )
        regenerated_conflicts = {e.target_key for e in gate_exc if e.category == "CONFLICTING_VALUE"}
        stored_conflicts = [
            e for e in current.exceptions
            if e.status == "OPEN" and e.category == "CONFLICTING_VALUE" and e.target_key not in regenerated_conflicts
        ]
        open_conflict_keys = {e.target_key for e in stored_conflicts}
        active_map = {
            key: f for key, f in reconciled.items()
            if f.is_active and f.validation_status != "CONFLICT" and key not in open_conflict_keys
        }
        missing_records = {
            f.field_id: f for f in active_map.values()
            if f.validation_status in {"MISSING_CRITICAL", "MISSING_NON_CRITICAL"}
        }
        for index, field in enumerate(all_fields):
            if field.field_id in missing_records:
                all_fields[index] = missing_records[field.field_id]
            elif field.is_active and field.value is None and not field.citation.doc_id:
                # Retain the placeholder in the revision history after a source fills the gap.
                all_fields[index] = field.model_copy(update={"is_active": False})

        metrics, calc_exc = compute_metrics(updated_deal, active_map, new_anchors, new_peers)
        compliance_tests, _sim, pol_exc = evaluate_policy(
            updated_deal,
            active_map,
            metrics,
            bid_request=_build_deal_bid_request(current),
            policy_config=load_policy_config(),
            exceptions=gate_exc + stored_conflicts,
        )

        # Filing-type warnings are tied to the original upload and are not regenerated.
        new_field_keys = {f.field_key for f in stamped_new_fields}
        prior_doc_ids = {d.doc_id for d in current.documents}
        preserved_exc = [
            e for e in current.exceptions
            if e.status != "OPEN" or (e.category == "RECONCILIATION_DIFF" and e.target_key in prior_doc_ids)
        ]
        resolved_untouched = {
            (e.category, e.target_key)
            for e in current.exceptions
            if e.status == "RESOLVED" and e.target_key not in new_field_keys and e.target_key != doc.doc_id
        }
        fresh_exc = [
            e
            for e in (gate_exc + calc_exc + pol_exc)
            if (e.category, e.target_key) not in resolved_untouched
        ]
        all_exc = preserved_exc + stored_conflicts + fresh_exc
        if cover_warning is not None:
            all_exc.append(cover_warning)

        sections = draft_ic_sections(
            updated_deal,
            list(active_map.values()),
            metrics,
            compliance_tests,
            all_exc,
            new_anchors,
            new_peers,
            llm_provider=bulk_draft_provider,
            documents=all_docs,
        )

        # Preserve untouched APPROVED sections; flag only affected approved sections NEEDS_RE_REVIEW
        old_metrics = {m.metric_key: m.result for m in current.metrics}
        old_tests = {t.rule_key: (t.status, t.actual_value) for t in current.compliance_tests}
        affected_sections: set[str] = set()
        for m in metrics:
            if old_metrics.get(m.metric_key) != m.result:
                affected_sections.update(m.affected_sections)
        for t in compliance_tests:
            if old_tests.get(t.rule_key) != (t.status, t.actual_value):
                affected_sections.update({"policy_compliance", "compliance", "exec_summary"})
        new_fids = {f.field_id for f in stamped_new_fields}
        for sec in sections:
            if new_fids.intersection(sec.verified_facts):
                affected_sections.add(sec.section_key)
        prev_sec_map = {s.section_key: s for s in current.ic_sections}
        reconciled_sections = []
        for sec in sections:
            prev_s = prev_sec_map.get(sec.section_key)
            if prev_s is not None and prev_s.reviewer_status == "APPROVED":
                if (
                    sec.section_key in affected_sections
                    or set(sec.verified_facts) != set(prev_s.verified_facts)
                    or sec.narrative != prev_s.narrative
                    or sec.prose_numeric_verified != prev_s.prose_numeric_verified
                ):
                    reconciled_sections.append(
                        sec.model_copy(
                            update={
                                "reviewer_status": "NEEDS_RE_REVIEW",
                                "stale_reason": f"Document '{doc.file_name}' uploaded in v{new_rev} impacted upstream facts.",
                            }
                        )
                    )
                else:
                    reconciled_sections.append(
                        sec.model_copy(
                            update={
                                "reviewer_status": "APPROVED",
                                "stale_reason": None,
                            }
                        )
                    )
            else:
                reconciled_sections.append(sec)
        sections = reconciled_sections

        new_bundle = DealBundle(
            deal=updated_deal,
            documents=all_docs,
            fields=all_fields,
            metrics=metrics,
            compliance_tests=compliance_tests,
            exceptions=all_exc,
            ic_sections=sections,
            anchor_rows=new_anchors,
            peer_rows=new_peers,
        )
        with store.write_transaction():
            if store.get_revision(deal_id, new_rev) is not None:
                raise HTTPException(status_code=409, detail="The deal changed during upload. Retry the upload.")
            store.insert_document(doc)
            store.save_revision(new_bundle)
            store.append_audit(AuditEvent(
                deal_id=deal_id,
                version=new_rev,
                actor=role,
                actor_role=role,
                action="DOC_INGESTED",
                target_type="DOCUMENT",
                target_key=doc.doc_id,
                source_file=doc.file_name,
                page_or_section=f"{doc.page_count} pp",
                after_value=f"extracted {len(new_fields)} fields -> v{new_rev}",
                reason=f"Uploaded {doc_type} ({confidentiality})",
            ))
        return mask_ic_note_bundle_for_role(store.get_revision(deal_id, new_rev) or new_bundle, role)

    @app.post("/api/deals/{deal_id}/override", response_model=OverrideResponseModel)
    def override_field(
        deal_id: str,
        req: OverrideRequest,
        x_user_role: str = Header(default="ANALYST"),
    ) -> OverrideResponseModel:
        role = _parse_role(x_user_role)
        _require_reviewer_role(role, "override_field")
        if not req.reason or not req.reason.strip():
            raise HTTPException(
                status_code=422,
                detail="Mandatory written rationale is required for every human field override (UC2 governance rule).",
            )
        current = store.get_revision(deal_id)
        if not current:
            raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' not found.")

        try:
            new_bundle, impact, audit_event = apply_override_cascade(
                bundle=current,
                field_key=req.field_key,
                new_value=req.new_value,
                new_source_file=req.new_source_file,
                reason=req.reason.strip(),
                actor=req.actor.strip() or role,
                actor_role=role,
                bid_request=_build_deal_bid_request(current),
                policy_config=load_policy_config(),
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        store.save_revision(new_bundle)
        store.append_audit(audit_event)
        persisted = store.get_revision(deal_id, new_bundle.deal.active_revision) or new_bundle
        return OverrideResponseModel(
            bundle=mask_ic_note_bundle_for_role(persisted, role),
            impact=impact,
            audit_event=audit_event,
        )

    @app.post("/api/deals/{deal_id}/exceptions/{exception_id}/resolve", response_model=ResolveExceptionResponseModel)
    def resolve_exception(
        deal_id: str,
        exception_id: str,
        req: ResolveExceptionRequest,
        x_user_role: str = Header(default="ANALYST"),
    ) -> ResolveExceptionResponseModel:
        role = _parse_role(x_user_role)
        _require_reviewer_role(role, "resolve_exception")
        if not req.rationale or not req.rationale.strip():
            raise HTTPException(
                status_code=422,
                detail="Mandatory rationale is required to resolve an exception or source conflict.",
            )
        current = store.get_revision(deal_id)
        if not current:
            raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' not found.")

        target_exc = next((e for e in current.exceptions if e.exception_id == exception_id), None)
        if not target_exc:
            raise HTTPException(status_code=404, detail=f"Exception '{exception_id}' not found.")
        if target_exc.status != "OPEN":
            raise HTTPException(status_code=409, detail="Only open exceptions can be resolved.")

        actor_name = req.actor.strip() or role
        cleaned_rationale = req.rationale.strip()

        if target_exc.category in _FIELD_RESOLVABLE_EXC_CATEGORIES:
            try:
                new_bundle, impact, override_event = apply_override_cascade(
                    bundle=current,
                    field_key=target_exc.target_key,
                    new_value=req.selected_value,
                    new_source_file=req.selected_source,
                    reason=cleaned_rationale,
                    actor=actor_name,
                    actor_role=role,
                    bid_request=_build_deal_bid_request(current),
                    policy_config=load_policy_config(),
                    selected_field_id=req.selected_field_id,
                )
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            store.save_revision(new_bundle)
            store.append_audit(override_event)
            store.append_audit(
                AuditEvent(
                    deal_id=deal_id,
                    version=new_bundle.deal.active_revision,
                    actor=actor_name,
                    actor_role=role,
                    action="CONFLICT_RESOLVED",
                    target_type="EXCEPTION",
                    target_key=target_exc.target_key,
                    source_file=override_event.source_file,
                    page_or_section=override_event.page_or_section,
                    before_value=override_event.before_value,
                    after_value=req.selected_value,
                    reason=cleaned_rationale,
                )
            )
        else:
            # Non-field exceptions (e.g. STALE_MARKET_DATA, UNSUPPORTED_CALCULATION, RECONCILIATION_DIFF):
            # resolve ONLY that exception in v(N+1) without minting any bogus field record.
            old_rev = current.deal.active_revision
            new_rev = old_rev + 1
            new_bundle = current.model_copy(deep=True)
            new_bundle.deal.active_revision = new_rev
            new_bundle.deal.updated_at = utc_now()
            new_bundle.exceptions = [
                exc.model_copy(
                    update={
                        "revision_id": new_rev,
                        "status": "RESOLVED",
                        "resolved_by": actor_name,
                        "selected_value": req.selected_value,
                        "selected_source": req.selected_source,
                        "resolution_rationale": cleaned_rationale,
                        "resolved_at": utc_now(),
                    }
                )
                if exc.exception_id == exception_id
                else exc
                for exc in new_bundle.exceptions
            ]
            impact = CascadeImpactSummary(
                trigger_key=target_exc.target_key,
                from_revision=old_rev,
                to_revision=new_rev,
                preserved_approved_sections=[
                    s.section_key for s in new_bundle.ic_sections if s.reviewer_status == "APPROVED"
                ],
            )
            store.save_revision(new_bundle)
            store.append_audit(
                AuditEvent(
                    deal_id=deal_id,
                    version=new_rev,
                    actor=actor_name,
                    actor_role=role,
                    action="CONFLICT_RESOLVED",
                    target_type="EXCEPTION",
                    target_key=target_exc.target_key,
                    source_file=req.selected_source,
                    before_value=target_exc.status,
                    after_value=req.selected_value or "RESOLVED",
                    reason=cleaned_rationale,
                )
            )

        persisted = store.get_revision(deal_id, new_bundle.deal.active_revision) or new_bundle
        return ResolveExceptionResponseModel(
            bundle=mask_ic_note_bundle_for_role(persisted, role),
            impact=impact,
        )

    @app.post("/api/deals/{deal_id}/simulate-bid", response_model=BidSimulationResult)
    def run_bid_simulation(
        deal_id: str,
        req: LiveBidSimulationRequest,
        revision: int | None = Query(default=None),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> BidSimulationResult:
        role = _parse_role(x_user_role)
        current = store.get_revision(deal_id, revision)
        if not current:
            raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' (rev={revision}) not found.")
        active_map, _ = reconcile_fields(deal_id, current.deal.active_revision, current.fields, current.documents)
        try:
            result = simulate_bid(
                current.deal, active_map, current.metrics, current.compliance_tests, req,
                exceptions=current.exceptions,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if role != "AUDITOR":
            store.append_audit(
                AuditEvent(
                    deal_id=deal_id,
                    version=current.deal.active_revision,
                    actor=role,
                    actor_role=role,
                    action="BID_SIMULATED",
                    target_type="BID_SIM",
                    target_key=f"app={req.proposed_application_cr}Cr@{req.expected_qib_oversubscription_x}x",
                    after_value=f"eligible={result.is_deal_eligible}, allot={result.lot_floored_allotment_cr}Cr, max_allot={result.max_valid_allotment_cr}Cr",
                    reason="Live what-if bid headroom simulation",
                )
            )
            return result
        return _mask_bid_sim_for_auditor(result)

    @app.post("/api/deals/{deal_id}/sections/{section_key}/status", response_model=DealBundle)
    def update_section_status(
        deal_id: str,
        section_key: str,
        req: UpdateSectionStatusRequest,
        x_user_role: str = Header(default="ANALYST"),
    ) -> DealBundle:
        role = _parse_role(x_user_role)
        _require_reviewer_role(role, "update_section_status")
        if not req.reason or not req.reason.strip():
            raise HTTPException(status_code=422, detail="Mandatory reason required when changing section approval status.")
        current = store.get_revision(deal_id)
        if not current:
            raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' not found.")

        new_rev = current.deal.active_revision + 1
        updated_sections = []
        before_status = None
        for sec in current.ic_sections:
            if sec.section_key == section_key:
                before_status = sec.reviewer_status
                updated_sections.append(
                    sec.model_copy(
                        update={
                            "revision_id": new_rev,
                            "reviewer_status": req.status,
                            "stale_reason": None if req.status == "APPROVED" else sec.stale_reason,
                        }
                    )
                )
            else:
                updated_sections.append(sec)
        if before_status is None:
            raise HTTPException(status_code=404, detail=f"IC section '{section_key}' not found.")

        new_bundle = current.model_copy(
            update={
                "deal": current.deal.model_copy(update={"active_revision": new_rev}),
                "ic_sections": updated_sections,
            }
        )
        store.save_revision(new_bundle)
        store.append_audit(
            AuditEvent(
                deal_id=deal_id,
                version=new_rev,
                actor=req.actor.strip() or role,
                actor_role=role,
                action="SECTION_APPROVED",
                target_type="IC_SECTION",
                target_key=section_key,
                before_value=before_status,
                after_value=req.status,
                reason=req.reason.strip(),
            )
        )
        persisted = store.get_revision(deal_id, new_rev) or new_bundle
        return mask_ic_note_bundle_for_role(persisted, role)

    @app.post("/api/deals/{deal_id}/sections/{section_key}/acknowledge-prose", response_model=DealBundle)
    def acknowledge_prose(
        deal_id: str,
        section_key: str,
        req: AcknowledgeProseRequest,
        revision: int | None = Query(default=None),
        x_user_role: str = Header(default="ANALYST"),
    ) -> DealBundle:
        role = _parse_role(x_user_role)
        _require_reviewer_role(role, "acknowledge unverified numeric prose overrides")
        reason = req.reason.strip()
        if not reason:
            raise HTTPException(
                status_code=422,
                detail="Mandatory written rationale required to acknowledge numeric prose override.",
            )
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", reason):
            raise HTTPException(status_code=422, detail="Use plain text for the rationale and remove control characters.")

        with store.write_transaction():
            current = store.get_revision(deal_id)
            if current is None:
                raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' not found.")
            if revision is not None and revision != current.deal.active_revision:
                raise HTTPException(status_code=409, detail="Open the latest revision and review its flagged prose before acknowledging it.")
            section = next((sec for sec in current.ic_sections if sec.section_key == section_key), None)
            if section is None:
                raise HTTPException(status_code=404, detail=f"IC section '{section_key}' not found.")
            if section.prose_override_acknowledged:
                return current
            if not section.is_applicable or section.prose_numeric_verified or not section.unverified_tokens:
                raise HTTPException(status_code=409, detail="This section has no flagged numeric prose to acknowledge.")

            new_rev = current.deal.active_revision + 1
            updated_section = section.model_copy(
                update={
                    "revision_id": new_rev,
                    "prose_override_acknowledged": True,
                    "prose_override_rationale": reason,
                }
            )
            new_bundle = current.model_copy(
                update={
                    "deal": current.deal.model_copy(update={"active_revision": new_rev}),
                    "ic_sections": [updated_section if sec is section else sec for sec in current.ic_sections],
                }
            )
            event = AuditEvent(
                deal_id=deal_id,
                version=new_rev,
                actor=req.actor.strip() or role,
                actor_role=role,
                action="PROSE_OVERRIDE_ACKNOWLEDGED",
                target_type="IC_SECTION",
                target_key=section_key,
                page_or_section=section.section_name,
                before_value="UNVERIFIED",
                after_value="ACKNOWLEDGED",
                reason=reason,
            )
            store.save_revision(new_bundle)
            store.append_audit(event)
            return new_bundle.model_copy(update={"audit_events": [*current.audit_events, event]})

    @app.post("/api/deals/{deal_id}/comments", response_model=ReviewerComment)
    def add_comment(
        deal_id: str,
        req: AddCommentRequest,
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> ReviewerComment:
        role = _parse_role(x_user_role)
        _require_writable_role(role, "add_comment")
        if not req.body or not req.body.strip():
            raise HTTPException(status_code=422, detail="Comment body cannot be blank.")
        current = store.get_revision(deal_id)
        if not current:
            raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' not found.")
        comment = ReviewerComment(
            deal_id=deal_id,
            revision_id=current.deal.active_revision,
            target_type=req.target_type,  # type: ignore[arg-type]
            target_key=req.target_key,
            author=req.author.strip() or role,
            author_role=role,
            body=req.body.strip(),
        )
        store.add_comment(comment)
        store.append_audit(
            AuditEvent(
                deal_id=deal_id,
                version=current.deal.active_revision,
                actor=comment.author,
                actor_role=role,
                action="COMMENT_ADDED",
                target_type=req.target_type,
                target_key=req.target_key,
                after_value=comment.body[:160],
                reason="Reviewer comment recorded",
            )
        )
        return comment

    @app.get("/api/deals/{deal_id}/crops/{filename}")
    def get_crop_image(
        deal_id: str,
        filename: str,
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> FileResponse:
        role = _parse_role(x_user_role)
        safe_name = Path(filename).name
        if role == "AUDITOR":
            bundle = store.get_revision(deal_id)
            low_name = safe_name.lower()
            is_restricted_crop = any(tok in low_name for tok in ("cme", "policy", "restricted"))
            if bundle is not None:
                non_public_docs = {
                    d.doc_id: d
                    for d in bundle.documents
                    if d.confidentiality in ("RESTRICTED", "INTERNAL_REDACTED")
                }
                for fld in bundle.fields:
                    if fld.citation.crop_image_path and Path(fld.citation.crop_image_path).name == safe_name:
                        if fld.citation.doc_id in non_public_docs:
                            is_restricted_crop = True
                            break
                if not is_restricted_crop:
                    for doc in non_public_docs.values():
                        stem = Path(doc.file_name).stem.lower()
                        if doc.doc_id.lower() in low_name or (len(stem) >= 4 and stem in low_name):
                            is_restricted_crop = True
                            break
            if is_restricted_crop:
                raise HTTPException(
                    status_code=403,
                    detail=f"Role AUDITOR cannot access restricted or internal-redacted crop '{safe_name}'.",
                )
        target = c_root / deal_id / safe_name
        if not target.exists():
            raise HTTPException(status_code=404, detail=f"Evidence crop '{safe_name}' not found.")
        return FileResponse(path=str(target), media_type="image/png", filename=safe_name)

    def _get_export_bundle(
        deal_id: str,
        role_param: str | None,
        header_role: str | None,
        revision: int | None = None,
    ) -> tuple[DealBundle, UserRole]:
        eff_role = _effective_export_role(role_param, header_role)
        bundle = store.get_revision(deal_id, revision)
        if not bundle:
            raise HTTPException(status_code=404, detail=f"Deal '{deal_id}' (rev={revision}) not found.")
        return bundle, eff_role

    def _record_ic_note_export(bundle: DealBundle, out: Path, role: UserRole, draft_bypass: bool) -> None:
        if role == "AUDITOR":
            return
        reason = f"Exported tagged Draft IC Note ({out.suffix})"
        if draft_bypass:
            reason += " with the prose gate bypass enabled"
        store.append_audit(
            AuditEvent(
                deal_id=bundle.deal.deal_id,
                version=bundle.deal.active_revision,
                actor=role,
                actor_role=role,
                action="EXPORT_GENERATED",
                target_type=f"EXPORT_{out.suffix[1:].upper()}",
                target_key=out.name,
                reason=reason,
            )
        )

    @app.get("/api/deals/{deal_id}/export/xlsx")
    def export_xlsx(
        deal_id: str,
        role: str | None = Query(default=None),
        revision: int | None = Query(default=None),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> FileResponse:
        bundle, eff_role = _get_export_bundle(deal_id, role, x_user_role, revision)
        rev = bundle.deal.active_revision
        slug = bundle.deal.symbol or deal_id
        out = e_root / f"AURIC_{slug}_v{rev}_{eff_role}_Working.xlsx"
        bid_sim = _compute_export_bid_sim(bundle, eff_role)
        export_ipo_working_xlsx(bundle, out, bid_sim=bid_sim, role=eff_role)
        if eff_role != "AUDITOR":
            store.append_audit(
                AuditEvent(
                    deal_id=deal_id,
                    version=rev,
                    actor=eff_role,
                    actor_role=eff_role,
                    action="EXPORT_GENERATED",
                    target_type="EXPORT_XLSX",
                    target_key=out.name,
                    reason="Exported live-formula Excel IPO Working",
                )
            )
        return FileResponse(
            path=str(out),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=out.name,
        )

    @app.get("/api/deals/{deal_id}/export/docx")
    def export_docx(
        deal_id: str,
        role: str | None = Query(default=None),
        revision: int | None = Query(default=None),
        allow_unverified_prose: bool = Query(default=False),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> FileResponse:
        bundle, eff_role = _get_export_bundle(deal_id, role, x_user_role, revision)
        rev = bundle.deal.active_revision
        slug = bundle.deal.symbol or deal_id
        out = e_root / f"AURIC_{slug}_v{rev}_{eff_role}_IC_Note.docx"
        bid_sim = _compute_export_bid_sim(bundle, eff_role)
        _render_ic_note(bundle, out, bid_sim, eff_role, allow_unverified_prose)
        _record_ic_note_export(bundle, out, eff_role, allow_unverified_prose)
        return FileResponse(
            path=str(out),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=out.name,
        )

    @app.get("/api/deals/{deal_id}/export/pdf")
    def export_pdf(
        deal_id: str,
        role: str | None = Query(default=None),
        revision: int | None = Query(default=None),
        allow_unverified_prose: bool = Query(default=False),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> FileResponse:
        bundle, eff_role = _get_export_bundle(deal_id, role, x_user_role, revision)
        rev = bundle.deal.active_revision
        slug = bundle.deal.symbol or deal_id
        bid_sim = _compute_export_bid_sim(bundle, eff_role)
        with tempfile.TemporaryDirectory() as tmp:
            docx_tmp = Path(tmp) / f"AURIC_{slug}_v{rev}_IC_Note.docx"
            _render_ic_note(bundle, docx_tmp, bid_sim, eff_role, allow_unverified_prose)
            out_pdf = e_root / f"AURIC_{slug}_v{rev}_{eff_role}_IC_Note.pdf"
            rendered = convert_docx_to_pdf(docx_tmp, out_pdf)
            if not rendered or not rendered.exists():
                raise HTTPException(
                    status_code=503,
                    detail="LibreOffice PDF conversion unavailable on this host; download .docx instead.",
                )
        _record_ic_note_export(bundle, out_pdf, eff_role, allow_unverified_prose)
        return FileResponse(path=str(out_pdf), media_type="application/pdf", filename=out_pdf.name)

    @app.get("/api/deals/{deal_id}/export/exceptions.csv")
    def export_exceptions(
        deal_id: str,
        role: str | None = Query(default=None),
        revision: int | None = Query(default=None),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> FileResponse:
        bundle, eff_role = _get_export_bundle(deal_id, role, x_user_role, revision)
        out = e_root / f"AURIC_{bundle.deal.symbol or deal_id}_v{bundle.deal.active_revision}_{eff_role}_Exceptions.csv"
        export_exceptions_csv(bundle, out, role=eff_role)
        return FileResponse(path=str(out), media_type="text/csv", filename=out.name)

    @app.get("/api/deals/{deal_id}/export/audit.csv")
    def export_audit_trail_csv(
        deal_id: str,
        role: str | None = Query(default=None),
        revision: int | None = Query(default=None),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> FileResponse:
        bundle, eff_role = _get_export_bundle(deal_id, role, x_user_role, revision)
        out = e_root / f"AURIC_{bundle.deal.symbol or deal_id}_v{bundle.deal.active_revision}_{eff_role}_AuditTrail.csv"
        export_audit_csv(mask_ic_note_bundle_for_role(bundle, eff_role), out, role=eff_role)
        return FileResponse(path=str(out), media_type="text/csv", filename=out.name)

    @app.get("/api/deals/{deal_id}/export/audit.json")
    def export_audit_trail_json(
        deal_id: str,
        role: str | None = Query(default=None),
        revision: int | None = Query(default=None),
        x_user_role: str | None = Header(default="REVIEWER"),
    ) -> FileResponse:
        bundle, eff_role = _get_export_bundle(deal_id, role, x_user_role, revision)
        out = e_root / f"AURIC_{bundle.deal.symbol or deal_id}_v{bundle.deal.active_revision}_{eff_role}_AuditTrail.json"
        export_audit_json(mask_ic_note_bundle_for_role(bundle, eff_role), out, role=eff_role)
        return FileResponse(path=str(out), media_type="application/json", filename=out.name)

    return app


def _render_ic_note(
    bundle: DealBundle,
    path: Path,
    bid_sim: BidSimulationResult | None,
    role: UserRole,
    allow_unverified_prose: bool,
) -> None:
    try:
        export_ic_note_docx(
            bundle, path, bid_sim=bid_sim, role=role, enforce_prose_gate=not allow_unverified_prose
        )
    except ProseVerificationError as exc:
        raise HTTPException(
            status_code=409,
            detail={"message": str(exc), "blocked_sections": exc.blocked_sections},
        ) from exc


app = create_app()
