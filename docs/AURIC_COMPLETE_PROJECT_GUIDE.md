# AURIC Complete Project Guide

**Project:** AURIC (Auditable Unified RHP Ingestion and Compliance)  
**Event:** AUreka Hackathon 2026, AU Small Finance Bank, Track UC2  
**Team:** The Orchestrators (Dev Kumar Sharma, Abhay Gupta, Ayushi Sehgal, Saket Jain)  
**Purpose of this guide:** Explain the entire system in plain English so any team member can understand, run, and defend every file, calculation, API endpoint, and jury question without guesswork.

> Note on numbers used here: All bank-level capital examples in this guide use the public illustrative template from `config/local_baselines.example.yaml` (Net Worth Rs 19,500.00 Cr, Paid-up Capital and Reserves Rs 20,000.00 Cr, Tier I+II Capital Funds Rs 22,000.00 Cr). Internal AU Bank capital figures are never stored in version control or in this document.

---

## 1. The 1-Minute Big Picture

When a bank's Debt/Equity Capital Markets (DCM) team evaluates an Indian IPO, they have to read a 400 to 700 page Red Herring Prospectus (RHP), newspaper price-band ads (English and Hindi), exchange parameter filings, rating rationales, anchor intimation letters, internal Investment Policy PDFs, and Capital Market Exposure (CME) trackers. Doing that manually takes hours and makes errors easy to miss when a price band changes.

AURIC turns that entire document pack into four auditable deliverables:
1. A live-formula Excel IPO Working (`.xlsx`), recalculated in headless LibreOffice.
2. A tagged Draft Investment Committee (IC) Note (`.docx` and `.pdf`).
3. An Exceptions CSV preserving every open conflict, missing field, or policy breach.
4. An Append-Only Audit Trail (`.csv` and `.json`).

### The Three Strict Boundaries

Every rule in AURIC exists to enforce three separate jobs:

| Boundary | What runs here | What it is NOT allowed to do |
| --- | --- | --- |
| AI Plane (`backend/app/extraction/`, `backend/app/llm/`) | Suggests structured field extractions with page citations and drafts IC note prose grounded in verified fact IDs. | Cannot calculate financial ratios, cannot resolve conflicting numbers, cannot decide Bid/No-Bid. |
| Deterministic Python Plane (`backend/app/engine/`) | Performs all arithmetic using Python `decimal.Decimal` (never binary `float`), checks unit conversions, runs YAML policy rules, detects conflicts, and computes the BFS dependency cascade. | Zero LLM imports, zero network imports (enforced automatically by CI AST check in `.github/workflows/ci.yml`). |
| Human Governance Plane (`backend/app/api/main.py`, `backend/app/storage/db.py`, `frontend/`) | Human reviewers inspect physical 300-DPI evidence crops, resolve every material conflict with mandatory rationale, create immutable `v1 -> v2` revisions, and approve IC note sections. | The software never makes or executes an investment decision. |

Every single output item carries one of three evidence tags:
- `[EXTRACTED]`: read directly from a source document with page and excerpt.
- `[CALCULATED]`: computed deterministically by Python `decimal.Decimal` (or live Excel `=` formulas).
- `[AI NARRATIVE]`: prose drafted solely from verified fact IDs and checked by a numeric prose verifier.

---

## 2. System Architecture and End-to-End Flow

```mermaid
flowchart TD
    A["IPO Document Pack (PDF / PPTX / XLSX / HTML)"] --> B["Upload & SHA-256 Registry (main.py + db.py)"]
    B --> C["TOC Router & Bilingual Parser / RapidOCR (toc_router.py, pack_parsers.py, ocr_cropper.py)"]
    C --> D["300-DPI Crops & Evidence Quality Score (confidence.py, traceability.py)"]
    D --> E["Source Hierarchy & Conflict Gate (conflict_gate.py)"]
    E --> F{"Material conflict?"}
    F -- "Yes" --> G["Open ExceptionRecord + BLOCKED PENDING REVIEW"]
    G --> H["Human REVIEWER inspects side-by-side crops & selects winner (selected_field_id)"]
    H --> I["Immutable New Revision v2 + BFS Cascade (cascade.py)"]
    F -- "No" --> J["Deterministic Decimal Calculator (calculator.py)"]
    I --> J
    J --> K["YAML Policy & Bid-Sizing Engine (policy.py + policy_rules.au_v1.yaml)"]
    K --> L["8-Tab Next.js 15 Workbench (frontend/src/)"]
    K --> M["Auditable Exports: .xlsx / .docx / .pdf / .csv / .json (exports/)"]
    M --> N["Headless LibreOffice Recalculation Check"]
```

### Data privacy routing rule
- `PUBLIC` documents (for example, SEBI RHPs and newspaper price-band ads) may use a configured LLM provider.
- `INTERNAL_REDACTED` and `RESTRICTED` documents (for example, internal CME sheets and Investment Policy scans) are forced onto local GPU inference (`local_llamacpp`) or deterministic `offline_mock` inside `backend/app/llm/provider.py`.
- Note: local routing alone is not physical network isolation. Bank pilots require VPC controls and formal infosec approval.

---

## 3. Complete Codebase Map (Every File Explained Simply)

The repository has **28 Python files** under `backend/app/` and **24 TypeScript/TSX files** under `frontend/src/`.

### Backend (`backend/app/`)

| File | Role in plain English |
| --- | --- |
| `contracts/schemas.py` (445 lines) | Frozen canonical Pydantic v2 data models (`DealSummary`, `DocumentRecord`, `ExtractedFieldRecord`, `CalculatedMetricRecord`, `ComplianceTestRecord`, `ICNoteSection`, `ExceptionRecord`, `AuditEvent`, `BidSimulationRequest`, `BidSimulationResult`, `DealBundle`). Stores monetary values as exact strings and uses `StrictInt` for `existing_au_shares` so booleans and floats are rejected. |
| `ingestion/toc_router.py` (378 lines) | Reads the Table of Contents of large 400 to 700 page SEBI RHPs (even without PDF bookmarks) to locate relevant chapter page ranges before deep parsing. |
| `ingestion/pack_parsers.py` (4,153 lines) | Extracts structured facts from RHPs, NSE parameter filings, price-band ads, rating rationales, anchor letters, and SME filings using `pdfplumber` and `pypdfium2`. Tags derived summed `total_debt_*` rows as `[CALCULATED]` with both component tokens and citations. |
| `ingestion/ocr_cropper.py` (427 lines) | Renders 300-DPI PNG page crops around extracted values and runs local Apache-2.0 RapidOCR on scanned English/Hindi documents (such as *Financial Express* and *Jansatta* ads). Flags confidence below 0.75 for human verification. |
| `ingestion/confidence.py` (92 lines) | Computes deterministic 6-signal Evidence Quality scores (`0.49` to `0.9227` across the 11-RHP corpus, replacing the old flat `0.98` default). Caps ambiguous/unverified bindings at `0.49` and OCR-only lines at `0.74`. Measures extraction signals, not probability of correctness. |
| `ingestion/traceability.py` (161 lines) | Strict validator verifying `doc_id`, valid physical page range, non-empty excerpt, and >= 0.80 excerpt match ratio against cited PDF text. Powers `GET /api/deals/{deal_id}/traceability`. |
| `extraction/pipeline.py` (794 lines) | Orchestrates extraction, builds the 10-section draft IC note structure, and verifies that numeric tokens written inside narrative prose trace back to verified facts/metrics. |
| `engine/conflict_gate.py` (419 lines) | Reconciles multiple source records per field key using the 6-tier source hierarchy (`RHP > Exchange/Issuer/BRLM > Anchor > Investment Policy > Public Snapshots > Previous Notes`). Precedence guides display only; any material disagreement opens an `ExceptionRecord` instead of picking a winner silently. |
| `engine/calculator.py` (2,023 lines) | Pure `decimal.Decimal` calculation library. Computes valuation, net offer size, EV, EV/EBITDA, unrounded PAT EPS and P/E, CAGR, peer medians, anchor statistics, and stop-loss prices. Blocks invalid cross-period growth (`stub vs FY`). |
| `engine/policy.py` (1,243 lines) | Loads `config/policy_rules.au_v1.yaml` and evaluates 19 total rule implementations (14 Mainboard Sec. vi profile rules, 6 SME Sec. vii profile rules, with shared rules such as stop-loss). Computes `pre_bid_headroom` (`limit_amount - current_utilisation`) and post-bid `headroom`, enforces hard eligibility gates first, floors bid shares to exact lot multiples (`ROUND_FLOOR`), and blocks sizing with `BLOCKED PENDING REVIEW` whenever any sizing input has an open conflict. |
| `engine/cascade.py` (448 lines) | Executes human overrides and conflict resolutions. Binds the winning candidate's exact citation (`doc_id`, `file_name`, `page_number`, `section`, `excerpt`, `bbox`, `crop_image_path`, `ocr_engine`) when `selected_field_id` is supplied, refuses to copy a losing candidate's citation when omitted on conflicted fields, preserves `[CALCULATED]` provenance on summed debt confirmations, runs BFS over the dependency graph, flips affected policy verdicts, flags impacted IC note sections `NEEDS_RE_REVIEW`, and preserves unaffected approved sections. |
| `exports/_helpers.py` (533 lines) | Shared pure-`Decimal` formatting, alias lookup, confidential-key classification, and LibreOffice `soffice` locator. |
| `exports/excel_exporter.py` (3,008 lines) | Builds the multi-sheet `.xlsx` IPO Working with live Excel `=` formulas (560 formulas on Tonbo Mainboard; 288 on SME demo), full Lineage sheet, and conflict-safe `BLOCKED PENDING REVIEW` guards (even when `bid_sim=None`). Includes `verify_xlsx_with_libreoffice`. |
| `exports/word_exporter.py` (1,685 lines) | Builds the 10-section tagged `.docx` Draft IC Note (and converts to `.pdf` via headless LibreOffice). Blocks `PASS` verdicts in the regulatory limits table whenever any sizing conflict is open. |
| `exports/audit_exporter.py` (497 lines) | Produces `Exceptions.csv`, `AuditTrail.csv`, and `AuditTrail.json`, plus `mask_bundle_for_role` (masks restricted baseline values, `pre_bid_headroom`, `headroom`, `limit_amount`, and supported PII patterns for `AUDITOR`). |
| `storage/db.py` (520 lines) | SQLite persistence layer (`AuricStore`) with 6 tables and 8 `BEFORE UPDATE`/`BEFORE DELETE` `ABORT` triggers making documents, revisions, comments, and audit events append-only. |
| `llm/provider.py` (298 lines) | Pluggable LLM adapter supporting `offline_mock` (default clean-room mode), `local_llamacpp` (local GPU server), `openai`, and AWS `bedrock`. Enforces the local-only guard for `INTERNAL_REDACTED` and `RESTRICTED` documents. |
| `api/demos.py` (717 lines) | Built-in demo builders: Tonbo Imaging (official pack when present locally), BharatOptics (`SYNTHETIC DEMO DATA`, Mainboard conflict & cascade), and NovaPrecision (`SYNTHETIC SME DEMO`, NSE Emerge). |
| `api/main.py` (1,548 lines) | FastAPI application exposing all 25 HTTP endpoints, role checks (`X-User-Role`), upload security, conflict resolution, bid simulation, HTTP `409` prose blocker, HTTP `422` validation, and masked exports. |

### Frontend (`frontend/src/`)

| File | Role in plain English |
| --- | --- |
| `app/layout.tsx`, `app/page.tsx`, `app/globals.css` | Next.js 15 App Router shell, typography (`Playfair Display`, `Inter`, `JetBrains Mono`), institutional plum/ivory styling, container queries for the bid simulator, and responsive wrapping rules for the 6-column Policy table. |
| `app/sitemap.ts`, `app/robots.ts` | Next.js 15 dynamic metadata routes serving `/sitemap.xml` and `/robots.txt` using `NEXT_PUBLIC_SITE_URL` (default `http://127.0.0.1:3000`). |
| `components/TopHeaderBar.tsx` | 56px executive header with grouped deal/sample switcher, revision dropdown (`v1`, `v2`, ...), role selector (`ANALYST` / `REVIEWER` / `AUDITOR`), LibreOffice status dot, and `Export Pack` download menu. |
| `components/DocumentVaultRail.tsx` | Collapsible left rail listing every uploaded source document, tier badge, SHA-256 prefix, confidentiality lock icon, OCR badge, and document upload control. |
| `components/EvidenceRail.tsx` | Collapsible right rail (auto-collapses below `1360px` on `IC Brief` and `Policy & Bid`) showing the clicked fact's exact value, source filename, physical page, 300-DPI crop (clickable to zoom), verbatim excerpt, OCR engine, Evidence Quality breakdown, and SHA-256 hash. |
| `components/WorkbenchClient.tsx` | Main stateful coordinator managing the 8 tabs, role switching, revision switching, historical read-only lock, deal-specific missing price-band banner, and API orchestration. |
| `components/CascadeImpactToast.tsx` | Popup card shown immediately after resolving a conflict or overriding a field, listing recomputed metrics, flipped policy verdicts, flagged `NEEDS_RE_REVIEW` sections, and preserved sections. |
| `components/tabs/ICBriefTab.tsx` | Default landing tab. One-page Investment Committee readout showing separate counts for Blockers, Mandatory Fields Present, and Citations Checked, offer terms, valuation, key policy status (`BLOCKED PENDING REVIEW` when disputed), open review owners, and executive summary. |
| `components/tabs/PolicyBidTab.tsx` | Risk-first Policy Compliance table (sorted `FAIL`, `CONDITIONAL`, `MANUAL_REVIEW`, `PASS`, `NOT_APPLICABLE`) displaying Threshold, Actual, Pre-Bid Headroom, Post-Bid Headroom, and Verdict above the interactive Bid Sizing & CME Headroom simulator. Shows amber `Manual review warnings` when eligible with warnings. |
| `components/tabs/ExtractedFactsTab.tsx` | Searchable, filterable facts ledger with `[EXTRACTED]`, `[CALCULATED]`, and `HUMAN REVIEW` tags, Evidence Quality column, raw component expressions for summed debt, and `REVIEWER`-only override buttons. |
| `components/tabs/MetricsTab.tsx` | Deterministic `Decimal` metrics table showing formula, exact unrounded value, display value, inputs, and period-mismatch guards. |
| `components/tabs/ExceptionsTab.tsx` | Conflict & Exception gate with side-by-side competing source comparison cards, `Precedence Hint (Not Auto-Applied)` badge, `Select This Source` button (passes `selected_field_id`), mandatory rationale field, and `REVIEWER`-only submit gate. |
| `components/tabs/ICNoteTab.tsx` | 10-section Draft IC Note viewer with `[EXTRACTED]` / `[CALCULATED]` / `[AI NARRATIVE]` chips, numeric prose verification status, `REVIEWER`-only prose acknowledgment and section approve/reject controls. |
| `components/tabs/VersionDiffTab.tsx` | Immutable `v1 -> v2` comparison showing changed fields, recomputed metrics, verdict flips, and IC section diffs. |
| `components/tabs/AuditTrailTab.tsx` | Chronological append-only audit log table showing actor, role, action, target, before/after values, source file, reason, timestamp, and revision. |
| `components/modals/*.tsx` | `ImageLightboxModal` (zoomable 300-DPI evidence crops), `NewDealModal` (create blank Mainboard/SME deal), `OverrideDrawerModal` (`REVIEWER`-only governed override with mandatory rationale). |
| `lib/api.ts`, `lib/types.ts`, `lib/committee.ts`, `lib/format.ts` | Typed REST client, TypeScript interfaces matching frozen backend schemas, shared readiness/blocker helpers, and Indian currency/number display formatters. |

### Config, Scripts, Evaluation, and Submission

| Path | Role |
| --- | --- |
| `config/policy_rules.au_v1.yaml` | Declarative Mainboard (Sec. vi) and SME (Sec. vii) policy rules, thresholds, clauses, and illustrative bank defaults. |
| `config/local_baselines.example.yaml` | Safe public template (`net_worth_cr: "19500.00"`). Copy to gitignored `config/local_baselines.yaml` for private authorized local runs. |
| `start_auric.ps1` | Windows one-command launcher creating `.venv` via `uv`, installing frontend dependencies, and starting FastAPI (`:8000`) and Next.js (`:3000`). |
| `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile` | Containerized stack defaulting to `AURIC_LLM_MODE=offline_mock`, read-only config mount, named volume storage, and Next.js same-origin `/backend/api/:path*` rewrite. |
| `eval/` | `run_benchmark.py` (Tonbo 7-criterion rubric + LibreOffice oracle), `run_multi_ipo_benchmark.py` (11 public SEBI RHPs), `public_rhp_holdout_gold.json` (44 independent primary-source labels), `run_generalization_test.py` (unseen Veritas RHP). |
| `submission/` | `prototype_deck.html`, `PROTOTYPE_SLIDE_MANIFEST.md`, `render_prototype_deck.py` (outputs vector PDF + widescreen PPTX with 12 speaker notes), `HACKEREARTH_PROTOTYPE_COPY.md`, `JURY_QA_PLAYBOOK_DEC22.md`, and clean-room `prototype_screenshots/`. |

---

## 4. Financial Math and Policy Rules Demystified

All backend math runs in `decimal.Decimal` on unrounded inputs. Display rounding happens only when rendering UI/Word/PDF/Excel text.

### Core Formulas (`backend/app/engine/calculator.py`)

| Metric Key | Exact Formula | Why it matters |
| --- | --- | --- |
| `employee_discount_total_cr` | `employee_reservation_shares * employee_discount_inr / 1e7` | Subtracts employee discount from gross issue proceeds. |
| `gross_issue_size_upper_cr` | `total_offer_shares * offer_price_upper / 1e7` | Total offer size in INR Crores at cap price (`1 Cr = 1e7`). |
| `net_issue_size_upper_cr` | `gross_issue_size_upper_cr - employee_discount_total_cr` | Net offer size (Tonbo upper band: Rs 852.09222 Cr after Rs 0.091 Cr discount). |
| `post_issue_mcap_upper_cr` | `post_issue_shares * offer_price_upper / 1e7` | Hard Mainboard eligibility gate (`>= Rs 2,000 Cr`). |
| `ev_upper_cr` | `post_issue_mcap_upper_cr + total_debt_fy26 - cash_and_eq_fy26` | Enterprise Value at cap price (Tonbo: Rs 4,087.18 Cr display). |
| `ev_ebitda_upper` | `ev_upper_cr / ebitda_fy26` | Valuation multiple (Tonbo: `39.07x`). |
| `eps_unrounded_fy26` | `pat_fy26 * 1e7 / post_issue_shares` | Avoids compounding RHP rounding errors before P/E division. |
| `pe_upper_unrounded` | `post_issue_mcap_upper_cr / pat_fy26` (or annualized stub guard) | Tonbo upper-band P/E: `78.81x`. |
| `revenue_stub_vs_fy26_growth` | Blocked with `PERIOD_MISMATCH` unless `period_months == 12` | Stops comparing a 3M/6M/9M stub period directly against a 12M fiscal year. |
| `stop_loss_trigger_price` | `offer_price_upper * 0.95` | 5% post-allotment stop-loss covenant (`80%` MAT early-warning threshold inside drop). |
| `full_book_ex_anchor_cr` | `net_issue_size_upper_cr - anchor_total_cr - employee_portion_cr` | Mainboard non-anchor book; SME skips anchor deduction. |

### Key Policy Rules (`backend/app/engine/policy.py` and `config/policy_rules.au_v1.yaml`)

- **4 verdicts:** `PASS`, `FAIL`, `CONDITIONAL` (monitoring covenant like stop-loss), `MANUAL_REVIEW` (missing/qualitative data or unverified clause).
- **Hard eligibility rules (run first in `simulate_bid`):**
  - Mainboard (`14` profile rules): `RULE_CREDIT_RATING` (`>= BBB- Stable`), `RULE_MIN_MCAP_2000CR` (`>= Rs 2,000 Cr`), `RULE_PROFITABILITY_3YR`, `RULE_FREE_FLOAT_10PCT`.
  - SME (`6` profile rules): `RULE_SME_PROFITABILITY_2YR`, `RULE_SME_FREE_FLOAT_20PCT`.
  - If any hard eligibility rule is `FAIL` (or any material sizing input has an open `CONFLICTING_VALUE`), `max_valid_allotment_cr = "0"` and `max_valid_application_cr = "0"`.
- **Strict shareholding caps (never round up):**
  - Mainboard (`RULE_BANK_HOLDING_LT_1PCT`): strictly `< 1.0%`, floored to integer `lot_size` multiples via `ROUND_FLOOR`.
  - SME (`RULE_SME_BANK_HOLDING_LT_5PCT`): strictly `< 5.0%`, floored to integer `lot_size` multiples.
- **Concentration and exposure limits (pre-bid vs post-bid headroom):**
  - `pre_bid_headroom = limit_amount - current_utilisation` (computed directly in `policy.py` and masked for `AUDITOR`).
  - `headroom` (post-bid remaining) `= pre_bid_headroom - proposed_addition`.
  - Limits evaluated with illustrative public template (`NW = Rs 19,500 Cr`, `Paid-up+Reserves = Rs 20,000 Cr`, `Tier I+II = Rs 22,000 Cr`):
    - `RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW`: 15% of Net Worth (`Rs 2,925.00 Cr`).
    - `RULE_INTERNAL_SINGLE_IPO_10PCT_NW`: 10% of Net Worth (`Rs 1,950.00 Cr`).
    - `RULE_SME_INTERNAL_LIMIT_1_5PCT_NW`: 1.5% of Net Worth (`Rs 292.50 Cr`).
    - `RULE_REG_TOTAL_CME_40PCT`: 40% of Paid-up + Reserves (`Rs 8,000.00 Cr`).
    - `RULE_REG_DIRECT_EQUITY_CME_20PCT`: 20% of Paid-up + Reserves (`Rs 4,000.00 Cr`).
    - `RULE_SINGLE_BORROWER_10PCT_CAPFUNDS`: 10% of Tier I+II (`Rs 2,200.00 Cr`).
    - `RULE_INDUSTRY_GROUP_50CR`: `<= Rs 50.00 Cr` (unknown group exposure returns `MANUAL_REVIEW` and `industry_group_pass = False`).
    - `RULE_BR_ACT_SEC19_2_30PCT`: `<= 30%` investee capital.

### Worked Reference Examples

1. **Tonbo Imaging India Limited (Official Reference Pack, Mainboard):**
   - Price band: Rs 665 to Rs 700 (NSE parameter filing p. 1), lot size `21` shares.
   - Upper-band net offer: Rs 852.09222 Cr; Market cap: Rs 4,009.75 Cr (display); EV: Rs 4,087.18 Cr; EV/EBITDA: `39.07x`; P/E: `78.81x`.
   - Rs 595 Cr application at `25x` oversubscription -> Rs 23.80 Cr expected allotment -> floored to lot `21` -> `339,990` shares (`Rs 23.7993 Cr`, `0.5935% < 1%`). Max valid whole-lot allotment: `Rs 40.09719 Cr` (assuming zero existing shares). Stop-loss trigger at Rs 700 acquisition: Rs 665.00.
2. **BharatOptics Ltd. (`SYNTHETIC DEMO DATA`, Mainboard Cascade):**
   - `20 Cr` post-issue shares. Disputed upper price: `FE_PriceBand_EN.pdf` (`Rs 102`) vs `Jansatta_Ad_HI.pdf` (`Rs 99`).
   - On `v1`, bid sizing returns `BLOCKED PENDING REVIEW` (`max_valid_allotment_cr = "0"`).
   - `REVIEWER` selects `Jansatta_Ad_HI.pdf` (`Rs 99`) via `selected_field_id` -> `v2` binds active citation/crop to `Jansatta_Ad_HI.pdf` p. 1, upper-band Market Cap drops `Rs 2,040 Cr -> Rs 1,980 Cr`, `RULE_MIN_MCAP_2000CR` flips `PASS -> FAIL`, ineligible bid ceiling becomes `Rs 0`, `7` affected IC note sections become `NEEDS_RE_REVIEW`, and `2` unaffected sections remain preserved.
3. **NovaPrecision Components Ltd. (`SYNTHETIC SME DEMO`, NSE Emerge):**
   - Lot size `1,200`, `6`-rule Sec. vii profile, `288` live Excel formulas with `0` LibreOffice errors.

---

## 5. Immutability, Audit Trail, and Citation Binding

`backend/app/storage/db.py` creates **6 SQLite tables** and **8 `ABORT` triggers**:

| Table | Purpose | Trigger protection |
| --- | --- | --- |
| `deals` | Current deal pointer (`active_revision`, issuer metadata) | Updated only when a new revision is committed |
| `document_records` | Uploaded file metadata, SHA-256 hash, tier, confidentiality | `trg_docs_no_update`, `trg_docs_no_delete` (`ABORT`) |
| `deal_revisions` | Complete immutable JSON snapshot per revision (`v1`, `v2`, ...) | `trg_revisions_no_update`, `trg_revisions_no_delete` (`ABORT`) |
| `audit_events` | Append-only ledger (`actor`, `actor_role`, `action`, `before`, `after`, `reason`, `source_file`, `timestamp`, `version`) | `trg_audit_no_update`, `trg_audit_no_delete` (`ABORT`) |
| `reviewer_comments` | Append-only review comments anchored to targets | `trg_comments_no_update`, `trg_comments_no_delete` (`ABORT`) |
| `ocr_cache` | Cached OCR payloads keyed by `(sha256, engine)` for fast reruns | Reusable cache only |

### How `selected_field_id` prevents citation mix-ups
In `backend/app/engine/cascade.py`:
- When the UI submits `ResolveExceptionPayload` with `selected_field_id`, the backend verifies that record belongs to the same field key and selected value, then deep-copies its exact `doc_id`, `file_name`, `page_number`, `section`, `excerpt`, `bbox`, `crop_image_path`, and `ocr_engine` into the new `v2` active field record.
- If `selected_field_id` is invalid or mismatches the value, the API raises a validation error.
- If `selected_field_id` is omitted on a conflicted field, `cascade.py` never falls back to copying the losing candidate's citation or crop.
- `v1` stays intact in `deal_revisions` with the original `Financial Express` record untouched.

---

## 6. All 25 Backend API Endpoints and RBAC Matrix

Prototype role control uses the `X-User-Role` HTTP header (`ANALYST`, `REVIEWER`, `AUDITOR`). Note that query param `?role=` can never escalate above `X-User-Role`.

> Prototype limitation: Caller-selected `X-User-Role` headers are NOT production authentication. A bank pilot must replace headers with bank SSO and server-side role assignment. Default headers are `ANALYST` on `override`, `resolve`, `section status`, and `acknowledge-prose` (so unprivileged callers fail closed with `HTTP 403`), and `REVIEWER` on read/demo/export routes.

| Method | Endpoint | Allowed Roles | Notes |
| --- | --- | --- | --- |
| `GET` | `/api/health` | All | Reports `llm_provider`, `is_local_airgapped`, `libreoffice_available`, `official_pack_present` |
| `GET` | `/api/config/baselines` | All | Role-filtered bank baselines (`Cache-Control: no-store`; `AUDITOR` sees masked amounts) |
| `GET` | `/api/deals` | All | Lists all deals |
| `POST` | `/api/deals` | `ANALYST`, `REVIEWER` | Creates blank deal (`AUDITOR` -> `403`) |
| `POST` | `/api/deals/demo/tonbo` | `ANALYST`, `REVIEWER` | Loads official Tonbo reference pack |
| `POST` | `/api/deals/demo/synthetic` | `ANALYST`, `REVIEWER` | Loads BharatOptics conflict/cascade demo |
| `POST` | `/api/deals/demo/sme` | `ANALYST`, `REVIEWER` | Loads NovaPrecision SME demo |
| `GET` | `/api/deals/{deal_id}` | All | Returns role-masked `DealBundle` (optional `?revision=`) |
| `GET` | `/api/deals/{deal_id}/revisions` | All | Lists immutable revision history |
| `GET` | `/api/deals/{deal_id}/traceability` | All | Live traceability validation report |
| `GET` | `/api/deals/{deal_id}/diff` | All | Compares any two immutable revisions (`v1` vs `v2`) |
| `POST` | `/api/deals/{deal_id}/documents` | `ANALYST`, `REVIEWER` | Uploads PDF/PPTX/XLSX/HTML (`409` on concurrent deal change) |
| `POST` | `/api/deals/{deal_id}/override` | `REVIEWER` only | `ANALYST`/`AUDITOR` -> `403`; blank reason -> `422`; creates new revision + BFS cascade |
| `POST` | `/api/deals/{deal_id}/exceptions/{exception_id}/resolve` | `REVIEWER` only | `ANALYST`/`AUDITOR` -> `403`; blank reason -> `422`; non-open -> `409`; binds `selected_field_id` |
| `POST` | `/api/deals/{deal_id}/simulate-bid` | All | Live Decimal bid sizing (`422` on malformed/negative/non-integer inputs; `BLOCKED PENDING REVIEW` on open conflict) |
| `POST` | `/api/deals/{deal_id}/sections/{section_key}/status` | `REVIEWER` only | Approves or rejects an IC note section (`ANALYST`/`AUDITOR` -> `403`) |
| `POST` | `/api/deals/{deal_id}/sections/{section_key}/acknowledge-prose` | `REVIEWER` only | Acknowledges flagged unverified numeric prose with rationale (`403`/`409`/`422`) |
| `POST` | `/api/deals/{deal_id}/comments` | `ANALYST`, `REVIEWER` | Adds append-only comment |
| `GET` | `/api/deals/{deal_id}/crops/{filename}` | All | Serves 300-DPI evidence crop PNG (`403` for restricted crops if unauthorized) |
| `GET` | `/api/deals/{deal_id}/export/xlsx` | All | Live-formula Excel IPO Working (`AUDITOR` masked) |
| `GET` | `/api/deals/{deal_id}/export/docx` | All | Draft IC Note Word doc (`409` if unacknowledged unverified numeric prose exists) |
| `GET` | `/api/deals/{deal_id}/export/pdf` | All | Draft IC Note PDF via LibreOffice (`409` on unacknowledged prose blocker) |
| `GET` | `/api/deals/{deal_id}/export/exceptions.csv` | All | Exception ledger CSV |
| `GET` | `/api/deals/{deal_id}/export/audit.csv` | All | Append-only audit trail CSV |
| `GET` | `/api/deals/{deal_id}/export/audit.json` | All | Append-only audit trail JSON |

---

## 7. Frontend Workbench Guide (8 Tabs and 4-Minute Jury Sequence)

| Tab | What it shows |
| --- | --- |
| `IC Brief` (default) | One-page committee summary: Blockers, Mandatory Fields Present, Citations Checked, Offer Terms, Valuation, Bid Status, Escalation Owners, Executive Summary. |
| `Policy & Bid` | Risk-first policy verdict table (Threshold, Actual, Pre-Bid Headroom, Post-Bid Headroom, Verdict) above the Bid Sizing & CME Headroom simulator. |
| `Facts` | Extracted ledger with `[EXTRACTED]` / `[CALCULATED]` / `HUMAN REVIEW` tags, Evidence Quality score, raw component tokens, and `REVIEWER`-only Override button. |
| `Metrics` | Deterministic formulas, unrounded values, and period-mismatch alerts. |
| `Exceptions` | Competing sources side-by-side, `Precedence Hint (Not Auto-Applied)`, `Select This Source`, rationale box, `REVIEWER`-only lock. |
| `IC Note` | 10-section draft note with evidence chips, numeric prose check, and section approval controls. |
| `Diff` | Side-by-side immutable revision comparison (`v1` vs `v2`). |
| `Audit` | Immutable event history with actor, action, source, before/after, reason, and timestamp. |

### Exact 4-Minute Demo Sequence
1. Open **BharatOptics `v1`** on `IC Brief`. Point out `BLOCKED PENDING REVIEW` and separate blocker/mandatory/citation counts.
2. Click `Policy & Bid` to prove conflicted cap price blocks sizing (ceiling Rs 0).
3. Click `Exceptions`. Switch role briefly to `ANALYST` to show controls are locked. Switch back to `REVIEWER`.
4. Click `Select This Source` on **`Jansatta_Ad_HI.pdf` (Rs 99)**, type rationale, submit. Show the live **Cascade Impact Toast** (`PASS -> FAIL`, 7 sections flagged `NEEDS_RE_REVIEW`, 2 preserved).
5. Click `Diff` (`v1 -> v2`) and verify the Source Evidence rail shows **`Jansatta_Ad_HI.pdf` p. 1** (never the losing `FE_PriceBand_EN.pdf` crop).
6. Switch to **Tonbo Imaging**, click `offer_price_lower` in `Facts` to show the real 300-DPI NSE crop, then show `Policy & Bid` with `Pre-Bid Headroom`, `Post-Bid Headroom`, and `Verdict`.
7. Export the Excel working and Word/PDF note, then close on the human-approval rule.

---

## 8. Verification, Privacy, Licensing, and Evaluation Numbers

- **Automated tests:** `275` local pytest tests passing (clean-room CI tests plus 3 official-pack tests plus 1 unseen public Veritas RHP test).
- **Static & build checks:** `ruff check backend eval` (0 errors), `tsc --noEmit` (0 errors), `next build` (passes, including `/sitemap.xml` and `/robots.txt`), AST zero-LLM engine check (0 violations).
- **5 GitHub Actions Ubuntu CI jobs (`.github/workflows/ci.yml`):** `engine-purity-check`, `license-check`, `privacy-guard`, `backend-lint-test`, `frontend-check`.
- **Zero-AGPL core stack:** `pypdfium2` (Apache-2.0/BSD-3-Clause), `pdfplumber` (MIT), `rapidocr-onnxruntime` (Apache-2.0), `openpyxl` (MIT), `python-docx` (MIT), `python-pptx` (MIT), LibreOffice (MPL-2.0), `fastapi` (MIT), Next.js 15 (MIT). No `PyMuPDF`/`fitz` and no `surya-ocr` weights.
- **Tonbo reference case (`eval/EVALUATION_REPORT.md`):**
  - Extraction: `35/35` public-gold fields (`100.0%`).
  - Numerical: `13/13` gold metrics, `560` live Excel formulas, `0` LibreOffice errors, `10/10` configured Python `Decimal` oracle cells matched.
  - Traceability: `112/112` material source links (`100.0%`).
  - Policy: `12/12` expected clause verdicts (including `MANUAL_REVIEW`).
  - Completeness: `10/10` IC note sections; SME demo: `288` live Excel formulas, `0` errors.
  - Productivity: `89.5%` **estimated** time reduction (`8.101s` cached rerun + `3.745s` export + estimated `25.0m` human review vs assumed `240.0m` baseline; cold ingest disclosed separately at `78.828s`).
  - BFS cascade recompute: `8.9 ms`.
- **11-RHP public SEBI corpus (`eval/MULTI_IPO_BENCHMARK_REPORT.md`):**
  - `11` genuine RHPs (`5,610` pages: `5` dev + `6` holdout), `0` crashes, `0` red flags, `627/627` (`100.00%`) strict excerpt and signed numeric token traces.
  - Against `44` independently verified primary-source PDF labels across the `6` holdout RHPs: **`39/39` (`100.00%`) emitted precision**, **`39/44` (`88.64%`) exact accuracy**, `5` explicit missing abstentions, `0` sign/scale/value/wrong-period errors. Disclosure: the universal `FY YYYY-YY` fix used holdout feedback (pre-fix `36/44` = `81.82%` exact, `36/39` = `92.31%` precision).

---

## 9. Jury Rapid-Fire Cheat Sheet

| If a judge asks... | Open / cite... | Say this clearly |
| --- | --- | --- |
| "Can an LLM hallucinate a financial number?" | `backend/app/engine/calculator.py`, `ci.yml` (`engine-purity-check`) | "No. All financial math runs in Python `decimal.Decimal` with zero LLM or network imports, enforced by an AST CI check, and cross-checked by 560 live Excel formulas in headless LibreOffice." |
| "What if two price-band ads disagree?" | `backend/app/engine/policy.py`, `cascade.py`, `ExceptionsTab.tsx` | "Precedence never resolves conflicts silently. Any material sizing conflict puts bid sizing into `BLOCKED PENDING REVIEW` with Rs 0 ceiling until a `REVIEWER` selects a candidate source (`selected_field_id`) with rationale." |
| "Does selecting Jansatta accidentally keep Financial Express's citation?" | `backend/app/engine/cascade.py`, `Diff` tab | "No. `selected_field_id` binds the winning record's exact page, excerpt, crop, and OCR metadata to `v2`, while `v1` stays immutable in SQLite. Omitted IDs on conflicts never reuse losing evidence." |
| "How do you stop someone editing history?" | `backend/app/storage/db.py` | "Six SQLite tables protected by eight `BEFORE UPDATE`/`BEFORE DELETE` `ABORT` triggers. Every human change creates a new revision plus an immutable `AuditEvent`." |
| "Can an Analyst approve an IC note or override a price?" | `backend/app/api/main.py` (`_require_reviewer_role`) | "No. Override, resolution, prose acknowledgment, and section approval return `HTTP 403` for `ANALYST` and `AUDITOR`, and controls are disabled in the UI." |
| "Is `X-User-Role` secure for production?" | `README.md`, `api/main.py` | "No, and we disclose that explicitly. Caller-selected role headers are prototype simulation; a bank pilot replaces them with bank SSO and server-side RBAC." |
| "How do you handle Grey Market Premium (GMP)?" | `exports/_helpers.py`, `pack_parsers.py` | "Scheduled banks never rely on unregulated GMP. It can only be logged as a timestamped snapshot with a mandatory non-reliance caveat and never enters valuation or compliance." |
| "Why is the Mainboard cap `< 1%` instead of `<= 1%`?" | `backend/app/engine/policy.py` | "Strict inequality. We floor share counts to exact `lot_size` multiples using `ROUND_FLOOR` so `1.0000%` never slips through." |
| "What about `total_debt` sums from two balance-sheet rows?" | `backend/app/ingestion/pack_parsers.py`, `cascade.py` | "Tagged `[CALCULATED]` with both component tokens and page references, and preserved even if a reviewer confirms the value." |
| "Do you use AGPL libraries like PyMuPDF?" | `.github/workflows/ci.yml` (`license-check`), `backend/pyproject.toml` | "No. Zero-AGPL core stack: `pypdfium2`, `pdfplumber`, `RapidOCR` (Apache-2.0), `openpyxl`, `python-docx`, `python-pptx`, and LibreOffice (MPL-2.0). Model weights receive separate license review." |
| "What if an uploaded doc has Restricted bank data?" | `backend/app/llm/provider.py`, `exports/audit_exporter.py` | "`INTERNAL_REDACTED` and `RESTRICTED` documents are restricted to local GPU or `offline_mock`. Restricted baselines and `pre_bid_headroom` are masked for `AUDITOR`." |
| "What happens if the LLM writes a number not in the facts?" | `backend/app/api/main.py`, `extraction/pipeline.py` | "Word and PDF exports return `HTTP 409` until a `REVIEWER` explicitly acknowledges flagged numeric prose with mandatory written rationale." |
| "How accurate is it beyond Tonbo?" | `eval/MULTI_IPO_BENCHMARK_REPORT.md`, `public_rhp_holdout_gold.json` | "Across 11 real SEBI RHPs (5,610 pages), 0 crashes, 0 red flags, 627/627 strict traces. On 44 holdout PDF labels: 39/39 emitted precision, 39/44 exact, 5 explicit abstentions; we disclose the `FY YYYY-YY` fix used holdout feedback." |
| "Does a 40% SME rule get mixed up with Mainboard?" | `config/policy_rules.au_v1.yaml`, `PolicyBidTab.tsx` | "No. Mainboard uses Section vi (14 profile rules, 15% NW, `< 1%` holding, Rs 50 Cr group cap) and SME uses Section vii (6 profile rules, 1.5% NW, `< 5%` holding, market maker check)." |
| "What is the biggest gap before bank production?" | `docker-compose.yml`, `README.md` | "Bank SSO/trusted RBAC, formal model-weight and infosec approval inside the bank VPC (ECS/RDS/KMS/private Bedrock or local GPU), and official redacted policy clause verification." |

---

## 10. 20-Minute Study Plan and Team Ownership

- **Minutes 0 to 5 (Dev):** Memorize the 3 Strict Boundaries (Section 1) and practice the 4-minute BharatOptics -> Jansatta -> Tonbo click flow (Section 7).
- **Minutes 5 to 10 (Dev):** Read Sections 4 and 5 once so `Decimal`, `ROUND_FLOOR`, `pre_bid_headroom`, `selected_field_id`, and the 8 SQLite triggers come out naturally.
- **Minutes 10 to 15 (Team):** Practice the 15 rapid-fire answers in Section 9 out loud with teammates interrupting you.
- **Minutes 15 to 20 (Team):** Assign backup Q&A lanes:
  - **Dev Kumar Sharma (Lead):** Architecture, `IC Brief` / `Policy & Bid` UI, live demo flow, deployment boundary (`docker-compose.yml`, `start_auric.ps1`).
  - **Abhay Gupta:** `toc_router.py`, `pack_parsers.py`, `ocr_cropper.py`, bilingual EN/HI scans, `confidence.py`.
  - **Ayushi Sehgal:** `api/main.py` (25 routes, RBAC `403`/`409`/`422`), `storage/db.py` (6 tables, 8 triggers), `excel_exporter.py` / `word_exporter.py` / `audit_exporter.py`.
  - **Saket Jain:** `calculator.py`, `policy.py`, LibreOffice formula verification, 11-RHP benchmark, `public_rhp_holdout_gold.json`.

Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
