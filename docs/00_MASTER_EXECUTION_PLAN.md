# 00 · Master Execution Plan — Team The Orchestrators (AUreka UC2)

> **Objective:** Clear Idea Phase shortlisting (out of **1,247 teams**) on **9 Dec 2026**, build a benchmark-proven, bank-grade UC2 prototype by **20 Dec 2026**, and win the **Grand Finale** (₹5L + PPI + PoC) in Jaipur on **28 Dec 2026**.

---

## 1. Strategic Ruling: PPT First — Yes, With a Strict Timebox

**Should we build the PPT first? YES — strictly.**
- Eliminated on Dec 9 = Prototype Phase doesn't exist.
- Over-engineering multi-machine daemons or full PDF parsers *before* the PPT is ready is the #1 hackathon failure mode.
- **Our 48-Hour Split (70 / 30 Rule):**
  - **70% Priority — Submission Package (ships first):** Master docs -> crisp, institutional-grade **12-slide PDF deck** (plus editable `.pptx`) + structured rich-text **HackerEarth `Description`**.
  - **30% Priority — Vertical-Slice Proof (timeboxed 4–6h on Dec 8):** A tiny, *real*, deterministic end-to-end demo (`₹102 -> ₹99` offer-price cascade, click-to-cite bbox viewer, live `=` Excel `.xlsx`, tagged Word `.docx`, immutable audit log on **clearly labeled synthetic data**) strictly to put **authentic working screenshots** (and an optional hosted demo / 90s clip) inside the deck. **If time compresses, ship the deck with crisp vector diagrams — never miss the buffer deadline.**

---

## 2. Why We Can Win UC2 (Competitive Edge Matrix)

| Typical Competing Team (95% of field) | **The Orchestrators (Our Edge)** |
|---|---|
| Generic *"upload RHP -> ChatGPT summary"* wrapper | **Auditable IC Review Workbench**: strict separation of AI extraction, pure-Python `Decimal` compute, and human sign-off |
| Floats & LLM arithmetic (breaks on rounding) | **Unrounded `Decimal` DAG** + live `=` **Excel formulas** (100% deterministic accuracy) |
| Silent auto-pick when documents disagree | **6-tier source hierarchy** + mandatory **`ExceptionRecord`** blocking silent resolution |
| Ignores scanned Hindi ads (*Jansatta*) | **Bilingual English + Devanagari Hindi OCR** (`PaddleOCR` + VLM fallback) + **cross-lingual conflict detection** |
| Misses Tonbo's 100% OFS structure | Handles **100% OFS**, Fresh+OFS, dual price-band valuation (`₹665` & `₹700`), and **FY26 profitable-but-declining** nuance |
| Static pass/fail table | **4-state policy engine** (`pass / fail / conditional / manual_review`) + `5% stop-loss` as **conditional covenant** + **live Bid Headroom slider** |
| Uses AGPL `PyMuPDF` or copies unlicensed repos | **Zero-AGPL commercial-safe stack** (MIT / Apache-2.0 / BSD) ready for AU Bank PoC/incubation |
| One-shot text export | **Reactive Dependency-Cascade Graph**: edit `₹102 -> ₹99` and watch market cap (`₹2,040 -> ₹1,980 Cr`), policy (`PASS -> FAIL`), Excel cells, and IC note sections auto-flag `Needs Re-Review` |

---

## 3. Team Roster, Devices & Real-World Schedule

| Person / Node | Core Strengths | Devices & AI Fleet | Real Availability | Primary Ownership |
|---|---|---|---|---|
| **Antigravity (Leader)** | Architecture, specs, verification, PR review, deck engineering, risk control | Runs on **PC #1** (`i9-14900K`, 32GB RAM, **RTX 5070 Ti**) | Always on via Dev | Master contracts, Task Packets, diff review, integration, benchmark audit, PPT generation |
| **Dev Kumar Sharma** *(Lead / Operator)* | Next.js/React/TS, FastAPI, AWS EC2, Gemini Vision, ML, Hackathon Lead | **PC #1** (Antigravity + Codex CLI) + **Laptop #2** (Antigravity Jio Pro + Codex Plus) | Post-MST, active daily | Orchestration operator, Frontend Review UI, vertical slice, cloud/local deployment, final pitch |
| **Abhay Gupta** (`@contact2abhaygupta`) | Python, ML, data pipelines, SQL, RAG, full-stack, cloud | Own device + Codex Plus | **CDAC daytime; free nights** (~8:30 PM–2 AM IST) | Ingestion, TOC 21-chapter splitter, Docling + EN/HI OCR, structured extraction pipeline |
| **Ayushi Sehgal** (`@sehgalayushi488`) | FastAPI, DevOps, GitHub Actions, SQL/DB, ML | Own device + Codex Plus | Free evenings + flexible | **Idea PPT collaboration**, FastAPI API layer, SQLite schema/migrations, CI/CD, Word/Excel export integration |
| **Saket Jain** (`@jsaket287`) | **Mechatronics** (systems engineering, deterministic control/state machines, rigorous QA/fault testing) | **Separate Laptop** (Antigravity + Codex Plus) | **Exam on 8 Dec** -> free from 8 Dec evening onward | **Deterministic Calculation & Policy Rule QA**, YAML rule tables, boundary/fault-injection test suites (`pytest`), Excel formula verification, gold-label benchmark grading & timing study |

> **Why Saket's Mechatronics background is a weapon (not a weakness):** In banking compliance, 70% of UC2's score is **deterministic verification** — state machines, edge-case fault injection, unit propagation, and tolerance testing. Pairing Saket's systems discipline with Codex Plus + Antigravity turns him into our **Deterministic Engine & Verification Lead**!

### Communication Cadence (Async-First)
- **No daytime blocking meetings** (respects Abhay's CDAC schedule & exams).
- **Daily 15-min Async Check-in:** WhatsApp update by 9:00 PM IST (`Done / Next / Blocker`).
- **One optional 15-min Night Sync:** 9:30 PM IST on Google Meet when merging major waves.
- **Single Source of Truth:** GitHub repository (`main` + feature branches + `docs/packets/`), never scattered WhatsApp snippets.

---

## 4. Phase A — 48-Hour Idea Phase Sprint (`7 Dec 23:45 -> 9 Dec 23:59 IST`)

**Hard Buffer Target:** Submit complete draft **9 Dec by 6:00 PM IST** (6-hour safety buffer before 11:59 PM IST close).

| Window (IST) | Milestone | Owner(s) | Exit Artifact |
|---|---|---|---|
| **7 Dec, 23:45 – 8 Dec, 01:30** | Freeze master planning docs (`AGENTS.md`, `00`–`06`), send Ayushi updated deck blueprint, confirm team brand/title | Antigravity + Dev + Ayushi | All `.md` blueprints done; Ayushi aligned |
| **8 Dec, Morning – 14:00** | Generate high-craft **12-slide Idea Deck** (vector HTML->PDF + editable `.pptx` + custom SVG diagrams: pipeline, source pyramid, architecture, cascade DAG, UI wireframe) | Antigravity + Dev + Ayushi | `submission/AUreka_UC2_Deck_v1.pdf` + `.pptx` |
| **8 Dec, 14:00 – 20:00** | *(Timeboxed 6h)* Initialize GitHub repo (`Lost-Alien`), build **minimal synthetic vertical slice** (`₹102 -> ₹99` cascade backend + React review screen + real `.xlsx`/`.docx` generator) -> capture 3–4 real crisp screenshots | Dev (PC #1 + Laptop #2 Codex) + Antigravity | Real UI / Excel / Word / Audit screenshots |
| **8 Dec, 20:00 – 23:30** | Saket returns post-exam; Abhay joins night shift. **Team review of Deck v1**, replace wireframe mockups with **real vertical-slice screenshots**, polish HackerEarth `Title` + rich-text `Description` | All 4 + Antigravity | `submission/AUreka_UC2_Deck_v2.pdf` (<15 MB) |
| **9 Dec, 10:00 – 16:00** | QA audit of every single slide (visual check of all 12 rendered pages, arithmetic check, zero unverified claims, zero typos, zero AGPL mentions, clean links). Optional 90s screen-recording walkthrough link in `Description` | Saket + Ayushi + Dev + Antigravity | `AUreka_UC2_Deck_FINAL.pdf` |
| **9 Dec, 16:00 – 18:00** | Upload to HackerEarth (`Save as Draft` -> verify PDF preview & Theme selection -> **`Submit`**). Confirm team roster (4/4 locked) | Dev (Team Leader) | Submitted confirmation screenshot |
| **9 Dec, 18:00 – 23:59** | Reserve buffer only (emergency polish if needed). **Prepare Prototype Phase Tailscale/SSH + worktrees** | Dev | Multi-device swarm tested & ready |

---

## 5. Phase B — 11-Day Prototype Phase Sprint (`10 Dec 18:00 -> 20 Dec 23:59 IST`)

*(Hard buffer target: Submit **20 Dec by 6:00 PM IST**.)*

### Wave 1 — Foundation & Official Pack Ingestion (`10 Dec – 12 Dec`)
- **10 Dec 18:00:** Download official UC2 input pack immediately. Read *Detailed Problem Statement*, *Detailed Data Document*, and *Read Me* (check restrictions & licensing on Rating Rationale / web scraping!).
- Store organiser files in `data/official_pack/` (**gitignored** — never push confidential bank files to GitHub!).
- Compute SHA-256 of every pack file. Inspect exact column layout of **Sample IPO Working (Excel)**, section layout of **Sample IC Note (Word)**, and exact clauses of the **13-page scanned Investment Policy**.
- Freeze updated `backend/app/contracts/schemas.py` and `config/policy_rules.au_v1.yaml` with **real clause IDs**.
- Dispatch **4 parallel Codex worktrees** (Lane 1 Ingestion, Lane 2 Extraction, Lane 3 Calc/Policy, Lane 4 Exports/UI).

### Wave 2 — End-to-End Integration on Tonbo Imaging (`13 Dec – 15 Dec`)
- Parse 554-page Tonbo RHP using TOC chapter router + `pdfplumber` / `Docling`.
- Run **English + Devanagari Hindi OCR** on 13-page policy + *Financial Express* & *Jansatta* (12-Oct-2026) ads; verify cross-lingual consistency.
- Load Anchor Intimation Letter, NSE Issue Info, Post-anchor parameters, Rating Rationale (respecting license rule), and 30-Sep-2026 Capital Market Exposure summary.
- Generate full **live-formula Excel IPO Working** matching sample structure + **Word/PDF Draft IC Note** with `[EXTRACTED]` / `[CALCULATED]` / `[AI NARRATIVE]` tags + **Exception Report** + **Audit Trail CSV/JSON**.
- Wire **Next.js Review Workbench**: split-pane table/IC note ↔ PDF page-crop bounding-box viewer, conflict resolution modal, live Proposed Bid headroom slider, version diff (`v1` vs `v2`), one-click regeneration.
- Add **SME IPO profile test** (synthetic or sample NSE Emerge structure) proving Task 5 reusability!

### Wave 3 — Gold Benchmark, Hardening & Demo (`16 Dec – 20 Dec`)
- **16–17 Dec:** Create gold-labeled ground-truth JSON for mandatory Tonbo fields, formula expectations, and boundary policy tests. Run automated `eval/run_benchmark.py`. Fix every single extraction error until **≥95% mandatory-field accuracy**, **100% formula accuracy**, **100% citation linkage**, **≥90% note completeness**.
- **18 Dec:** Run timed **first-draft prep study** (manual baseline vs workbench) to document honest **≥60% time reduction**. Stress-test edge cases: missing field, Hindi-vs-English price conflict, stale snapshot, div-by-zero, negative denominator, role-based masking, non-overwrite regeneration.
- **19 Dec:** Record crisp **2.5-min demo video** (cold upload/view -> Hindi OCR + citation crop -> conflict resolution -> `₹102->₹99` / dual-band cascade -> live bid headroom slider -> exported Excel live `=` formulas + Word IC note + audit CSV + benchmark scores). Deploy demo / verify one-command Docker + local run.
- **20 Dec (by 6:00 PM IST):** Final code freeze, README polish, verify clean Git history (`Lost-Alien`), submit Prototype Phase!

### Grand Finale Prep (`21 Dec – 28 Dec`, Jaipur)
- Prepare offline-resilient laptop demo (cached embeddings + local RTX GPU / fallback snapshots so venue Wi-Fi cannot kill live jury testing!).
- Practice live hidden-document / hidden-correction Q&A (FAQ #12: *"live testing, prototype demos, pitching, jury Q&A"*).

---

## 6. Risk Register & Strict Mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **Eliminated in Idea Phase (1,247 teams)** | Medium | Fatal | Ship PPT first with institutional design + 8 hidden UC2 traps + real vertical-slice screenshots + rich-text table in `Description` |
| **Over-engineering multi-device automation before Dec 9** | High | High | Freeze multi-machine SSH setup until *after* Idea Deck is drafted; use simple Git branches for Wave 0 |
| **Official UC2 pack has unexpected template/clause rules** | High | Medium | Everything rule-driven via versioned YAML + Jinja/Excel mapping configs; zero hardcoded clause numbers |
| **554-page RHP parsing too slow live** | Medium | High | TOC-first chapter targeting (only extract ~45–60 high-value financial/issue/risk pages deeply; index full 554 pages lazily) + checksum caching |
| **Degraded Hindi newsprint scan (`Jansatta`)** | High | Medium | 2-tier OCR: `PaddleOCR` (`hi`, 300 DPI + deskew/denoise) -> auto-route lines with confidence `<0.75` to multimodal VLM + flag uncertain cells with raw image crop in UI |
| **No API credits / Wi-Fi drop during demo** | Medium | High | Pluggable `LLMProvider`: Local open-weight model on RTX 5070 Ti + cached extraction snapshot + OpenAI/Bedrock option |
| **Git merge conflicts across 4 Codex agents** | Medium | High | Strict directory ownership per branch + frozen `contracts/schemas.py` owned solely by Orchestrator |
| **Unlicensed / confidential files committed publicly** | Low | Fatal | **Private GitHub repo** during build, strict `.gitignore` for `data/official_pack/`, `*.env`, WhatsApp exports |
