"""Frozen Canonical Data Contracts for AURIC (AUreka 2026 Track UC2).

Ownership Rule (AGENTS.md):
    ONLY the Orchestrator may modify this file.
    All monetary, share-count, price, ratio, and percentage values are serialized
    as exact Decimal strings (never binary float) to guarantee zero rounding drift.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictInt


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:10]}"


# ---------------------------------------------------------------------------
# Core Enums (Strict Literals)
# ---------------------------------------------------------------------------

DocType = Literal[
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
]

SourceTier = Literal[1, 2, 3, 4, 5, 6]
# 1=RHP, 2=Exchange/Issuer/BRLM/Price-Band Ad, 3=Anchor, 4=Policy, 5=Public Snapshot, 6=Previous Note

ConfidentialityTier = Literal["PUBLIC", "INTERNAL_REDACTED", "RESTRICTED"]
IpoSegment = Literal["MAINBOARD", "SME"]
OfferStructure = Literal["FRESH_ISSUE", "OFS_ONLY", "MIXED_FRESH_AND_OFS"]

ValidationStatus = Literal[
    "EXTRACTED",
    "NEEDS_REVIEW",
    "CONFLICT",
    "VERIFIED",
    "OVERRIDDEN",
    "MISSING_CRITICAL",
    "MISSING_NON_CRITICAL",
    "NOT_APPLICABLE",
]

ExceptionCategory = Literal[
    "MISSING_FIELD",
    "CONFLICTING_VALUE",
    "STALE_MARKET_DATA",
    "UNSUPPORTED_CALCULATION",
    "LOW_CONFIDENCE",
    "POLICY_BREACH",
    "POLICY_UNCERTAIN",
    "RECONCILIATION_DIFF",
]

Severity = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
ComplianceStatus = Literal["PASS", "FAIL", "CONDITIONAL", "MANUAL_REVIEW"]
EvidenceTag = Literal["EXTRACTED", "CALCULATED", "AI_NARRATIVE", "HUMAN_REVIEW"]
SectionReviewStatus = Literal["DRAFT", "NEEDS_RE_REVIEW", "APPROVED", "REJECTED"]
UserRole = Literal["ANALYST", "REVIEWER", "AUDITOR"]

CalcExceptionStatus = Literal[
    "OK",
    "DIV_BY_ZERO",
    "NEG_DENOM",
    "PERIOD_MISMATCH",
    "MISSING_INPUT",
]

AuditAction = Literal[
    "DEAL_CREATED",
    "DOC_INGESTED",
    "FIELD_EXTRACTED",
    "FIELD_OVERRIDDEN",
    "CONFLICT_RESOLVED",
    "METRIC_RECOMPUTED",
    "POLICY_TESTED",
    "SECTION_APPROVED",
    "PROSE_OVERRIDE_ACKNOWLEDGED",
    "COMMENT_ADDED",
    "EXPORT_GENERATED",
    "BID_SIMULATED",
    "REVISION_CREATED",
]


# ---------------------------------------------------------------------------
# 1. Document Metadata & Source Citation
# ---------------------------------------------------------------------------


class DocumentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(default_factory=lambda: new_id("doc"))
    deal_id: str
    file_name: str
    stored_path: str = ""
    doc_type: DocType
    source_tier: SourceTier
    language: Literal["en", "hi", "mixed"] = "en"
    version_or_date: str = "UNKNOWN"
    retrieved_at: datetime | None = None
    source_owner: str = "Unknown"
    confidentiality: ConfidentialityTier = "PUBLIC"
    sha256: str
    page_count: int = 0
    is_scanned: bool = False
    is_stale: bool = False
    ingested_at: datetime = Field(default_factory=utc_now)


class SourceCitation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str
    file_name: str
    page_number: int | None = None  # 1-based physical PDF page
    section: str = ""
    excerpt: str = ""
    bbox: list[float] | None = None  # Normalized [x0, y0, x1, y1] in 0..1
    crop_image_path: str | None = None
    ocr_engine: str | None = None  # pdfplumber | pypdfium2 | rapidocr_en | rapidocr_hi | vlm | python_pptx | manual
    retrieved_at: datetime | None = None


# ---------------------------------------------------------------------------
# 2. Five Brief-Mandated Output Record Objects
# ---------------------------------------------------------------------------


class ExtractedFieldRecord(BaseModel):
    """Brief Required Object #1."""

    model_config = ConfigDict(extra="forbid")

    field_id: str = Field(default_factory=lambda: new_id("fld"))
    deal_id: str
    revision_id: int = 1
    field_key: str
    field_name: str
    category: Literal[
        "issuer",
        "issue",
        "financial",
        "valuation",
        "market",
        "risk",
        "objects",
        "anchor",
        "exposure",
        "governance",
    ]
    raw_value: str | None = None
    value: str | None = None  # Exact Decimal string for numeric fields; None if missing (NEVER fabricated)
    unit: Literal["INR", "INR_CR", "INR_LAKH", "INR_MILLION", "SHARES", "PCT", "X", "TEXT", "DATE", "RATING", "DAYS", "COUNT"] = "TEXT"
    period: str = "ISSUE"
    period_months: int | None = None
    source_tier: SourceTier = 1
    citation: SourceCitation
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    validation_status: ValidationStatus = "EXTRACTED"
    is_active: bool = True
    is_mandatory: bool = True
    criticality: Literal["CRITICAL", "NON_CRITICAL"] = "CRITICAL"
    original_field_id: str | None = None
    caveat: str | None = None


class CalculatedMetricRecord(BaseModel):
    """Brief Required Object #2."""

    model_config = ConfigDict(extra="forbid")

    metric_id: str = Field(default_factory=lambda: new_id("met"))
    deal_id: str
    revision_id: int = 1
    metric_key: str
    metric_name: str
    result: str | None = None  # Unrounded exact Decimal string; None if blocked/invalid
    display_value: str = "UNAVAILABLE"
    formula: str
    excel_formula_hint: str = ""
    inputs: dict[str, dict[str, Any]] = Field(default_factory=dict)
    upstream_keys: list[str] = Field(default_factory=list)
    period: str = "ISSUE"
    unit: str = "INR_CR"
    exception_status: CalcExceptionStatus = "OK"
    exception_detail: str | None = None
    excel_targets: list[str] = Field(default_factory=list)
    affected_sections: list[str] = Field(default_factory=list)


class ComplianceTestRecord(BaseModel):
    """Brief Required Object #3."""

    model_config = ConfigDict(extra="forbid")

    test_id: str = Field(default_factory=lambda: new_id("pol"))
    deal_id: str
    revision_id: int = 1
    rule_key: str
    rule_name: str
    policy_version: str
    policy_clause: str
    operator: str
    threshold: str
    actual_value: str | None = None
    limit_amount: str | None = None
    current_utilisation: str | None = None
    proposed_addition: str | None = None
    post_bid_utilisation: str | None = None
    pre_bid_headroom: str | None = None
    headroom: str | None = None
    status: ComplianceStatus
    auto_blocked_reason: str | None = None
    upstream_keys: list[str] = Field(default_factory=list)
    reviewer_note: str | None = None


class ICNoteSection(BaseModel):
    """Brief Required Object #4."""

    model_config = ConfigDict(extra="forbid")

    section_id: str = Field(default_factory=lambda: new_id("sec"))
    deal_id: str
    revision_id: int = 1
    section_key: str
    section_name: str
    order_index: int
    verified_facts: list[str] = Field(default_factory=list)  # field_ids -> [EXTRACTED]
    calculated_facts: list[str] = Field(default_factory=list)  # metric_ids -> [CALCULATED]
    narrative: str = ""  # [AI_NARRATIVE] grounded in verified fact/metric IDs
    prose_numeric_verified: bool = True
    unverified_tokens: list[str] = Field(default_factory=list)
    prose_override_acknowledged: bool = False
    prose_override_rationale: str | None = None
    sources: list[SourceCitation] = Field(default_factory=list)
    reviewer_status: SectionReviewStatus = "DRAFT"
    stale_reason: str | None = None
    is_applicable: bool = True


class AuditEvent(BaseModel):
    """Brief Required Object #5 (Append-Only, Never Mutated or Deleted)."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(default_factory=lambda: new_id("aud"))
    deal_id: str
    version: int = 1
    actor: str
    actor_role: Literal["ANALYST", "REVIEWER", "AUDITOR", "SYSTEM"] = "SYSTEM"
    action: AuditAction
    target_type: str
    target_key: str
    source_file: str | None = None
    page_or_section: str | None = None
    before_value: str | None = None
    after_value: str | None = None
    reason: str
    timestamp: datetime = Field(default_factory=utc_now)


# ---------------------------------------------------------------------------
# 3. Supporting Entities (Exceptions, Comments, Anchor Rows, Bid Simulation)
# ---------------------------------------------------------------------------


class ExceptionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exception_id: str = Field(default_factory=lambda: new_id("exc"))
    deal_id: str
    revision_id: int = 1
    category: ExceptionCategory
    severity: Severity
    target_key: str
    summary: str
    candidates: list[dict[str, Any]] = Field(default_factory=list)
    suggested_tier1_id: str | None = None
    status: Literal["OPEN", "RESOLVED", "ACKNOWLEDGED"] = "OPEN"
    resolved_by: str | None = None
    selected_value: str | None = None
    selected_source: str | None = None
    resolution_rationale: str | None = None
    resolved_at: datetime | None = None


class ReviewerComment(BaseModel):
    """Supports REQ-17 reviewer commenting without overwriting facts."""

    model_config = ConfigDict(extra="forbid")

    comment_id: str = Field(default_factory=lambda: new_id("cmt"))
    deal_id: str
    revision_id: int
    target_type: Literal["FIELD", "METRIC", "POLICY", "SECTION", "EXCEPTION", "DEAL"]
    target_key: str
    author: str
    author_role: UserRole
    body: str = Field(min_length=1)
    created_at: datetime = Field(default_factory=utc_now)


class AnchorInvestorRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sr_no: int
    investor_name: str
    category: Literal["MUTUAL_FUND", "INSURANCE", "FPI", "AIF", "OTHER"]
    shares_allocated: int
    pct_of_anchor: str
    allocation_price: str
    amount_inr: str
    page_number: int


class PeerCompanyRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: str
    face_value: str | None = None
    eps_diluted: str | None = None
    pe_ratio: str | None = None
    ronw_pct: str | None = None
    nav_per_share: str | None = None
    page_number: int | None = None


class BidSimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposed_application_cr: str  # Decimal string (e.g. "595.00" or "15.00")
    expected_qib_oversubscription_x: str = "25"  # "1" for direct allotment, "25"/"50" for pro-rata QIB
    existing_au_shares: StrictInt = 0
    existing_industry_group_allotment_cr: str = "0"
    existing_mainboard_pipeline_cr: str | None = None
    existing_equity_portfolio_cr: str | None = None
    existing_sme_pipeline_cr: str = "0"
    offer_price_override: str | None = None


class BidSimulationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_deal_eligible: bool
    blocking_reasons: list[str] = Field(default_factory=list)
    offer_price_used: str
    lot_size: int
    proposed_application_cr: str
    expected_oversubscription_x: str
    expected_allotment_cr: str
    lot_floored_allotment_shares: int
    lot_floored_allotment_cr: str
    post_allotment_bank_holding_pct: str
    bank_holding_cap_pct: str
    bank_holding_pass: bool
    industry_group_post_allotment_cr: str
    industry_group_pass: bool
    mainboard_or_sme_limit_cr: str
    mainboard_or_sme_headroom_before_cr: str
    mainboard_or_sme_headroom_after_cr: str
    max_valid_allotment_cr: str  # 0 if ineligible; else floor_lot(min(holding cap, 50 Cr, etc.))
    max_valid_application_cr: str  # Bounded by internal subscription & direct CME limits
    stop_loss_trigger_price: str


class CascadeImpactSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trigger_key: str
    from_revision: int
    to_revision: int
    recomputed_metrics: list[str] = Field(default_factory=list)
    retested_rules: list[str] = Field(default_factory=list)
    flipped_rules: list[dict[str, str]] = Field(default_factory=list)
    flagged_excel_cells: list[str] = Field(default_factory=list)
    flagged_ic_sections: list[str] = Field(default_factory=list)
    preserved_approved_sections: list[str] = Field(default_factory=list)


class DealSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deal_id: str = Field(default_factory=lambda: new_id("deal"))
    issuer_name: str
    symbol: str = ""
    segment: IpoSegment = "MAINBOARD"
    offer_structure: OfferStructure = "OFS_ONLY"
    is_tech_led: bool = False
    is_synthetic: bool = False
    active_revision: int = 1
    policy_version: str = "AU_EQ_POLICY_2026_V1"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class DealBundle(BaseModel):
    """Complete immutable snapshot of one deal revision."""

    model_config = ConfigDict(extra="forbid")

    deal: DealSummary
    documents: list[DocumentRecord] = Field(default_factory=list)
    fields: list[ExtractedFieldRecord] = Field(default_factory=list)
    metrics: list[CalculatedMetricRecord] = Field(default_factory=list)
    compliance_tests: list[ComplianceTestRecord] = Field(default_factory=list)
    exceptions: list[ExceptionRecord] = Field(default_factory=list)
    ic_sections: list[ICNoteSection] = Field(default_factory=list)
    anchor_rows: list[AnchorInvestorRow] = Field(default_factory=list)
    peer_rows: list[PeerCompanyRow] = Field(default_factory=list)
    comments: list[ReviewerComment] = Field(default_factory=list)
    audit_events: list[AuditEvent] = Field(default_factory=list)


class TraceabilityReport(BaseModel):
    """Structured strict citation verification summary for a deal revision."""

    model_config = ConfigDict(extra="forbid")

    total_material_fields: int
    passed_count: int
    coverage_pct: float
    all_passed: bool
    page_text_checked_count: int = 0
    failures: list[dict[str, Any]] = Field(default_factory=list)
