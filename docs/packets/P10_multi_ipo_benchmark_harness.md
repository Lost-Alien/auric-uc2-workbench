# Packet P10 - Portable 10-20 IPO Multi-Sector Benchmark Harness & Manifest

- **Branch:** `feat/multi-ipo-benchmark-harness`
- **Executor Node:** `Dell` (`<CLEANROOM_WIN10_NODE>`, `<CLEANROOM_DECK_DIR>\repo`, Codex Plus CLI)
- **Allowed Paths (WRITE ONLY HERE):**
  - `eval/run_multi_ipo_benchmark.py` *(new portable 10-20 IPO benchmark CLI)*
  - `eval/sebi_rhp_manifest.example.json` *(curated 16-IPO primary-source public SEBI Mainboard + SME RHP manifest)*
  - `backend/tests/test_multi_ipo_benchmark.py` *(fast CI-safe unit tests for harness aggregation & calibration diagnostics)*
- **Forbidden Paths (NEVER EDIT):**
  - Everything inside `backend/app/`, existing tests in `backend/tests/`, `frontend/`, `config/`, `eval/run_benchmark.py`, `eval/run_generalization_test.py`, `eval/tonbo_gold.json`, `README.md`, `submission/`, `.github/`, `docker-compose.yml`, `AGENTS.md`, `docs/`.

## Objective
Give the team and AU Bank evaluators a **one-command, reproducible 10-20 IPO Multi-Sector Benchmark Harness** (`eval/run_multi_ipo_benchmark.py`) so anyone can point AURIC at a folder of 10-20 real public SEBI Mainboard & SME RHPs (or fetch them via the curated public manifest) and immediately get an honest, brutal multi-IPO engineering scorecard — with ZERO fake flat-98% metrics and ZERO overfitting!

## Required Deliverables

### 1. Curated 16-IPO Public Primary-Source Manifest (`eval/sebi_rhp_manifest.example.json`)
Create a clean JSON manifest documenting **16 diverse real public Indian IPO RHPs** (12 Mainboard + 4 SME, split cleanly into `split: "dev"` [8 issuers] and `split: "holdout"` [8 issuers], strictly public SEBI / NSE / BSE / issuer URLs, zero confidential data!):
- **Dev (8):** Atomberg Technologies (`https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1796617177892.pdf`), Veritas Finance (`https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1796963161800.pdf`), Hyundai Motor India (`https://www.sebi.gov.in/filings/public-issues/oct-2024/hyundai-motor-india-limited-rhp_87531.html`), Swiggy (`https://www.sebi.gov.in/filings/public-issues/oct-2024/swiggy-limited-rhp_88045.html`), Bajaj Housing Finance (`https://www.sebi.gov.in/filings/public-issues/aug-2024/bajaj-housing-finance-limited-rhp_86381.html`), Senores Pharmaceuticals (`https://www.sebi.gov.in/filings/public-issues/dec-2024/senores-pharmaceuticals-limited-rhp_89951.html`), SAR Televenture SME (`https://nsearchives.nseindia.com/emerge/corporates/content/SAR_Televenture_RHP.pdf`), Ganesh Green Bharat SME (`https://ganeshgreen.com/media/ewdikqym/rhp.pdf`).
- **Holdout (8):** Concord Biotech (`https://www.sebi.gov.in/filings/public-issues/jul-2023/concord-biotech-limited-rhp_74629.html`), NTPC Green Energy (`https://www.sebi.gov.in/filings/public-issues/nov-2024/ntpc-green-energy-limited-rhp_88431.html`), Tata Technologies (`https://www.sebi.gov.in/filings/public-issues/nov-2023/tata-technologies-limited-rhp_79133.html`), Turtlemint Fintech (`https://www.sebi.gov.in/filings/public-issues/jun-2026/turtlemint-fintech-solutions-limited-rhp_102389.html`), Encube Ethicals RHP (`https://www.sebi.gov.in/filings/public-issues/nov-2026/encube-ethicals-limited-rhp_103861.html`), Swara Baby Products RHP (`https://www.sebi.gov.in/filings/public-issues/nov-2026/swara-baby-products-limited-rhp_103317.html`), Baweja Studios SME (`https://www.bawejastudios.com/uploads/1705651538.pdf`), Three M Paper Boards SME (`https://www.bseindia.com/corporates/download/385518/SME_IPO%20Open/RHP%20THREE%20M%20PAPER%20-%20FINAL_20240706192031.pdf`).
- Each entry includes: `slug`, `issuer`, `segment` (`MAINBOARD` | `SME`), `sector`, `split` (`dev` | `holdout`), `filing_type` (`RHP`), `source_url`, `filename`.

### 2. Multi-IPO Benchmark CLI (`eval/run_multi_ipo_benchmark.py`)
Write a clean, zero-AGPL Python 3.12 CLI script that runs AURIC end-to-end across a directory of PDFs (`--corpus-dir <dir>`):
- CLI flags:
  - `--corpus-dir <path>` (required unless `--print-manifest-summary`): scans all `*.pdf` files (and optional `manifest.json` metadata in `--corpus-dir`).
  - `--json-out <path>` and `--md-out <path>` (optional report outputs; default prints compact summary table to stdout).
  - `--max-filings <int>` (optional cap for quick spot checks).
  - `--enable-crops` (default `False` for fast text/table benchmark; when `False`, patches crop PNG rendering out cleanly like `run_generalization_test.py` without breaking traceability).
- For EACH PDF in `--corpus-dir`, cleanly run:
  1. Cover filing-type classification (`RHP` vs `PROSPECTUS` vs `DRHP` vs `UNKNOWN` by inspecting physical pages 1-3 via `pypdfium2` — separating true RHPs from Final Prospectuses cleanly in the summary!).
  2. `build_rhp_chapter_index` latency + chapters routed (`X/14`).
  3. `parse_rhp` latency + extracted field count + **18-key sentinel coverage checklist** (`issuer_name`, `cin`, `registered_office`, `promoters`, `face_value`, `offer_structure`, `fresh_issue_cr`, `ofs_shares`, `issue_open_date`, `issue_close_date`, `pre_issue_shares`, `objects_of_issue`, `revenue_fy26`/`latest_fy`, `pat_fy26`/`latest_fy`, `net_worth_fy26`/`latest_fy`, `total_debt_fy26`, `cash_equivalents_fy26`, `diluted_eps_fy26`) + **automatic red-flag anomaly detectors**:
     - `FLAT_CONFIDENCE_COLLAPSE`: flags if `>= 80%` of non-null fields share the exact same confidence value (e.g. legacy hardcoded `0.98`!).
     - `OFS_DISCLAIMER_IN_MIXED_OBJECTS`: flags if `offer_structure == "MIXED_FRESH_AND_OFS"` and `objects_of_issue` starts with `"Our Company will not receive any proceeds from the Offer for Sale"`.
     - `REGISTER_OFFICE_CONTACT_LEAK`: flags if `registered_office` contains `"Contact Person"`.
     - `EXCERPT_MISMATCH`: strict `verify_bundle_traceability(bundle, page_texts=...)` against actual PDF pages (`min_ratio=0.80`) + exact numeric token presence check on cited page!
     - `INVALID_CALENDAR_DATE`: validates every `unit == "DATE"` field via `datetime.fromisoformat(...)`.
  4. Deterministic engine smoke run (`reconcile_fields` + `compute_metrics`) verifying zero unhandled crashes.
- Aggregate summary metrics across the corpus (separating `RHP` vs `PROSPECTUS` strata cleanly!):
  - Total filings evaluated, total pages, median/p95 TOC & parse latency, median sentinel coverage %, strict excerpt traceability %, **Confidence Spread Report** (`min`, `median`, `max`, `unique_confidence_values`, `flat_collapse_filings`), total automated red-flag anomalies by category, and zero-crash rate.
- Pure functions (`classify_cover_filing_type`, `detect_field_anomalies`, `summarize_confidence_distribution`, `aggregate_corpus_results`, `render_markdown_report`) cleanly separated for deterministic unit testing!
- **ZERO em dashes (`\u2014`)**, **ZERO confidential literals**, **ZERO AGPL imports**!

### 3. Fast CI-Safe Unit Tests (`backend/tests/test_multi_ipo_benchmark.py`)
Write focused pure-Python pytest unit tests covering:
- `classify_cover_filing_type` distinguishes `RED HERRING PROSPECTUS` (`RHP`), `DRAFT RED HERRING PROSPECTUS` (`DRHP`), and `PROSPECTUS` (`PROSPECTUS`).
- `summarize_confidence_distribution` catches flat `0.98` collapse (`flat_collapse=True`) and passes differentiated evidence-quality scores (`flat_collapse=False`).
- `detect_field_anomalies` catches OFS-disclaimer pollution in `MIXED_FRESH_AND_OFS`, `Contact Person:` leak in `registered_office`, and invalid dates (`2026-02-31`).
- `eval/sebi_rhp_manifest.example.json` validates cleanly: 16 entries, 8 `dev` + 8 `holdout`, 12 `MAINBOARD` + 4 `SME`, unique slugs, valid `https://` URLs.
- `render_markdown_report` produces clean Markdown with zero em dashes (`\u2014`).

## Done Gate (Run via Python inside `<CLEANROOM_DECK_DIR>\repo` before exiting)
1. Validate JSON syntax of `eval/sebi_rhp_manifest.example.json` and `py_compile` of `eval/run_multi_ipo_benchmark.py` and `backend/tests/test_multi_ipo_benchmark.py`.
2. Assert ZERO em dashes (`\u2014`), ZERO confidential baseline hashes, ZERO AGPL tokens (`pymupdf`/`fitz`).
3. Run the pure-Python unit assertions directly via Python (even if `pytest` isn't installed on Dell, execute every test function cleanly via a runner script in `<CLEANROOM_DECK_DIR>\tmp` and report exact counts!).
4. Output valid JSON matching `docs/packets/packet_result.schema.json` to `-o`.
