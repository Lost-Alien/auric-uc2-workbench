# 01 · Product Requirements Document (PRD) & UC2 Traceability Matrix

- **Problem Statement:** UC2 — *AI-Powered IPO Note and Investment Working Automation* ([PDF](../context/problem-statements/UC2_IPO_Automation.pdf))
- **Business Owner:** AU Small Finance Bank — **Debt Capital Markets (DCM)** team
- **Output Consumer:** **Investment Committee (IC)** & human DCM reviewers
- **Reference Case:** **Tonbo Imaging India Limited** *(official pack delivered in Prototype Phase starting 10 Dec 2026, 6:00 PM IST)*
- **Core Mandate:** Decision-support workbench only. **Humans review and approve every output. The system NEVER makes or executes an investment decision.**

---

## 1. End-to-End Requirement Traceability Matrix

| Req ID | Brief Task | Requirement Summary | Input(s) | Output / Record | Verification Test |
|---|---|---|---|---|---|
| **REQ-01** | Task 1 (Must) | Upload RHP, anchor file, redacted policy extract, approved public snapshots, output templates | PDF, XLSX, DOCX, PNG/JPG, JSON/HTML snapshot | `DocumentRecord` | Upload test; rejects corrupt/empty files |
| **REQ-02** | Task 1 (Must) | Capture metadata per input: `doc_id`, `file_name`, `doc_type`, `version_date`, `source_owner`, `confidentiality`, `sha256`, `ingested_at` | Uploaded file + form metadata | `DocumentRecord` in SQLite | SHA-256 deterministic match; duplicate detection |
| **REQ-03** | Task 1 (Must) | Parse digital text, financial statements & complex multi-row tables; **OCR scanned/image pages** (13-pg policy + English & Hindi price-band ads) | 554-pg RHP + scanned PDFs | Page text JSON, table matrices, page PNG crops | Digital table fidelity + EN/HI scanned OCR fixture |
| **REQ-04** | Task 1 (Must) | Accept date- & time-stamped NSE/BSE & approved public snapshots; display retrieval timestamp on changeable market data | Snapshot file + `retrieved_at` | `DocumentRecord` + staleness flag | Stale threshold check (e.g., >24h -> `STALE_MARKET_DATA`) |
| **REQ-05** | Task 2 (Must) | Extract mandatory issuer, issue, financial, valuation, market, risk, objects-of-issue, and anchor fields | Parsed chapters & tables | `ExtractedFieldRecord[]` | Gold benchmark **≥95% mandatory-field accuracy** |
| **REQ-06** | Task 2 (Must) | Store per field: `name`, `value`, `unit`, `period`, `source_file`, `page/section`, `confidence`, `validation_status` | Extractor output | `ExtractedFieldRecord` | Pydantic strict schema check; **100% citation linkage** |
| **REQ-07** | Task 2 (Must) | Flag missing mandatory fields as `critical` / `non_critical` **without fabricating values**; show source excerpt or page image when table extraction is uncertain | Extraction output | `ExceptionRecord` (`MISSING_FIELD` / `LOW_CONFIDENCE`) + bbox crop PNG | Missing-field fixture asserts `value is None`, never `0` |
| **REQ-08** | Task 3 (Must) | Apply **6-tier source hierarchy** & detect cross-document conflicts; **never silently pick a value when sources disagree** | Multiple `ExtractedFieldRecord` for same canonical key | `ExceptionRecord` (`CONFLICTING_VALUE`) | Conflict fixture blocks auto-overwrite; ranks display order |
| **REQ-09** | Task 3 (Must) | Record reviewer's selected value, rationale, source, and timestamp for each resolved conflict | UI resolution payload | Updated active field + `AuditEvent` | Rejects resolution without non-empty `rationale` |
| **REQ-10** | Task 3 (Must) | Produce **Exception Report** covering all 6 classes: missing, conflicting, stale, unsupported calculations, low-confidence, policy breaches | Active deal state | Exception Report (UI + XLSX sheet + CSV/JSON + IC summary) | All 6 classes seeded -> all 6 rendered cleanly |
| **REQ-11** | Task 4 (Must) | Compute financial, valuation, allocation & exposure metrics **deterministically on unrounded values** with formula, inputs, unit, period, source lineage | Verified `ExtractedFieldRecord` (`Decimal`) | `CalculatedMetricRecord[]` | **100% exact formula match** against hand-verified suite |
| **REQ-12** | Task 4 (Must) | Flag division by zero, negative denominators, and non-comparable reporting periods (e.g., 6M vs 12M FY without annualization tag) | Edge-case inputs | `CalculatedMetricRecord` (`exception_status`) + `ExceptionRecord` | Dedicated negative-denom, zero-denom, stub-period tests |
| **REQ-13** | Task 4 (Must) | Apply configurable **Investment Policy rules** with exact clause references: **7 mandatory checks** + issuer, annual, instrument & CME exposure limits (utilisation + headroom) | Metrics + `policy_rules.yaml` + proposed bid | `ComplianceTestRecord[]` | Boundary tests (`1,999.99` vs `2,000.00` Cr, `0.99%` vs `1.00%`) |
| **REQ-14** | Task 4 (Must) | Report each check as `pass`, `fail`, `conditional`, or `manual_review`; **block automated conclusion** if inputs or policy version are uncertain | Policy engine | `ComplianceTestRecord.status` | Missing rating / unverified clause -> `manual_review`, never `pass` |
| **REQ-15** | Task 5 (Must) | Generate **IPO Working (Excel `.xlsx`)** & **Draft IC Note (Word `.docx` / PDF)** from reusable templates adapting to **Mainboard AND SME IPOs** | Active deal revision + template profile | `.xlsx` (live `=` formulas) + `.docx` + `.pdf` | Open `.xlsx` verify live formula strings; test Mainboard & SME fixtures |
| **REQ-16** | Task 5 (Must) | Visually separate `[EXTRACTED]`, `[CALCULATED]`, and `[AI NARRATIVE]`; cite source & page for every material fact; label `UNAVAILABLE` / `N/A` cleanly without breaking output | `ICNoteSection[]` | Tagged `.docx`/`.pdf` + color-coded `.xlsx` | Regex/XML check: every material fact carries `[Doc · p.X]` |
| **REQ-17** | Task 6 (Good-to-have; **MVP-required**) | Reviewer workflow: comment, correct values with reason, approve, **regenerate without overwriting source data**, version history (`v1 -> v2`), export audit trail | Reviewer actions | `DealRevision` + `AuditEvent[]` + Audit CSV/JSON | Edit `₹102 -> ₹99`, regenerate `v2`, confirm `v1` & raw extract untouched |
| **REQ-18** | Task 6 (Good-to-have) | Confidentiality-based access control (`PUBLIC`, `INTERNAL_REDACTED`, `RESTRICTED`) & mask/remove unrequired sensitive data | User role + doc tier | Masked fields/exports by role | Viewer role cannot see masked restricted rows |

---

## 2. Official Evaluation Weights & Acceptance Targets

| Evaluation Area | Weight | Target Indicator | Category |
|---|---:|---|---|
| Extraction accuracy | **20%** | ≥95% accuracy on mandatory fields | **Objective Core (70%)** |
| Numerical accuracy | **20%** | **100%** accuracy on formula-driven calculations | **Objective Core (70%)** |
| Source traceability | **15%** | **100%** of material facts linked to source & page | **Objective Core (70%)** |
| Policy compliance | **15%** | All applicable limits tested; breaches & uncertainty flagged | **Objective Core (70%)** |
| Output completeness | **10%** | ≥90% of standard IC note sections populated | Deliverable Quality (30%) |
| Productivity | **10%** | ≥60% reduction in first-draft preparation time | Deliverable Quality (30%) |
| Usability & auditability | **10%** | Reviewer can correct, approve, regenerate & inspect history | Deliverable Quality (30%) |

*(All figures above are brief targets — zero benchmark results are claimed until measured against gold data.)*

---

## 3. Six-Tier Source Hierarchy (Mandatory Order)

| Rank | Source Class | Example Files | Rule |
|---:|---|---|---|
| **1** | **RHP** (highest primary truth) | Tonbo Imaging RHP (554 pages) | Authoritative issuer disclosure |
| **2** | Official exchange, issuer, or BRLM filings | NSE Issue Info, BSE filings, price-band ads | Official post-RHP issue updates (price band) |
| **3** | Anchor filing | Anchor Intimation Letter (post-anchor NSE params) | Anchor price, shares, allottee allocation |
| **4** | Investment Policy | Redacted Equity/IPO Investment Policy (13-pg scan) | Authoritative rule thresholds & clauses |
| **5** | Approved public snapshots | Timestamped Chittorgarh / InvestorGain / NSE pages | Market sentiment / sub updates only; show `retrieved_at` |
| **6** | Previous notes / workings | Prior sample Excel/Word | **Format & logic reference ONLY — never primary factual evidence** |

> **Critical invariant:** When Tier 1 and Tier 2/3/5 disagree beyond tolerance (e.g., ₹0.01 Cr rounding or differing share count), the engine flags the Tier order as *suggested precedence* **and pauses in `CONFLICTING_VALUE` until a human selects the winning source with rationale.**

---

## 4. Seven Mandatory Policy Checks + Exposure Limits

> **Disclaimer:** These 7 checks come from the **UC2 problem brief** (AU Bank internal policy summary), NOT universally applicable SEBI/RBI law. Exact clause IDs, inclusive/exclusive operators (`>=` vs `>`), definitions (e.g., standalone vs consolidated PAT, free-float exclusions), and exceptions MUST be confirmed from the 13-page redacted Investment Policy when released on 10 Dec 2026.

| # | Policy Check (Brief) | Provisional Threshold | Expected Handling / Edge Case |
|---:|---|---|---|
| 1 | **Credit Rating** | `BBB− (Stable)` or better | Map ordinal rating scale (`AAA`..`D`) + outlook (`Stable`/`Positive` vs `Negative`/`Watch`). If absent or rating rationale unlicensed -> `manual_review` |
| 2 | **Post-Issue Market Cap** | `≥ ₹2,000 Cr` | Evaluate at **both lower and upper price band** (`total_post_issue_shares × price`). If lower band `< 2,000` and upper `≥ 2,000` -> `conditional` + warning |
| 3 | **3-Year Profitability** | Positive profit for preceding **3 FYs** | Check restated PAT for FY-2, FY-1, FY0 (all > 0). Also surface **YoY growth contraction** as a qualitative risk warning even on `pass` |
| 4 | **Post-Issue Free Float** | `≥ 10%` | Non-promoter public shareholding post-issue (verify lock-in exclusions in official policy). Flag if computed solely from issue/mcap proxy |
| 5 | **Bank Holding Cap** | `< 1%` | `(existing_au_shares + proposed_bid_shares) / total_post_issue_shares < 0.01`. Dynamic with **Proposed Bid** input |
| 6 | **Industry / Group Allotment Concentration** | `≤ ₹50 Cr` | `existing_industry_or_group_exposure + proposed_bid_inr <= 50 Cr`. Verify whether check applies to industry, group, or both once policy arrives |
| 7 | **Stop-Loss Covenant** | `5%` from acquisition price | **Cannot statically pass/fail pre-listing.** Emit **`conditional`** (post-allotment monitoring covenant) + compute exact trigger price (`acquisition_price × 0.95`) |
| 8+ | **Internal Limits & Headroom** | Issuer, Instrument, Annual, CME (`30-Sep-2026`) | Output: `limit`, `current_utilisation`, `proposed_addition`, `post_bid_utilisation`, `remaining_headroom`, **`max_compliant_bid_inr`** |

### General Indian Regulatory Context *(for domain awareness — subordinate to AU Bank's internal policy)*
- **RBI Capital Market Exposure (CME):** Scheduled banks are subject to aggregate CME cap of **40% of net worth / eligible capital base** (solo & consolidated) and direct equity investment sub-cap of **20%** (generally measured at cost price). *(Verify any SFB-specific or internal board-approved sub-limits inside AU Bank's 30-Sep-2026 CME sheet!)*
- **SEBI ICDR Anchor Lock-In:** Anchor portion is up to **60% of QIB** (with **1/3rd reserved for domestic mutual funds**, min ₹10 Cr anchor application on Mainboard). Post-allotment anchor lock-in is **50% for 30 days** and **50% for 90 days** — important context in IC Note Anchor Assessment & Stop-Loss liquidity commentary!

---

## 5. Mainboard vs SME IPO Template Adaptability (Task 5)

| Dimension | Mainboard IPO (`NSE / BSE`) | SME IPO (`NSE Emerge / BSE SME`) | Template Adaptation |
|---|---|---|---|
| **Filing Review** | Cleared by SEBI (ICDR Schedule VI) | Cleared by Stock Exchange | Switch regulator metadata label |
| **Listing Platform** | Dual listing common | Single SME platform | Dynamic exchange badge |
| **Lot Size & Min App** | ~₹14k–₹15k (1 lot retail); trades 1 share post-listing | Min **2 lots (>₹2L)**; trades in fixed lots post-listing | Lot-size calculator + post-listing liquidity risk note |
| **Reporting Frequency** | Quarterly (mandatory) | Half-yearly permitted | Period-comparability guard adjusts stub detection |
| **Market Maker** | Not mandatory | **Mandatory 3 yrs** (min inventory / two-way quotes) | Auto-show/hide *Market Maker & Underwriting* section |
| **Anchor Book** | Standard institutional book | Optional / lighter; mark `N/A` if fixed-price | Mark anchor section `N/A` without breaking Excel/Word |
| **Typical Size** | Larger (checks ₹2,000 Cr mcap) | Typically <₹50–100 Cr | **SME automatically fails `≥₹2,000 Cr` unless policy has SME carve-out -> flag clearly** |

---

## 6. Reference Case Preview: Tonbo Imaging India Limited

> **UNVERIFIED PUBLIC-PORTAL PREVIEW ONLY:** The figures below come from public web search snippets (Oct 2026) solely to inform schema and edge-case design. They are **NOT** extracted from AU Bank's official RHP and MUST NOT be presented as verified pack results.

- **Issue Window:** Anchor **14-Oct-2026** · Open **15-Oct-2026** · Close **19-Oct-2026** · Listed **23-Oct-2026** (NSE Designated).
- **Price Band:** `₹665 – ₹700` per equity share (scanned price-band ads dated **12-Oct-2026** in **Financial Express [English]** and **Jansatta [Hindi]**).
- **Structure:** **100% Offer for Sale (OFS)** (~₹852.18 Cr @ ₹700) — **zero fresh issue proceeds to issuer**. *Schema edge case: Objects of Issue must handle "Company will not receive any proceeds from the Offer."*
- **Anchor Book:** `36,48,013` shares @ `₹700` -> exact unrounded `₹2,553,609,100` (`₹255.36091 Cr`).
- **Approx. Post-Issue Market Cap @ ₹700:** `~₹4,009.75 Cr` (above ₹2,000 Cr threshold).
- **Approx. Restated Financials (Public Portals):**
  - Revenue from Ops: FY24 `~₹428.19 Cr` -> FY25 `~₹469.08 Cr` -> FY26 `~₹362.65 Cr` *(YoY decline in FY26)*
  - PAT: FY24 `~₹68.54 Cr` -> FY25 `~₹72.76 Cr` -> FY26 `~₹50.88 Cr` *(positive all 3 yrs = passes profitability rule, yet contracted YoY = qualitative risk!)*
- **5% Stop-Loss Check Preview:** At `₹700` acquisition price, `700 × 0.95 = ₹665.00` (coincides with lower price band!).

---

## 7. SEBI ICDR Schedule VI RHP Chapter Index (For Fast 554-Page Navigation)

Rather than feeding 554 pages blindly into an LLM or OCR engine, our parser indexes PDF bookmarks -> printed TOC -> heading regex against standard SEBI ICDR Schedule VI (Part A) chapters and prioritizes **high-value extraction chapters** (marked ★):

1. ★ Cover Pages (Issuer, BRLMs, Registrar, Issue Dates, Fresh/OFS)
2. Definitions & Abbreviations (unit conventions: ₹ in millions vs lakhs vs crores)
3. Notice / Presentation of Financial Information
4. ★ Risk Factors (top internal/external, quantified legal/customer concentration)
5. ★ Summary of Offer Document (quick cross-check source!)
6. ★ The Issue (QIB / NII / RII / Anchor / Employee splits)
7. ★ Capital Structure (pre/post-issue share count, promoter shareholding, lock-ins)
8. ★ Objects of the Issue (Fresh use of proceeds OR 100% OFS statement)
9. ★ Basis for Issue Price (EPS, P/E, RoNW, NAV, **listed industry peers**, KPIs)
10. Statement of Possible Tax Benefits
11. Industry Overview (market size, CAGR, drivers)
12. ★ Our Business (strengths, strategies, order book, facilities, customer mix)
13. History & Corporate Matters
14. Management & Organisation Structure (Board, KMPs)
15. Promoters & Promoter Group
16. Dividend Policy
17. ★ **Restated Financial Information** (Consolidated P&L, Balance Sheet, Cash Flow — 3 FYs + interim stub)
18. ★ Outstanding Litigation & Material Developments / Government Approvals
19. Other Regulatory & Statutory Disclosures (SEBI eligibility, credit rating mentions)
20. Offer Procedure (lot size, bid structure)
21. Description of Equity Shares / AoA
