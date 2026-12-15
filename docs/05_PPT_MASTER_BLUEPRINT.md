# 05 · Idea Phase PPT Master Blueprint & HackerEarth Submission Copy

- **Submission Close:** **9 December 2026, 11:59 PM IST** *(Internal target: **6:00 PM IST**)*
- **Upload Format:** `.pdf` (recommended so fonts/layouts never break!) — **Max 50 MB** *(keep editable `.pptx` too)*
- **Official Slide Limit / Template:** **None** (verified via Admin reply on HackerEarth Discussion).
- **Recommended Length:** **12 crisp 16:9 widescreen slides** (10 core narrative slides + 1 visual UI/deliverables slide + 1 closing/rubric/team slide). Judges skim fast in a **1,247-team pool** — every slide has **one McKinsey-style action headline** and **≤ 60–75 body words** with strong visual hierarchy!

---

## 1. Visual Design System (Institutional Banking — AU Bank Palette)

> **Avoid generic dark-neon hackathon slides.** AU Small Finance Bank DCM executives read crisp, light, high-contrast investment-committee packs.

| Token | Hex | Usage |
|---|---|---|
| **Primary Brand (AU Purple)** | `#4E2A84` | Headers, section bars, primary accents, badges |
| **Deep Institutional Navy/Slate** | `#0F172A` | Primary body headlines, data tables, dark cover band |
| **Canvas Background** | `#F8FAFC` / `#FFFFFF` | Clean white slide surface, subtle slate cards |
| **Warm Gold / Amber Accent** | `#D97706` | `CONDITIONAL` / `NEEDS RE-REVIEW` / callout highlights |
| **Muted Plum Tint** | `#F3EFFA` | Soft highlight cards, AI-plane callouts |
| **Pass (Emerald)** | `#047857` (bg `#ECFDF5`) | `PASS`, `[CALCULATED]` verified badges |
| **Fail / Breach (Crimson)** | `#BE123C` (bg `#FFF1F2`) | `FAIL`, `CONFLICT`, policy breach callouts |
| **Info / Extracted (Indigo)** | `#1D4ED8` (bg `#EFF6FF`) | `[EXTRACTED]` fact badges |
| **Typography** | `Plus Jakarta Sans` / `Inter` (headings & UI) + `JetBrains Mono` (formulas, numbers, SHA-256, `Decimal`) | Tabular lining numerals (`font-variant-numeric: tabular-nums`) |
| **Footer Strip (every content slide)** | Left: `The Orchestrators · AUreka 2026 · UC2` · Center: `Decision-Support Only — Human Approval Required` · Right: `Slide X / 12` | Builds instant governance trust |

---

## 2. Best Build Pipeline for the Deck

1. **Primary PDF (`AUreka_UC2_The_Orchestrators.pdf`):** Build in **16:9 precision HTML/CSS (`1280×720px` / `13.333×7.5in`) with crisp inline SVG diagrams + embedded real screenshots -> export via headless Chromium/Playwright print-to-PDF**. Render every page to PNG and inspect visually for zero overflow, razor-sharp typography, and <10 MB size.
2. **Editable Companion (`AUreka_UC2_The_Orchestrators.pptx`):** Export clean companion slides for Ayushi/team edits in PowerPoint or Canva if needed.

---

## 3. Slide-by-Slide Blueprint (12 Slides)

### Slide 1 · Cover (Executive Dark-Accent Split)
- **Kicker:** `AU SMALL FINANCE BANK · AUREKA HACKATHON 2026 · TRACK UC2`
- **Title:** **IPO Committee Review Workbench**
- **Subtitle:** Turn 500+ page IPO filings, scanned policies, and market snapshots into a **traceable, policy-checked, human-approved IC pack** with live Excel formulas and page-level citations.
- **Right-side Key Visual:** Minimal clean mini-preview diagram: `554-pg RHP + Scanned EN/HI Ads + Policy` -> `Verified Citations · Decimal Engine · Policy Checks` -> `Live .xlsx · Tagged .docx · Audit Log`
- **Bottom Metadata:** **Team: The Orchestrators** — Dev Kumar Sharma *(Lead)* · Abhay Gupta · Ayushi Sehgal · Saket Jain
- **Governance Strip:** *Decision-support workbench only. Humans review and approve every output. Never executes investment decisions.*

### Slide 2 · The Problem (Why Generic AI Fails DCM)
- **Action Headline:** **Manual IPO appraisal is slow — and one late edit silently breaks Excel, Word, and policy checks.**
- **Left Column — Today's DCM Workflow Pain (4 compact cards):**
  1. **554+ page dense filings:** Extracting financials, objects, risks, and anchor tables across *multiple* heterogeneous documents.
  2. **Scanned & bilingual sources:** 13-page scanned Investment Policy + scanned English (*Financial Express*) & **Hindi (*Jansatta*)** price-band ads.
  3. **Cross-document conflicts:** RHP vs exchange filings vs anchor letters vs market portals change right up to bidding.
  4. **Stale propagation risk:** Changing one offer price forces manual re-edits across spreadsheet tabs, IC narrative, and policy checks.
- **Right Column — Why "Upload RHP -> LLM Summary" Fails:**
  - Table comparing **Generic RAG Chatbot** vs **Bank IC Requirement**: floats/hallucinated math vs `100% formula accuracy`; silent conflict guess vs `mandatory human exception`; missing citations vs `100% page-linked`; black-box edit vs `immutable audit trail`.
- **Rubric Anchor Badge:** `70% of UC2 score = Extraction (20%) + Math (20%) + Traceability (15%) + Policy (15%)`

### Slide 3 · Our Solution & Three Strict Boundaries
- **Action Headline:** **A 7-stage, reviewer-controlled workbench separating AI extraction, deterministic math, and human approval.**
- **Top Visual (Clean Horizontal 7-Step Chevron Pipeline):**
  1. **Ingest** *(SHA-256 + tier)* -> 2. **Parse & OCR** *(EN + Hindi)* -> 3. **Extract** *(Page + BBox)* -> 4. **Conflict Gate** *(6-tier check)* -> 5. **Compute & Policy** *(`Decimal` DAG)* -> 6. **Human Review** *(Override + reason)* -> 7. **Export** *(`.xlsx` / `.docx` / Audit)*
- **Bottom 3 Pillar Cards (The Law of Separation):**
  - **AI Plane (Suggests):** Structured field extraction with page excerpts + narrative drafting bound strictly to verified `fact_id`s.
  - **Deterministic Plane (Computes):** Pure Python `decimal.Decimal` — **zero LLM imports** in math, ratios, rounding, or policy rules.
  - **Human Plane (Decides):** Resolves conflicts, signs off sections, adjusts bid size, approves final IC pack.

### Slide 4 · Source Hierarchy, Conflict Gate & Bilingual OCR
- **Action Headline:** **Precedence guides reviewers — the system never silently overrides a document disagreement.**
- **Left Half — 6-Tier Source Hierarchy Pyramid (SVG):**
  - `Tier 1` **RHP** *(primary truth)*
  - `Tier 2` **Exchange / Issuer / BRLM Filings** *(incl. price-band ads)*
  - `Tier 3` **Anchor Intimation Filing**
  - `Tier 4` **Redacted Investment Policy**
  - `Tier 5` **Timestamped Public Snapshots** *(shows `retrieved_at` + staleness flag)*
  - `Tier 6` **Previous Notes & Workings** *(format/logic reference ONLY — never primary fact)*
- **Right Half — Bilingual Hybrid OCR + Exception Gate:**
  - **Digital pages:** Schedule VI **21-chapter TOC router** skips straight to priority chapters (~50–65 of 554 pages deeply parsed; full text indexed lazily).
  - **Scanned pages (EN + Hindi/Devanagari):** *13-pg Policy* + *Financial Express (EN)* + ***Jansatta (HI)*** -> 300 DPI `pypdfium2` + deskew -> **`PaddleOCR` (`en`/`hi`)** -> lines `<0.75` confidence auto-routed to multimodal VLM + flagged with raw image crop.
  - **6 Mandatory Exception Classes:** `Missing (critical/non-critical)` · `Conflicting value` · `Stale market data` · `Unsupported calc` · `Low confidence` · `Policy breach`. **Never fabricates `0` for missing fields.**

### Slide 5 · System Architecture & Zero-AGPL Commercial Stack
- **Action Headline:** **100% permissive open-source stack with pluggable air-gapped Local, OpenAI, and AWS Bedrock AI routing.**
- **Center Architecture Block Diagram (Clean Layered SVG):**
  - *UI Layer:* Next.js + TypeScript + Tailwind (Split-Pane Review Workbench + PDF Crop Viewer + RBAC)
  - *API & Control:* FastAPI + Pydantic v2 + SQLite WAL *(append-only audit tables; Postgres-ready)*
  - *Parsing/OCR:* `pypdfium2` (Apache-2/BSD) · `pdfplumber` (MIT) · `Docling` (MIT) · `PaddleOCR` (Apache-2)
  - *Compute Plane:* Pure Python `decimal.Decimal` DAG + versioned YAML Policy Packs *(zero network/LLM calls)*
  - *Pluggable `LLMProvider` (matches `OpenAI | aws` ecosystem):*
    - **`INTERNAL_REDACTED` / `RESTRICTED` docs -> Local Air-Gapped GPU** *(or AU Bank private AWS Bedrock VPC)* — zero data leakage!
    - **`PUBLIC` filings -> OpenAI API / AWS Bedrock / Local LLM**
- **Bottom Legal-Readiness Callout Strip:** **Zero AGPL / Zero Unlicensed Code** — deliberately avoids `PyMuPDF` (AGPL v3.0) and revenue-capped OCR weights so AU Bank can take this straight to PoC/incubation.

### Slide 6 · Deterministic Math, 7 Policy Checks & Live Bid Headroom
- **Action Headline:** **Unrounded `Decimal` calculations, 4-state policy logic, and real-time max-compliant bid headroom.**
- **Left Table — All 7 Mandatory Brief Checks + Limits *(Clause IDs kept configurable until official policy arrives)*:**
  - `1` **Credit Rating** `≥ BBB− (Stable)` *(missing/unlicensed -> `MANUAL REVIEW`)*
  - `2` **Post-Issue Market Cap** `≥ ₹2,000 Cr` *(tested at **both** lower & upper price bands)*
  - `3` **3-Yr Profitability** `PAT > 0` for 3 prior FYs *(flags YoY decline as qualitative risk!)*
  - `4` **Post-Issue Free Float** `≥ 10%` *(non-promoter public float)*
  - `5` **Bank Holding Cap** `< 1%` *(strict inequality, dynamic with bid)*
  - `6` **Industry / Group Conc.** `≤ ₹50 Cr` *(existing + proposed allotment)*
  - `7` **5% Stop-Loss** **`CONDITIONAL` covenant** *(computes post-allotment trigger price)*
  - `8+` **Issuer / Annual / CME Exposure** *(30-Sep-2026 baseline: utilisation + remaining headroom)*
- **Right Top — Calculation Guards:** `UNROUNDED INPUTS` (`36,48,013 × ₹700 = ₹255.36091 Cr`) · `DIV_BY_ZERO` · `NEG_DENOM` · `PERIOD_MISMATCH` (6M stub vs 12M FY).
- **Right Bottom — 4 Policy States + Live Bid Slider Visual:**
  - Badges: **`PASS`** · **`FAIL`** · **`CONDITIONAL`** · **`MANUAL REVIEW`** *(blocks auto-approval if inputs or policy version uncertain)*.
  - Interactive mock slider: `Proposed Bid: ₹15.0 Cr` -> shows **`Max Compliant Bid`**, `% Holding`, `Group Headroom`, `CME Headroom`!

### Slide 7 · Signature Differentiator: Live Dependency-Cascade Engine *(Synthetic Demo)*
- **Action Headline:** **One correction propagates instantly — flagging every downstream metric, policy flip, Excel cell, and IC section.**
- **Explicit Banner Tag:** `ILLUSTRATIVE SYNTHETIC WALKTHROUGH · BharatOptics Precision Ltd. (20.00 Cr post-issue shares)`
- **Visual Before (`v1`) → Reviewer Action → After (`v2`) Cascade Flow:**
  - **Trigger:** Cross-lingual conflict detected (English draft `₹102` vs Hindi corrigendum `₹99`). Reviewer selects **`₹99.00`** with mandatory rationale.
  - **Before (`v1` @ ₹102):** Market Cap **`₹2,040.00 Cr`** (`PASS`) · 5% Stop-Loss **`₹96.90`** · Bid Shares (`₹15 Cr`) `14,70,588` (`0.7353%`)
  - **After (`v2` @ ₹99):** Market Cap **`₹1,980.00 Cr`** (**`PASS → FAIL`**, breach `−₹20 Cr`!) · 5% Stop-Loss **`₹94.05`** · Bid Shares `15,15,151` (`0.7576%`)
  - **Targeted Stale Invalidation:**
    - Flagged `NEEDS RE-REVIEW`: Excel `Summary!D8`, `Valuation!C14`, `Policy!E4` · IC Note `§1 Exec Summary`, `§7 Valuation`, `§9 Compliance`
    - Untouched (`APPROVED` preserved): `§2 Company Profile`, `§5 Strengths`
  - **Zero Overwrite:** `v1` & raw extraction stay immutable; `AuditEvent` logs actor, before/after, source, reason, timestamp.
- *(Drop REAL vertical-slice screenshot here on Dec 8!)*

### Slide 8 · Domain Readiness: Tonbo Reference Case & SME Adaptability
- **Action Headline:** **Engineered for real Indian IPO edge cases — 100% OFS, YoY contraction, and both Mainboard & SME formats.**
- **Left Card — Tonbo Imaging Edge Cases *(Public Preview Only — awaiting official pack)*:**
  - **100% Offer for Sale (OFS):** Company receives **₹0 fresh proceeds** — Objects of Issue never hallucinates capex/debt use.
  - **Dual Price-Band Math (`₹665–₹700`):** Anchor `36,48,013 × ₹700 = ₹255.36091 Cr` unrounded; 5% stop-loss on `₹700` = **`₹665.00`**.
  - **Profitable-but-Declining FY26:** Public portals suggest positive 3-yr PAT *(passes hard rule)* while FY26 revenue/PAT contracted YoY *(raised as IC risk commentary)*.
  - **Anchor Lock-In Awareness:** SEBI **50% 30-day / 50% 90-day** lock-in dates auto-noted beside liquidity/stop-loss.
  - *Footnote: Preview figures from public filings/portals; official validation runs solely on AU Bank's Dec 10 pack.*
- **Right Card — Reusable Mainboard vs SME Templates (Task 5):**
  - Clean 5-row comparison matrix showing how YAML template profiles toggle: Listing exchange (`NSE/BSE` vs `NSE Emerge/BSE SME`), Lot size (`1 lot ~₹15k` vs `min 2 lots >₹2L` fixed post-listing), Reporting (`Quarterly` vs `Half-yearly`), Market Maker (`Optional` vs `Mandatory 3 yrs`), Anchor book (`Standard` vs `Optional/N/A without breaking layout`).

### Slide 9 · Four Committee Deliverables & Five Audit Schemas
- **Action Headline:** **Every output cleanly separates extracted facts, live calculations, and AI prose — down to cell and page.**
- **Top 4 Deliverable Cards (or real output screenshots on Dec 8):**
  1. **IPO Working (`.xlsx`):** Multi-tab workbook with **live `=` Excel formulas** (zero hardcoded outputs), unrounded inputs tab, valuation comps, anchor book, exposure headroom, policy tests, source lineage tab, exceptions tab.
  2. **Draft IC Note (`.docx` / `.pdf`):** All 10 standard sections *(Exec Summary -> Human Recommendation Sign-Off)*. Inline colour badges: **`[EXTRACTED]`** · **`[CALCULATED]`** · **`[AI NARRATIVE]`** + `[Doc · p.X]` citations. Missing fields labelled `UNAVAILABLE` / `N/A`.
  3. **Exception Report:** All 6 exception classes with severity, source candidates, reviewer resolution & rationale.
  4. **Audit Trail (`.csv` / `.json`):** Full immutable history (`source, page, original, revised, actor, rationale, timestamp, version`).
- **Bottom Visual Strip — 5 Canonical Pydantic v2 Record Objects:**
  - `ExtractedFieldRecord` · `CalculatedMetricRecord` · `ComplianceTestRecord` · `ICNoteSection` · `AuditEvent` *(+ `DocumentRecord` with SHA-256 & confidentiality tier)*

### Slide 10 · Reviewer Workbench UX & Governance Controls
- **Action Headline:** **Split-pane click-to-cite verification with role-based confidentiality masking and version diffs.**
- **Center UI Preview / Wireframe *(swap with live vertical-slice screenshot on Dec 8!)*:**
  - 3-column workbench layout:
    - *Left Rail:* Document vault (tier badge, SHA-256, `retrieved_at` timestamp, staleness pill) + Deal Revision selector (`v1`, `v2`).
    - *Center Pane:* Fact / Metric / Policy / IC Note tabs with `[EXTRACTED]`/`[CALCULATED]`/`[AI]` badges, inline Override modal *(requires non-empty rationale)*, Exception Resolver.
    - *Right Pane:* **Click-to-Cite PDF Evidence Inspector** showing cropped 300 DPI page PNG with highlighted bounding box + OCR confidence score!
- **Bottom Governance Bar (3 Mini Cards):**
  - **RBAC Tiers:** `ANALYST` (edit draft) · `REVIEWER` (resolve/approve) · `AUDITOR` (read-only export)
  - **Confidentiality Masking:** `PUBLIC` · `INTERNAL_REDACTED` · `RESTRICTED` (PII scrubbed before lower-role view/export)
  - **Zero-Overwrite History:** Side-by-side `v1 vs v2` diff; instant one-click regeneration preserving older exports.

### Slide 11 · Evaluation Plan & Honest Rubric Alignment
- **Action Headline:** **70% of the rubric is deterministic and measurable — here is our automated verification plan.**
- **Main Table — All 7 Official Criteria Mapped:**
  - Extraction Accuracy (**20%**, `≥95%`) -> Gold-labeled Tonbo fields (`±0.01%` tol; double flag on fabrication)
  - Numerical Accuracy (**20%**, `100%`) -> Exact `Decimal` oracle + `.xlsx` zero `#DIV/0!`/`#REF!` formula check
  - Source Traceability (**15%**, `100%`) -> Every material fact asserts valid page range + excerpt match
  - Policy Compliance (**15%**, all limits + uncertainty) -> **15-case fault-injection suite** (boundaries, missing rating, EN/HI conflict, stub periods, unverified clauses)
  - Output Completeness (**10%**, `≥90%`) -> Mainboard + SME template coverage check
  - Productivity (**10%**, `≥60%` faster) -> Transparent stopwatch study (compute + human review time reported separately)
  - Usability & Auditability (**10%**) -> E2E override, blank-reason rejection, `v1->v2` immutability, audit CSV export
- **Honest Status Badge:** *Current status: Architecture, data contracts & synthetic walkthrough ready. Official benchmark scores will be reported strictly after Dec 10 pack ingestion.*

### Slide 12 · 10–20 Dec Prototype Roadmap & Team `The Orchestrators`
- **Action Headline:** **A realistic 11-day wave plan driven by isolated parallel ownership and automated CI verification.**
- **Top Timeline (3 Waves, Dec 10 6 PM -> Dec 20 6 PM IST buffer -> Dec 28 Jaipur Finale):**
  - **Wave 1 (Dec 10–12):** Official pack ingestion (SHA-256), map exact 13-pg policy clauses + sample Excel/Word layout, lock `policy_rules.au_v1.yaml`.
  - **Wave 2 (Dec 13–15):** Full 554-pg Tonbo RHP + EN/HI OCR, deterministic `Decimal` DAG, live-formula `.xlsx` & tagged `.docx` exports, Next.js click-to-cite workbench + SME profile test.
  - **Wave 3 (Dec 16–20):** Gold benchmark evaluation (`eval/`), 15-case fault-injection audit, timed prep-speed study, 2.5-min demo video, offline-resilient packaging for Jaipur live testing.
- **Bottom 4-Column Team Cards (`The Orchestrators`):**
  - **Dev Kumar Sharma** *(Lead)* — Architecture, Next.js Workbench, Deployment, Integration
  - **Abhay Gupta** — Document Ingestion, TOC Router, Docling + EN/HI OCR, Extraction Pipeline
  - **Ayushi Sehgal** — FastAPI Backend, SQLite Audit Store, Exports, GitHub Actions CI/CD
  - **Saket Jain** — Deterministic Engine QA, Fault-Injection Testing, Formula Audit, Benchmark & Timing Study
- **Closing Line:** *"Every figure traceable to a page. Every formula reproducible. Every decision owned by a human."*

---

## 4. Ready-to-Paste HackerEarth Idea Submission Form Copy

> Verify Theme dropdown matches **exactly**: `AI-Powered IPO Note and Investment Working Automation`

### Field 1 — `Title *`
```text
AURIC: IPO Committee Review Workbench
```

### Field 2 — `Theme *`
`AI-Powered IPO Note and Investment Working Automation`

### Field 3 — `Description *` *(Paste formatted into TinyMCE Rich Text Editor — audited against WP:Signs of AI writing)*

> **AURIC** (Auditable Unified RHP Ingestion and Compliance) is an IPO review workbench built for AU Small Finance Bank's Debt Capital Markets team. It automates document extraction, financial workings, policy checks, and draft Investment Committee (IC) notes while keeping every approval and judgment call with human reviewers. The software never recommends or executes an investment.
>
> **Why simple LLM wrappers break on IPO appraisals**
>
> Dropping a 554-page RHP into a chat prompt fails in predictable ways. Models guess missing figures, introduce floating-point or arithmetic errors, pick a number silently when two documents disagree, miss scanned Hindi or English newspaper filings, and leave old numbers scattered across Excel tabs and Word paragraphs the moment one input changes.
>
> **How AURIC splits responsibilities**
>
> We separate the pipeline into three layers so the model never touches financial math or compliance verdicts:
> - The AI layer reads PDFs, proposes structured field extractions with page and bounding-box citations, and drafts narrative text constrained to verified fact IDs.
> - A pure-Python `decimal.Decimal` engine runs every formula, unit conversion, and YAML policy check with zero LLM calls. All calculations run on unrounded inputs and flag division by zero, negative denominators, and mismatched reporting periods (such as 6-month stubs vs full-year figures).
> - Human reviewers resolve every conflict, override values with a mandatory written reason, test bid sizes, and sign off versioned IC packs.
>
> **How edits cascade without breaking the audit trail**
>
> Every extracted fact, metric, policy test, Excel cell, and IC note section sits in a dependency graph. For example, on a synthetic deal with 20 Cr shares and zero existing AU holding, changing the offer price from ₹102 to ₹99 drops post-issue market cap from ₹2,040 Cr to ₹1,980 Cr, flips the ₹2,000 Cr market cap rule from PASS to FAIL, clamps maximum valid bid to ₹0 (eligibility is checked before headroom), moves the 5% stop-loss trigger from ₹96.90 to ₹94.05 (assuming acquisition price equals offer price), and marks only the affected Excel cells and note sections as NEEDS RE-REVIEW. Untouched approved sections stay intact, and version 1 remains immutable in the audit log.
>
> **Source conflicts and bilingual scanned documents**
>
> Documents follow a six-tier precedence order: RHP, official exchange/issuer/BRLM filings, anchor intimation letters, Investment Policy, timestamped public snapshots, and prior notes (format reference only). Precedence sets display order only; it never resolves a mismatch automatically. Any material disagreement creates an open exception until a reviewer picks the winning value and records why.
>
> For scanned inputs (such as the 13-page scanned Investment Policy and scanned English *Financial Express* and Hindi *Jansatta* price-band ads), we use pypdfium2 and PaddleOCR (English and Devanagari), escalating cells below 0.75 confidence to a VLM fallback and running cross-lingual conflict checks between the English and Hindi notices.
>
> **Policy checks, Indian IPO edge cases, and reusability**
>
> The compliance engine outputs four states (PASS, FAIL, CONDITIONAL, or MANUAL_REVIEW) across all seven brief rules plus issuer, instrument, annual, and Capital Market Exposure (CME) limits: credit rating (BBB- stable), dual price-band market cap (at least ₹2,000 Cr), 3-year positive PAT (still surfacing YoY contraction as a risk note), post-issue free float (at least 10%), bank holding cap (strictly below 1%), industry/group concentration (up to ₹50 Cr), and the 5% stop-loss trigger (marked CONDITIONAL because it applies post-allotment to the actual acquisition price). Any missing input or unverified policy clause forces MANUAL_REVIEW instead of guessing. A live bid simulator checks eligibility first, then lot multiples and remaining headroom.
>
> Templates and YAML profiles adapt to both Mainboard (NSE/BSE) and SME (NSE Emerge / BSE SME) IPOs, 100% Offer for Sale (OFS) structures where the issuer receives no fresh proceeds, SEBI anchor lock-ins (50% for 30 days, 50% for 90 days), and unrounded Indian unit scaling across lakhs, millions, and crores.
>
> **Stack, licensing, and data routing**
>
> All core libraries use permissive MIT, Apache-2.0, or BSD licenses (pypdfium2, pdfplumber, Docling, PaddleOCR, openpyxl, python-docx, FastAPI, Next.js, and SQLite with INSERT-only triggers, ready for PostgreSQL). We deliberately avoid AGPL PyMuPDF and revenue-capped OCR weights; any local model weights are tracked separately. A pluggable provider layer keeps internal redacted policy and CME files on a local GPU with no outbound network access by default, while supporting AWS Bedrock PrivateLink (separate VPC trust zone) and OpenAI API for public filings. Exported Excel workbooks are recalculated in headless LibreOffice and verified cell-by-cell against the Python Decimal engine so cached values match live formulas.
>
> **Outputs produced**
> | Deliverable | Format | Contents |
> |---|---|---|
> | **IPO Working** | .xlsx | Live Excel formulas, unrounded inputs, financials, dual-band valuation, anchor analysis, limits and headroom, policy tests, lineage, and exceptions tabs |
> | **Draft IC Note** | .docx / .pdf | Standard 10-section committee note separating [EXTRACTED], [CALCULATED], and [AI NARRATIVE] blocks with [Doc, p.X] citations and reviewer sign-off fields |
> | **Exception Report** | UI / .xlsx / .csv | Missing fields (critical and non-critical), value conflicts, stale snapshots, unsupported calculations, low-confidence OCR cells, and policy breaches |
> | **Audit Trail** | .csv / .json | Append-only log recording source file, page/section, original value, revised value, reviewer, rationale, timestamp, and immutable version |
>
> **Current status and prototype plan**
>
> For Idea Phase, we have finalized the architecture, five Pydantic v2 data schemas, the deterministic formula catalog, the configurable policy schema (with zero invented clause IDs), the synthetic cascade walkthrough, and a 15-case fault-injection test design.
>
> During Prototype Phase (Dec 10 to Dec 20), once the official Tonbo Imaging India Limited pack and redacted Investment Policy are released, we will calibrate the pipeline and report reproducible benchmark results against the brief targets: at least 95% mandatory-field extraction accuracy, 100% formula accuracy, 100% source and page traceability, at least 90% IC note section completeness, and at least 60% reduction in first-draft prep time.
>
> **Team (The Orchestrators):** Dev Kumar Sharma, Abhay Gupta, Ayushi Sehgal, Saket Jain.
