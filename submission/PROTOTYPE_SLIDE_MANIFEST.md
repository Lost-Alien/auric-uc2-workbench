# AURIC prototype slide manifest

Prototype deck v2 (glass edition) | 20 December 2026

Copyright (c) Dev Kumar Sharma. Team The Orchestrators.

Twelve 1280 x 720 slides, 16:9 widescreen. Five Obsidian frosted-glass slides (01, 04, 06, 10, 12) alternate with seven Warm Ceramic Ivory slides (02, 03, 05, 07, 08, 09, 11). Zero em dashes, zero confidential bank baselines, zero local Windows paths.

## Slides

### Slide 01: AURIC Flagship Cover

Introduce AURIC (Auditable Unified RHP Ingestion & Compliance), an IPO Committee Review Workbench built by Team The Orchestrators for AU Small Finance Bank's DCM team under AUreka Hackathon 2026 Track UC2. On the Tonbo reference case, reported results are 35/35 public-gold extraction fields, 13/13 gold metrics, 112/112 material source links, and 560 live Excel formulas with zero LibreOffice errors. The core stack has zero AGPL dependencies, 275 passing local pytest tests, and 5/5 green GitHub Actions Ubuntu CI gates. The right frosted-glass blueprint embeds a real 300-DPI Tonbo price-range crop (Rs 665 to Rs 700, page 1), shareholding headroom bar (0.5935% below strict 1.00%), and the synthetic BharatOptics cascade preview. Live demo video: https://youtu.be/9gteyt7HmhE. Repository: https://github.com/Lost-Alien/auric-uc2-workbench. Human approval is required for every output.

### Slide 02: Problem and Forensic Discovery

Explain why a generic "upload RHP to LLM summary" wrapper fails Investment Committee governance. Dense 554-page filings mix Rs millions, lakhs, and crores alongside stub-period losses such as Tonbo's Q1FY27 -Rs 17.737 Cr, which trigger distinct NEG_DENOM and PERIOD_MISMATCH guards. Bilingual scanned notices span English Financial Express and Hindi Jansatta alongside a 13-page scanned Investment Policy. During our Tier-6 sample-working forensic audit, scan_legacy_excel_hygiene flagged 10 broken #REF! cells, an HR appraisal sheet named Sheet3, and unrelated legacy notes; those findings are quarantined so Tier 6 serves strictly as a format reference, never a verified fact source. Seventy percent of the UC2 rubric grades four deterministic pillars: extraction (20%), math (20%), traceability (15%), and policy (15%).

### Slide 03: Seven-Stage Pipeline and Three Strict Planes

Walk through the seven stages: Ingest (SHA-256), Parse and OCR (EN+HI), Cite Fields (300-DPI), Conflict Gate (6-tier), Compute (Decimal DAG), Review (REVIEWER RBAC), and Export Pack (live .xlsx, .docx/.pdf, CSV). The AI plane proposes Pydantic v2 cited extractions and narrative grounded in verified [[fact_id]] tokens, with optional local Qwen3.8-27B fallback strictly on scans scoring below 0.75. The deterministic plane uses pure Python decimal.Decimal on unrounded inputs with zero LLM or network imports, enforced by the engine-purity-check CI AST guard. The human plane enforces REVIEWER-only resolution, override, and sign-off (HTTP 403 for ANALYST and AUDITOR, HTTP 422 for blank rationale). The post-generation numeric prose verifier blocks Word/PDF export with HTTP 409 until a REVIEWER logs rationale for any unverified narrative number.

### Slide 04: Enterprise Architecture and Zero-AGPL Core

Present the stack from Next.js 15 (/ overview and /workbench full app) through FastAPI governance, RapidOCR and pypdfium2 ingestion, pure Python Decimal compute, and SQLite with 8 BEFORE UPDATE/DELETE ABORT triggers protecting originals, revisions, and audit events. Highlight the pluggable LLMProvider confidentiality router: RESTRICTED policy and CME documents default to local GPU inference (Qwen3.8-27B), AWS Bedrock PrivateLink is the proposed bank VPC pilot path, OpenAI/cloud API is restricted to public RHPs, and offline_mock powers deterministic CI and public demos. Core libraries exclude AGPL (pypdfium2 Apache-2/BSD-3, pdfplumber MIT, RapidOCR Apache-2.0, openpyxl and python-docx MIT), audited by license-check in CI. Disclose honestly that local routing alone is not physical air-gapping, caller-selected X-User-Role headers require Bank SSO and trusted roles in a pilot, and open-weight LLM licenses require separate review.

### Slide 05: Bilingual OCR, Source Precedence and Real 300-DPI Crops

Show the six-tier source hierarchy: T1 RHP, T2 exchange/issuer/BRLM (including NSE, Financial Express, and Jansatta), T3 anchor intimation, T4 redacted Investment Policy and CME sheet, T5 timestamped public snapshots (GMP excluded from policy and valuation), and T6 previous notes as format reference only. Precedence guides review order; any material disagreement creates an ExceptionRecord with zero silent overrides. Across 11 genuine public SEBI RHPs (5,610 pages), bookmark-free TOC routing achieved p50 1.28s (p95 1.57s), 14-15 of 15 Schedule VI chapters, and 3.52s median parse time; SHA-256 cached reruns complete in 8.10s. Show both real Tonbo 300-DPI crops side by side: NSE Security Parameters (Rs 665 to Rs 700, Lot 21) and the cap-price line (Rs 700.00). Conclude with all six mandatory exception classes: MISSING_FIELD, CONFLICTING_VALUE, STALE_MARKET_DATA, UNSUPPORTED_CALC, LOW_CONFIDENCE, and POLICY_BREACH.

### Slide 06: Signature Innovation (Synthetic BharatOptics Cascade)

State clearly that BharatOptics is SYNTHETIC DEMO DATA (20 Cr post-issue shares, not the official Tonbo pack). v1 holds the Financial Express EN Rs 102 upper price (M-Cap Rs 2,040 Cr, PASS), with bid sizing blocked due to the open conflict. When an ANALYST attempts to mutate, the API returns HTTP 403. A REVIEWER verifies the Jansatta HI p.1 excerpt and crop, selects Rs 99 via selected_field_id, and records a rationale (HTTP 422 if blank). The deterministic BFS DAG recomputes in 8.9 ms, flips M-Cap to Rs 1,980 Cr (below the Rs 2,000 Cr gate: PASS to FAIL), sets ineligible bid ceiling to Rs 0, flags 7 affected IC sections NEEDS_RE_REVIEW, and preserves 2 untouched sections. Passing selected_field_id binds the active fact, UI Source Inspector, and exported Excel Lineage directly to Jansatta's p.1 crop with zero stale FE citation. Eight SQLite ABORT triggers preserve v1 immutably. Figures 05 and 03 show the live cascade toast and side-by-side v1 to v2 diff.

### Slide 07: Official Tonbo Reference Case

Present the official AU Bank Tonbo Imaging India Limited Mainboard OFS-only reference pack using public metrics only. Figure 01 shows the refreshed three-pane workbench linking the Rs 665 floor price directly to POSTANCHOR_PARAMETERS_TONBO.pdf, physical page 1, NSE Security Parameters, with its 300-DPI bounding-box crop. Key extracted terms: 10 documents, 554-page RHP, Rs 665 to Rs 700 price band, Face Value Rs 2, Lot 21, 100% OFS (zero fresh proceeds). Calculated upper-band metrics on unrounded Decimal inputs: Net Offer Rs 852.09222 Cr (after Rs 0.091 Cr employee discount), Market Cap Rs 4,009.75 Cr, EV Rs 4,087.18 Cr, EV/EBITDA 39.07x, and P/E 78.81x (using unrounded PAT-based EPS). Anchor book: 43 allottees, Rs 255.36091 Cr, 57.72% domestic MF participation across 12 MFs and 25 schemes. Note the FY26 YoY dip and the isolated Q1FY27 -Rs 17.737 Cr stub loss.

### Slide 08: Policy Engine and Lot-Floored Bid Simulator

Compare Mainboard Section vi (Tonbo, 14 rules, Figure 02) and SME Section vii (NovaPrecision SYNTHETIC DEMO DATA, 6 rules, Lot 1,200, Figure 04). On Tonbo, a Rs 595 Cr application at 25x oversubscription yields Rs 23.80 Cr expected allotment, floored to lot 21 at 339,990 shares (Rs 23.7993 Cr actual allotment), giving 0.5935% holding below the strict 1.00% cap (assuming zero existing bank shares). The maximum valid whole-lot allotment strictly under 1% is Rs 40.09719 Cr. An ineligible deal returns a Rs 0 bid ceiling even if headroom remains, and malformed sizing inputs return HTTP 422. Show the four-state verdict model: PASS, FAIL, CONDITIONAL (Section VI stop-loss Rs 665 at Rs 700 acquisition price), and MANUAL_REVIEW (missing input or UNVERIFIED_CLAUSE). NovaPrecision uses a strictly public illustrative Rs 19,500 Cr net worth baseline producing a Rs 292.50 Cr SME 1.5% limit with zero Mainboard substitution.

### Slide 09: Committee Deliverable Pack and Frozen Contracts

Show actual clean-room BharatOptics v2 previews of the generated Excel IPO Working (rendered via headless LibreOffice) and the tagged Draft IC Note PDF. Reference Tonbo workbook metrics: 560 live Excel = formulas, 0 LibreOffice formula errors, and 10/10 configured Python Decimal oracle cells matched; SME workbook: 288 live formulas and 0 errors. Every Draft IC Note separates [EXTRACTED], [CALCULATED], and [AI NARRATIVE] across 10/10 complete sections, carries NEEDS_RE_REVIEW callouts after edits, and enforces the HTTP 409 prose guard. Exceptions.csv retains open and resolved issues with competing candidates and rationale; AuditTrail.csv/json preserves append-only actor, action, before, after, reason, source, timestamp, and version. All modules communicate through five frozen Pydantic v2 contracts serializing Decimal values as exact strings: ExtractedFieldRecord, CalculatedMetricRecord, ComplianceTestRecord, ICNoteSection, and AuditEvent.

### Slide 10: Engineering Differentiators and Evidence Quality

Compare six controls against a chat-only baseline (architectural design comparison, not a competitor benchmark): dual-oracle Decimal plus LibreOffice verification, 8 SQLite ABORT triggers, local GPU restricted-data routing, 300-DPI EN/HI evidence crops, isolated Mainboard/SME YAML profiles, and a zero-AGPL core stack. Introduce 6-signal deterministic Evidence Quality (backend/app/ingestion/confidence.py), which replaces flat parser defaults. Across 11 genuine SEBI RHPs, scores range from 0.49 to 0.9227 (median 0.8896, 8 unique values, 0 flat filings). Ambiguous or unverified bindings are capped at 0.49 (Review Required), and OCR-only lines at 0.74. Emphasize that these are deterministic evidence signals, not calibrated correctness probabilities. Summarize the four enforced live HTTP governance gates: 403 (RBAC mutation block), 409 (unverified prose export block), 422 (blank rationale or invalid sizing), and 200 (REVIEWER v2 commit).

### Slide 11: Measured Benchmarks and Honest Scoping

Walk through the official 7-criteria UC2 scorecard on the Tonbo reference case: extraction 35/35 (100.0%), numerical 13/13 plus 560 live formulas with 0 LibreOffice errors (100.0%), traceability 112/112 (100.0%), policy 12/12 expected clause verdicts including MANUAL_REVIEW (100.0%), completeness 10/10 IC sections plus SME 288 formulas with 0 errors (100.0%), productivity 89.5% estimated time reduction (8.101s cached + 3.745s export + estimated 25.0m review vs assumed 240.0m manual baseline; cold ingest 78.828s disclosed separately), and end-to-end Rs 102 to Rs 99 cascade verification. On the 11-RHP public SEBI corpus (5,610 pages, 5 dev + 6 holdouts, zero issuer branching): 627/627 strict traces (100.00%), 0 crashes (11/11), 0 red flags, and 83.33% median 18-sentinel coverage. A separate 24-filing, 16,209-page stress run recorded 0 crashes (including 15 final prospectuses as negative controls). On independent 6-holdout semantic gold (44 primary-source PDF labels, 5 Mainboard + 1 SME): 39/39 emitted precision (100.00%), 39/44 exact accuracy (88.64%), 5 explicit abstentions, and 0 sign/scale/value/period errors; disclose explicitly that the FY YYYY-YY fix used holdout feedback (pre-fix 36/44 exact, 36/39 emitted precision). Technical verification: 8.9 ms BFS cascade, 275 passing local pytest tests, and 5/5 green Ubuntu CI gates.

### Slide 12: Flagship Web Platform, Pilot Path and Team

Close with the three-stage roadmap alongside a preview of the redesigned Obsidian glass product overview homepage (/) linking directly to /workbench. Dec 20 (shipped): verified prototype with Docker and start_auric.ps1 launchers, 275 passing tests, 5/5 green Ubuntu CI gates, zero ruff/tsc errors, and the 3:44 1440p60 demo video at https://youtu.be/9gteyt7HmhE. Dec 22 (virtual Teams jury): live walkthrough of 300-DPI evidence zoom, Rs 102 to Rs 99 cascade and diff, SME Section vii track, LibreOffice workbook, and 6-holdout gold. Dec 28+ (proposed AU Bank pilot): AWS VPC deployment with ECS, RDS PostgreSQL, KMS, and Bedrock PrivateLink or local GPU, strictly gated on Bank SSO, trusted role assignment, security review, and model-weight license approval. Credit Team The Orchestrators: Dev Kumar Sharma (Team Lead, architecture, UI, integration), Abhay Gupta (TOC router, EN+HI OCR, extraction), Ayushi Sehgal (FastAPI, audit, exports, CI), and Saket Jain (Decimal QA, formula audit, benchmarking). Close on the core mandate: every figure traceable to a 300-DPI crop, 560 formulas verified in LibreOffice, and every investment decision owned by a human.

## Screenshot references

- `prototype_screenshots/00_home_hero_glass.png`
- `prototype_screenshots/tonbo_price_band_crop.png`
- `prototype_screenshots/tonbo_jansatta_cap_crop.png`
- `prototype_screenshots/01_tonbo_3pane_300dpi_crop.png`
- `prototype_screenshots/02_tonbo_policy_bid_simulator.png`
- `prototype_screenshots/03_synthetic_cascade_version_diff.png`
- `prototype_screenshots/04_sme_sec_vii_track.png`
- `prototype_screenshots/05_live_dag_cascade_toast.png`
- `prototype_screenshots/export_xlsx_p1.png`
- `prototype_screenshots/export_note_p1.png`
