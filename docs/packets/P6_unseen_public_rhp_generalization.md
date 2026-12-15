# Packet P6 - Unseen Real Public SEBI Mainboard RHP Generalization Stress Test

- **Branch:** `feat/unseen-rhp-generalization`
- **Executor Node:** `Saket` (`<CLEANROOM_WIN11_NODE>`, `<CLEANROOM_WORKER_DIR>\repo`, Codex Plus CLI, Python 3.12 venv)
- **Allowed Paths (WRITE ONLY HERE):**
  - `backend/app/ingestion/toc_router.py`
  - `backend/app/ingestion/pack_parsers.py`
  - `eval/run_generalization_test.py` *(new standalone unseen-RHP benchmark CLI)*
  - `eval/GENERALIZATION_REPORT.md` *(honest before/after measured report)*
  - `backend/tests/test_generalization.py` *(new deterministic synthetic + optional-PDF regression suite)*
- **Forbidden Paths (NEVER EDIT):**
  - `backend/app/contracts/`, `backend/app/engine/`, `backend/app/exports/`, `backend/app/api/`, `backend/app/extraction/`, `backend/app/ingestion/traceability.py`, `backend/app/ingestion/ocr_cropper.py`, `backend/app/storage/`, `backend/app/llm/`, existing files in `backend/tests/`, `frontend/`, `config/`, `README.md`, `submission/`, `.github/`, `docker-compose.yml`, `AGENTS.md`, `docs/`.

## Objective
Prove empirically that AURIC's RHP ingestion pipeline generalizes to a **real, completely unseen Indian Mainboard SEBI Red Herring Prospectus** from a different sector and offer structure — **Veritas Finance Limited RHP (December 2026 public SEBI filing, NBFC / Financial Services)** — without overfitting to Tonbo Imaging!
1. Run our existing `build_rhp_chapter_index` (`toc_router.py`), `parse_rhp` (`pack_parsers.py`), and `verify_bundle_traceability` (`traceability.py`) on the staged public PDF `<CLEANROOM_WORKER_DIR>\public_rhp\Veritas_Finance_RHP_Dec2026.pdf` and measure baseline performance honestly (TOC timing, chapters routed, fields extracted vs null, strict traceability %, crashes or mis-parses).
2. Fix **strictly generic, filing-agnostic SEBI ICDR parsing gaps** discovered on this unseen real RHP inside `toc_router.py` and `pack_parsers.py` — **ZERO issuer-specific hardcoding** (NEVER write `"Veritas"` or `"Tonbo"` special-case branches!).
3. Author `eval/run_generalization_test.py` (portable CLI accepting `--pdf <path>`) so any AU Bank evaluator can point AURIC at ANY public SEBI Mainboard/SME RHP PDF and get an instant JSON + Markdown generalization scorecard.
4. Record exact before-vs-after measured telemetry honestly in `eval/GENERALIZATION_REPORT.md` and lock in all generic parser fixes with deterministic CI-safe unit tests in `backend/tests/test_generalization.py` (zero dependency on the 20 MB uncommitted PDF in CI!).

## Non-Negotiable Constraints
- **Zero Issuer Overfitting:** Every fix in `toc_router.py` and `pack_parsers.py` MUST follow general SEBI ICDR Schedule VI conventions (e.g., NBFC/BFSI `"Total income"` / `"Total revenue from operations"` / `"Net worth"`, mixed `FRESH_ISSUE` + `OFS` cover-page & The Offer table parsing, `INR_MILLION`/`INR_CR`/`INR_LAKH` unit detection, registered office / CIN / promoter / face value / BRLM / registrar patterns, printed-to-physical page offset calibration).
- **Zero Regression on Existing Tests:** All existing clean-room tests (`backend/tests -k "not official"` + `test_adversarial_24.py`) MUST pass 100% after your changes!
- **Zero Confidential Literals & Zero PDFs Committed:** Never write any AU Bank confidential figures (`<REDACTED_AU_PAIDUP_CR>`, `<REDACTED_AU_NETWORTH_CR>`, `<REDACTED_AU_CAPFUNDS_CR>`, `<REDACTED_AU_CME_CR>`, `<REDACTED_AU_MB_PIPE_CR>`, `<REDACTED_AU_EQ_PORT_CR>`) or copy the 20 MB RHP PDF inside `repo/`. Keep the PDF strictly outside `repo/` at `<CLEANROOM_WORKER_DIR>\public_rhp\Veritas_Finance_RHP_Dec2026.pdf`.
- **Zero AGPL:** Only `pypdfium2`, `pdfplumber`, `decimal.Decimal`, stdlib (`re`, `time`, `argparse`, `json`, `pathlib`, etc.).
- **Honest Limitations:** NBFC/BFSI issuers do not report manufacturing EBITDA (`ebitda_fy26` should legitimately remain `None` rather than fabricated!). Never fabricate missing fields or fake EBITDA for a financial services company!

## Required Deliverables

### 1. Baseline Diagnosis & Generic Parser Improvements (`toc_router.py`, `pack_parsers.py`)
1. First run baseline ingestion on `<CLEANROOM_WORKER_DIR>\public_rhp\Veritas_Finance_RHP_Dec2026.pdf` and capture exact BEFORE metrics:
   - Total physical pages, TOC routing latency (seconds), chapters resolved out of `CHAPTER_PATTERNS`, printed-to-physical offset accuracy.
   - `parse_rhp` latency (seconds), total non-null extracted fields, which core issuer/issue/financial/governance fields succeeded vs returned `None` vs extracted inaccurately (spot-check every extracted value against actual PDF text on the cited physical page!).
   - Strict `verify_bundle_traceability` coverage % against actual extracted `pypdfium2` page texts of `Veritas_Finance_RHP_Dec2026.pdf` (`min_ratio=0.80`).
2. Fix every real generic SEBI RHP parsing gap you uncover in `toc_router.py` and `pack_parsers.py` (for example: NBFC `"Total income"` fallback for `revenue_fy*`, mixed Fresh Issue + OFS detection & `fresh_issue_cr` / `ofs_shares` / `offer_structure`, multi-line issuer name / CIN / registered office / promoters / BRLM / registrar / face value, accurate physical page citations so `verify_bundle_traceability` hits **100.0%** on the unseen PDF!).
3. Re-run the exact same script AFTER your fixes and compare BEFORE vs AFTER honestly.

### 2. Portable CLI Harness (`eval/run_generalization_test.py`)
Create a clean, standalone CLI tool:
- `python eval/run_generalization_test.py --pdf <path-to-any-sebi-rhp.pdf> [--json-out <path>] [--md-out <path>]`
- Computes SHA-256, page count, `build_rhp_chapter_index` latency + chapters found, `parse_rhp` latency + extracted fields table (field_key, value, unit, period, physical page, confidence, excerpt preview), strict `verify_bundle_traceability` coverage % against actual cited PDF pages via `pypdfium2`, and runs deterministic `compute_all_metrics` + `reconcile_fields` cleanly to confirm zero exceptions/crashes on unseen filings!
- Must work cleanly when invoked with `PYTHONPATH=backend` (or editable backend install) and emit deterministic JSON + Markdown summary.

### 3. Honest Measured Report (`eval/GENERALIZATION_REPORT.md`)
Document:
- Exact public SEBI filing metadata (issuer name, official SEBI public URL `https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1796963161800.pdf`, page count, SHA-256, filing type: NBFC Mainboard Mixed Fresh+OFS RHP — completely unseen during initial development).
- Exact **BEFORE vs AFTER** table (TOC latency, chapters found, core fields extracted accurately with verified page citations, strict traceability % against actual PDF pages, zero-crash engine compute confirmation).
- Every generic parser fix made (explaining why it is SEBI-ICDR general, not issuer-specific).
- Explicit honest limitations (e.g., NBFC issuers omit EBITDA, mainboard RHPs omit price band prior to statutory ad, scanned tables/addenda require OCR/human review).
- Zero em dashes (`\u2014`) anywhere in `eval/GENERALIZATION_REPORT.md`!

### 4. CI-Safe Regression Tests (`backend/tests/test_generalization.py`)
Write focused, fast, pure-Python synthetic regression tests (no 20 MB PDF required in CI!) covering EVERY generic fix you added:
- Bookmark-free printed TOC parsing with Roman-numeral front-matter offset calibration (`i..xx` -> physical offset).
- NBFC / Financial Services RHP restated financials parsing (`Total Income`, `Profit for the year/period`, `Net Worth`, legitimately leaving `ebitda` as `None` without fabricating!).
- Mixed Fresh Issue + OFS Mainboard RHP cover/The Offer extraction (`offer_structure = "MIXED_FRESH_AND_OFS"`, `fresh_issue_cr` / `ofs_shares` / `face_value` / `cin` / `promoters`).
- Strict `verify_bundle_traceability` check confirming every emitted citation from synthetic RHP parsing matches its page bounds and excerpt text (`>= 0.80`).
- Optional `@pytest.mark.skipif(...)` check if `AURIC_UNSEEN_RHP_PDF` env var points to a local PDF.

## Done Gate (Run via `<CLEANROOM_WORKER_DIR>\.venv\Scripts\python.exe` before exiting)
1. `<CLEANROOM_WORKER_DIR>\.venv\Scripts\ruff.exe check --no-cache backend/app/ingestion/toc_router.py backend/app/ingestion/pack_parsers.py eval/run_generalization_test.py backend/tests/test_generalization.py` -> exit 0
2. `<CLEANROOM_WORKER_DIR>\.venv\Scripts\pytest.exe backend/tests/test_generalization.py backend/tests/test_adversarial_24.py -v` -> 100% passed
3. `<CLEANROOM_WORKER_DIR>\.venv\Scripts\pytest.exe backend/tests -k "not official" -q` -> 100% passed
4. Run `eval/run_generalization_test.py --pdf <CLEANROOM_WORKER_DIR>\public_rhp\Veritas_Finance_RHP_Dec2026.pdf` -> exit 0, strict traceability verified cleanly, ZERO crashes, ZERO confidential literals or em dashes in `eval/GENERALIZATION_REPORT.md`.
5. Output valid JSON matching `docs/packets/packet_result.schema.json` to `-o`.
