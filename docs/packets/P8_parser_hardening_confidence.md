# Packet P8 - Brutal SEBI RHP Parser Hardening & Calibrated Confidence Engine

- **Branch:** `feat/parser-hardening-p0` (worktree `<WORKTREE_ROOT>`)
- **Executor Node:** `PC1-Codex` (`model_reasoning_effort="high"`)
- **Allowed Paths (WRITE ONLY HERE):**
  - `backend/app/ingestion/confidence.py` *(new deterministic evidence-quality confidence module)*
  - `backend/app/ingestion/toc_router.py`
  - `backend/app/ingestion/pack_parsers.py`
  - `backend/tests/test_parser_hardening.py` *(new additive pytest regression suite)*
- **Forbidden Paths (NEVER EDIT):**
  - `backend/app/contracts/`, `backend/app/engine/`, `backend/app/exports/`, `backend/app/api/`, `backend/app/extraction/`, `backend/app/storage/`, `backend/app/ingestion/traceability.py`, `backend/app/ingestion/ocr_cropper.py`, existing test files in `backend/tests/`, `frontend/`, `config/`, `eval/`, `README.md`, `submission/`, `.github/`.

## Objective
Fix EVERY P0, P1, and P2 parser defect and dishonest hardcoded `0.98` confidence score documented in `tmp/PC1_CODEX_BRUTAL_AUDIT.md` using **100% generic SEBI ICDR Schedule VI logic** (ZERO issuer-specific hardcoding for Atomberg, Veritas, InCred, Integris, Monomark, Foodlink, or Tonbo!).

## Mandatory Reference
Read `tmp/PC1_CODEX_BRUTAL_AUDIT.md` in full before editing! Every exact PDF page, code line, and failure mechanism is already diagnosed there. You also have live read access to the real public filings inside `tmp/sebi_benchmark_corpus/` (`01_atomberg_technologies_rhp.pdf` through `17_jio_platforms.pdf`) for live regression testing!

## Required Deliverables

### 1. Deterministic Evidence-Calibrated Confidence Module (`backend/app/ingestion/confidence.py`)
Implement a pure-Python, `decimal.Decimal`-backed, zero-AGPL evidence-quality scorer replacing hardcoded `0.98` across `pack_parsers.py`:
- Formula (`PC1_CODEX_BRUTAL_AUDIT.md` §6):
  `score = Decimal("0.30") + Decimal("0.69") * (Decimal("0.15")*M + Decimal("0.20")*T + Decimal("0.25")*B + Decimal("0.10")*U + Decimal("0.15")*N + Decimal("0.15")*C)`
- Inputs (all clamped cleanly to `[0, 1]` as `Decimal`):
  - `method` (`M`): `"table_cell"` -> `1.00`, `"labelled_row"` -> `0.85`, `"anchored_prose"` -> `0.78`, `"regex_scoped"` -> `0.62`, `"ocr_line"` -> `Decimal("0.75") * ocr_score`, `"fallback_heuristic"` -> `0.45`.
  - `text_match` (`T`): actual measured match ratio (`0.0..1.0`) comparing excerpt/value against the cited page text (exact value/date token present on cited page -> `>= 0.95`; fuzzy-only -> scaled lower; missing token -> cap total score at `0.49`!).
  - `binding` (`B`): column/period/row/entity alignment certainty (`1.00` unambiguous single-entity column header match, `0.85` labelled cover/section anchor, `0.65` inferred/fallback row, `<= 0.40` ambiguous multi-column -> cap total score at `0.49`!).
  - `unit_certainty` (`U`): `1.00` explicit cell/table unit or non-monetary field, `0.80` inherited same-statement unit, `0.40` uncertain/defaulted scale (caps monetary field at `0.49`!).
  - `numeric_sanity` (`N`): `1.00` valid signed/grouped Decimal or valid calendar ISO date or clean non-truncated text; `0.50` partial/truncated prose; `0.00` invalid.
  - `corroboration` (`C`): `0.50` single sound observation, `0.75` corroborated across two sections/tables in same doc, `1.00` independent second source, `0.00` conflict.
- Return `(score_float: float, reason_str: str)` where `score_float` is rounded to 4 decimals (NEVER a flat `0.98` across unrelated fields!) and `reason_str` is a compact human-readable audit explanation (e.g. `"Evidence quality 88% | labelled_row, exact token, period aligned, explicit unit, single source"`). Append/preserve this cleanly in `caveat` ONLY when `caveat` does not overwrite an existing regulatory warning (or join cleanly with `" | "`).
- Retire ALL blind `confidence=0.98` hardcodes in `pack_parsers.py` (`_make_field` default and `add_rhp_field` line 853!). Preserve genuine RapidOCR confidence on OCR paths (passing `ocr_score` into `method="ocr_line"`).

### 2. P0 Parser & Router Fixes (`backend/app/ingestion/toc_router.py` & `backend/app/ingestion/pack_parsers.py`)
Every single fix below MUST be strictly SEBI-ICDR generic (ZERO issuer names in code!):
1. **Chapter Routing (`toc_router.py`):**
   - Add `"RESTATED CONSOLIDATED SUMMARY STATEMENTS"` and `"RESTATED STANDALONE SUMMARY STATEMENTS"` (and `"PROFIT AND LOSS"` / `"PROFITS AND LOSS"` variants) to `CHAPTER_PATTERNS` / heading matching.
   - Allow `build_rhp_chapter_index` to scan both Summary Financial Information AND Restated Financial Statements cleanly (do not let Summary blindly prevent fallback/corroboration when Restated is also present).
2. **Multi-Column Financial Header & Row Binding (NO Silent Right-Trim!!):**
   - Fix `_parse_financial_columns` to parse:
     - Comparative interim headers joined with `and` (e.g. `Six months ended September 30, 2026 and September 30, 2025` -> BOTH `H1FY27` and `H1FY26` columns!).
     - Shared month/day rows with separate year rows below (`As at / For the year ended March 31,` followed by `2026  2025  2024`, as in InCred!).
     - Day-first dates (`31 March 2026`, `30 September 2026`, as in Veritas detailed statements!).
     - Multi-entity comparative tables (e.g., peer tables with Issuer + Peer1 + Peer2 columns, as in Integris!): NEVER collapse a multi-entity table to one date and grab the last peer column! Identify the issuer column/row explicitly or reject!
   - **DELETE silent right-truncation (`values = values[-len(cols):]`) when `len(values) != len(cols)`!** If column-count != value-count (after filtering genuine footnote/note-ref columns), reject ambiguous alignment instead of shifting FY25 into FY26 or H1FY26 into H1FY27!
   - Ensure `revenue_stub` / `pat_stub` ALWAYS bind to the **latest** interim stub (e.g. `H1FY27`), while keeping comparative interim period (`H1FY26`) under its distinct period key (`revenue_stub_prev` / `pat_stub_prev` or `revenue_h1fy26`) so it NEVER overwrites `revenue_stub`!
3. **Financial Semantics, Units & Numeric/Date Primitives (`pack_parsers.py`):**
   - **Numbers (`parse_indian_number`):** Fix parenthesized integer losses like `(100)` -> `-100` (not `None`!) and reject malformed comma grouping like `12,34,56`!
   - **Dates (`parse_date_iso`):** Validate actual calendar dates via `datetime(y, m, d)` (reject impossible dates like `31 February 2026` -> `None`, never `2026-02-31`!) and do not silently turn `Dec 2026` into `2026-12-31`.
   - **Units (`_detect_unit_from_header`):** Support `₹`/`Rs.`/`INR` + `lakh`/`lac`/`lakhs`, `million`/`mn`, `crore`/`cr`, bare rupees; inherit unit safely across continuation pages of the SAME statement; NEVER default an unknown EBITDA table unit blindly to `million` (prevents 10× Monomark error!) and NEVER default a lakh balance-sheet continuation to crores (prevents 100× Monomark error!).
   - **Revenue:** Strip leading row labels like `(a)`, `(i)`, `I.`, `1.` before matching `Revenue from operations` / `Total revenue from operations` (fixes Foodlink!), and NEVER silently overwrite a valid `Revenue from operations` with `Total income`!
   - **PAT:** Match `Profit / (loss) after tax for the period / year`, `Profit/(loss) for the period/year`, `Restated profit/(loss) for the year/period` (including wrapped `period / year` continuation lines across line breaks -> fixes Atomberg's 5 missing PAT values!).
   - **Net Worth vs Total Equity:** NEVER match `Total equity and liabilities` as equity or net worth (fixes Monomark!). Prefer explicit disclosed `Net Worth` (e.g. from Basis for Offer Price / Summary / Restated Other Financial Information) over Balance Sheet `Total Equity`; if only `Total Equity` is present, store cleanly with an explicit caveat noting `"Derived from Balance Sheet Total Equity; verify against disclosed Net Worth definition"`.
   - **Total Borrowings / Debt:** Handle both separate `Non-current liabilities -> Borrowings` + `Current liabilities -> Borrowings` (summed cleanly with Decimal when both non-current & current groups exist, without matching `"Current Borrowings"` inside `"Non-Current Borrowings"`!) AND NBFC `Debt securities` + `Borrowings (other than debt securities)` (fixes Atomberg `257.528 Cr` and Veritas `7374.097 Cr`!). Never treat a missing debt line silently as `0` when the other line is also absent.
   - **Cash & Cash Equivalents:** Handle wrapped `Cash and cash equivalents at the end of the period / year` (cash flow statement) AND Balance Sheet `Cash and cash equivalents` row cleanly (distinct from `Other bank balances` -> fixes Atomberg `40.753 Cr`!).
   - **Diluted EPS:** Scan continuation pages of Statement of Profit & Loss (even when page 2 of P&L does not repeat `Revenue from operations`!) AND Basis for Offer Price EPS table; match `Diluted profit/(loss) per equity share` as well as `Diluted earnings per share`, preserving negative losses (`-3.09` on Atomberg, `24.99` on Veritas!).
   - **EBITDA:** Distinguish `EBITDA` from `Adjusted EBITDA`; search both Basis for Offer Price and Other Financial Information / Summary tables without blindly grabbing a peer company's column (fixes Atomberg `-33.004 Cr`, Integris `124.078`, Monomark `48.7423`, Veritas `1046.447`!).
   - **RoNW & NAV:** Support negative RoNW (`-67.05%` on Atomberg!), weighted average RoNW across wrapped lines, and standalone NAV tables even when there are zero listed peers!
   - **Contingent Liabilities:** Do not hardwire a latest-FY period onto an interim contingent-liabilities table.
4. **Cover, Governance, Objects & Share Capital Fixes (`pack_parsers.py`):**
   - **Objects of the Offer (`objects_of_issue`):** On `MIXED_FRESH_AND_OFS` or `FRESH_ISSUE` offers, extract the **actual Fresh Issue Net Proceeds utilisation items/table** across pages (e.g. debt repayment, marketing, R&D, capital base augmentation, GCP) — NEVER prepend the OFS disclaimer sentence (`"Our Company will not receive any proceeds from the Offer for Sale..."`) as the primary `objects_of_issue` for a Fresh/Mixed offer! Keep the OFS disclaimer ONLY for `OFS_ONLY` deals!
   - **Registered Office:** Stop cleanly before `Contact Person:` / `Telephone` / `Email` / `Website` (fixes Atomberg contamination!).
   - **Promoters:** Support both `OUR PROMOTERS:` label AND cover/Promoters-chapter full-sentence phrasing (`"Our Promoters are X and Y"`, `"The Promoters of our Company are..."`) as well as explicit `"professionally managed / does not have an identifiable promoter"`.
   - **Dates (`issue_open_date`, `issue_close_date`, `anchor_date`):** Handle `BID/ OFFER PROGRAMME` (with space after `/`), `Anchor Investor Bid/Offer Period` / `Anchor Investor Bidding Date`, optional comma after weekday (`TUESDAY DECEMBER 15, 2026*`), and trailing footnote markers `*`/`^`!
   - **Listing Exchanges:** Handle quoted `"in-principle"` / `“in-principle”` approvals (fixes Atomberg & Veritas!).
   - **Pre-Issue Shares:** Handle `(BEFORE THE OFFER)` / separate pre-offer and post-offer rows in Capital Structure / The Offer (fixes Atomberg `515,251,381` and Veritas `131,284,209`!).
   - **Business Overview & Top Risks:** Strip footnote superscript blocks where cleanly separable and avoid cutting mid-clause on a single short fragment.
   - **Document Filing Date (`version_or_date`):** Prefer cover-page `Dated: <date>` immediately near `RED HERRING PROSPECTUS` / `PROSPECTUS` over conversion/incorporation certificate dates on page 3!

### 3. Regression Verification Suite (`backend/tests/test_parser_hardening.py`)
Write focused, fast, CI-safe pytest unit tests (no 20 MB PDFs required in CI!) verifying EVERY single bug fixed above:
- Atomberg-style 5-column comparative H1 header (`Six months ended Sep 30, 2026 and Sep 30, 2025` + FY26/25/24) binds `H1FY27` accurately and NEVER shifts `H1FY26` into `H1FY27`.
- InCred-style split date/year rows bind FY26/FY25/FY24 accurately; ambiguous column count mismatch is REJECTED instead of silently right-trimmed.
- Integris-style multi-entity peer EBITDA table NEVER picks a peer column as issuer EBITDA.
- Monomark-style `Total equity and liabilities` is NEVER extracted as `net_worth_fy26`, and lakh tables NEVER silently default to crore or million.
- Foodlink-style `(a) Revenue from operations` is extracted accurately without falling back to `Total income`.
- Atomberg-style wrapped `Profit/(loss) after tax for the period / year`, split `Non-current` + `Current` `Borrowings`, `Cash and cash equivalents`, `Diluted profit/(loss) per equity share` on P&L page 2, negative RoNW `-67.05%`, `Contact Person:` boundary on `registered_office`, `TUESDAY DECEMBER 15, 2026*` close date, quoted `"in-principle"` exchanges, full-sentence `Our Promoters are ...`, and Fresh Issue `objects_of_issue` (no OFS disclaimer pollution on Mixed offers!).
- `parse_indian_number("(100)") == Decimal("-100")`, `parse_indian_number("12,34,56") is None`, `parse_date_iso("31 February 2026") is None`.
- Calibrated `confidence.py`: produces genuinely differentiated evidence-quality scores (NOT flat `0.98`), caps ambiguous/unverified extractions `<= 0.49`, caps OCR-only `<= 0.74`, and attaches clear human-readable `reason_str`.

## Done Gate (Run ALL inside worktree before exiting)
1. Live spot-verification on Atomberg (`tmp/sebi_benchmark_corpus/01_atomberg_technologies_rhp.pdf`), Veritas (`02_veritas_finance_rhp.pdf`), InCred (`04_incred_holdings.pdf`), Integris (`05_integris_medtech.pdf`), Monomark (`08_monomark_engineering.pdf`), and Foodlink (`09_foodlink_fnb.pdf`): verify EVERY wrong value from `PC1_CODEX_BRUTAL_AUDIT.md` is fixed (or honestly abstained/null — ZERO wrong period/entity/unit shifts!) AND confidence scores are genuinely differentiated (NOT flat 0.98!).
2. Zero issuer hardcoding check: `git diff -- backend/app/ingestion/` MUST contain ZERO occurrences of `atomberg`, `veritas`, `incred`, `integris`, `monomark`, `foodlink`, `tonbo`, or `laxmi`.
3. Privacy grep MUST return zero matches across `config/ backend/ frontend/ eval/`.
4. `ruff check --no-cache backend eval` -> exit 0.
5. `pytest backend/tests/test_parser_hardening.py backend/tests/test_generalization.py backend/tests/test_adversarial_24.py -v` -> 100% passed.
6. `pytest backend/tests -k "not official" -q` -> 100% passed (ZERO regressions!).
7. Output valid JSON matching `docs/packets/packet_result.schema.json` to `-o`.
