# P4 clean-room QA report

SYNTHETIC DEMO DATA. No official input files used by the new suite.

Host: `<CLEANROOM_WIN11_NODE>`. Python: `3.12.10`. Platform: `Windows-11-10.0.26300-SP0`.
Executed UTC: `2026-12-15T13:50:06.886773+00:00`.
Workspace: `<CLEANROOM_WORKER_DIR>\repo`. Clean-room archive; no Git commands executed.

Environment: `PYTHONPATH=<repo>\backend`, `PYTHONDONTWRITEBYTECODE=1`, `PYTEST_ADDOPTS=-p no:cacheprovider`; `AURIC_STORAGE_DIR` points to an isolated temporary directory.
Commands below use the supplied Windows venv executables. Output is captured verbatim (including durations).

## Measured command

```text
<CLEANROOM_WORKER_DIR>\.venv\Scripts\ruff.exe check --no-cache backend/app/ingestion/traceability.py backend/tests/test_adversarial_24.py
```

Exit code: `0`.

```text
All checks passed!
```

## Measured command

```text
<CLEANROOM_WORKER_DIR>\.venv\Scripts\pytest.exe backend/tests/test_adversarial_24.py -v
```

Exit code: `0`.

```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- <CLEANROOM_WORKER_DIR>\.venv\Scripts\python.exe
rootdir: <CLEANROOM_WORKER_DIR>\repo\backend
configfile: pyproject.toml
plugins: anyio-4.16.0
collecting ... collected 24 items

backend\tests\test_adversarial_24.py::test_adv_01_valid_traceability_and_normalization PASSED [  4%]
backend\tests\test_adversarial_24.py::test_adv_02_out_of_range_page_and_unknown_document PASSED [  8%]
backend\tests\test_adversarial_24.py::test_adv_03_zero_page_and_blank_excerpt PASSED [ 12%]
backend\tests\test_adversarial_24.py::test_adv_04_hallucinated_excerpt_rejected PASSED [ 16%]
backend\tests\test_adversarial_24.py::test_adv_05_unrounded_market_cap_boundary PASSED [ 20%]
backend\tests\test_adversarial_24.py::test_adv_06_mainboard_strict_holding_cap PASSED [ 25%]
backend\tests\test_adversarial_24.py::test_adv_07_sme_strict_lot_cap PASSED [ 29%]
backend\tests\test_adversarial_24.py::test_adv_08_industry_group_exact_boundary PASSED [ 33%]
backend\tests\test_adversarial_24.py::test_adv_09_zero_revenue_does_not_crash PASSED [ 37%]
backend\tests\test_adversarial_24.py::test_adv_10_nonpositive_denominators PASSED [ 41%]
backend\tests\test_adversarial_24.py::test_adv_11_stub_periods_block_growth PASSED [ 45%]
backend\tests\test_adversarial_24.py::test_adv_12_dual_band_is_conditional PASSED [ 50%]
backend\tests\test_adversarial_24.py::test_adv_13_price_override_cascade_is_immutable PASSED [ 54%]
backend\tests\test_adversarial_24.py::test_adv_14_blank_rationale_rejected PASSED [ 58%]
backend\tests\test_adversarial_24.py::test_adv_15_auditor_cannot_mutate PASSED [ 62%]
backend\tests\test_adversarial_24.py::test_adv_16_sqlite_triggers_block_all_tampering PASSED [ 66%]
backend\tests\test_adversarial_24.py::test_adv_17_snapshot_staleness_fixed_clock PASSED [ 70%]
backend\tests\test_adversarial_24.py::test_adv_18_en_hi_conflict_never_auto_selected PASSED [ 75%]
backend\tests\test_adversarial_24.py::test_adv_19_unverified_policy_blocks_pass PASSED [ 79%]
backend\tests\test_adversarial_24.py::test_adv_20_ofs_zero_proceeds_valid PASSED [ 83%]
backend\tests\test_adversarial_24.py::test_adv_21_mainboard_sme_live_excel_formulas PASSED [ 87%]
backend\tests\test_adversarial_24.py::test_adv_22_negative_peer_pe_excluded_from_word_and_metrics PASSED [ 91%]
backend\tests\test_adversarial_24.py::test_adv_23_auditor_redacts_restricted_strings PASSED [ 95%]
backend\tests\test_adversarial_24.py::test_adv_24_engine_ast_zero_llm_or_network_imports PASSED [100%]

============================= 24 passed in 2.46s ==============================
```

## Measured command

```text
<CLEANROOM_WORKER_DIR>\.venv\Scripts\pytest.exe backend/tests -k "not official" -q
```

Exit code: `0`.

```text
........................................................................ [ 96%]
...                                                                      [100%]
============================== warnings summary ===============================
..\.venv\Lib\site-packages\fastapi\testclient.py:1
  <CLEANROOM_WORKER_DIR>\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
75 passed, 3 deselected, 1 warning in 29.90s
```

## Final validation after independent audit

Earlier measured results above preceded audit hardening. The following commands validate the final sources.


```text
<CLEANROOM_WORKER_DIR>\.venv\Scripts\ruff.exe check --no-cache backend/app/ingestion/traceability.py backend/tests/test_adversarial_24.py
```

Exit code: `0`.

```text
All checks passed!
```

```text
<CLEANROOM_WORKER_DIR>\.venv\Scripts\pytest.exe backend/tests/test_adversarial_24.py -v
```

Exit code: `0`.

```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- <CLEANROOM_WORKER_DIR>\.venv\Scripts\python.exe
rootdir: <CLEANROOM_WORKER_DIR>\repo\backend
configfile: pyproject.toml
plugins: anyio-4.16.0
collecting ... collected 24 items

backend\tests\test_adversarial_24.py::test_adv_01_valid_traceability_and_normalization PASSED [  4%]
backend\tests\test_adversarial_24.py::test_adv_02_out_of_range_page_and_unknown_document PASSED [  8%]
backend\tests\test_adversarial_24.py::test_adv_03_zero_page_and_blank_excerpt PASSED [ 12%]
backend\tests\test_adversarial_24.py::test_adv_04_hallucinated_excerpt_rejected PASSED [ 16%]
backend\tests\test_adversarial_24.py::test_adv_05_unrounded_market_cap_boundary PASSED [ 20%]
backend\tests\test_adversarial_24.py::test_adv_06_mainboard_strict_holding_cap PASSED [ 25%]
backend\tests\test_adversarial_24.py::test_adv_07_sme_strict_lot_cap PASSED [ 29%]
backend\tests\test_adversarial_24.py::test_adv_08_industry_group_exact_boundary PASSED [ 33%]
backend\tests\test_adversarial_24.py::test_adv_09_zero_revenue_does_not_crash PASSED [ 37%]
backend\tests\test_adversarial_24.py::test_adv_10_nonpositive_denominators PASSED [ 41%]
backend\tests\test_adversarial_24.py::test_adv_11_stub_periods_block_growth PASSED [ 45%]
backend\tests\test_adversarial_24.py::test_adv_12_dual_band_is_conditional PASSED [ 50%]
backend\tests\test_adversarial_24.py::test_adv_13_price_override_cascade_is_immutable PASSED [ 54%]
backend\tests\test_adversarial_24.py::test_adv_14_blank_rationale_rejected PASSED [ 58%]
backend\tests\test_adversarial_24.py::test_adv_15_auditor_cannot_mutate PASSED [ 62%]
backend\tests\test_adversarial_24.py::test_adv_16_sqlite_triggers_block_all_tampering PASSED [ 66%]
backend\tests\test_adversarial_24.py::test_adv_17_snapshot_staleness_fixed_clock PASSED [ 70%]
backend\tests\test_adversarial_24.py::test_adv_18_en_hi_conflict_never_auto_selected PASSED [ 75%]
backend\tests\test_adversarial_24.py::test_adv_19_unverified_policy_blocks_pass PASSED [ 79%]
backend\tests\test_adversarial_24.py::test_adv_20_ofs_zero_proceeds_valid PASSED [ 83%]
backend\tests\test_adversarial_24.py::test_adv_21_mainboard_sme_live_excel_formulas PASSED [ 87%]
backend\tests\test_adversarial_24.py::test_adv_22_negative_peer_pe_excluded_from_word_and_metrics PASSED [ 91%]
backend\tests\test_adversarial_24.py::test_adv_23_auditor_redacts_restricted_strings PASSED [ 95%]
backend\tests\test_adversarial_24.py::test_adv_24_engine_ast_zero_llm_or_network_imports PASSED [100%]

============================== warnings summary ===============================
tests/test_adversarial_24.py::test_adv_15_auditor_cannot_mutate
  <CLEANROOM_WORKER_DIR>\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 24 passed, 1 warning in 7.30s ========================
```

## Additional measured artifact and oracle checks

Executed via the supplied `python.exe` with a single-quoted stdin script. The script imported only the new synthetic fixture helpers, patched the Excel policy loader to the synthetic config, exported each segment to a temporary directory, counted live formulas with openpyxl, invoked `verify_xlsx_with_libreoffice`, verified test numbering and prohibited literal absence, and computed the following Decimal oracle and SHA-256 values.

```json
{
  "test_functions": 24,
  "forbidden_confidential_literals": 0,
  "decimal_oracle": {
    "cap_boundary_price": "100",
    "mainboard_near_cap_pct": "0.999900",
    "sme_near_cap_pct": "4.9999500"
  },
  "workbooks": {
    "MAINBOARD": {
      "formula_count": 291,
      "libreoffice_check": {
        "verified": false,
        "libreoffice_available": false,
        "formula_count": 291,
        "errors": [],
        "mismatches": []
      }
    },
    "SME": {
      "formula_count": 282,
      "libreoffice_check": {
        "verified": false,
        "libreoffice_available": false,
        "formula_count": 282,
        "errors": [],
        "mismatches": []
      }
    }
  },
  "sha256": {
    "backend\\app\\ingestion\\traceability.py": "4a13f000ca1e79629191d5b3ca0c07056ee19bf2740cca99286efeaf31c3cd0c",
    "backend\\tests\\test_adversarial_24.py": "6c6692a8ced2208f6964438630244ced4ca6ffda20e6b8bf67f28fd23a53fb3d"
  }
}
```

```text
<CLEANROOM_WORKER_DIR>\.venv\Scripts\pytest.exe backend/tests -k "not official" -q
```

Exit code: `0`.

```text
........................................................................ [ 96%]
...                                                                      [100%]
============================== warnings summary ===============================
..\.venv\Lib\site-packages\fastapi\testclient.py:1
  <CLEANROOM_WORKER_DIR>\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
75 passed, 3 deselected, 1 warning in 34.05s
```

## Result and review status

Final Ruff exit code: 0. Final adversarial suite: **24 passed, 0 failed, 1 warning in 7.30s**, exit 0.
Final full clean-room suite: **75 passed, 0 failed, 3 deselected, 1 warning in 34.05s**, exit 0.
The three deselections are the actual pytest `not official` selection result, not claimed test passes.
The warning is the existing Starlette/httpx deprecation shown verbatim above.

Status: **needs_review** for the baseline semantic differences and unavailable artifact recalculation below.
All requested pytest and scoped Ruff gates pass. No frozen contracts or existing source/test files were edited.
Only the three packet deliverables were intentionally written. Runtime artifacts were created by pytest/API/export
execution; final runs redirected API storage to temporary directories and disabled Python/pytest caches.
No Git commands, official input pack, external market research, or investment decision were involved.

## Findings and verification limits

- Case 10: existing engine returns `DIV_BY_ZERO` for zero net worth and `NEG_DENOM` for negative net worth.
  Nonpositive EBITDA returns `NEG_DENOM`. The suite asserts these measured distinctions rather than falsely
  claiming zero net worth returns `NEG_DENOM`. Changing this classification requires the engine owner.
- Case 17: fixed-clock reconciliation raises `STALE_MARKET_DATA` at 24h 01m and not at 23h 59m.
  It does not mutate immutable document metadata: `DocumentRecord.is_stale` stays false for the supplied record.
  This is exception-age coverage, not a claim that reconciliation sets `is_stale=True`.
- Supplied page texts are checked against every non-null field, including inactive/conflicting candidates.
  Missing document IDs, missing/zero/negative/out-of-range pages and blank excerpts fail. Page counts of zero
  have no known upper bound, but a positive physical page is still required. Null fields are excluded.
  Empty bundles have vacuous 100% coverage. Missing page-text keys perform metadata-only validation as the
  packet specifies; `all_passed` alone does not establish textual grounding unless all cited pages are supplied.
- Fuzzy matching uses unrounded SequenceMatcher ratios for threshold decisions and rounds only the returned
  score. Typography normalization preserves numeric signs and decimal punctuation. The mandated 0.80 fuzzy
  criterion can accept altered numbers in otherwise similar sentences. It verifies citation resemblance,
  not numerical truth or human approval. No automated conflict resolution is introduced.
- Cases 21/22 isolate exporter policy loaders with explicit synthetic configs. The new test module contains
  none of the six prohibited confidential numeric literals. Existing baseline tests/configs are outside this
  packet's ownership; the complete-suite command executes those existing tests unchanged.
- Actual supplemental exports contain 291 Mainboard and 282 SME live formulas and no inspected error tokens.
  `verify_xlsx_with_libreoffice` was invoked on both; it reports `libreoffice_available=false` and
  `verified=false`. No recalculated cached-value, rendered workbook, Word visual layout, PDF glyph/latency,
  or official-pack verification is claimed. LibreOffice validation remains for the lead environment.
- API integration uses a temporary SQLite store populated by the new synthetic fixture. It checks health,
  AUDITOR mutation 403, blank-rationale 422, unchanged stored revision, and no added audit events.
  The immutable-table case attempts both UPDATE and DELETE on populated rows in all four protected tables
  and verifies identical rows after every rejected mutation.
- The source-hierarchy conflict test preserves both synthetic price candidates, an OPEN exception,
  `selected_value=None`, and an inactive CONFLICT marker, despite different source tiers.

## Independent cold-eyes audit

A separate read-only auditor reviewed both new Python files and rechecked the corrected implementation.
Findings addressed: Rs-prefix collision with RSVP; incorrect synthetic SME threshold; missing group-policy
verdict assertions; exporter default-policy isolation; `from google import genai` AST guard coverage.
API integration was strengthened during review. Final recheck found no new material implementation concerns
and explicitly retained the limitations above. The auditor edited no files and ran no Git commands.

## Execution notes

Before the captured measured runs, the initial scoped Ruff check found one I001 import-order error (exit 1).
The initial adversarial run passed 24 tests in 3.81s. Scoped `ruff check --no-cache --fix` corrected imports,
and `ruff format --no-cache` formatted only the two new Python files. Subsequent captured checks and the
final audit-hardening checks above all passed. All scripts used PowerShell single-quoted stdin here-strings
with the supplied Python executable; no nested `python -c` quoting was used.

`rg` is unavailable on this node, so repository reads used PowerShell Get-Content/Select-String.
The authoritative `context/HACKEREARTH_PORTAL_SNAPSHOT.md` file is absent from the archive; it was not needed
for synthetic code verification and no portal/domain claims are made. Available docs 00 through 06 and the
packet result schema were consulted. No contract change is requested.
