# HackerEarth prototype submission copy

Prepared 20 December 2026. Paste the contents under each field heading. Submission and video upload remain with the team lead; this file does not claim either has happened.

## Title

AURIC: IPO Committee Review Workbench

## Theme

AI-Powered IPO Note and Investment Working Automation

## Short Tagline

Cited IPO facts, Decimal workings and versioned IC notes with human approval.

## Description

AURIC (Auditable Unified RHP Ingestion and Compliance) is an IPO Committee Review Workbench for AU Small Finance Bank's DCM team, built by The Orchestrators for AUreka Hackathon 2026, Track UC2. Dev Kumar Sharma leads architecture and UI; Abhay Gupta owns ingestion, OCR and extraction; Ayushi Sehgal owns API, audit and exports; Saket Jain owns engine QA, formula audit and benchmarking.

IPO appraisal combines long RHPs, English and Hindi scans, policy clauses and spreadsheet workings. A late correction can leave stale numbers in several outputs. AURIC links material facts to document ID, filename, physical page, section and excerpt or crop, then tracks the downstream calculations and note sections that need review.

AI suggests cited structured extractions and drafts narrative grounded in verified fact IDs. Python decimal.Decimal performs every calculation, unit conversion, conflict check and policy test on unrounded inputs; rounding is for display. Human reviewers resolve all material source disagreements with a written reason, create immutable revisions and approve outputs. Source precedence guides review order only. Missing mandatory values stay null with an exception, and uncertain policy clauses remain UNVERIFIED_CLAUSE with MANUAL_REVIEW. The system never makes or executes an investment decision.

IC Brief opens with blocker, mandatory-field and citation counts, offer terms, valuation and the draft executive summary. Policy & Bid puts failed and conditional verdicts ahead of the simulator, and selecting a fact or citation opens Source Evidence. A missing price band calls for the dated notice or exchange filing. English Financial Express and Hindi Jansatta scans retain human crop review when degraded. GMP never drives valuation or compliance. The root route (/) serves the AURIC product overview with an interactive BharatOptics cascade and RBAC preview, and /workbench opens the full IPO Committee Review Workbench.

On the official AU Bank Tonbo Imaging India Limited Mainboard OFS-only reference pack, reported results are 100.0% extraction (35/35 public-gold fields), numerical accuracy (13/13 gold metrics), source traceability (112/112 material facts), policy verdict accuracy (12/12 expected clause verdicts) and output completeness (10/10 tagged IC-note sections). The Tonbo workbook has 560 live Excel = formulas, 0 LibreOffice formula errors and 10/10 configured Decimal oracle cells matched; the SME workbook has 288 formulas and 0 errors. Policy profiles cover 14 Mainboard Section vi rules, 6 SME Section vii rules, Section VI Stop-Loss and Section V Delegated Authority; these counts differ from the 12 gold verdicts, which include MANUAL_REVIEW.

Generalisation was tested on 11 genuine public SEBI Mainboard and SME RHPs, 5,610 pages, with 5 dev and 6 initially locked holdouts and zero issuer-specific branching. Median coverage of 18 sentinel fields is 83.33% overall, 88.89% dev and 77.78% holdout. Strict excerpt and signed numeric token traceability is 100.00% (627/627 non-null facts, summed from the filing table), with 0 red flags across 5 defined anomaly categories and 100.00% zero-crash rate (11/11). Citation validity and populated-field coverage do not establish semantic accuracy.

Independent 6-holdout semantic gold contains 44 primary-source PDF labels across 5 Mainboard and 1 SME RHP. Emitted precision is 100.00% (39/39) and overall exact accuracy is 88.64% (39/44), with 5 explicit missing abstentions and 0 sign, unit-scale, value or wrong-period errors. The FY YYYY-YY fix used holdout feedback. Exact accuracy moved from 36/44 (81.82%) to 39/44 (88.64%) and emitted precision moved from 36/39 (92.31%) to 39/39 (100.00%). A separate stress evaluation reported zero crashes across 24 unique real Indian IPO filings, 16,209 pages, including 15 final prospectuses as negative controls; that is not an extraction-accuracy score.

Evidence Quality uses 6 weighted Decimal signals with observed scores from 0.49 to 0.9227, 8 unique values and 0 flat filings. Ambiguous or unverified bindings are capped at 0.49 (Review Required), and OCR-only lines at 0.74. These are deterministic evidence scores, not calibrated probabilities of correctness.

The Dec 17 verified suite has 275 local pytest tests passing: 271 clean-room CI tests, 3 official-pack tests and 1 unseen public Veritas RHP test. Ruff and tsc --noEmit report 0 errors, the Next.js production build passes, and all 5 GitHub Actions Ubuntu gates are green: backend-lint-test, frontend-check, privacy-guard, engine-purity-check and license-check.

In the synthetic BharatOptics case, the disputed cap blocks sizing. A REVIEWER compares the Financial Express and Jansatta excerpts and crops, selects Jansatta's Rs 99 cap, and records a rationale. The review creates v2, preserves v1, flips market-cap eligibility from PASS to FAIL, and flags affected sections NEEDS_RE_REVIEW. The exports carry the revised value, calculations, and winning source citation: passing `selected_field_id` binds the active fact, UI inspector, and exported workbook Lineage directly to Jansatta's page, excerpt, crop, and OCR metadata, while preserving v1 and recording the decision in the audit log. The reported deterministic BFS cascade is 8.9 ms. SQLite BEFORE UPDATE and BEFORE DELETE triggers protect original records, revisions and audit events. The API and workbench enforce REVIEWER-only access for conflict resolution, field overrides, and section sign-off (rejecting ANALYST and AUDITOR mutations with HTTP 403); unacknowledged unverified numeric prose blocks Word/PDF export with HTTP 409, and blank rationale or invalid sizing inputs are rejected with HTTP 422. Caller-selected role headers are a prototype limitation; a bank pilot needs SSO, trusted roles and security approval.

The reported estimated time reduction is 89.5%, using 8.101s cached rerun, 3.745s export and estimated 25.0m human review against an assumed 240.0m manual baseline. Cold ingest is disclosed separately at 78.828s. This is an assumption-based estimate, not a timed banker study or independent bank validation.

Outputs are live-formula Excel workings, Word/PDF draft IC notes, exception reports and audit exports, separated as [EXTRACTED], [CALCULATED] and [AI NARRATIVE]. Public demos are labelled SYNTHETIC DEMO DATA and use public example baselines; confidential bank inputs are supplied only through authorised local configuration. Restricted documents use a local route or offline_mock, with core dependencies excluding AGPL and model-weight licences reviewed separately. The proposed AWS VPC pilot remains subject to bank review.

## Repository URL

https://github.com/Lost-Alien/auric-uc2-workbench

## Instructions to Run

Use a full public repository clone, not a submission-only packet. The public synthetic demos need no official pack or model credentials. For Docker, install Docker with Compose before evaluation, then run from the repository root:

```sh
git clone https://github.com/Lost-Alien/auric-uc2-workbench.git
cd auric-uc2-workbench
docker compose up --build
```

Open http://localhost:3000 for the AURIC product overview (including the interactive BharatOptics cascade and RBAC preview) or http://localhost:3000/workbench for the full IPO Committee Review Workbench; API documentation is at http://localhost:8000/docs. Compose defaults to offline_mock and serves synthetic demos. Select Synthetic Cascade (BharatOptics) or SME (NovaPrecision), both SYNTHETIC DEMO DATA. Offline_mock is fixture-backed and does not demonstrate live model inference on an unseen document.

Windows alternative, with Python 3.12, uv, Node.js 20+, npm and LibreOffice already installed:

```powershell
$env:AURIC_LLM_PROVIDER = "offline_mock"
.\start_auric.ps1
```

The launcher creates the environment and installs missing project dependencies; allow internet during initial setup. LibreOffice must be available for Excel recalculation and IC-note PDF export. Prebuild and rehearse on the demo machine before going offline; neither first-time installation nor an image build is an offline fallback. Do not add the official pack or confidential baseline configuration to the public repository. Stop the Docker demo with Ctrl+C, then docker compose down if desired.

## Demo Video 4-Minute Shot-by-Shot Script

Record a 1280 x 720 workbench window with readable zoom and a clean desktop. Use the synthetic demos for shared-screen actions; show only approved public Tonbo metrics and the benchmark report. The eight shots below total exactly 04:00, including pauses and clicks.

| Time | Screen and action | Spoken script |
|---|---|---|
| 00:00-00:20 | Title, then default IC Brief and deal/sample switcher. | AURIC is our IPO Committee Review Workbench for AU Small Finance Bank's DCM team. It prepares cited facts, deterministic workings and draft IC notes. Reviewers retain approval and every investment decision. We are The Orchestrators: Dev, Abhay, Ayushi and Saket. |
| 00:20-00:50 | Select BharatOptics; show SYNTHETIC DEMO DATA, then expand Vault and Evidence rails. | This is synthetic demo data. The public demo runs without bank files or model credentials. From a fact, I can inspect its document, physical page, section and excerpt or crop. A source ranking helps review order; it never silently resolves conflicting values. |
| 00:50-01:20 | Open a cited field and Evidence Quality inspector; show a missing field if available. | Evidence Quality combines six deterministic signals. Observed scores span 0.49 to 0.9227; ambiguous bindings are capped at 0.49 and OCR-only lines at 0.74. These are review signals, not correctness probabilities. Missing values stay null, and degraded English or Hindi scans retain crop review. |
| 01:20-01:55 | Show blocked sizing, compare the competing sources, select Jansatta as REVIEWER and show the verdict flip. | The disputed cap blocks sizing. I inspect the Jansatta excerpt and crop, select its Rs 99 cap, and record why. Upper-band market cap moves from Rs 2,040 crore to Rs 1,980 crore, the gate flips from PASS to FAIL, and the ceiling becomes zero. Version one remains in the audit. |
| 01:55-02:25 | Switch to NovaPrecision; open policy and Bid Sizing & CME Headroom. | NovaPrecision is also synthetic demo data. Mainboard and SME use distinct profiles, fourteen and six rules respectively. Bid sizing checks eligibility and lot multiples before headroom. Stop-loss depends on actual acquisition price. A missing input or uncertain clause requires manual review; a policy result is never investment approval. |
| 02:25-02:55 | Open the revised synthetic workbook, tagged note and audit CSV. | The workbook, note, and audit CSV all carry the revised figures and bind the active fact and Lineage to the selected Jansatta source record (page, excerpt, and crop). For the Tonbo reference case, 560 live formulas recalculated with zero LibreOffice errors, and ten configured cells matched the Decimal oracle. |
| 02:55-03:25 | Show multi-IPO report filing table and semantic-gold aggregate. | Across eleven public RHPs and 5,610 pages, strict citation checks passed for 627 of 627 facts, with zero defined red flags. Six-holdout gold gives 39 of 39 emitted values correct and 39 of 44 labels exact, with five abstentions. The FY YYYY-YY fix used holdout feedback, taking the exact count from 36 to 39. |
| 03:25-04:00 | Show supplied CI evidence, seven-criterion scorecard, then human-approval close. | The verified suite reports 275 local tests and all five Ubuntu CI gates green. The reported 89.5 percent time reduction includes estimated 25-minute human review against an assumed four-hour baseline; cold ingest is separate. Caller-selected role headers need bank SSO before a pilot. AURIC keeps the evidence and revision history available for the reviewer. Every investment decision remains human. |

## Evidence notes for the submitter

The copy uses Task Packet P13's Dec 17 verified suite and UI update, eval/EVALUATION_REPORT.md, eval/MULTI_IPO_BENCHMARK_REPORT.md and README.md. The filing table totals 627/627, correcting the packet's provisional 631/631. README's 160 and the historical evaluation's 54 tests are older snapshots. The broader stress corpus, pre-fix gold baseline and current CI state are supplied P13 evidence, not newly run Dell measurements.

Price-band sourcing example: [SEBI-hosted pre-issue advertisement](https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1797222052386.pdf). This supports using the advertisement as evidence; do not claim every RHP legally must omit a price band. No uploaded video URL or submission receipt has been invented.
