# Packet P5 — Prototype Phase 12-Slide Institutional Deck HTML/SVG & Manifest

- **Target Deliverable Location:**
  - `submission/prototype_deck.html` *(on Dell inside `<CLEANROOM_DECK_DIR>\repo\submission\prototype_deck.html` -> retrieved by PC #1)*
  - `submission/PROTOTYPE_SLIDE_MANIFEST.md` *(speaker notes + Dec 14 requirement checklist)*
- **Executor Node:** `Dell` (`<CLEANROOM_WIN10_NODE>`, `<CLEANROOM_DECK_DIR>\repo`, Codex Plus CLI `<CLEANROOM_DECK_DIR>\bin\cli\codex.exe`, `model_reasoning_effort="high"`)
- **Allowed Paths (WRITE ONLY HERE):**
  - `submission/prototype_deck.html`
  - `submission/PROTOTYPE_SLIDE_MANIFEST.md`
- **Forbidden Paths (NEVER EDIT):**
  - Everything outside `submission/prototype_deck.html` and `submission/PROTOTYPE_SLIDE_MANIFEST.md`. Do NOT touch `submission/deck_v4.html`, `backend/`, `frontend/`, `config/`, or `eval/`.

## Objective
Author the complete, institutional-grade **12-slide (16:9, `1280×720px`) Prototype Phase Presentation** (`submission/prototype_deck.html`) plus speaker notes (`submission/PROTOTYPE_SLIDE_MANIFEST.md`) for our Dec 20 submission and Dec 22 AU Bank Virtual Teams Jury Presentation. Reuse the proven **Obsidian Plum (`#10081B`/`#42265E`) + Warm Alabaster Ivory (`#F6F2EB`) + Saffron Amber (`#E5621B`) + Instrument Serif / Plus Jakarta Sans / JetBrains Mono + Zero-Blur SVG Elevation** visual system from `submission/deck_v4.html`!

## Mandatory Requirements (Dec 14 HackerEarth Email + Hostile Audit Rules)
1. **Must Cover All 6 Mandatory Dec 14 Submission Sections:**
   - **(1) Problem Statement & Proposed Solution** (Slides 1–3)
   - **(2) Key Features & Functionalities** (Slides 4, 6, 8)
   - **(3) Technical Architecture & Implementation Approach** (Slide 5 + Slide 7 governance/RBAC/licensing)
   - **(4) Demo Screenshots & Solution Walkthrough** (Slides 9–10 embedding our real captured UI screenshots `prototype_screenshots/01_tonbo_3pane_300dpi_crop.png` through `05_live_dag_cascade_toast.png`!)
   - **(5) Performance Metrics, Results & Overall Impact** (Slide 11 — STRICTLY verified measured metrics from `eval/EVALUATION_REPORT.md`!)
   - **(6) Key Innovations & Differentiators** (woven prominently across Slide 4 LibreOffice Dual-Oracle, Slide 4 Tier-6 Forensic Audit, Slide 6 `₹102->₹99` Cascade, Slide 5 Zero-AGPL Air-Gapped Stack, Slide 12 Dec 22 -> Dec 28 Roadmap!)
2. **ONLY Verified Measured Numbers (`eval/EVALUATION_REPORT.md` — ZERO Invention):**
   - Extraction Accuracy: **`100.0%` (`36/36` mandatory Tonbo fields)** (target >= 95%)
   - Numerical Accuracy: **`100.0%` (`13/13` gold metrics)**, **`560` live Excel `=` formulas** verified in **headless LibreOffice (`0` errors, `0` mismatches against 10 Python `Decimal` oracle cells)**; Tonbo Net Offer **`Rs 852.09222 Cr`** (net of `Rs 0.091 Cr` employee discount), Post-Issue M-Cap **`Rs 4,009.75 Cr`**, EV **`Rs 4,087.18 Cr`**, EV/EBITDA **`39.07x`**, P/E **`78.81x`**, Anchor **`Rs 255.36091 Cr`** (`43` allottees, `57.72%` domestic MF across `12` MFs / `25` schemes), Q1FY27 3M stub loss **`-Rs 17.737 Cr`** caught (`NEG_DENOM` / `PERIOD_MISMATCH`)
   - Source Traceability: **`100.0%` (`112/112` material facts)** with `doc_id`, physical page & 300-DPI crop
   - Policy Compliance: **`100.0%` (`12/12` real AU Bank clauses)** across **Mainboard Sec. vi (`14` rules) + SME Sec. vii (`6` rules) + Stop-Loss Sec. VI + Delegated Authority Sec. V**
   - Output Completeness: **`100.0%` (`10/10` IC sections, prose numeric verified)** + SME Demo Workbook (**`288` live Excel `=` formulas, `0` LibreOffice errors**)
   - Productivity: **`89.5%` time reduction** transparently broken down: **`8.10s` cached ingest (`78.8s` cold) + `3.75s` export + `25.0m` human DCM review** vs `240.0m` manual baseline
   - Verification Suite: **`8.9 ms`** BFS cascade (`v1 -> v2`), **`54` pytest tests passing** (incl. AST zero-LLM guard & 15 fault tests), `ruff` `0` errors, `tsc --noEmit` `0` errors, **`0` browser console/network errors**
   - Tier-6 Forensic Discovery in Official Sample Working: AURIC flagged **10 `#REF!` cells**, **`Sheet3` accidental HR appraisal PII**, and leftover unrelated notes instead of copying Tier 6 blindly!
   - Known Limitations Disclosed Honestly: degraded newsprint OCR (`RapidOCR <0.75` conf) always keeps human crop-verify flag; GMP is strictly non-reliant & excluded from compliance/valuation.
3. **CRITICAL Confidentiality Rule (Public Submission Safety!):**
   - **DO NOT put AU Bank's confidential internal capital, CME, or pipeline figures (`<REDACTED_AU_PAIDUP_CR>`, `<REDACTED_AU_NETWORTH_CR>`, `<REDACTED_AU_CAPFUNDS_CR>`, `<REDACTED_AU_CME_CR>`, `<REDACTED_AU_MB_PIPE_CR>`, `<REDACTED_AU_EQ_PORT_CR>`) ANYWHERE in `prototype_deck.html` or `PROTOTYPE_SLIDE_MANIFEST.md`!**
   - Discuss CME, Net Worth (`15%`/`10%`/`1.5%`), and RBI (`40%`/`20%`) limits purely via percentage thresholds, synthetic demo examples (`BharatOptics Rs 2,040 -> Rs 1,980 Cr` / `NovaPrecision SME lot 1200`), or lot-floored Tonbo metrics (`lot 21`, `339,990 sh`, `0.5935% < 1%`, `max valid allotment Rs 40.09719 Cr`)!
   - Wait: inspect `submission/prototype_screenshots/01..05.png` — embed ONLY clean screenshot `<img src="prototype_screenshots/...">` paths using relative `prototype_screenshots/` so Chromium renders them cleanly on PC #1 (`<img src="prototype_screenshots/01_tonbo_3pane_300dpi_crop.png" ...>` with `object-fit: contain; width: 100%; height: 100%;`). Check each image's real aspect ratio `1440x900` (`16:10` = `1.6:1`) so screenshot boxes use matching `1.6:1` aspect ratio (`e.g. 560x350` or `480x300`) with ZERO distortion or cropping!
4. **Anti-AI-Writing & Layout Rules (`AGENTS.md` §7 Rule 5 & Rule 6):**
   - **ZERO em dashes (`—` / `&mdash;`) anywhere in text, headings, badges, footers, or speaker notes!** Replace with `:`, `-`, `( )`, or `,`.
   - Plain institutional banking English (no "delve", "tapestry", "testament", "game-changer", "seamless", "holistic", "revolutionize").
   - Concise scannable cards (`<= 75` body words per slide outside compact tables), NO overlapping text, NO clipped height inside fixed `720px` `.slide` boxes!
   - Must copy `<defs>` / core CSS tokens from `submission/deck_v4.html` lines 1–650 (or reference exact same CSS classes `.slide.obsidian`, `.slide.light`, `.slide.royal`, `.hdr`, `.body`, `.ftr`, `.sheet`, `.glass-strong`, `.st`, etc.) so Prototype Deck looks unmistakably cohesive with our winning Idea Deck v4!

## Clean 12-Slide Plan
1. **Slide 1 (Obsidian Cover):** *AURIC: IPO Committee Review Workbench* · From Idea to Verified Prototype (live 100% scorecard pills, Team The Orchestrators, Dec 15–20 Prototype Phase)
2. **Slide 2 (Light — Problem & Sample Forensic Discovery):** Why generic PDF chatbots fail DCM + AURIC's forensic Tier-6 catch in sample workings (`10 #REF!`, HR PII leak, `-Rs 17.737 Cr` stub loss)
3. **Slide 3 (Light — Solution & 3 Strict Planes):** 7-Stage Pipeline + Law of Separation (`AI Suggests -> Pure Python Decimal Computes -> Human Decides`) + Post-Gen Numeric Prose Blocker
4. **Slide 4 (Light — Architecture, Zero-AGPL Stack & Security):** Layered SVG architecture (`Next.js 15` / `FastAPI` / `pypdfium2 + RapidOCR + Qwen3.8-27B` / `Decimal + YAML` / `SQLite ABORT triggers`), Zero-AGPL table, Cloud-Egress Air-Gap + RBAC + PII scrubber
5. **Slide 5 (Light — Bilingual OCR, TOC Router & 6-Tier Source Hierarchy):** `0.34s` 554-pg bookmark-free TOC routing + EN/HI broadsheet RapidOCR + 6-Tier conflict gate (never silent auto-pick)
6. **Slide 6 (Obsidian — Signature Innovation: Live 8.9 ms Cascade + Dual-Oracle):** Step-by-step `BharatOptics Rs 102 -> Rs 99` walkthrough with embedded `05_live_dag_cascade_toast.png` + `03_synthetic_cascade_version_diff.png` (`PASS -> FAIL`, `policy_compliance` `NEEDS_RE_REVIEW`, `v1` immutable)
7. **Slide 7 (Light — Official Tonbo Case Walkthrough & Live UI):** Embedded **`01_tonbo_3pane_300dpi_crop.png`** (`1440x900` crisp UI showing 554-pg RHP, 10 documents, 300-DPI FE crop for `Rs 665`, Q1FY27 `-17.737 Cr` stub guard) + key extracted Tonbo outputs (`Rs 852.09222 Cr`, `39.07x EV/EBITDA`, `43` anchors)
8. **Slide 8 (Light — Real AU Bank Policy Engine & Lot-Floored Bid Simulator):** Embedded **`02_tonbo_policy_bid_simulator.png`** (`Rs 595 Cr @ 25x`, `lot 21`, `339,990 sh`, `0.5935% < 1%` cap, `Rs 665` stop-loss) + Mainboard `Sec. vi` (`14` rules) vs SME `Sec. vii` (`6` rules) + embedded **`04_sme_sec_vii_track.png`**!
9. **Slide 9 (Light — Auditable Committee Outputs & Schema Integrity):** The 4 deliverables (`560` live Excel `=` formulas verified by LibreOffice `0` errors + `10`-section tagged IC Note `.docx`/`.pdf` + Exception CSV + Append-Only Audit JSON/CSV) + Human-Only IC Sign-Off
10. **Slide 10 (Light — Why AURIC Beats Generic Wrappers — Competitive Diff):** Concrete 6-row engineering comparison (`Dual-Oracle LibreOffice`, `DB Triggers vs App Checks`, `Air-Gapped Local 27B vs Cloud Leak`, `300-DPI EN/HI Crops`, `Mainboard + SME Dual Profile`, `Zero-AGPL Bank Readiness`)
11. **Slide 11 (Light — Reproducible 7-Criteria Benchmark Scorecard):** Full measured table (`100%` Extraction, `100%` Numerical + `560` LibreOffice `=`, `100%` Traceability, `100%` Policy, `100%` IC Note + `288` SME formulas, `89.5%` Productivity transparent breakdown, `54 pytest` passing) + Honest Limitations box
12. **Slide 12 (Royal Purple Finale — Production Deployment Path & Team):** Local Prototype (`start_auric.ps1`, Docker, 5-Gate CI) -> AU Bank AWS VPC Finale Architecture (`ECS + RDS PostgreSQL + KMS + Bedrock VPC` / local GPU) + Team Roles + Closing Mandate (*"Every figure traceable. Every formula verified in LibreOffice. Every investment decision owned by a human."*)

## Done Gate (Verify inside `<CLEANROOM_DECK_DIR>\repo` before exiting)
1. Assert BOTH `submission/prototype_deck.html` and `submission/PROTOTYPE_SLIDE_MANIFEST.md` exist and contain **ZERO em dashes (`—` or `&mdash;`)** via Python check!
2. Assert **ZERO confidential literals** (`<REDACTED_AU_PAIDUP_CR>`, `<REDACTED_AU_NETWORTH_CR>`, `<REDACTED_AU_CAPFUNDS_CR>`, `<REDACTED_AU_CME_CR>`, `<REDACTED_AU_MB_PIPE_CR>`, `<REDACTED_AU_EQ_PORT_CR>`) appear anywhere in either file!
3. Assert all 12 `<section class="slide ...">` elements and all 5 `<img src="prototype_screenshots/...">` image links exist and match exact filenames in `submission/prototype_screenshots/`!
4. Assert valid output JSON matching `docs/packets/packet_result.schema.json`.
