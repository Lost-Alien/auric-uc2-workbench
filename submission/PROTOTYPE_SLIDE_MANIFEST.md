# AURIC prototype slide manifest

Prototype deck sync | 17 December 2026

Copyright (c) Dev Kumar Sharma. Team The Orchestrators.

Twelve 1280 x 720 slides, 16:9. CSS, fonts, slide order and all five relative screenshot paths are unchanged. Each summary and speaker-note body below is copied verbatim from its slide-metadata JSON in prototype_deck.html. The visible-copy block transcribes all on-slide text nodes, including table cells and footer, in reading order.

## Slides

### Slide 01: AURIC

Summary:

AURIC

Visible slide copy (verbatim text nodes):

```text
AU Small Finance Bank · AUreka 2026 · Track UC2
PROTOTYPE PHASE · VERIFIED 17 DEC 2026
AURIC
From idea to verified prototype
IPO Committee
Review Workbench
Cited evidence. Deterministic financial workings.
Versioned committee outputs, approved by a human.
100.0% Extraction
100.0% Numerical
100.0% Traceability
Team The Orchestrators · Dec 20 submission · Dec 22 virtual jury
Reference-case evidence
35/35
public-gold fields
13/13
gold metrics
112/112
material fact links
Tonbo benchmark
No automated investment decision.
The Orchestrators · AUreka 2026 · UC2
Evidence: eval/EVALUATION_REPORT.md section 1
HUMAN APPROVAL REQUIRED · 01 / 12
```

Speaker notes:

Introduce AURIC as the IPO Committee Review Workbench, built by The Orchestrators for AUreka UC2. The three cover results are reference-case benchmark results: 35/35 public-gold extraction fields, 13/13 gold metrics, and 112/112 material fact links. They do not imply universal accuracy on unseen IPOs. Explain the central outcome: cited evidence becomes deterministic workings and a versioned committee pack. A human reviewer owns every approval and investment decision. The prototype submission is Dec 20; the virtual Teams jury is Dec 22.

Evidence: `eval/EVALUATION_REPORT.md`, section 1; `eval/evaluation_report.json`, `rubric_scorecard`. Cover percentages are reported results, not a new Dell benchmark run.

### Slide 02: A summary alone cannot control an IPO appraisal

Summary:

A summary alone cannot control an IPO appraisal

Visible slide copy (verbatim text nodes):

```text
01 · Problem and forensic discovery
SOURCE HYGIENE BEFORE REUSE
A summary alone cannot control an IPO appraisal
01
Dense filings and mixed periods
Tables, bilingual scans and quarterly stubs need source verification.
02
Conflicting evidence
A ranked source never substitutes for reviewer resolution.
03
Late corrections
Every affected formula and paragraph must be reviewed again.
Tier-6 sample-working forensic audit
10
#REF! cells
Sheet3HR appraisal PII
Legacy notesUnrelated content
Quarantine findings; retain format reference only.
Q1FY27: -Rs 17.737 Cr · Three-month loss:
NEG_DENOM /
PERIOD_MISMATCH guards.
The Orchestrators · AUreka 2026 · UC2
Sources: eval/tonbo_gold.json; backend/app/ingestion/pack_parsers.py
HUMAN APPROVAL REQUIRED · 02 / 12
```

Speaker notes:

Show why summarising a filing does not control the spreadsheet, policy verdicts or IC note. The packet reports 10 broken `#REF!` cells, an HR appraisal sheet named `Sheet3`, and unrelated legacy notes in the official sample working. State the finding without exposing personal information or showing the affected sheet. Tier 6 is a format reference, not a verified fact source. Separately, Tonbo's Q1FY27 three-month loss is -Rs 17.737 Cr. `NEG_DENOM` blocks invalid loss-based valuation; `PERIOD_MISMATCH` blocks comparisons between unequal periods. These are distinct fault codes, not interchangeable labels.

Evidence: `docs/packets/P5_prototype_ppt_source.md`, verified-number / forensic bullet; `eval/tonbo_gold.json`, `pat_stub`; `backend/app/ingestion/pack_parsers.py`, `scan_legacy_excel_hygiene`; `backend/tests/test_ingestion.py`. Exact forensic counts are packet-reported, not independently reproduced from the confidential workbook on Dell.

### Slide 03: AI suggests. Decimal computes. Humans decide.

Summary:

AI suggests. Decimal computes. Humans decide.

Visible slide copy (verbatim text nodes):

```text
02 · Proposed solution
SEVEN STAGES · THREE STRICT PLANES
AI suggests. Decimal computes. Humans decide.
01Register
02Parse / OCR
03Cite fields
04Conflict gate
05Compute
06Review
07Export
AI plane
Propose cited facts
Cited extractions and prose bound to verified fact IDs.
[EXTRACTED]
[AI NARRATIVE]
Deterministic plane
Compute and validate
Unrounded Decimal, units, conflicts and YAML policy.
[CALCULATED]
No LLM/network calls.
Human plane
Resolve and approve
Mandatory rationale, revision and immutable audit event.
REVIEWER SIGN-OFF
Numeric prose verifier enforces HTTP 409 Word/PDF export block until REVIEWER override with rationale.
The Orchestrators · AUreka 2026 · UC2
Sources: docs/02 sections 1-2; llm/provider.py: verify_prose_numbers
HUMAN APPROVAL REQUIRED · 03 / 12
```

Speaker notes:

Follow register, parse/OCR, cite fields, conflict gate, compute, human review and export. AI proposes fields and narrative tied to verified fact IDs. Pure Python `decimal.Decimal` handles every calculation, unit conversion, rounding for display, conflict check and policy test. It has no LLM or network calls. Humans resolve conflicts, supply a reason, create a revision and approve outputs. The post-generation numeric prose verifier enforces a hard `HTTP 409` Word and PDF export gate whenever unverified narrative numbers remain unacknowledged; only a `REVIEWER` can unblock export with a mandatory written rationale (`POST /api/deals/{deal_id}/sections/{section_key}/acknowledge-prose`), creating an immutable revision and a `PROSE_OVERRIDE_ACKNOWLEDGED` audit event plus an amber reviewer-override callout in the exported Word note. Missing mandatory fields remain null and create a critical or non-critical exception. Blank rationale returns HTTP 422. An uncertain policy clause remains `UNVERIFIED_CLAUSE` and yields `MANUAL_REVIEW`.

Evidence: `docs/02_ARCHITECTURE_AND_STACK.md`, sections 1-2; `backend/app/llm/provider.py`, `verify_prose_numbers`; `backend/app/extraction/pipeline.py`; `backend/tests/test_foundation.py`.

### Slide 04: A local trust boundary, enforced at each layer

Summary:

A local trust boundary, enforced at each layer

Visible slide copy (verbatim text nodes):

```text
03 · Architecture and implementation
ZERO-AGPL CORE · LOCAL PROCESSING
A local trust boundary, enforced at each layer
WorkbenchNext.js 15API and governanceFastAPI + prototype RBACEvidence and extractionpypdfium2 + RapidOCR → local Qwen3.8-27BDeterministic computePython Decimal DAG + versioned YAML policyImmutable storageSQLite · ABORT update/delete triggers
Restricted evidence stays local
Local processing route
Local routing. Role masking and legacy-sheet PII detection.
Component
License family
pypdfium2
Apache / BSD
RapidOCR
Apache-2.0
FastAPI / Next.js
MIT
SQLite
Public domain
Core dependencies exclude AGPL.
Model weights require separate license review.
SHA-256 originals. Immutable revisions. Database-enforced history.
The Orchestrators · AUreka 2026 · UC2
Sources: eval/EVALUATION_REPORT.md section 3; storage/db.py; docs/02
HUMAN APPROVAL REQUIRED · 04 / 12
```

Speaker notes:

Read the stack from UI to immutable storage. Next.js 15 exposes the review workbench; FastAPI applies API and role controls. pypdfium2 renders evidence, RapidOCR reads scans, and the historical local model reported in the evaluation is Qwen3.8-27B. Decimal and versioned YAML operate in a separate deterministic plane. SQLite triggers reject updates and deletions on protected history and original-record tables. Explain ANALYST draft editing, REVIEWER conflict resolution and approval, and AUDITOR read-only access. Restricted files stay within the local route. Local document routing alone does not establish physical network isolation. Known restricted values are masked for lower-role views and exports; legacy-sheet scanning detects PII. These scoped controls do not establish general PII scrubbing. Role checks use caller-selectable headers in this prototype, with REVIEWER as the default; production authentication, bank SSO and trusted role assignment remain pilot work. Zero-AGPL describes core dependency selection, not a bank certification. Model weights need their own license review.

Evidence: `eval/EVALUATION_REPORT.md`, section 3; `backend/app/storage/db.py`, protected-table triggers; `backend/app/llm/provider.py`, confidentiality guard; `docs/02_ARCHITECTURE_AND_STACK.md`. The report names the model; this packet does not independently establish its upstream release or weight license.

### Slide 05: Read English and Hindi scans. Keep every disagreement.

Summary:

Read English and Hindi scans. Keep every disagreement.

Visible slide copy (verbatim text nodes):

```text
04 · Ingestion and source control
554-PAGE RHP · BOOKMARK-FREE ROUTING
Read English and Hindi scans. Keep every disagreement.
TOC-first evidence route
Route chapters before deep extraction
EN
+
HI
Financial Express / Jansatta
RapidOCR → local VLM fallback
Confidence <0.75 retains human crop verification.
300-DPI CROPS
HUMAN VERIFY
Six-tier source hierarchy
T1
RHP
T2
Exchange / issuer / BRLM
T3
Anchor intimation
T4
Investment Policy
T5
Timestamped public snapshots
T6
Previous notes: format reference only
Precedence guides display; conflicts create an ExceptionRecord.
Price-band evidence: post-RHP advertisements / exchange filings. No silent source selection.
The Orchestrators · AUreka 2026 · UC2
Sources: eval/EVALUATION_REPORT.md section 3; docs/02; ingestion/toc_router.py
HUMAN APPROVAL REQUIRED · 05 / 12
```

Speaker notes:

Describe bookmark-free TOC routing of the 554-page RHP before targeted extraction. Show the English Financial Express and Hindi Jansatta evidence path: RapidOCR, optional local VLM fallback and human crop verification. Confidence below 0.75 never silently clears a degraded scan. Walk through RHP, exchange/issuer/BRLM, anchor, Investment Policy, timestamped public snapshots and previous-note tiers. Source precedence guides review order; it never resolves a material conflict. Price-band evidence comes from post-RHP statutory advertisements or exchange filings rather than being invented from an RHP that omits the band. GMP is excluded from compliance and valuation.

Evidence: `eval/EVALUATION_REPORT.md`, section 3; `docs/02_ARCHITECTURE_AND_STACK.md`; `backend/app/ingestion/toc_router.py`; screenshot 01. The packet's 0.34s routing figure is not repeated as a measured benchmark: it is absent from the evaluation report and its JSON.

### Slide 06: One correction. Every affected dependency rechecked.

Summary:

One correction. Every affected dependency rechecked.

Visible slide copy (verbatim text nodes):

```text
05 · Signature innovation
SYNTHETIC DEMO DATA · BHARATOPTICS
One correction. Every affected dependency rechecked.
Reviewer + rationaleRs 102 → Rs 99
Market capRs 2,040 → Rs 1,980 Cr
Rs 2,000 Cr gatePASS → FAIL
Measured BFS cascade8.9 ms · v1 immutable
Live cascade and targeted review flags
FIG. 05
Immutable v1 → v2 comparison
FIG. 03
policy_compliance: NEEDS_RE_REVIEW · Ineligible bid ceiling: Rs 0. Dual oracle: Decimal → LibreOffice formulas.
The Orchestrators · AUreka 2026 · UC2
Evidence: eval/EVALUATION_REPORT.md section 1; screenshots 03 / 05
HUMAN APPROVAL REQUIRED · 06 / 12
```

Speaker notes:

Say SYNTHETIC DEMO DATA before the walkthrough. BharatOptics has 20 Cr post-issue shares. A reviewer resolves the price conflict from Rs 102 to Rs 99 with a rationale. Decimal changes market cap from Rs 2,040 Cr to Rs 1,980 Cr, below the Rs 2,000 Cr eligibility gate. The market-cap verdict changes PASS to FAIL. The ineligible bid ceiling is Rs 0 even if another headroom test has room. `policy_compliance` becomes `NEEDS_RE_REVIEW`; unaffected approved sections remain approved. The measured BFS recompute is 8.9 ms, not end-to-end inference or UI latency. Screenshot 05 shows the cascade toast and screenshot 03 the stored v1/v2 comparison. They are separate captures; visible counters reflect different views and should not be treated as one identical event trace. v1 is preserved. Decimal and headless LibreOffice provide independent checks of the exported formulas.

Evidence: `eval/EVALUATION_REPORT.md`, section 1; `eval/evaluation_report.json`, usability and auditability; `docs/03_DATA_CONTRACTS_AND_SCHEMAS.md`, synthetic fixture; screenshots 03 and 05. The synthetic 5% trigger moves Rs 96.90 to Rs 94.05 only if acquisition equals the selected offer price.

### Slide 07: Verify a figure against its physical evidence

Summary:

Verify a figure against its physical evidence

Visible slide copy (verbatim text nodes):

```text
06 · Official Tonbo reference case
OFFICIAL PACK · PUBLIC METRICS
Verify a figure against its physical evidence
Vault / Evidence rails → facts → FE crop
FIG. 01
[EXTRACTED]
10 documents · 554-page RHP
Rs 665 floor: FE ad, physical page 1, 300-DPI crop. Evidence Quality inspector.
[CALCULATED] · upper band
Rs 852.09222 Cr
Net offer, after Rs 0.091 Cr employee discount.
EV / EBITDA39.07x
P/E78.81x
M-cap
Rs 4,009.75 Cr
EV
Rs 4,087.18 Cr
[EXTRACTED] counts / [CALCULATED] total
43 allottees
Rs 255.36091 Cr
57.72% domestic MF · 12 MFs / 25 schemes
The Orchestrators · AUreka 2026 · UC2
Sources: eval/evaluation_report.json; eval/tonbo_gold.json; screenshot 01
HUMAN APPROVAL REQUIRED · 07 / 12
```

Speaker notes:

This is the official-pack reference case, distinct from both synthetic deals. Follow the grouped deal/sample switcher, collapsible Document Vault and Source Evidence rails, structured facts and Evidence Quality inspector described in P13. The supplied capture has 10 documents and a 554-page RHP. The Rs 665 floor price is linked to `TIIL_Price Band Ad_FE_12.10.2026.pdf`, physical page 1, section Price Band Banner, with an excerpt and 300-DPI evidence crop. The upper-band net offer is Rs 852.09222 Cr after the Rs 0.091 Cr employee discount. Display market cap Rs 4,009.75 Cr, EV Rs 4,087.18 Cr, EV/EBITDA 39.07x and P/E 78.81x. P/E uses unrounded PAT-based EPS, not the rounded RHP diluted EPS. Anchor allocation is Rs 255.36091 Cr. The packet reports 43 allottees and 57.72% domestic MF participation across 12 MFs and 25 schemes. Use only public example baselines in the presentation. Source PNGs are absent from this checkout, so their refreshed pixels are not independently verified here.

Evidence: `eval/evaluation_report.json`, numerical details; `eval/tonbo_gold.json`; screenshot 01; `backend/app/ingestion/pack_parsers.py` for anchor counts. Exact unrounded metric bases are 4009.747 Cr market cap and 4087.179 Cr EV. Decimal preflight verifies rounding only at display.

### Slide 08: Separate Mainboard and SME rules. Floor every lot.

Summary:

Separate Mainboard and SME rules. Floor every lot.

Visible slide copy (verbatim text nodes):

```text
07 · Policy and bid simulator
ELIGIBILITY FIRST · HUMAN-ONLY APPROVAL
Separate Mainboard and SME rules. Floor every lot.
Tonbo · Sec. vi · 14 rules
FIG. 02
NovaPrecision · Sec. vii · 6 rules · SYNTHETIC DEMO DATA
FIG. 04
Tonbo application
Lot-floored result
Holding and ceiling
Distinct SME profile
Rs 595 Cr / 25x
Expected allotment: Rs 23.80 Cr
339,990 shares · lot 21
Actual allotment: Rs 23.7993 Cr
0.5935% < 1%
Max valid allotment: Rs 40.09719 Cr
Lot 1,200
Track-specific limits; no Mainboard substitution
Sec. VI stop-loss: Rs 665 assuming Rs 700 acquisition. Sec. V delegated authority requires human sign-off.
The Orchestrators · AUreka 2026 · UC2
Sources: screenshots 02 / 04; engine fault tests; eval policy results
HUMAN APPROVAL REQUIRED · 08 / 12
```

Speaker notes:

Compare Tonbo Mainboard Sec. vi (14 rules) with NovaPrecision SME Sec. vii (6 rules). NovaPrecision is SYNTHETIC DEMO DATA and has a 1,200-share lot. These profile rule counts differ from the 12 gold clause verdicts in the benchmark. Tonbo's Rs 595 Cr application at 25x gives Rs 23.80 Cr expected allotment. Floor to lot 21: 339,990 shares worth Rs 23.7993 Cr, or 0.5935% holding. The strict holding ceiling must remain below 1%; the maximum whole-lot valid allotment is Rs 40.09719 Cr. It is an allotment ceiling, not an application amount. The screenshot rounds it to Rs 40.10 Cr for display; exact calculations retain precision. Assume zero existing bank shares for the example. Sec. VI stop-loss is conditional: Rs 665 only for a Rs 700 acquisition price. Sec. V authority stays with the approving human. Use public example baselines in the light-surface Bid Sizing & CME Headroom simulator.

Evidence: screenshots 02 and 04; `backend/tests/test_engine_faults.py`, Tonbo real-math and bid-sizing test; `eval/evaluation_report.json`, policy details. Distinguish pre-bid available headroom from post-bid remaining headroom; neither is reproduced here.

### Slide 09: A committee pack with reproducible workings

Summary:

A committee pack with reproducible workings

Visible slide copy (verbatim text nodes):

```text
08 · Output walkthrough and schema integrity
GENERATE → VERIFY → REVIEW → SIGN
A committee pack with reproducible workings
01 · IPO Working
560
Live Excel formulas
Headless LibreOffice:
0 errors; 10-cell oracle matched.
[CALCULATED]
02 · Draft IC Note
10
Complete sections
Tagged .docx / .pdf.
Numeric prose verified.
[AI NARRATIVE]
03 · Exceptions
CSV
Open issues retained
Severity, candidates, rationale.
REVIEW REQUIRED
04 · Audit trail
JSON / CSV
Append-only history
Actor, source, change, rationale, timestamp, version.
v1 PRESERVED
ExtractedFieldRecord
CalculatedMetricRecord
ComplianceTestRecord
ICNoteSection
AuditEvent
Fact lineage: document ID, filename, page, section, excerpt / crop. Human-only IC sign-off.
The Orchestrators · AUreka 2026 · UC2
Sources: eval/EVALUATION_REPORT.md section 2; eval/run_benchmark.py; contracts
HUMAN APPROVAL REQUIRED · 09 / 12
```

Speaker notes:

Walk through generation, formula verification, reviewer inspection and sign-off. The reported Tonbo workbook has 560 live Excel `=` formulas, recalculated in headless LibreOffice with zero formula errors and zero mismatches against 10 configured Python Decimal oracle cells. This does not mean all 560 cells were individually compared to a Decimal oracle. The tagged IC note has 10/10 sections and numeric prose verification. Exceptions preserve unresolved issues. Audit export preserves actor, action, before, after, reason, source, timestamp and revision. Source lineage must include document ID, filename, physical page, section and excerpt or crop. The five canonical record names shown are unchanged; `ExceptionRecord` and `DocumentRecord` support the wider model. JSON is an audit export capability; the evaluation lists CSV as the generated reference artifact.

Reference filenames, exactly as reported:

- `AURIC_TONBO_IPO_Working.xlsx`
- `AURIC_TONBO_Draft_IC_Note.docx`
- `AURIC_TONBO_Draft_IC_Note.pdf`
- `AURIC_TONBO_Exceptions.csv`
- `AURIC_TONBO_AuditTrail.csv`
- `AURIC_SME_Demo_IPO_Working.xlsx`
- `AURIC_SME_Demo_Draft_IC_Note.docx`

Evidence: `eval/EVALUATION_REPORT.md`, section 2; `eval/evaluation_report.json`, `libreoffice_tonbo` and `libreoffice_sme`; `eval/run_benchmark.py`, `tonbo_expected_cells` (10 entries); `backend/app/contracts/schemas.py`. Reference outputs were not regenerated on this clean-room node.

### Slide 10: Controls that a chat-only workflow does not provide

Summary:

Controls that a chat-only workflow does not provide

Visible slide copy (verbatim text nodes):

```text
09 · Engineering differentiators
DESIGN COMPARISON · NO COMPETITOR BENCHMARK
Controls that a chat-only workflow does not provide
Control
Chat-only baseline
AURIC implementation
Proof point
Dual-oracle verification
Generated numbers
Decimal + headless LibreOffice
560 formulas; 0 errors
Audit immutability
Application checks
SQLite ABORT triggers
v1 retained after v2
Restricted-data route
Cloud-only request path
Restricted documents: local route
Local trust boundary
Evidence inspection
Text snippet
300-DPI EN / HI evidence crops
Click-to-cite viewer
Policy applicability
One generic checklist
Mainboard + SME YAML profiles
14 / 6 rule tracks
Dependency hygiene
Unspecified licenses
Zero-AGPL core stack
Apache / MIT / BSD
Evidence Quality: 6 Decimal signals; 0.49-0.9227, 8 values.
Review caps: ambiguous / unverified 0.49; OCR-only 0.74.
Evidence scores measure extraction signals, not correctness probabilities. No competitor benchmark.
The Orchestrators · AUreka 2026 · UC2
Sources: eval/MULTI_IPO_BENCHMARK_REPORT.md; ingestion/confidence.py
HUMAN APPROVAL REQUIRED · 10 / 12
```

Speaker notes:

The six controls are Decimal/LibreOffice verification, SQLite immutability, restricted-data routing, bilingual physical evidence, separate Mainboard/SME profiles and core dependency licensing. This is an architectural comparison with a chat-only workflow, not a measured competitor study. Evidence Quality uses 6 weighted Decimal signals, replacing the former flat parser default. Across 11 RHPs scores span 0.49 to 0.9227 with 8 unique values and 0 flat filings. Ambiguous or unverified bindings are capped at 0.49 (Review Required), and OCR-only lines at 0.74. These scores measure deterministic evidence signals, not probabilities that a field is correct; semantic correctness is measured separately against gold labels. Reviewer inspection remains mandatory.

Evidence: eval/MULTI_IPO_BENCHMARK_REPORT.md, confidence spread; Task Packet P13, confidence.py scoring and caps; README.md, architectural boundaries.

### Slide 11: Seven criteria. Reproducible reference-case evidence.

Summary:

Seven criteria. Reproducible reference-case evidence.

Visible slide copy (verbatim text nodes):

```text
10 · Performance, results and impact
REFERENCE CASE · REPORTED BENCHMARK
Seven criteria. Reproducible reference-case evidence.
Criterion / weight
Target
Measured result
Scope and evidence
Extraction · 20%
≥95%
100.0% · 35/35
Public-gold Tonbo fields
Numerical · 20%
100%
100.0% · 13/13
560 live Excel = formulas; LibreOffice: 0 errors
Traceability · 15%
100%
100.0% · 112/112
Material facts with document, page and excerpt
Policy · 15%
All limits
100.0% · 12/12
Expected clause verdicts, including MANUAL_REVIEW
Completeness · 10%
≥90%
100.0% · 10/10
IC sections; SME: 288 formulas, 0 LibreOffice errors
Productivity · 10%
≥60% faster
89.5% reduction
8.101s cached + 3.745s export + estimated 25.0m review
Usability / auditability · 10%
Full E2E
8.9 ms · 220 tests passed
216 CI + 3 official-pack + 1 unseen public RHP test
11 RHPs · 5,610 pages · 5 dev / 6 holdout
627/627 strict traces; 83.33% median sentinel coverage.
Gold: 39/39 precision; 39/44 exact (88.64%); 5 missing.
6-holdout gold: 100.00% emitted precision; 0 red flags across 11 RHPs.
Baseline: 240.0m assumed; cold ingest: 78.828s.
The Orchestrators · AUreka 2026 · UC2
Sources: eval/EVALUATION_REPORT.md; eval/MULTI_IPO_BENCHMARK_REPORT.md
HUMAN APPROVAL REQUIRED · 11 / 12
```

Speaker notes:

Read the Tonbo denominators: extraction 35/35, numerical 13/13, traceability 112/112, policy 12/12 expected clause verdicts including MANUAL_REVIEW, and completeness 10/10 sections. The workbook has 560 live formulas, 0 LibreOffice errors and 10/10 configured Decimal oracle cells matched; SME has 288 formulas and 0 errors. Productivity is 89.5% using 8.101s cached rerun, 3.745s export and estimated 25.0m human review against an assumed 240.0m manual baseline; cold ingest is separately 78.828s. P13 reports 220 local tests: 216 clean-room CI, 3 official-pack and 1 unseen public RHP test. The historical evaluation's 54 and README's 160 are older snapshots, not the current integrated count. The 8.9 ms is deterministic BFS cascade time, not end-to-end latency.

The public corpus has 11 genuine SEBI RHPs, 5,610 pages, 5 dev and 6 initially locked holdouts with zero issuer-specific branching. The filing table sums to 627/627 strict excerpt and signed numeric token traces, not the packet's 631/631; this checks citations, not semantic accuracy. Median 18-sentinel coverage is 83.33% overall, 88.89% dev and 77.78% holdout. Zero-crash rate is 11/11, with 0 red flags across the 5 defined categories. Independent 6-holdout gold has 44 primary-source PDF labels across 5 Mainboard and 1 SME RHP: 100.00% emitted precision (39/39), 88.64% exact accuracy (39/44), 5 explicit missing abstentions and 0 sign, scale, value or wrong-period errors. Untouched pre-fix holdout accuracy was 81.82% and precision 92.31%; fixing universal FY 2023-24 to FY24 used holdout feedback, so the post-fix result is not a fresh blind evaluation. Missing fields stay null and require review. These are scoped results, not independent bank validation.

Evidence: eval/MULTI_IPO_BENCHMARK_REPORT.md, filing and gold tables; eval/EVALUATION_REPORT.md; Task Packet P13, Dec 17 verified state. No benchmark was rerun here.

### Slide 12: From verified prototype to a controlled bank pilot

Summary:

From verified prototype to a controlled bank pilot

Visible slide copy (verbatim text nodes):

```text
11 · Deployment path and team
DEC 20 → DEC 22 → DEC 28
From verified prototype to a controlled bank pilot
Dec 20
Local prototype
start_auric.ps1, Docker
5/5 Ubuntu CI gates green
Dec 22
Teams jury
6-holdout gold, Evidence Quality
Evidence, cascade, exports
Dec 28
Proposed AWS VPC
ECS, RDS PostgreSQL, KMS
Bedrock private endpoint, local GPU
220 local tests; ruff / tsc: 0 errors; production build passes. Pilot needs SSO and security review.
Dev Kumar Sharma
Lead, architecture, UI
Abhay Gupta
Ingestion, OCR, extraction
Ayushi Sehgal
API, audit, exports
Saket Jain
QA, formulas, benchmark
Every figure traceable. 560 formulas recalculated in LibreOffice.
Every investment decision owned by a human.
The Orchestrators · AUreka 2026 · UC2
Sources: docs/00_MASTER_EXECUTION_PLAN.md; docs/05_PPT_MASTER_BLUEPRINT.md; docker-compose.yml
HUMAN APPROVAL REQUIRED · 12 / 12
```

Speaker notes:

Dec 20 packages start_auric.ps1 and Docker; P13 reports 5/5 GitHub Actions Ubuntu CI gates green: backend-lint-test, frontend-check, privacy-guard, engine-purity-check and license-check. The same Dec 17 verified update reports 220 local pytest tests, ruff 0 errors, tsc --noEmit 0 errors and a passing Next.js production build. Dec 22 demonstrates 6-holdout semantic gold, Evidence Quality, cited evidence, a reasoned correction, cascade and exports. Dec 28 is the proposed bank-pilot path with ECS, RDS PostgreSQL, KMS and a Bedrock private endpoint or local GPU, subject to bank approval; these are not a completed production deployment. A pilot requires bank SSO, trusted role assignment, security review and data-routing approval. Dev Kumar Sharma owns lead architecture/UI, Abhay Gupta ingestion/OCR/extraction, Ayushi Sehgal API/audit/exports and Saket Jain QA/formulas/benchmarking. Close with the bounded evidence: 560 formulas recalculated in LibreOffice, and every investment decision owned by a human. The broader 24-filing, 16,209-page zero-crash result, including 15 final-prospectus negative controls, is packet-reported and separate from the 11-RHP accuracy corpus.

Evidence: Task Packet P13, Dec 17 verified state; README.md, quick start and five-gate CI. Reported verification is not a new Dell test run.

## Evidence and verification scope

P13 supplies the Dec 17 integrated verification state; older 54-test evaluation and 160-test README snapshots remain historical inputs. The public filing table sums to 627/627 strict traces; 631/631 in the packet does not match that table. The 6-holdout post-fix result uses holdout feedback and must not be described as a fresh blind test.

Source PNGs are absent from this checkout. Text/layout rendering cannot validate their pixels, privacy or refreshed UI appearance; final visual sign-off requires the unchanged screenshot directory and intended fonts. Backend/frontend folders are absent here; no application tests, benchmark, workbook recalculation or export generation were rerun. P13 metrics are supplied verified results, not new Dell runs.

Writing review follows [Wikipedia:Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing): direct claims, named evidence, sentence-case headings and no promotional filler.

## Screenshot references

- `prototype_screenshots/05_live_dag_cascade_toast.png`
- `prototype_screenshots/03_synthetic_cascade_version_diff.png`
- `prototype_screenshots/01_tonbo_3pane_300dpi_crop.png`
- `prototype_screenshots/02_tonbo_policy_bid_simulator.png`
- `prototype_screenshots/04_sme_sec_vii_track.png`

## Dell P13 verification

Python checks pass across all four deliverables: zero Unicode em dashes or em-dash entities, zero banned phrases, zero prohibited personal paths, 12 slide sections, unchanged CSS/font links and five exact original image references. All 12 summaries, visible-copy transcriptions and speaker-note bodies agree with the HTML. Decimal checks confirm 627/627 strict traces, 5,610 pages, 39/44 = 88.64%, the 89.5% cached-path estimate and the inherited strict lot-floor example. All 12 jury answers have three sentences; the video and live-demo intervals are contiguous and total 240 and 420 seconds.

Installed headless Chrome rendered 12 PDF pages with the used Google font faces loaded. Browser text-range checks found no text outside any 1280 x 720 slide; pypdfium2 found no replacement or black-square glyphs, and all 12 rendered slide PNGs were visually inspected. Existing font line-box and pipeline-arrow scroll extents were unchanged from the source deck; no text clipping was observed. Temporary renders remain outside the submission deliverables. Missing source screenshots remain broken-image areas in this render, so screenshot pixels, privacy and complete final appearance are not signed off. No packages were installed.

The independent read-only adversarial auditor returned PASS with no material content defects and the same missing-screenshot limitation. No application build, application tests, workbook recalculation or benchmark was rerun in this submission-only checkout. Final deck sign-off still requires the five unchanged screenshots beside the HTML and a complete render inspection on the presentation machine.
