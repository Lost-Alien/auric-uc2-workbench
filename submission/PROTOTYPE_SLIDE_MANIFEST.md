# AURIC prototype slide manifest

Prototype deck build | 15 December 2026

Copyright (c) Dev Kumar Sharma. Team The Orchestrators.

Deliverables: [prototype_deck.html](prototype_deck.html) and this manifest. Twelve 1280 x 720 slides, 16:9. Obsidian cover and cascade, ivory content, royal-purple close. Core CSS tokens, typography, zero-blur surfaces and SVG drafting definitions are reused from `deck_v4.html`; that source is unchanged.

The detailed 12-slide plan controls the sequence. Screenshot evidence appears on slides 6-8; slide 9 continues the output walkthrough and slide 10 compares engineering controls. This resolves the packet's earlier, conflicting slide-number references without moving the requested case studies or duplicating image links.

## Dec 14 submission requirement checklist

| Required section | Slides | Coverage |
|---|---|---|
| Problem statement and proposed solution | 1-3 | Appraisal failure modes, sample-working forensics, seven-stage pipeline and three strict planes |
| Key features and functionalities | 4-8 | Local architecture, bilingual crop verification, source conflicts, revision cascade, policy and lot-floor simulator |
| Technical architecture and implementation | 3-5, 9, 12 | Next.js / FastAPI / OCR / local model, Decimal + YAML, SQLite triggers, contracts, proposed VPC path |
| Demo screenshots and walkthrough | 6-9 | All five supplied PNGs, actual UI workflow, version diff and committee outputs |
| Performance, results and impact | 1, 6, 9, 11 | Seven reported benchmark criteria, exact denominators, timing assumptions and known limitations |
| Innovations and differentiators | 2, 4, 6, 9-10, 12 | Tier-6 forensics, database immutability, local trust boundary, dependency cascade, Decimal / LibreOffice dual oracle, rollout plan |

## Presentation notes

### Slide 01: From idea to verified prototype

Introduce AURIC as the IPO Committee Review Workbench, built by The Orchestrators for AUreka UC2. The three cover results are reference-case benchmark results: 35/35 public-gold extraction fields, 13/13 gold metrics, and 112/112 material fact links. They do not imply universal accuracy on unseen IPOs. Explain the central outcome: cited evidence becomes deterministic workings and a versioned committee pack. A human reviewer owns every approval and investment decision. The prototype submission is Dec 20; the virtual Teams jury is Dec 22.

Evidence: `eval/EVALUATION_REPORT.md`, section 1; `eval/evaluation_report.json`, `rubric_scorecard`. Cover percentages are reported results, not a new Dell benchmark run.

### Slide 02: Appraisal controls and sample-working forensics

Show why summarising a filing does not control the spreadsheet, policy verdicts or IC note. The packet reports 10 broken `#REF!` cells, an HR appraisal sheet named `Sheet3`, and unrelated legacy notes in the official sample working. State the finding without exposing personal information or showing the affected sheet. Tier 6 is a format reference, not a verified fact source. Separately, Tonbo's Q1FY27 three-month loss is -Rs 17.737 Cr. `NEG_DENOM` blocks invalid loss-based valuation; `PERIOD_MISMATCH` blocks comparisons between unequal periods. These are distinct fault codes, not interchangeable labels.

Evidence: `docs/packets/P5_prototype_ppt_source.md`, verified-number / forensic bullet; `eval/tonbo_gold.json`, `pat_stub`; `backend/app/ingestion/pack_parsers.py`, `scan_legacy_excel_hygiene`; `backend/tests/test_ingestion.py`. Exact forensic counts are packet-reported, not independently reproduced from the confidential workbook on Dell.

### Slide 03: Seven stages and three strict planes

Follow register, parse/OCR, cite fields, conflict gate, compute, human review and export. AI proposes fields and narrative tied to verified fact IDs. Pure Python `decimal.Decimal` handles every calculation, unit conversion, rounding for display, conflict check and policy test. It has no LLM or network calls. Humans resolve conflicts, supply a reason, create a revision and approve outputs. The post-generation numeric prose verifier enforces a hard `HTTP 409` Word and PDF export gate whenever unverified narrative numbers remain unacknowledged; only a `REVIEWER` can unblock export with a mandatory written rationale (`POST /api/deals/{deal_id}/sections/{section_key}/acknowledge-prose`), creating an immutable revision and a `PROSE_OVERRIDE_ACKNOWLEDGED` audit event plus an amber reviewer-override callout in the exported Word note. Missing mandatory fields remain null and create a critical or non-critical exception. An uncertain policy clause remains `UNVERIFIED_CLAUSE` and yields `MANUAL_REVIEW`.

Evidence: `docs/02_ARCHITECTURE_AND_STACK.md`, sections 1-2; `backend/app/llm/provider.py`, `verify_prose_numbers`; `backend/app/extraction/pipeline.py`; `backend/tests/test_foundation.py`.

### Slide 04: Local architecture and governance

Read the stack from UI to immutable storage. Next.js 15 exposes the review workbench; FastAPI applies API and role controls. pypdfium2 renders evidence, RapidOCR reads scans, and the local model reported in the evaluation is Qwen3.8-27B. Decimal and versioned YAML operate in a separate deterministic plane. SQLite triggers reject updates and deletions on protected history and original-record tables. Explain ANALYST draft editing, REVIEWER conflict resolution and approval, and AUDITOR read-only access. Restricted files stay within the local route. Known restricted values are masked for lower-role views and exports; legacy-sheet scanning detects PII. These scoped controls do not establish general PII scrubbing. Role checks use caller-selectable headers in this prototype, with REVIEWER as the default; production authentication, bank SSO and trusted role assignment remain pilot work. Zero-AGPL describes core dependency selection, not a bank certification. Model weights need their own license review.

Evidence: `eval/EVALUATION_REPORT.md`, section 3; `backend/app/storage/db.py`, protected-table triggers; `backend/app/llm/provider.py`, confidentiality guard; `docs/02_ARCHITECTURE_AND_STACK.md`. The report names the model; this packet does not independently establish its upstream release or weight license.

### Slide 05: Bilingual OCR and six-tier evidence

Describe bookmark-free TOC routing of the 554-page RHP before targeted extraction. Show the English Financial Express and Hindi Jansatta evidence path: RapidOCR, optional local VLM fallback and human crop verification. Confidence below 0.75 never silently clears a degraded scan. Walk through RHP, exchange/issuer/BRLM, anchor, Investment Policy, timestamped public snapshots and previous-note tiers. Source precedence guides review order; it never resolves a material conflict. Price-band evidence comes from post-RHP statutory advertisements or exchange filings rather than being invented from an RHP that omits the band. GMP is excluded from compliance and valuation.

Evidence: `eval/EVALUATION_REPORT.md`, section 3; `docs/02_ARCHITECTURE_AND_STACK.md`; `backend/app/ingestion/toc_router.py`; screenshot 01. The packet's 0.34s routing figure is not repeated as a measured benchmark: it is absent from the evaluation report and its JSON.

### Slide 06: Live correction, immutable version and dual oracle

Say SYNTHETIC DEMO DATA before the walkthrough. BharatOptics has 20 Cr post-issue shares. A reviewer resolves the price conflict from Rs 102 to Rs 99 with a rationale. Decimal changes market cap from Rs 2,040 Cr to Rs 1,980 Cr, below the Rs 2,000 Cr eligibility gate. The market-cap verdict changes PASS to FAIL. The ineligible bid ceiling is Rs 0 even if another headroom test has room. `policy_compliance` becomes `NEEDS_RE_REVIEW`; unaffected approved sections remain approved. The measured BFS recompute is 8.9 ms, not end-to-end inference or UI latency. Screenshot 05 shows the cascade toast and screenshot 03 the stored v1/v2 comparison. They are separate captures; visible counters reflect different views and should not be treated as one identical event trace. v1 is preserved. Decimal and headless LibreOffice provide independent checks of the exported formulas.

Evidence: `eval/EVALUATION_REPORT.md`, section 1; `eval/evaluation_report.json`, usability and auditability; `docs/03_DATA_CONTRACTS_AND_SCHEMAS.md`, synthetic fixture; screenshots 03 and 05. The synthetic 5% trigger moves Rs 96.90 to Rs 94.05 only if acquisition equals the selected offer price.

### Slide 07: Official Tonbo case and evidence inspector

This is the official-pack reference case, distinct from both synthetic deals. Follow the document vault, structured facts and right-hand evidence inspector. The supplied capture has 10 documents and a 554-page RHP. The Rs 665 floor price is linked to `TIIL_Price Band Ad_FE_12.10.2026.pdf`, physical page 1, section Price Band Banner, with an excerpt and 300-DPI evidence crop. The upper-band net offer is Rs 852.09222 Cr after the Rs 0.091 Cr employee discount. Display market cap Rs 4,009.75 Cr, EV Rs 4,087.18 Cr, EV/EBITDA 39.07x and P/E 78.81x. P/E uses unrounded PAT-based EPS, not the rounded RHP diluted EPS. Anchor allocation is Rs 255.36091 Cr. The packet reports 43 allottees and 57.72% domestic MF participation across 12 MFs and 25 schemes. This deck exposes no confidential bank capital or pipeline amounts.

Evidence: `eval/evaluation_report.json`, numerical details; `eval/tonbo_gold.json`; screenshot 01; `backend/app/ingestion/pack_parsers.py` for anchor counts. Exact unrounded metric bases are 4009.747 Cr market cap and 4087.179 Cr EV. Decimal preflight verifies rounding only at display.

### Slide 08: Mainboard and SME policy simulation

Compare Tonbo Mainboard Sec. vi (14 rules) with NovaPrecision SME Sec. vii (6 rules). NovaPrecision is SYNTHETIC DEMO DATA and has a 1,200-share lot. These profile rule counts differ from the 12 gold clause verdicts in the benchmark. Tonbo's Rs 595 Cr application at 25x gives Rs 23.80 Cr expected allotment. Floor to lot 21: 339,990 shares worth Rs 23.7993 Cr, or 0.5935% holding. The strict holding ceiling must remain below 1%; the maximum whole-lot valid allotment is Rs 40.09719 Cr. It is an allotment ceiling, not an application amount. The screenshot rounds it to Rs 40.10 Cr for display; exact calculations retain precision. Assume zero existing bank shares for the example. Sec. VI stop-loss is conditional: Rs 665 only for a Rs 700 acquisition price. Sec. V authority stays with the approving human. No capital or pipeline inputs are disclosed.

Evidence: screenshots 02 and 04; `backend/tests/test_engine_faults.py`, Tonbo real-math and bid-sizing test; `eval/evaluation_report.json`, policy details. Policy-pack percentages may be discussed without bank amounts: Mainboard total 15% and single IPO 10% of net worth; SME 1.5%; regulatory CME context 40% / 20%. These are supplied policy-pack thresholds, not a newly verified statement of current law. Distinguish pre-bid available headroom from post-bid remaining headroom; neither is reproduced here.

### Slide 09: Output walkthrough and contracts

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

### Slide 10: Concrete engineering differences

Explain six controls: Decimal plus spreadsheet recalculation; database triggers rather than relying solely on application convention; a local restricted-data route; physical bilingual evidence crops; distinct Mainboard and SME profiles; and permissive core dependencies. These are architectural comparisons with a chat-only baseline, not measured results against named competitors. Do not suggest every other product lacks these controls. Tie source forensics to preventing broken legacy formulas and accidental PII reuse. Tie revision governance to targeted re-review rather than approving stale outputs. Air gap means the local route has no outbound document egress; an AWS VPC is a separate proposed trust zone.

Evidence: `eval/EVALUATION_REPORT.md`; `backend/app/storage/db.py`; `backend/app/llm/provider.py`; screenshots 01-05; architecture documentation.

### Slide 11: Seven-criterion benchmark and honest limits

Read every denominator. Extraction 100.0% means 35/35 public-gold Tonbo fields (confidential CME baseline excluded from public repo and stored in gitignored local override). Numerical 100.0% means 13/13 gold metrics, separately supported by 560 formula cells and zero LibreOffice errors. Traceability is 112/112 material fact links; live strict traceability (`GET /api/deals/{deal_id}/traceability`) verifies document identity, physical page bounds and >= 0.80 excerpt match against extracted PDF page texts. Policy 100.0% is 12/12 expected verdicts, including MANUAL_REVIEW: it does not mean every rule passed. Completeness is 10/10 IC sections; the SME workbook has 288 formulas and zero LibreOffice errors. Productivity uses 8.101s cached rerun plus 3.745s export plus estimated 25.0m human review against an assumed 240.0m baseline. Decimal gives 89.501069...%, displayed as 89.5%. The 78.828s cold path is separately disclosed and would yield about 89.0% under the same assumptions, not the cached result. Usability includes 8.9 ms cascade, v1 immutability and a verified post-Wave-2 pytest run of 109 passed tests (105 clean-room CI + 3 local official pack + 1 unseen 572-page Veritas Finance Dec 2026 SEBI Mainboard RHP stress test achieving 29/29 strict PDF excerpt citations and 17/20 accurate core fields with zero issuer hardcoding). The result is specific to the supplied benchmarks, not independent bank validation.

Degraded RapidOCR scans below 0.75 keep the human crop-verify flag. GMP is a non-reliant snapshot and is excluded from valuation and compliance. The packet mentions AST zero-LLM protection and 15 fault scenarios. It also reports zero ruff, TypeScript and browser errors, but supporting run logs are absent from the evaluation artifacts in this checkout. Those zero-error claims are not presented as measured scorecard results and were not re-run on Dell.

Evidence: `eval/EVALUATION_REPORT.md`, sections 1-3; `eval/evaluation_report.json`; `eval/run_benchmark.py`. All scorecard percentages and times are reported from those artifacts.

### Slide 12: Deployment path and team

Use the dates as milestones supplied by the packet. Dec 20 is the submission package, including the local launcher, Docker packaging and five-gate CI plan. Dec 22 is the virtual Teams jury: rehearse evidence inspection, a reasoned correction, cascade, bid simulation and exports. Dec 28 is the finale and proposed bank-pilot path. ECS, RDS PostgreSQL, KMS and a Bedrock private endpoint or local GPU are proposed architecture, not an implemented production deployment. Any pilot needs bank security and integration review, authenticated role assignment and an enforced numeric-prose export blocker. Dev owns architecture and UI; Abhay ingestion/OCR/extraction; Ayushi API, audit and exports; Saket engine QA, formula audit and benchmarking. Close with the exact on-slide mandate: "Every figure traceable. Every formula verified in LibreOffice. Every investment decision owned by a human."

Evidence: `docs/00_MASTER_EXECUTION_PLAN.md`; `docs/05_PPT_MASTER_BLUEPRINT.md`, team roster; `start_auric.ps1`; `docker-compose.yml`.

## Screenshot inventory and handling

The packet describes 1440 x 900 images, but the PNG IHDR headers show all five supplied files are **1024 x 640**. Both are 1.6:1. No screenshot was resized on disk, edited or re-captured. Every `<img>` uses a relative `prototype_screenshots/` path with `object-fit: contain; width: 100%; height: 100%`. The viewport is 560 x 350 for paired images and 800 x 500 for the Tonbo hero. Both preserve 1.6:1 without cropping or distortion. UI text is most readable in the hero or at browser zoom; paired full-screen captures are context views supported by larger captions and the speaker walkthrough.

| Figure | Exact relative path | Slide | Data label |
|---|---|---:|---|
| 01 | `prototype_screenshots/01_tonbo_3pane_300dpi_crop.png` | 7 | Official-pack Tonbo reference |
| 02 | `prototype_screenshots/02_tonbo_policy_bid_simulator.png` | 8 | Official-pack Tonbo reference |
| 03 | `prototype_screenshots/03_synthetic_cascade_version_diff.png` | 6 | SYNTHETIC DEMO DATA: BharatOptics |
| 04 | `prototype_screenshots/04_sme_sec_vii_track.png` | 8 | SYNTHETIC DEMO DATA: NovaPrecision |
| 05 | `prototype_screenshots/05_live_dag_cascade_toast.png` | 6 | SYNTHETIC DEMO DATA: BharatOptics |

All five source PNGs were opened and visually inspected. Their visible areas do not expose the prohibited confidential numeric literals or the HR worksheet. Screenshot 02 shows some derived bid headroom; the underlying confidential bank inputs are not reproduced in slide text or notes. Original images are immutable and untouched.

## Verification and handoff

Python preflight recalculated the offer discount, net offer, market cap, EV, EV/EBITDA, PAT-based P/E, anchor allocation, bid shares, strict lot-floored ceiling, synthetic market-cap change and both productivity paths using `decimal.Decimal`. It also checked the screenshot dimensions and 1.6:1 viewports. Financial math uses unrounded inputs. The near-1% maximum is deliberately not displayed as 1.0000%.

The clean-room HTML verifier must assert: two deliverables exist; zero Unicode em dashes and zero named or numeric em-dash entities; zero prohibited confidential literals including comma-formatted variants; exactly 12 slide sections; exactly five image elements matching the inventory; balanced HTML; unique IDs and resolved internal SVG references; <=75 body words per slide outside tables; copied core palette and SVG definitions; reported scorecard agreement; and packet-result schema conformance. It must not run Git, create outputs elsewhere, install dependencies or invoke the application.

Rendered-output handoff remains required on PC #1. Browser discovery on Dell returned "The browser access host is unavailable" and no browsers. The supplied Python has no Playwright, Pillow or pypdfium2. In-memory Node attempts could not load Playwright. Consequently no deck slide was browser-rendered, no PDF was rebuilt, and no rendered glyph, overlap or latency checks passed on Dell. Structural/layout estimates are not a substitute for the required visual gate. Open `prototype_deck.html` beside its unchanged screenshot directory, allow the Google font request to finish, print at 100% with background graphics and no browser headers, and inspect all 12 slides before publishing. If offline, the stylesheet falls back to Georgia / Segoe UI / Consolas; typography may reflow and needs its own render inspection. The Google font request carries no document content.

Backend and frontend test gates were not run: this packet edits only HTML and Markdown, the tools/dependencies are absent, and installing or running project builds would violate the write boundary. The 54-test result is existing evaluation evidence, not a Dell run. The authoritative portal snapshot referenced by AGENTS.md is missing from this checkout; Dec 14 coverage and future dates follow the user's packet.

Final review state: Python structural/content gates PASS; independent read-only adversarial audit COMPLETE with author corrections; rendered deck review REQUIRED on PC #1. Packet status is `needs_review`, because rendered-output verification is a mandatory sign-off gate. No schema changes requested. No Git commands run. No C-drive file edits.

Verification command (exit 0):

```powershell
& 'C:\Program Files\Python312\python.exe' <CLEANROOM_DECK_DIR>\tmp\verify_p5.py
```

Verified: zero em dashes or prohibited literals in either deliverable; 12 slide sections; five exact existing PNG paths; balanced HTML; unique IDs and valid SVG references; <=75 body words outside compact tables; all image boxes at 1.6:1; original palette and drafting SVG reused; Decimal arithmetic and scorecard consistency; result JSON conforms to `docs/packets/packet_result.schema.json`. No PDF or workbook was regenerated.

Independent audit corrections:

- Numeric prose: `backend/app/extraction/pipeline.py:752` records verification; `backend/app/exports/word_exporter.py:430` exports narrative and a warning. Slide 3 and its notes now describe flagging, and identify export blocking as a remaining implementation gap.
- Governance: `backend/app/ingestion/pack_parsers.py:2785` detects legacy-sheet hygiene issues; `backend/app/exports/audit_exporter.py:63` masks known restricted tokens. Slide 4 and notes describe these scoped controls. `backend/app/api/main.py:117` shows prototype header-selected roles, now disclosed in the notes.
- Slide 12 was shortened to meet the word cap and its footer numbering corrected. Slide 6 spacing was tightened from a static height estimate. Both still require rendered inspection.

Only the two named submission deliverables were written inside the repository. The temporary read-only verifier is in the explicitly permitted `<CLEANROOM_DECK_DIR>\tmp` directory. The manifest's verification claims describe this source/content check, not the unavailable browser render.
