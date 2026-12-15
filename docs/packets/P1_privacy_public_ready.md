# Packet P1 — Public-Repo Confidentiality Scrub, Local Baseline Override & PII Scrubber

- **Branch:** `feat/privacy-public-ready` (worktree `<WORKTREE_ROOT>`)
- **Executor Node:** `PC1-Codex` (`codex-cli 0.166.0`, `model_reasoning_effort="high"`)
- **Allowed Paths (WRITE ONLY HERE):**
  - `config/policy_rules.au_v1.yaml`
  - `backend/app/engine/policy.py`
  - `backend/app/exports/_helpers.py`
  - `backend/app/exports/excel_exporter.py`
  - `backend/app/exports/word_exporter.py`
  - `backend/app/exports/audit_exporter.py`
  - `backend/app/api/demos.py`
  - `backend/app/api/main.py`
  - `frontend/src/lib/api.ts`
  - `frontend/src/components/tabs/PolicyBidTab.tsx`
  - `eval/tonbo_gold.json`
  - `eval/run_benchmark.py`
  - `eval/EVALUATION_REPORT.md`
  - `eval/evaluation_report.json`
  - `backend/tests/test_foundation.py`
  - `backend/tests/test_engine_faults.py`
  - `backend/tests/test_exports.py`
  - `backend/tests/test_api_e2e.py`
  - `backend/tests/test_ingestion.py`
- **Forbidden Paths (NEVER EDIT):**
  - `backend/app/contracts/` (already updated cleanly by Orchestrator)
  - `backend/app/ingestion/`, `backend/app/extraction/`, `backend/app/engine/calculator.py`, `backend/app/engine/cascade.py`, `backend/app/storage/`
  - `AGENTS.md`, `docs/`, `.gitignore`, `.github/`, `docker-compose.yml`

## Objective
AUreka Hackathon rules (Dec 14 email) mandate making our GitHub repository **public** by Dec 20, while `05_Read_Me.docx` and `AGENTS.md` strictly forbid publishing confidential AU Bank internal figures or personal machine paths. Remove every hardcoded AU Bank internal capital/CME/pipeline number (`<REDACTED_AU_PAIDUP_CR>`, `<REDACTED_AU_NETWORTH_CR>`, `<REDACTED_AU_CAPFUNDS_CR>`, `<REDACTED_AU_CME_CR>`, `<REDACTED_AU_MB_PIPE_CR>`, `<REDACTED_AU_EQ_PORT_CR>`) and personal `<LOCAL_WORKSPACE>\...` path from all tracked files by routing confidential bank baselines cleanly through untracked `config/local_baselines.yaml`, add a working `/api/config/baselines` endpoint + frontend integration, and implement the regex PII/secret scrubber in `audit_exporter.py` (`docs/02` §7).

## Frozen Contracts & Existing Files
- Read `AGENTS.md`, `backend/app/contracts/schemas.py` (`BidSimulationRequest` lines 346-357 now default `existing_mainboard_pipeline_cr: str | None = None` and `existing_equity_portfolio_cr: str | None = None`), and `config/local_baselines.example.yaml`.
- Do NOT inspect or commit anything under `Resources_by_AUbank/`.
- Note that in the worktree, `config/local_baselines.yaml` is gitignored (not present unless `AURIC_LOCAL_BASELINES_PATH` is set or copied locally). Every unit test MUST pass cleanly BOTH without `config/local_baselines.yaml` (CI/public clone mode) AND when `config/local_baselines.yaml` exists!

## Required Deliverables

### 1. Externalize Bank Capital / CME Baselines (`config/policy_rules.au_v1.yaml`, `backend/app/engine/policy.py`, `exports/`)
1. Update `config/policy_rules.au_v1.yaml` `bank_capital_defaults` to clean illustrative synthetic benchmark defaults (zero real AU Bank figures):
   - `paid_up_capital_and_reserves_cr: "20000.00"`
   - `net_worth_cr: "19500.00"`
   - `capital_funds_tier1_tier2_cr: "22000.00"`
   - `existing_cme_total_cr: "900.00"`
   - `existing_cme_pct_net_worth: "4.50"`
   - `existing_cme_as_on: "2026-09-30"`
   - `existing_direct_equity_cme_cr: "15.00"`
   - `existing_mainboard_pipeline_cr: "2300.00"`
   - `existing_sme_pipeline_cr: "0"`
   Add a concise YAML comment noting these are illustrative public/CI benchmark defaults and that real bank baselines override them from untracked `config/local_baselines.yaml` (or `AURIC_LOCAL_BASELINES_PATH`).
2. In `backend/app/engine/policy.py`:
   - In `load_policy_config`: after loading the base YAML, resolve optional local override path from `os.getenv("AURIC_LOCAL_BASELINES_PATH")` or `Path(config_path).resolve().parent / "local_baselines.yaml"`. If that file exists, merge its `bank_capital_defaults` dictionary into `cfg["bank_capital_defaults"]`. Keep zero network imports in `backend/app/engine/` (`ast` guard test must still pass!).
   - In `_bank_capital_baselines`, also expose `"existing_direct_equity_cme_cr"`, `"existing_mainboard_pipeline_cr"`, and `"existing_sme_pipeline_cr"` using `_field_cr(...)` fallback -> `defaults` (synthetic `"15.00"`, `"2300.00"`, `"0"`).
   - In `_compute_bid_mechanics` and `simulate_bid` and `evaluate_policy`:
     Accept optional `baselines: dict[str, Decimal] | None = None` in `_compute_bid_mechanics`. When `bid_request.existing_mainboard_pipeline_cr is None`, fall back to `baselines["existing_mainboard_pipeline_cr"]`; when `bid_request.existing_equity_portfolio_cr is None`, fall back to `baselines["existing_direct_equity_cme_cr"]`. Explicit `"0"` stays `Decimal("0")`.
3. In `backend/app/exports/_helpers.py`, `excel_exporter.py`, `word_exporter.py`:
   - Update `DEFAULT_BANK_CAPITAL` and all fallback strings from `"<REDACTED_AU_PAIDUP_CR>"`, `"<REDACTED_AU_NETWORTH_CR>"`, `"<REDACTED_AU_CAPFUNDS_CR>"`, `"<REDACTED_AU_CME_CR>"`, `"<REDACTED_AU_MB_PIPE_CR>"`, `"<REDACTED_AU_EQ_PORT_CR>"` to the matching illustrative defaults (`"20000.00"`, `"19500.00"`, `"22000.00"`, `"900.00"`, `"2300.00"`, `"15.00"`), and read `existing_direct_equity_cme_cr` & `existing_mainboard_pipeline_cr` from `policy_cfg.get("bank_capital_defaults", DEFAULT_BANK_CAPITAL)` so local `local_baselines.yaml` automatically populates exact AU Bank baselines on PC #1!

### 2. Clean Synthetic Demos, API Endpoint & Frontend Config Fetch (`demos.py`, `main.py`, `api.ts`, `PolicyBidTab.tsx`)
1. In `backend/app/api/demos.py`:
   - Replace hardcoded `"<REDACTED_AU_CME_CR>"`, `"<REDACTED_AU_MB_PIPE_CR>"`, `"<REDACTED_AU_EQ_PORT_CR>"` in `build_synthetic_cascade_deal`, `build_sme_demo_deal`, and `build_tonbo_official_deal` with values pulled cleanly from `load_policy_config()["bank_capital_defaults"]` (and omit `existing_mainboard_pipeline_cr` / `existing_equity_portfolio_cr` or set from `bank_defaults` in `BidSimulationRequest`!). For synthetic demos' mock `CME_Summary.pptx` field `cme_existing_exposure_cr`, use explicit synthetic `"880.00"` (not `"<REDACTED_AU_CME_CR>"`), and mark its excerpt `"SYNTHETIC DEMO CME Exposure: Rs. 880.00 Cr"`.
   - Note: `DEFAULT_OFFICIAL_PACK_DIR` in `demos.py` already uses relative `_REPO_ROOT / "Resources_by_AUbank" / ...` + `os.getenv("AURIC_OFFICIAL_PACK_DIR")`, which does NOT contain `<LOCAL_WORKSPACE>\...`. Leave that relative fallback intact.
2. In `backend/app/api/main.py`:
   - Add `GET /api/config/baselines` accepting `x_user_role: str | None = Header(default="REVIEWER")`.
   - When role is `AUDITOR`, return all numeric baseline values masked as `MASKED_PLACEHOLDER` (preserving `existing_cme_as_on`). When `REVIEWER` or `ANALYST`, return `load_policy_config()["bank_capital_defaults"]`.
   - Update `_build_deal_bid_request` so it reads `existing_cme_total_cr` / pipeline defaults cleanly if not in fields (or passes `None` so `simulate_bid` resolves from `baselines`).
3. In `frontend/src/lib/api.ts` and `frontend/src/components/tabs/PolicyBidTab.tsx`:
   - Add `getBankBaselines(role: UserRole)` calling `/api/config/baselines` with `X-User-Role`.
   - Replace ALL hardcoded `"<REDACTED_AU_MB_PIPE_CR>"` and `"<REDACTED_AU_EQ_PORT_CR>"` literals in `PolicyBidTab.tsx` with baseline values loaded via `/api/config/baselines` (with safe illustrative fallback `"2300.00"` / `"15.00"`, and showing `[MASKED — RESTRICTED]` placeholder nicely when `AUDITOR`!).

### 3. Regex PII & Secret Scrubber (`backend/app/exports/audit_exporter.py`)
1. Implement `scrub_pii_text(text: str | None) -> str | None` in `audit_exporter.py`:
   - Mask Indian PAN (`\b[A-Z]{5}[0-9]{4}[A-Z]\b`) -> `"[REDACTED-PAN]"`.
   - Mask API/token secrets (`\bsk-[A-Za-z0-9_-]{12,}\b`, `\bgh[pousr]_[A-Za-z0-9]{12,}\b`) -> `"[REDACTED-KEY]"`.
   - Mask personal email addresses (`\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b`) -> `"[REDACTED-EMAIL]"`.
   - Mask Indian mobile numbers ONLY when clearly formatted as a phone number (e.g., `(?:\+91[\s\-]?)[6-9]\d{4}[\s\-]?\d{5}\b` or `\b(?:mobile|mob|phone|tel|contact)\s*[:\-]?\s*(?:0)?[6-9]\d{9}\b`) -> `"[REDACTED-PHONE]"` — **explicitly preserve** numeric decimals (`1234567890.00`), share counts (`57282100`), and corporate CINs (`U26700KA2003PLC033043`).
2. Call `scrub_pii_text` inside `mask_bundle_for_role` when `role != "REVIEWER"` across `fld.citation.excerpt`, `fld.caveat`, `ev.reason`, `exc.summary`, `exc.resolution_rationale`, `cmt.body`, `sec.narrative`, and `src.excerpt`. Also export `scrub_pii_text` in `backend/app/exports/__init__.py` if needed (or import directly from `app.exports.audit_exporter`).

### 4. Clean Tests & Evaluation Configs (`eval/` & `backend/tests/`)
1. Remove hardcoded `cme_existing_exposure_cr: "<REDACTED_AU_CME_CR>"` from tracked `eval/tonbo_gold.json` (instead, let `eval/run_benchmark.py` load optional `eval/tonbo_gold.local.json` if present to validate local confidential CME fields, while keeping public-filing Tonbo fields in `tonbo_gold.json`!).
2. In `eval/run_benchmark.py`:
   - Read `bank_defaults` from `load_policy_config()["bank_capital_defaults"]` instead of hardcoding `"<REDACTED_AU_MB_PIPE_CR>"` / `"<REDACTED_AU_EQ_PORT_CR>"`.
   - Dynamically compute expected `Limits!F6/J6/F7/J7` Excel verification targets from `load_policy_config()["bank_capital_defaults"]` using `Decimal`.
   - Replace `Resources_by_AUbank/` in `EVALUATION_REPORT.md` markdown line with `"Local organiser pack directory (strictly gitignored)"`, and scrub `"<REDACTED_AU_CME_CR>"` from `eval/evaluation_report.json` / `eval/EVALUATION_REPORT.md` if re-generated or regenerate cleanly if local pack is absent (or skip overwriting existing `eval/evaluation_report.json` — Wait: check carefully! If `config/local_baselines.yaml` is NOT in worktree, remove `"<REDACTED_AU_CME_CR>"` cleanly from `eval/evaluation_report.json` & regenerate `eval/` on public gold cleanly ONLY if Tonbo pack is accessible or update `eval/evaluation_report.json` cleanly to match `tonbo_gold.json`!).
3. In `backend/tests/test_foundation.py`, `test_engine_faults.py`, `test_exports.py`, `test_api_e2e.py`, `test_ingestion.py`:
   - Replace `"<REDACTED_AU_CME_CR>"`, `"<REDACTED_AU_PAIDUP_CR>"`, `"<REDACTED_AU_NETWORTH_CR>"`, `"<REDACTED_AU_CAPFUNDS_CR>"`, `"<REDACTED_AU_MB_PIPE_CR>"`, `"<REDACTED_AU_EQ_PORT_CR>"` in synthetic test fixtures and assertions with explicit synthetic figures (`"900.00"`, `"20000.00"`, `"19500.00"`, `"22000.00"`, `"2300.00"`, `"15.00"`) or dynamic `load_policy_config()` calls (and pass explicit test `policy_config` in unit tests so tests NEVER depend on whether `local_baselines.yaml` exists!).
   - Replace `r"<REPO_ROOT>\Resources_by_AUbank\..."` in `backend/tests/test_ingestion.py` line 48 with `Path(os.getenv("AURIC_OFFICIAL_PACK_DIR") or str(Path(__file__).resolve().parents[2] / "Resources_by_AUbank" / "Hackathon Final (1)02e060b" / "Hackathon Final" / "usecase 2_IPO Working Note"))`.
   - Add dedicated unit tests verifying:
     (a) `load_policy_config()` merges an optional `local_baselines.yaml` override without affecting the default YAML;
     (b) `scrub_pii_text()` masks PAN/phone/email/API keys while preserving SEBI CIN `U26700KA2003PLC033043` and numeric amounts like `57282100`;
     (c) `GET /api/config/baselines` returns unmasked baselines for `REVIEWER` and masked `[MASKED — RESTRICTED]` for `AUDITOR`.

## Done Gate (Run ALL inside worktree `<WORKTREE_ROOT>` before exiting)
1. Privacy grep MUST return zero matches across tracked code/config/frontend/tests:
   `git grep -n -E '<REDACTED_AU_PAIDUP_CR>|19626\.95|21708\.57|902\.71|2328\.84|16\.82|<LOCAL_WORKSPACE>' -- config/ backend/ frontend/ eval/ README.md`
2. Backend lint & non-official pytest (and AST engine check):
   `<REPO_ROOT>\backend\.venv\Scripts\ruff.exe check backend eval`
   `<REPO_ROOT>\backend\.venv\Scripts\pytest.exe backend\tests -k "not official" -v`
3. Frontend typecheck & build:
   Run `npm --prefix frontend ci` (or ensure `node_modules` junction if absent in worktree) -> `npm --prefix frontend run typecheck` -> `npm --prefix frontend run build`.
4. Commit cleanly onto `feat/privacy-public-ready` (author `Dev Kumar Sharma <devkumar31478@gmail.com>`) and write valid JSON matching `docs/packets/packet_result.schema.json` to the `-o` output path.

## Escalation Rule
If a change to `backend/app/contracts/` or `frontend/` layout outside `PolicyBidTab.tsx`/`api.ts` is needed, stop and report `"status": "blocked"` in `schema_change_requests`.
