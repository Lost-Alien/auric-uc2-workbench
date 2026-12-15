# Packet P4 — Strict Traceability Verifier & 24-Case Adversarial QA Suite

- **Branch:** `feat/eval-qa`
- **Executor Node:** `Saket` (`<CLEANROOM_WIN11_NODE>`, Codex Plus CLI, Python 3.12 test venv)
- **Allowed Paths (WRITE ONLY HERE):**
  - `backend/app/ingestion/traceability.py` *(new additive module)*
  - `backend/tests/test_adversarial_24.py` *(new additive pytest suite)*
  - `eval/P4_CLEANROOM_QA_REPORT.md` *(clean-room QA report)*
- **Forbidden Paths (NEVER EDIT):**
  - `backend/app/contracts/`, `backend/app/engine/`, `backend/app/exports/`, `backend/app/api/`, `backend/app/storage/`, `backend/app/llm/`, `backend/app/extraction/`, existing files in `backend/app/ingestion/`, existing files in `backend/tests/`, `config/`, `frontend/`, `AGENTS.md`, `README.md`.

## Objective
Apply rigorous systems-engineering verification (`docs/06_EVALUATION_AND_BENCHMARK_PLAN.md`) in a completely clean-room Windows environment (zero official AU Bank confidential files present):
1. Implement `backend/app/ingestion/traceability.py` providing strict programmatic citation verification (`1 <= page_number <= doc.page_count`, valid `doc_id`, non-empty excerpt, AND normalized substring / `difflib.SequenceMatcher` >= `0.80` match against actual extracted page text).
2. Author `backend/tests/test_adversarial_24.py` exercising **24 deterministic boundary, fault-injection, strict traceability, and clean-room integration tests** using purely synthetic & public fixtures.
3. Run the existing clean-room pytest suite + `ruff` + your new 24-case suite on Saket's fresh Windows machine and record exact measured command outputs in `eval/P4_CLEANROOM_QA_REPORT.md`.

## Required Deliverables

### 1. `backend/app/ingestion/traceability.py`
Implement pure-Python functions (zero AGPL libs, type-annotated):
- `normalize_trace_text(text: str) -> str`: collapses whitespace, lowercases, normalizes Unicode NFKC and common Indian rupee/punctuation symbols (`₹`/`Rs.` comparison friendly) for deterministic comparison.
- `excerpt_matches_page(excerpt: str, page_text: str, min_ratio: float = 0.80) -> tuple[bool, float]`:
  - Returns `(True, 1.0)` if normalized excerpt is an exact substring of normalized page text (or when excerpt length >= 8 chars and normalized tokens match sequentially).
  - Otherwise computes sliding-window best match ratio using `difflib.SequenceMatcher` (matching `len(norm_excerpt)` chunks over `norm_page_text` + whitespace step) and returns `(best_ratio >= min_ratio, round(best_ratio, 4))`.
- `verify_bundle_traceability(bundle: DealBundle, page_texts: dict[tuple[str, int], str] | None = None, min_ratio: float = 0.80) -> dict[str, Any]`:
  - Checks EVERY `ExtractedFieldRecord` in `bundle.fields` with `f.value is not None`:
    1) `f.citation.doc_id` exists in `{d.doc_id for d in bundle.documents}`
    2) If `doc.page_count > 0`: asserts `1 <= f.citation.page_number <= doc.page_count`
    3) Asserts non-empty `f.citation.excerpt.strip()`
    4) When `page_texts` includes `(f.citation.doc_id, f.citation.page_number)`, asserts `excerpt_matches_page(f.citation.excerpt, page_text, min_ratio=min_ratio)` passes!
  - Returns structured summary dict:
    `{"total_material_fields": int, "passed_count": int, "coverage_pct": float, "all_passed": bool, "failures": list[dict[str, Any]]}`.

### 2. `backend/tests/test_adversarial_24.py`
Write 24 focused, cleanly named, zero-flaky synthetic test functions (`test_adv_01_...` through `test_adv_24_...`) importing only public codebase contracts (`schemas`, `engine`, `exports`, `traceability`, `api.main`, `db`):
- `01–04` **Strict Traceability:** valid `1 <= page <= doc.page_count` passes `100%`; `page_number > doc.page_count` caught; `page_number == 0` caught; fabricated/hallucinated excerpt with `< 0.80` page-text match ratio caught (`all_passed=False`, failure entry populated).
- `05–08` **Strict Unrounded Threshold Boundaries:** Market Cap `₹1,999.99999 Cr` (`FAIL`) vs `₹2,000.00000 Cr` (`PASS`); Mainboard strict `< 1%` share cap (`1.00000%` -> `FAIL`, lot-floored `0.9999%` -> `PASS`); SME strict `< 5%` lot-floored cap (`5.0000%` -> `FAIL`, `< 5%` integer lot -> `PASS`); Industry/Group exact boundary `₹50.00000 Cr` (`PASS`) vs `₹50.00001 Cr` (`FAIL`).
- `09–12` **Denominator, Period & Band Edge Cases:** `revenue == 0` (`DIV_BY_ZERO`, zero crash), `net_worth <= 0` & `ebitda <= 0` (`NEG_DENOM`), 3M stub & 6M H1 stub vs 12M FY (`PERIOD_MISMATCH`), Dual-band split (`Lower < 2,000 Cr` and `Upper >= 2,000 Cr` -> `CONDITIONAL` not `PASS`).
- `13–16` **Governance, Immutability & Cascade:** `offer_price_override` below M-Cap threshold flips `simulate_bid` to `is_deal_eligible=False` and `max_valid_application_cr="0"`; blank rationale returns `ValueError`/`422`; `AUDITOR` mutation fails `PermissionError`/`403`; SQLite `BEFORE UPDATE` & `BEFORE DELETE` triggers block tampering on `audit_events`, `document_records`, `deal_revisions`, and `reviewer_comments`.
- `17–20` **Staleness, Conflicts & Unverified Policy:** snapshot age `23h 59m` (`is_stale=False`) vs `24h 01m` (`is_stale=True`, `STALE_MARKET_DATA` raised); EN vs HI conflict never silently auto-picked even when Tier 1/Tier 2 priority differs; `is_verified_policy=False` or `UNVERIFIED_CLAUSE` blocks automated `PASS` (`MANUAL_REVIEW`); `OFS_ONLY` (`fresh_issue_shares=0`) yields valid `₹0.00 Cr` (`ExceptionStatus="OK"`, never `MISSING_INPUT`).
- `21–24` **Deliverables, SME & Confidentiality Integrity:** Mainboard vs SME `.xlsx` export contains >200 live `=` formulas and zero `#REF!`/`#DIV/0!`/`#VALUE!`/`#NAME?` tokens; negative-PE peers excluded from peer P/E median in Word/metrics; `AUDITOR` masking redacts `RESTRICTED` doc values/comments/audit strings cleanly; AST engine guard re-verifies zero LLM/network imports in `backend/app/engine/`.
- **Important:** Do NOT hardcode AU Bank confidential values (`<REDACTED_AU_PAIDUP_CR>`, `<REDACTED_AU_NETWORTH_CR>`, `<REDACTED_AU_CAPFUNDS_CR>`, `<REDACTED_AU_CME_CR>`, `<REDACTED_AU_MB_PIPE_CR>`, `<REDACTED_AU_EQ_PORT_CR>`) anywhere in `test_adversarial_24.py`! Always pass explicit synthetic `policy_config` dicts or synthetic `DealBundle` values!

### 3. `eval/P4_CLEANROOM_QA_REPORT.md`
Record exact environment (`hostname`, Python version), exact commands executed (`ruff check backend/app/ingestion/traceability.py backend/tests/test_adversarial_24.py`, `pytest backend/tests/test_adversarial_24.py -v`, and `pytest backend/tests -k "not official" -q`), exact pass/fail counts, and any edge cases discovered. Do NOT invent unrun outputs.

## Done Gate (Run via `<CLEANROOM_WORKER_DIR>\.venv\Scripts\python.exe`)
- `<CLEANROOM_WORKER_DIR>\.venv\Scripts\ruff.exe check backend\app\ingestion\traceability.py backend\tests\test_adversarial_24.py` -> exit 0
- `<CLEANROOM_WORKER_DIR>\.venv\Scripts\pytest.exe backend\tests\test_adversarial_24.py -v` -> 24/24 passed
- `<CLEANROOM_WORKER_DIR>\.venv\Scripts\pytest.exe backend\tests -k "not official" -q` -> 100% passed
- Output valid JSON matching `docs/packets/packet_result.schema.json`.
