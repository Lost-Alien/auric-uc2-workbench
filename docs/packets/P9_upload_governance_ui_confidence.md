# Packet P9 - Upload Governance, Override Traceability & Calibrated Evidence UI

- **Branch:** `feat/upload-governance-ui-confidence`
- **Executor Node:** `Saket` (`<CLEANROOM_WIN11_NODE>`, `<CLEANROOM_WORKER_DIR>\repo`, Codex Plus CLI, Python 3.12 venv)
- **Allowed Paths (WRITE ONLY HERE):**
  - `backend/app/engine/cascade.py`
  - `backend/app/api/main.py`
  - `backend/app/extraction/pipeline.py`
  - `frontend/src/components/EvidenceRail.tsx`
  - `frontend/src/components/tabs/ExtractedFactsTab.tsx`
  - `backend/tests/test_upload_governance_hardening.py` *(new additive pytest suite)*
- **Forbidden Paths (NEVER EDIT):**
  - `backend/app/contracts/`, `backend/app/ingestion/`, `backend/app/exports/`, `backend/app/engine/calculator.py`, `backend/app/engine/policy.py`, `backend/app/engine/conflict_gate.py`, `backend/app/storage/`, existing test files in `backend/tests/`, `frontend/src/lib/types.ts`, `frontend/src/lib/api.ts`, `config/`, `eval/`, `README.md`, `submission/`, `.github/`.

## Objective
Fix the four governance, workflow, and UI-honesty defects uncovered by the brutal production audit (`tmp/PC1_CODEX_BRUTAL_AUDIT.md` §3):
1. **Override Excerpt Preservation (`backend/app/engine/cascade.py`):** When a reviewer overrides a field (`apply_override_cascade`), stop overwriting `citation.excerpt` with `"Overridden 'field_key' from ... to ..."` (which broke strict PDF excerpt traceability to `0.4519` on Atomberg rev 5!). Preserve the original verbatim PDF `citation` (keeping `doc_id`, `file_name`, `page_number`, `excerpt`, `bbox`, `crop_image_path` intact!) and store the override rationale in `caveat` + `AuditEvent.reason` (and update `citation.source_file`/section only if a new external authoritative source was supplied, while never destroying the traceable excerpt!).
2. **Upload Missing-Field Enforcement & Filing-Type Guard (`backend/app/api/main.py`):**
   - In the document upload / ingest endpoint (`POST /api/deals/{deal_id}/documents`), pass the canonical mandatory keys list for the deal segment (`MAINBOARD` vs `SME`) into `reconcile_fields(..., mandatory_keys=...)` so omitted core fields (PAT, Debt, Cash, EBITDA, Promoters, Close Date, etc.) NEVER disappear silently — they create explicit `MISSING_FIELD` `ExceptionRecord`s (and null `MISSING_CRITICAL` / `MISSING_NON_CRITICAL` field placeholders if not already present)!
   - Inspect uploaded RHP PDF cover text cleanly (first 3 pages via `pypdfium2`, zero AGPL!) to warn via a `LOW`/`MEDIUM` `ExceptionRecord` (without crashing) if a user uploads a `PROSPECTUS` or `DRHP` under `doc_type="RHP"` (distinguishing Draft DRHP / Final Prospectus from Red Herring Prospectus per Indian ECM standards!).
3. **Reconciled Active Fields Only into Narrative Drafting (`backend/app/api/main.py` & `backend/app/extraction/pipeline.py`):**
   - Ensure `draft_ic_sections` receives reconciled active fields (`list(active_map.values())` or strictly filtering `f.is_active and f.validation_status not in {"CONFLICT", "MISSING_CRITICAL", "MISSING_NON_CRITICAL"}`) so unverified conflicting candidates are NEVER labeled `verified_facts` or leaked into narrative prose allowlists!
4. **Honest Evidence Quality UI (`frontend/src/components/EvidenceRail.tsx` & `frontend/src/components/tabs/ExtractedFactsTab.tsx`):**
   - Relabel raw `"Confidence"` display to **`"Evidence Quality"`** (with clear tooltip/caption explaining it is a deterministic multi-signal evidence score, not a statistical probability!).
   - Surface field `caveat` / confidence breakdown cleanly right below the Evidence Quality score in `EvidenceRail.tsx` and as a compact info tooltip/sub-line in `ExtractedFactsTab.tsx`, showing explicit amber/red warning badges when `< 0.75` or `<= 0.49` ("Review Required").
   - Replace the hardcoded static `"100% Page-Level Traceability"` marketing text in `EvidenceRail.tsx` with honest evidence-bound copy (`"Page-Level Evidence Inspector"` / actual citation status of the selected field: verified page + crop vs missing crop).

## Non-Negotiable Constraints
- **Engine Purity (`backend/app/engine/cascade.py`):** ZERO LLM or network imports in `backend/app/engine/` (`engine-purity-check` AST test MUST pass!).
- **Zero Confidential Literals:** Never write AU Bank internal baseline numbers or personal machine paths anywhere!
- **Zero Regressions:** All existing tests (`pytest backend/tests -k "not official" -q`, including `test_adversarial_24.py`, `test_prose_traceability_gates.py`, `test_generalization.py`) MUST pass 100%!
- **Clean TypeScript:** Verify your edits to `EvidenceRail.tsx` and `ExtractedFactsTab.tsx` keep strict TypeScript types matching `frontend/src/lib/types.ts` (zero `any`, zero unused imports).

## Required Test Suite (`backend/tests/test_upload_governance_hardening.py`)
Write focused, fast, pure-Python tests verifying:
1. `apply_override_cascade` preserves the original field's `citation.excerpt` and `citation.page_number` (so `verify_bundle_traceability` STILL passes `100%` after a reviewer override!) while recording the rationale in `caveat` and `AuditEvent`.
2. Uploading a minimal synthetic PDF with missing PAT/Debt/Cash/Promoters to `POST /api/deals/{deal_id}/documents` generates explicit `MISSING_FIELD` `ExceptionRecord`s (NOT silent omission!) and flags a cover-type mismatch exception when a `PROSPECTUS` cover is uploaded as `RHP`.
3. `draft_ic_sections` excludes `CONFLICT` / inactive candidates from `verified_facts` and prose numeric allowlists.
4. AST engine purity check still passes on `backend/app/engine/cascade.py`.

## Done Gate (Run via Python 3.12 venv before exiting)
1. `ruff check --no-cache backend/app/engine/cascade.py backend/app/api/main.py backend/app/extraction/pipeline.py backend/tests/test_upload_governance_hardening.py` -> exit 0
2. `pytest backend/tests/test_upload_governance_hardening.py backend/tests/test_adversarial_24.py backend/tests/test_prose_traceability_gates.py -v` -> 100% passed
3. `pytest backend/tests -k "not official" -q` -> 100% passed
4. Output valid JSON matching `docs/packets/packet_result.schema.json` to `-o`.
