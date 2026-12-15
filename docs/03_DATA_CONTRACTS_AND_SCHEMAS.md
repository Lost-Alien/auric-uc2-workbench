# 03 · Frozen Data Contracts, Formula Catalog & Synthetic Fixture

> **Ownership Rule:** Once mirrored into `backend/app/contracts/schemas.py`, ONLY the Orchestrator may modify field names, types, or enum values. All monetary, share-count, price, and percentage numbers use **`Decimal` serialized as exact string** (e.g. `"255.36091"`), NEVER binary float.

---

## 1. Core Enums

```python
DocType = Literal[
    "RHP", "EXCHANGE_FILING", "PRICE_BAND_AD", "ANCHOR_FILING",
    "RATING_RATIONALE", "INVESTMENT_POLICY", "CME_EXPOSURE",
    "PUBLIC_SNAPSHOT", "PREVIOUS_NOTE", "TEMPLATE"
]

SourceTier = Literal[1, 2, 3, 4, 5, 6]
# 1=RHP, 2=Exchange/Issuer/BRLM, 3=Anchor, 4=Policy, 5=Public Snapshot, 6=Previous Note

ConfidentialityTier = Literal["PUBLIC", "INTERNAL_REDACTED", "RESTRICTED"]

IpoSegment = Literal["MAINBOARD", "SME"]

OfferStructure = Literal["FRESH_ISSUE", "OFS_ONLY", "MIXED_FRESH_AND_OFS"]

ValidationStatus = Literal[
    "EXTRACTED", "NEEDS_REVIEW", "CONFLICT", "VERIFIED",
    "OVERRIDDEN", "MISSING_CRITICAL", "MISSING_NON_CRITICAL", "NOT_APPLICABLE"
]

ExceptionCategory = Literal[
    "MISSING_FIELD", "CONFLICTING_VALUE", "STALE_MARKET_DATA",
    "UNSUPPORTED_CALCULATION", "LOW_CONFIDENCE", "POLICY_BREACH", "POLICY_UNCERTAIN"
]

Severity = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]

ComplianceStatus = Literal["PASS", "FAIL", "CONDITIONAL", "MANUAL_REVIEW"]

EvidenceTag = Literal["EXTRACTED", "CALCULATED", "AI_NARRATIVE", "HUMAN_REVIEW"]

SectionReviewStatus = Literal["DRAFT", "NEEDS_RE_REVIEW", "APPROVED", "REJECTED"]

UserRole = Literal["ANALYST", "REVIEWER", "AUDITOR"]
```

---

## 2. Canonical Record Schemas (Covers All 5 Brief Objects + Supporting Entities)

### 2.1 `DocumentRecord` (Task 1 Metadata)
| Field | Type | Required | Notes |
|---|---|---|---|
| `doc_id` | `str` (UUID) | Yes | Unique immutable identifier |
| `deal_id` | `str` | Yes | Parent IPO deal |
| `file_name` | `str` | Yes | Original uploaded filename |
| `doc_type` | `DocType` | Yes | Governs parser & default `source_tier` |
| `source_tier` | `SourceTier` | Yes | `1` (highest) to `6` (format reference only) |
| `language` | `Literal["en", "hi", "mixed"]` | Yes | Triggers Devanagari OCR if `"hi"` or `"mixed"` |
| `version_or_date` | `str` | Yes | Document date/version (ISO `YYYY-MM-DD` or label) |
| `retrieved_at` | `datetime \| None` | Cond. | **Mandatory** for `PUBLIC_SNAPSHOT` / market filings |
| `source_owner` | `str` | Yes | e.g., `"SEBI / BRLM"`, `"NSE"`, `"AU Bank DCM"` |
| `confidentiality` | `ConfidentialityTier` | Yes | Controls access & external LLM routing |
| `sha256` | `str` (64 hex) | Yes | Integrity checksum & cache key |
| `page_count` | `int` | Yes | Total PDF pages |
| `is_scanned` | `bool` | Yes | True if OCR ran on ≥1 page |
| `ingested_at` | `datetime` (UTC) | Yes | Ingestion timestamp |

### 2.2 `SourceCitation` (Embedded on every material fact)
```python
class SourceCitation(BaseModel):
    doc_id: str
    file_name: str
    page_number: int | None       # 1-based physical PDF page
    section: str                  # e.g., "Restated Consolidated P&L"
    excerpt: str                  # Short verbatim snippet (<= 400 chars)
    bbox: list[float] | None      # Normalized [x0, y0, x1, y1] in 0..1
    crop_image_path: str | None   # Pre-rendered PNG crop for click-to-cite UI
    ocr_engine: str | None        # "pdfplumber" | "docling" | "paddleocr_en" | "paddleocr_hi" | "vlm"
    retrieved_at: datetime | None # Shown for changeable market data
```

### 2.3 `ExtractedFieldRecord` *(Brief Required Object #1)*
| Field | Type | Notes |
|---|---|---|
| `field_id` | `str` | Unique immutable record ID (multiple rows can share `field_key` across docs!) |
| `deal_id` | `str` | Parent deal |
| `revision_id` | `int` | Revision version (`1`, `2`, ...) |
| `field_key` | `str` | Canonical key (e.g., `offer_price_upper`, `pat_fy0`) |
| `field_name` | `str` | Human display label |
| `category` | `str` | `issuer \| issue \| financial \| valuation \| market \| risk \| objects \| anchor \| exposure` |
| `raw_value` | `str \| None` | Exact original text (e.g., `"₹3,626.50 million"`) |
| `value` | `str \| None` | Normalized value (`Decimal` string for numbers; `None` if missing — **never fabricated**) |
| `unit` | `str` | `"INR"`, `"INR_CR"`, `"SHARES"`, `"PCT"`, `"X"`, `"TEXT"`, `"DATE"`, `"RATING"` |
| `period` | `str` | `"FY24"`, `"FY25"`, `"FY26"`, `"H1FY27"`, `"AS_ON_2026-09-30"`, `"ISSUE"` |
| `period_months` | `int \| None` | `12` for full FY, `6` for H1, `3` for Q1 (enables stub-period comparability check!) |
| `source_tier` | `SourceTier` | `1..6` |
| `citation` | `SourceCitation` | File, page, section, excerpt, bbox crop |
| `confidence` | `float` | `0.0` to `1.0` (`< 0.75` raises `LOW_CONFIDENCE` exception) |
| `validation_status` | `ValidationStatus` | Lifecycle status |
| `is_active` | `bool` | Whether this candidate feeds the calculation engine |
| `is_mandatory` | `bool` | Drives completeness & missing-field flags |
| `criticality` | `Literal["CRITICAL", "NON_CRITICAL"]` | For missing-field severity |
| `original_field_id` | `str \| None` | Links reviewer override back to untouched raw extraction |

### 2.4 `CalculatedMetricRecord` *(Brief Required Object #2)*
| Field | Type | Notes |
|---|---|---|
| `metric_id` | `str` | Unique record ID |
| `metric_key` | `str` | e.g., `post_issue_mcap_upper` |
| `metric_name` | `str` | Human label |
| `result` | `str \| None` | Unrounded exact `Decimal` string (`None` if blocked/invalid) |
| `display_value` | `str` | Rounded display string (e.g., `"₹2,040.00 Cr"`) or `"UNSUPPORTED"` |
| `formula` | `str` | Human-readable formula (`"post_issue_shares * offer_price_upper / 1e7"`) |
| `excel_formula_hint` | `str` | Formula mapping key for `openpyxl` export |
| `inputs` | `dict[str, dict]` | `{key: {"field_id": ..., "value": ..., "unit": ..., "period": ..., "source": ...}}` |
| `upstream_keys` | `list[str]` | Exact dependency edges for cascade invalidation DAG |
| `period` | `str` | Reporting period |
| `unit` | `str` | Output unit |
| `exception_status` | `Literal["OK", "DIV_BY_ZERO", "NEG_DENOM", "PERIOD_MISMATCH", "MISSING_INPUT"]` | Explicit calculation guard status |
| `excel_targets` | `list[str]` | e.g., `["Valuation!C14", "Summary!D8"]` |
| `affected_sections` | `list[str]` | e.g., `["exec_summary", "valuation", "compliance"]` |

### 2.5 `ComplianceTestRecord` *(Brief Required Object #3)*
| Field | Type | Notes |
|---|---|---|
| `test_id` | `str` | Unique record ID |
| `rule_key` | `str` | e.g., `RULE_MIN_MCAP_2000CR` |
| `rule_name` | `str` | Human rule title |
| `policy_version` | `str` | e.g., `"PLACEHOLDER_BRIEF_V0"` -> `"AU_EQ_POLICY_2026_V1"` |
| `policy_clause` | `str` | Exact clause ID or `"UNVERIFIED_CLAUSE (awaiting policy extract)"` |
| `operator` | `str` | `">="`, `">"`, `"<="`, `"<"`, `"ALL_GT_ZERO"`, `"RATING_GTE"`, `"COVENANT_MONITOR"` |
| `threshold` | `str` | Exact string representation of threshold |
| `actual_value` | `str \| None` | Evaluated exact value |
| `limit_utilisation` | `str \| None` | For exposure checks (`%` or `INR_CR`) |
| `headroom` | `str \| None` | Remaining headroom (`INR_CR`) |
| `status` | `ComplianceStatus` | `PASS \| FAIL \| CONDITIONAL \| MANUAL_REVIEW` |
| `auto_blocked_reason` | `str \| None` | Non-null if inputs or policy version uncertain |
| `upstream_keys` | `list[str]` | Cascade dependency edges |
| `reviewer_note` | `str \| None` | Reviewer annotation |

### 2.6 `ExceptionRecord` (Exception Report Entity)
```python
class ExceptionRecord(BaseModel):
    exception_id: str
    deal_id: str
    revision_id: int
    category: ExceptionCategory
    severity: Severity
    target_key: str               # field_key, metric_key, or rule_key
    summary: str                  # Plain-English description of issue
    candidates: list[dict]        # For conflicts: [{field_id, source_tier, file, page, value}]
    suggested_tier1_id: str | None  # Precedence hint ONLY (never auto-applied!)
    status: Literal["OPEN", "RESOLVED", "ACKNOWLEDGED"]
    resolved_by: str | None
    selected_value: str | None
    selected_source: str | None
    resolution_rationale: str | None
    resolved_at: datetime | None
```

### 2.7 `ICNoteSection` *(Brief Required Object #4)*
- `section_id`, `section_key`, `section_name`, `order_index`
- `verified_facts: list[str]` *(list of `field_id`s — tagged `[EXTRACTED]`)*
- `calculated_facts: list[str]` *(list of `metric_id`s — tagged `[CALCULATED]`)*
- `narrative: str` *(tagged `[AI_NARRATIVE]`, inline citation tokens `[[field_id]]` / `[[metric_id]]`)*
- `sources: list[SourceCitation]`
- `reviewer_status: SectionReviewStatus` (`DRAFT | NEEDS_RE_REVIEW | APPROVED | REJECTED`)
- `stale_reason: str | None` *(e.g., `"offer_price_upper edited in v2 (₹102 -> ₹99)"`)*
- `is_applicable: bool` *(False renders crisp `NOT APPLICABLE` badge for SME/OFS differences without breaking export)*

### 2.8 `AuditEvent` *(Brief Required Object #5 — Append-Only, Never Deleted)*
- `event_id` (UUID), `deal_id`, `version` (`int`)
- `actor` (`str` — user ID or `"SYSTEM"`) + `actor_role` (`UserRole | "SYSTEM"`)
- `action` (`"DOC_INGESTED" | "FIELD_EXTRACTED" | "FIELD_OVERRIDDEN" | "CONFLICT_RESOLVED" | "METRIC_RECOMPUTED" | "POLICY_TESTED" | "SECTION_APPROVED" | "EXPORT_GENERATED" | "BID_SIMULATED"`)
- `target_type`, `target_key`
- `source_file`, `page_or_section`
- `before_value: str | None`, `after_value: str | None`
- `reason: str` *(mandatory non-empty for all human mutations)*
- `timestamp: datetime` (UTC ISO-8601)

---

## 3. Mandatory Deterministic Formula Catalog (Pure `Decimal`)

Unit normalization prior to computation:
- `1 crore` = `10,000,000` (`10^7`) INR
- `1 million` = `1,000,000` (`10^6`) INR = **`0.1 crore`**
- `1 lakh` = `100,000` (`10^5`) INR = **`0.01 crore`**

| Metric Key | Formula (Unrounded `Decimal`) | Unit | Guard / Edge Case |
|---|---|---|---|
| `issue_size_lower` / `upper` | `total_offer_shares * price_band_{lower\|upper} / 1e7` | `INR_CR` | `MISSING_INPUT` if shares or price null |
| `fresh_issue_size_upper` | `fresh_issue_shares * offer_price_upper / 1e7` | `INR_CR` | `0` allowed when `OFS_ONLY` (not missing!) |
| `ofs_issue_size_upper` | `ofs_shares * offer_price_upper / 1e7` | `INR_CR` | Verify `fresh + ofs == total_offer_shares` -> else conflict |
| `post_issue_mcap_lower` / `upper` | `post_issue_shares * price_band_{lower\|upper} / 1e7` | `INR_CR` | Feeds `RULE_MIN_MCAP_2000CR` |
| `post_issue_free_float_pct` | `(public_non_promoter_post_shares / post_issue_shares) * 100` | `PCT` | `DIV_BY_ZERO` if shares <= 0 |
| `revenue_yoy_pct_fy0` | `((rev_fy0 - rev_fy1) / abs(rev_fy1)) * 100` | `PCT` | `PERIOD_MISMATCH` if `months(fy0) != months(fy1)`; `DIV_BY_ZERO` if `rev_fy1 == 0` |
| `revenue_cagr_2yr` | `((rev_fy0 / rev_fy2) ** 0.5 - 1) * 100` | `PCT` | `NEG_DENOM` if `rev_fy2 <= 0` or `rev_fy0 < 0` |
| `ebitda_margin_pct` | `(ebitda / revenue_from_ops) * 100` | `PCT` | `DIV_BY_ZERO` / `NEG_DENOM` |
| `pat_margin_pct` | `(pat / total_income) * 100` | `PCT` | Configurable denom (`revenue_from_ops` vs `total_income`) |
| `debt_to_equity` | `total_borrowings / total_equity` | `X` | **`NEG_DENOM`** if net worth <= 0 |
| `roe_pct` | `(pat / total_equity) * 100` | `PCT` | **`NEG_DENOM`** if net worth <= 0 |
| `roce_pct` | `(ebit / (total_equity + total_borrowings)) * 100` | `PCT` | **`NEG_DENOM`** if capital employed <= 0 |
| `eps_post_issue` | `(pat_fy0 * 1e7) / post_issue_shares` | `INR` | Check `period_months == 12`; flag if stub |
| `pe_upper` / `pe_lower` | `offer_price / eps_post_issue` | `X` | **`NEG_DENOM`** if loss-making (`eps <= 0`) |
| `ev_ebitda_upper` | `(mcap_upper + total_debt - cash_and_eq) / ebitda_fy0` | `X` | **`NEG_DENOM`** if `ebitda_fy0 <= 0` |
| `anchor_book_amount` | `anchor_shares * anchor_price / 1e7` | `INR_CR` | Exact unrounded (e.g., `255.36091 Cr`) |
| `anchor_top5_conc_pct` | `(sum(top5_anchor_shares) / anchor_shares) * 100` | `PCT` | Concentration risk check |
| `anchor_mf_share_pct` | `(domestic_mf_anchor_shares / anchor_shares) * 100` | `PCT` | Check vs SEBI 33.33% benchmark |
| `proposed_bid_shares` | `floor((proposed_bid_inr_cr * 1e7) / bid_price)` | `SHARES` | Respect lot-size multiple (`floor(shares/lot)*lot`) |
| `bank_holding_pct` | `((existing_au_shares + proposed_bid_shares) / post_issue_shares) * 100` | `PCT` | Must be `< 1.00%` |
| `stop_loss_trigger_price` | `acquisition_price * Decimal("0.95")` | `INR` | Rounded display to tick (`₹0.05`) |
| `max_compliant_bid_inr_cr` | `min(headroom_1pct_holding, headroom_50cr_group, headroom_issuer, headroom_annual, headroom_cme)` | `INR_CR` | Drives **Live Bid Headroom Slider**! |

---

## 4. Configurable Policy YAML Sketch (`config/policy_rules.placeholder.yaml`)

```yaml
policy_version: "PLACEHOLDER_BRIEF_V0"
status: "UNVERIFIED_AWAITING_OFFICIAL_POLICY_EXTRACT"
block_auto_approval_if_unverified: true

rules:
  - rule_key: RULE_CREDIT_RATING
    name: "Minimum Long-Term Credit Rating"
    clause: "UNVERIFIED_CLAUSE"
    operator: RATING_GTE
    min_rating: "BBB-"
    allowed_outlooks: ["Stable", "Positive"]
    on_missing_input: MANUAL_REVIEW

  - rule_key: RULE_MIN_MCAP_2000CR
    name: "Minimum Post-Issue Market Capitalisation"
    clause: "UNVERIFIED_CLAUSE"
    metric_keys: ["post_issue_mcap_lower", "post_issue_mcap_upper"]
    operator: ">="
    threshold_inr_cr: "2000"
    partial_band_status: CONDITIONAL

  - rule_key: RULE_3YR_PROFITABILITY
    name: "Profitability for Preceding 3 Financial Years"
    clause: "UNVERIFIED_CLAUSE"
    metric_keys: ["pat_fy_minus_2", "pat_fy_minus_1", "pat_fy0"]
    operator: ALL_GT_ZERO

  - rule_key: RULE_FREE_FLOAT_10PCT
    name: "Minimum Post-Issue Free Float"
    clause: "UNVERIFIED_CLAUSE"
    metric_key: "post_issue_free_float_pct"
    operator: ">="
    threshold_pct: "10"

  - rule_key: RULE_BANK_HOLDING_LT_1PCT
    name: "Bank Holding Below 1%"
    clause: "UNVERIFIED_CLAUSE"
    metric_key: "bank_holding_pct"
    operator: "<"
    threshold_pct: "1"

  - rule_key: RULE_GROUP_CONC_50CR
    name: "Industry / Group Allotment Concentration"
    clause: "UNVERIFIED_CLAUSE"
    metric_key: "post_bid_industry_group_exposure_cr"
    operator: "<="
    threshold_inr_cr: "50"

  - rule_key: RULE_STOP_LOSS_5PCT
    name: "Stop-Loss Covenant from Acquisition Price"
    clause: "UNVERIFIED_CLAUSE"
    operator: COVENANT_MONITOR
    stop_loss_pct: "5"
    pre_listing_status: CONDITIONAL
```

---

## 5. Canonical Synthetic Cascade Fixture (`SYNTHETIC DEMO DATA`)

Used in **Idea Deck Slide 7** and **Wave 0 Vertical Slice** *(explicitly labeled synthetic — NOT Tonbo official pack)*:

- **Synthetic Issuer:** `BharatOptics Precision Ltd. (SYNTHETIC DEMO)` · Segment: `MAINBOARD` · Structure: `OFS_ONLY` (100% OFS)
- **Post-Issue Equity Shares:** `20,00,00,000` (`20.00 Cr` shares)
- **Initial Offer Price (`v1`):** `₹102.00` (from synthetic RHP / English price-band ad p. 1)
  - `post_issue_mcap` = `20 Cr × ₹102` = **`₹2,040.00 Cr`** -> `RULE_MIN_MCAP_2000CR`: **`PASS`**
  - `stop_loss_trigger_price` = `₹102 × 0.95` = **`₹96.90`** -> `RULE_STOP_LOSS_5PCT`: **`CONDITIONAL`**
  - Proposed Bid = `₹15.00 Cr` -> `14,70,588` shares -> Bank holding = **`0.7353%`** (`< 1%`, **`PASS`**)
- **Seeded Cross-Lingual Conflict:** Synthetic Hindi ad (*Jansatta-style scan*) reports upper band **`₹99.00`** vs English draft **`₹102.00`** -> raises **`CONFLICTING_VALUE` (`HIGH`)**.
- **Reviewer Action (`v1 -> v2`):** Reviewer selects **`₹99.00`** with rationale `"Corrigendum price-band notice verified against NSE exchange filing"`:
  - `post_issue_mcap` = `20 Cr × ₹99` = **`₹1,980.00 Cr`** -> `RULE_MIN_MCAP_2000CR`: **`PASS -> FAIL`** (breach by `₹20.00 Cr`!)
  - `stop_loss_trigger_price` = `₹99 × 0.95` = **`₹94.05`**
  - `proposed_bid_shares` = `15,15,151` shares -> Bank holding = **`0.7576%`** (`PASS`)
  - **Auto-flagged `NEEDS_RE_REVIEW`:** Excel cells `Summary!D8`, `Valuation!C14`, `Policy!E4`; IC Note sections `§1 Executive Summary`, `§7 Valuation`, `§9 Policy Compliance`. Sections `§2 Company Profile`, `§5 Strengths` remain **`APPROVED`**.
  - **Immutable `AuditEvent` written**; `v1` snapshot preserved unchanged.

---

## 6. REST API Surface (`FastAPI`, `/api/v1`)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/deals` | Create new IPO deal (`MAINBOARD` / `SME`, `name`, `proposed_bid_cr`) |
| `GET` | `/deals/{deal_id}` | Full active revision summary, counts, status |
| `POST` | `/deals/{deal_id}/documents` | Upload file + metadata -> compute SHA-256 -> save `DocumentRecord` |
| `POST` | `/deals/{deal_id}/ingest` | Run TOC split + parse + EN/HI OCR + bbox crop cache |
| `POST` | `/deals/{deal_id}/extract` | Run field extractor + unit normalizer + conflict detection |
| `POST` | `/deals/{deal_id}/recompute` | Re-run deterministic `Decimal` DAG + policy engine |
| `POST` | `/deals/{deal_id}/fields/{field_key}/override` | Override active field (requires non-empty `reason` + role) -> bumps revision -> returns cascade impact diff! |
| `POST` | `/deals/{deal_id}/exceptions/{exc_id}/resolve` | Resolve conflict/exception with chosen candidate + rationale |
| `POST` | `/deals/{deal_id}/simulate-bid` | Stateless what-if simulation for Proposed Bid (returns headroom & `max_compliant_bid_inr_cr`) |
| `POST` | `/deals/{deal_id}/sections/{section_key}/approve` | Approve / reject IC Note section (`REVIEWER` role) |
| `GET` | `/deals/{deal_id}/documents/{doc_id}/pages/{page}/crop` | Serve cropped PNG evidence image for click-to-cite UI |
| `GET` | `/deals/{deal_id}/versions` | List immutable revision history + `vA vs vB` diff |
| `GET` | `/deals/{deal_id}/audit` | Query/export immutable `AuditEvent` stream (`?format=json\|csv`) |
| `POST` | `/deals/{deal_id}/export/{xlsx\|docx\|pdf\|exceptions}` | Generate versioned downloadable artifact without overwriting prior exports |
