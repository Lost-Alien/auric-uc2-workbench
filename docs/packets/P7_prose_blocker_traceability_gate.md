# Packet P7 - Enforced Numeric Prose Export Gate & Live Strict Traceability Integration

- **Branch:** `feat/prose-traceability-gate` (worktree `<WORKTREE_ROOT>`)
- **Executor Node:** `PC1-Codex` (`codex-cli 0.166.0`, `model_reasoning_effort="high"`)
- **Allowed Paths (WRITE ONLY HERE):**
  - `backend/app/exports/word_exporter.py`
  - `backend/app/api/main.py`
  - `backend/app/ingestion/traceability.py`
  - `frontend/src/lib/api.ts`
  - `frontend/src/components/tabs/ICNoteTab.tsx`
  - `frontend/src/components/WorkbenchClient.tsx`
  - `eval/run_benchmark.py`
  - `backend/tests/test_prose_traceability_gates.py` *(new additive pytest suite)*
- **Forbidden Paths (NEVER EDIT):**
  - `backend/app/contracts/` (already frozen cleanly by Orchestrator)
  - `frontend/src/lib/types.ts` (already frozen cleanly by Orchestrator)
  - `backend/app/engine/`, `backend/app/ingestion/pack_parsers.py`, `backend/app/ingestion/toc_router.py`, `backend/app/storage/`, `config/`, `README.md`, `submission/`, `.github/`, `docker-compose.yml`, `AGENTS.md`, `docs/`.

## Objective
Close the two real engineering limitations explicitly called out during our Wave 1 audit (Prototype Deck Slides 3 & 11):
1. Upgrade the **Post-Generation Numeric Prose Verifier** from a passive Word warning into an **enforced export gate** (`ProseVerificationError` -> `HTTP 409 Conflict` on Word/PDF export) with an audited **REVIEWER-only inline acknowledgement workflow** requiring mandatory written rationale (`v1 -> v2` immutable revision + `PROSE_OVERRIDE_ACKNOWLEDGED` audit event).
2. Wire Wave 1's strict `verify_bundle_traceability` (`1 <= page <= doc.page_count` + `>= 0.80` excerpt verification against real extracted PDF page texts) directly into a live FastAPI endpoint (`GET /api/deals/{deal_id}/traceability`), the Workbench UI header, and `eval/run_benchmark.py`.

## Frozen Contracts (Already Updated on `main`)
Inspect `backend/app/contracts/schemas.py` and `frontend/src/lib/types.ts`:
- `AuditAction` includes `"PROSE_OVERRIDE_ACKNOWLEDGED"`.
- `ICNoteSection` includes `prose_override_acknowledged: bool = False` and `prose_override_rationale: str | None = None`.
- `TraceabilityReport` schema/interface exists with fields: `total_material_fields`, `passed_count`, `coverage_pct`, `all_passed`, `page_text_checked_count`, `failures`.

## Required Deliverables

### 1. Enforced Numeric Prose Export Gate (`backend/app/exports/word_exporter.py` & `backend/app/api/main.py`)
1. In `backend/app/exports/word_exporter.py`:
   - Define `class ProseVerificationError(ValueError):` storing `self.blocked_sections: list[dict[str, Any]]` (each entry `{"section_key": str, "section_name": str, "unverified_tokens": list[str]}`).
   - Add helper `find_unacknowledged_prose_blocks(bundle: DealBundle) -> list[dict[str, Any]]` returning applicable sections where `not sec.prose_numeric_verified and bool(sec.unverified_tokens) and not sec.prose_override_acknowledged`.
   - In `export_ic_note_docx(..., enforce_prose_gate: bool = True)`:
     - When `enforce_prose_gate` is `True`, call `find_unacknowledged_prose_blocks(bundle)` BEFORE writing the file; if non-empty, raise `ProseVerificationError(...)` with a concise message naming the blocked section keys and unverified tokens.
     - When rendering a section in `_add_section_narrative_block`:
       - If `not section_rec.prose_numeric_verified and section_rec.unverified_tokens and section_rec.prose_override_acknowledged`: render an amber callout box `"REVIEWER-ACKNOWLEDGED PROSE OVERRIDE"` showing the flagged tokens and `section_rec.prose_override_rationale` (respecting `AUDITOR` masking!).
       - Keep the red `"PROSE NUMERIC VERIFICATION WARNING"` callout when `enforce_prose_gate=False` (explicit draft bypass).
2. In `backend/app/api/main.py`:
   - Add Pydantic request model `AcknowledgeProseRequest(BaseModel)` (`actor: str = "DCM Reviewer"`, `reason: str`).
   - Add `POST /api/deals/{deal_id}/sections/{section_key}/acknowledge-prose` returning `DealBundle`:
     - Enforce **REVIEWER-only** RBAC: if `role != "REVIEWER"` (`AUDITOR` or `ANALYST`), raise `HTTPException(status_code=403, detail="Only REVIEWER role may acknowledge unverified numeric prose overrides.")`.
     - If `not req.reason or not req.reason.strip()`, raise `HTTPException(status_code=422, detail="Mandatory written rationale required to acknowledge numeric prose override.")`.
     - Load active revision (`404` if deal or `section_key` missing). Create a new immutable revision (`active_revision + 1`, never mutating `v1`), update the matching section with `revision_id=new_rev`, `prose_override_acknowledged=True`, `prose_override_rationale=req.reason.strip()`, persist via `store.save_revision`, and append `AuditEvent(action="PROSE_OVERRIDE_ACKNOWLEDGED", target_type="IC_SECTION", target_key=section_key, before_value="UNVERIFIED", after_value="ACKNOWLEDGED", reason=req.reason.strip(), ...)`.
   - In `GET /api/deals/{deal_id}/export/docx` and `GET /api/deals/{deal_id}/export/pdf`:
     - Accept optional `allow_unverified_prose: bool = Query(default=False)`.
     - Pass `enforce_prose_gate=not allow_unverified_prose` to `export_ic_note_docx(...)`.
     - Catch `ProseVerificationError as exc` and raise `HTTPException(status_code=409, detail={"message": str(exc), "blocked_sections": exc.blocked_sections})`!

### 2. Strict Live Traceability Endpoint & Benchmark Wiring (`traceability.py`, `api/main.py`, `eval/run_benchmark.py`)
1. In `backend/app/ingestion/traceability.py`:
   - Add `"page_text_checked_count": page_text_checked` to the dict returned by `verify_bundle_traceability(...)` (counting every non-null field whose `(doc_id, page_number)` was actually checked against `page_texts`), keeping all existing keys (`total_material_fields`, `passed_count`, `coverage_pct`, `all_passed`, `failures`) identical so `test_adversarial_24.py` continues passing 24/24!
   - Add a helper `extract_cited_pdf_page_texts(bundle: DealBundle) -> dict[tuple[str, int], str]` using `pypdfium2` (zero AGPL!) that reads ONLY the distinct cited 1-based physical pages for documents where `doc.stored_path` exists on disk, ends with `.pdf` (case-insensitive), and `1 <= page_number <= doc.page_count` (handling missing/non-PDF files gracefully without crashing).
2. In `backend/app/api/main.py`:
   - Add `GET /api/deals/{deal_id}/traceability` (`revision: int | None = Query(default=None)`, `x_user_role: str | None = Header(default="REVIEWER")`) returning `TraceabilityReport`:
     - Loads bundle (404 if missing), applies `mask_bundle_for_role(bundle, role)` for safe response, extracts cited PDF page texts ONLY for non-restricted docs when `role == "AUDITOR"` (or skips checking masked placeholder excerpts against restricted PDFs so `AUDITOR` doesn't get false mismatches on `[MASKED — RESTRICTED]` excerpts!), calls `verify_bundle_traceability(...)`, and returns `TraceabilityReport(**report)`.
3. In `eval/run_benchmark.py`:
   - Upgrade the `Source Traceability` calculation in `run_benchmark()` to call `verify_bundle_traceability(tonbo, page_texts=extract_cited_pdf_page_texts(tonbo))` so the benchmark checks real `1 <= page <= doc.page_count` AND `>= 0.80` excerpt grounding against the local PDFs (recording `page_text_checked_count` and `failures` in the JSON report!). Note: keep zero confidential literals in `eval/run_benchmark.py`.

### 3. Frontend Workbench UI (`api.ts`, `ICNoteTab.tsx`, `WorkbenchClient.tsx`)
1. In `frontend/src/lib/api.ts`:
   - Add `acknowledgeProseOverride(dealId: string, sectionKey: string, payload: AcknowledgeProsePayload, role: UserRole): Promise<DealBundle>`.
   - Add `getDealTraceability(dealId: string, role: UserRole, revision?: number | null): Promise<TraceabilityReport>`.
2. In `frontend/src/components/tabs/ICNoteTab.tsx`:
   - Handle the three prose-gate states cleanly on every section card:
     - **Verified (`sec.prose_numeric_verified`):** existing green `Prose Numbers Verified` pill.
     - **Reviewer-Acknowledged (`!sec.prose_numeric_verified && sec.prose_override_acknowledged`):** amber `Prose Override Acknowledged` pill displaying `sec.prose_override_rationale`.
     - **Export Blocked (`!sec.prose_numeric_verified && sec.unverified_tokens.length > 0 && !sec.prose_override_acknowledged`):** crisp red `Export Blocked - Unverified Tokens (N)` banner listing `sec.unverified_tokens`, plus an inline **Acknowledge Override with Mandatory Rationale** input + button when `role === "REVIEWER"` (showing a clear read-only note for `ANALYST` and `AUDITOR` that only `REVIEWER` can unblock Word/PDF export).
3. In `frontend/src/components/WorkbenchClient.tsx`:
   - Fetch `getDealTraceability(bundle.deal.deal_id, role, activeRevision)` alongside the active deal and display a compact **Strict Traceability** pill in the deal status strip (e.g. `Traceability 100% (112/112)` in emerald when `all_passed`, or amber with failure count when not).
   - Ensure export error handling surfaces `HTTP 409` prose-gate details clearly in the UI status/error banner if a user attempts Word/PDF export while an unverified section is unacknowledged.

### 4. Dedicated Verification Suite (`backend/tests/test_prose_traceability_gates.py`)
Write focused, synthetic-only pytest tests (ZERO confidential AU Bank figures!) verifying:
1. `export_ic_note_docx` raises `ProseVerificationError` with exact `blocked_sections` on an unverified section, succeeds when `enforce_prose_gate=False`, and succeeds when `prose_override_acknowledged=True` (including rationale text inside the generated `.docx`).
2. `GET /api/deals/{id}/export/docx` returns `HTTP 409` when unverified prose is unacknowledged, `HTTP 200` when `allow_unverified_prose=true`, and `HTTP 200` after `REVIEWER` acknowledges!
3. `POST /api/deals/{id}/sections/{key}/acknowledge-prose` returns `403` for `AUDITOR`, `403` for `ANALYST`, `422` for blank rationale, and `200` for `REVIEWER` creating immutable `v2` (leaving `v1` untouched!) and appending `PROSE_OVERRIDE_ACKNOWLEDGED` to `audit_events`.
4. `GET /api/deals/{id}/traceability` returns `TraceabilityReport` (`all_passed=True`, `100.0%`) on a valid synthetic bundle AND catches an out-of-range page or hallucinated excerpt against a real temporary PDF created cleanly in `tmp_path` (using `reportlab`-free pure minimal PDF bytes or `pypdfium2` / `python-docx` -> no extra deps needed — or write a tiny valid 1-page PDF fixture in pure Python!).
5. `AUDITOR` calling `GET /api/deals/{id}/traceability` does not crash or leak restricted excerpts.

## Done Gate (Run ALL inside worktree `<WORKTREE_ROOT>` before exiting)
1. Privacy grep MUST return zero matches:
   `git grep -n -E '<REDACTED_AU_PAIDUP_CR>|19626\.95|21708\.57|902\.71|2328\.84|16\.82|<LOCAL_WORKSPACE>' -- config/ backend/ frontend/ eval/`
2. Backend lint & pytest (with `PYTHONPATH=<WORKTREE_ROOT>\backend`):
   - `<REPO_ROOT>\backend\.venv\Scripts\ruff.exe check --no-cache backend eval` -> exit 0
   - `<REPO_ROOT>\backend\.venv\Scripts\pytest.exe backend\tests\test_prose_traceability_gates.py backend\tests\test_adversarial_24.py -v` -> 100% passed
   - `<REPO_ROOT>\backend\.venv\Scripts\pytest.exe backend\tests -k "not official" -q` -> 100% passed
3. Frontend typecheck (`npm --prefix frontend run typecheck` -> exit 0; note `next build` may require internet for Google Fonts inside sandbox, which Orchestrator will re-verify unsandboxed).
4. Write valid JSON matching `docs/packets/packet_result.schema.json` to `-o`.
