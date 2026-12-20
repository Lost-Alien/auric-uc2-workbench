# HackerEarth prototype submission copy

Prepared 20 December 2026. Paste each field cleanly into HackerEarth's Prototype Phase form (use the HTML structure in TinyMCE editors so judges see crisp scannable headings and bullets instead of dense prose walls).

## Title

AURIC: IPO Committee Review Workbench

## Theme

AI-Powered IPO Note and Investment Working Automation

## Short Tagline

Cited IPO facts, Decimal workings and versioned IC notes with human approval.

## Video URL

https://youtu.be/9gteyt7HmhE

## Repository URL

https://github.com/Lost-Alien/auric-uc2-workbench

## Description

### Executive Overview
AURIC (Auditable Unified RHP Ingestion and Compliance) is an IPO Committee Review Workbench built for AU Small Finance Bank's DCM team by **Team The Orchestrators** (AUreka Hackathon 2026, Track UC2). Instead of relying on chat summaries that hide rounding drift and stale assumptions, AURIC separates three strict planes:

- **AI Plane (Suggests):** Proposes structured field extractions with physical page, section, and verbatim excerpt/crop citations, and drafts IC narrative grounded solely in verified fact IDs.
- **Deterministic Plane (Computes):** Runs pure Python `decimal.Decimal` calculations, unit conversions, conflict checks, and Mainboard/SME YAML policy rules on unrounded inputs (rounding is display-only). CI AST verification enforces zero LLM or HTTP imports inside `backend/app/engine/`.
- **Human Plane (Decides):** Reviewers resolve every source disagreement with a written rationale, mint immutable revisions (`v1 -> v2`), and approve outputs. Source precedence guides review order only; missing mandatory fields stay `null` with an exception, and uncertain clauses remain `UNVERIFIED_CLAUSE` (`MANUAL_REVIEW`). AURIC never makes or executes an investment decision.

### Live 3:44 Demo Highlights (`https://youtu.be/9gteyt7HmhE`)
- **Flagship Product Overview (`/`):** Dark Obsidian institutional overview with real bilingual EN + HI 300-DPI evidence crop previews, interactive BharatOptics cascade, and live `ANALYST` HTTP 403 RBAC gate.
- **Committee Workbench (`/workbench`):** Default **IC Brief** showing blocker, mandatory-field, and citation counts upfront; **Policy & Bid** placing failed/conditional verdicts ahead of the lot-floored simulator; and **Source Evidence** opening physical PDF pages with 300-DPI bounding-box crops on click.
- **Real Forensic Hygiene:** Our Tier-6 sample-working audit flagged `10` `#REF!` cells, an HR appraisal sheet (`Sheet3`), and unrelated legacy notes; `scan_legacy_excel_hygiene` quarantines them so legacy files serve strictly as format references.

### Signature Innovation: Reactive Dependency Cascade & Winning-Source Binding
In the synthetic **BharatOptics** case (`SYNTHETIC DEMO DATA`, 20 Cr shares), a disputed upper offer price (`Financial Express EN` Rs 102 vs `Jansatta HI` Rs 99) blocks bid sizing:

- A `REVIEWER` inspects both excerpts and crops, selects `Jansatta` Rs 99 via `selected_field_id`, and logs a written rationale (`ANALYST` and `AUDITOR` mutations return **HTTP 403**; blank rationale or malformed sizing inputs return **HTTP 422**).
- The deterministic BFS DAG recomputes in **8.9 ms**, moves post-issue market cap from **Rs 2,040 Cr to Rs 1,980 Cr** (below the Rs 2,000 Cr gate: **PASS -> FAIL**), locks the ineligible bid ceiling to **Rs 0**, flags **7** affected IC sections `NEEDS_RE_REVIEW`, and preserves **2** untouched sections.
- Binding via `selected_field_id` carries `Jansatta`'s exact page, excerpt, crop, and OCR metadata straight into the active fact, UI Source Inspector, and exported Excel `Lineage` tab (zero stale citations). Eight SQLite `BEFORE UPDATE` / `BEFORE DELETE ABORT` triggers preserve `v1` immutably.

### Verified Benchmark Evidence (Strictly Scoped)
- **Tonbo Official Reference Case (AU Bank Mainboard OFS-only pack):** `100.0%` extraction (`35/35` public-gold fields), `100.0%` numerical (`13/13` gold metrics), `100.0%` traceability (`112/112` material source links), `100.0%` policy verdict accuracy (`12/12` expected clause verdicts incl. `MANUAL_REVIEW`), and `100.0%` completeness (`10/10` IC sections). Workbook proof: **560 live Excel `=` formulas**, **0 LibreOffice errors**, and **10/10** configured Decimal oracle cells matched (`288` SME formulas, `0` errors). Policy profiles isolate **14 Mainboard Section vi** rules and **6 SME Section vii** rules alongside Section VI Stop-Loss and Section V Delegated Authority.
- **11-RHP Public SEBI Generalisation (`5,610` pages, 5 dev + 6 holdouts, zero issuer branching):** `100.00%` strict excerpt and signed numeric token traceability (**`627/627`** non-null facts), **`0` crashes (`11/11`)**, **`0` red flags** across 5 anomaly categories, and `83.33%` median 18-sentinel coverage (`88.89%` dev / `77.78%` holdout). A separate **24-filing, 16,209-page** stress evaluation recorded zero crashes (including 15 final prospectuses as negative controls). Citation validity and coverage do not establish semantic accuracy.
- **6-Holdout Semantic Gold (`44` primary-source PDF labels, 5 Mainboard + 1 SME):** **`100.00%` (`39/39`) emitted precision** and **`88.64%` (`39/44`) exact accuracy**, with `5` explicit missing abstentions and **`0` sign, unit-scale, value, or wrong-period errors**. Disclosure: the `FY YYYY-YY` fix used holdout feedback (pre-fix: `36/44` exact / `81.82%`, `36/39` emitted precision / `92.31%`).
- **6-Signal Deterministic Evidence Quality:** Scores across 11 RHPs span **`0.49` to `0.9227`** (median `0.8896`, `8` unique values, `0` flat filings). Ambiguous/unverified bindings cap at `0.49` (Review Required) and OCR-only lines at `0.74`. These are deterministic evidence signals, not calibrated correctness probabilities.
- **Productivity Estimate:** **`89.5%` estimated time reduction** using `8.101s` cached rerun, `3.745s` export, and estimated `25.0m` human review against an assumed `240.0m` manual baseline (cold ingest disclosed separately at `78.828s`). This is an assumption-based estimate, not a timed banker study.

### Architecture, Deliverable Pack & CI Quality
- **Deliverables:** Live-formula Excel IPO Working (`.xlsx`), tagged Word/PDF Draft IC Note (`.docx` / `.pdf`, separated as `[EXTRACTED]`, `[CALCULATED]`, and `[AI NARRATIVE]`), Exception Report (`.csv`), and append-only Audit Trail (`.csv` / `.json`). Unacknowledged unverified numeric prose blocks Word/PDF export with **HTTP 409** until `REVIEWER` override with rationale.
- **Engineering Verification:** **`275` local pytest tests passing** (`271` clean-room CI, `3` official-pack, `1` unseen public Veritas RHP), `ruff` and `tsc --noEmit` `0` errors, passing Next.js 15 production build, and **`5/5` green GitHub Actions Ubuntu CI gates** (`backend-lint-test`, `frontend-check`, `privacy-guard`, `engine-purity-check`, `license-check`).
- **Zero-AGPL Core & Local Routing:** Core dependencies exclude AGPL (`pypdfium2`, `pdfplumber`, `RapidOCR` EN+HI, `openpyxl`, `python-docx`, `FastAPI`, `Next.js`, `SQLite`); restricted documents route locally (`Qwen3.8-27B` / `offline_mock`), and model-weight licenses require separate review before bank deployment.

### Team The Orchestrators & Pilot Disclosures
- **Dev Kumar Sharma** (Team Lead: architecture, contracts, flagship UI, orchestration)
- **Abhay Gupta** (Ingestion, 554-pg TOC routing, bilingual EN+HI OCR, extraction)
- **Ayushi Sehgal** (FastAPI RBAC, SQLite triggers, live exports, GitHub Actions CI)
- **Saket Jain** (Decimal engine QA, Excel formula audit, multi-IPO benchmarking)
- **Honest Prototype Disclosures:** Public demos (`BharatOptics`, `NovaPrecision`) are labelled `SYNTHETIC DEMO DATA` with public illustrative baselines (`Rs 19,500 Cr` illustrative net worth); zero confidential AU Bank files or limits exist in the public repo. GMP never drives valuation or compliance. Caller-selected `X-User-Role` headers are a prototype control; production deployment inside AU Bank's proposed AWS VPC (ECS, RDS PostgreSQL, KMS, Bedrock PrivateLink or local GPU) requires Bank SSO, trusted role assignment, security review, and formal approval.

## Instructions to Run

Use a full public repository clone (no official AU Bank pack or model credentials required for synthetic demos).

### Option 1: Docker Compose (Recommended)
```sh
git clone https://github.com/Lost-Alien/auric-uc2-workbench.git
cd auric-uc2-workbench
docker compose up --build
```
- **Product Overview (Interactive Cascade & RBAC):** `http://localhost:3000`
- **Full IPO Committee Review Workbench:** `http://localhost:3000/workbench`
- **FastAPI OpenAPI Docs:** `http://localhost:8000/docs`

Compose defaults to `offline_mock` (fixture-backed; does not demonstrate live inference on unseen documents) and serves **Synthetic Cascade (BharatOptics)** and **SME (NovaPrecision)**, both labelled `SYNTHETIC DEMO DATA`. Stop with `Ctrl+C`, then `docker compose down`.

### Option 2: Windows Local Launcher
Prerequisite: Python 3.12, `uv`, Node.js 20+, `npm`, and LibreOffice (required for Excel formula recalculation and Draft IC Note PDF export).
```powershell
$env:AURIC_LLM_PROVIDER = "offline_mock"
.\start_auric.ps1
```
Allow internet access during initial setup for dependencies; prebuild before presenting offline. Never add official organiser packs or confidential baseline files to the public repository.
