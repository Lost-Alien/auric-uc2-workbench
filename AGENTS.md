# AGENTS.md — Repository Constitution (`The Orchestrators` · AUreka UC2)

> **Project:** IPO Committee Review Workbench — AI-Powered IPO Note & Investment Working Automation (AU Small Finance Bank · AUreka Hackathon 2026 · Track UC2).  
> **Role Hierarchy:** Antigravity (PC #1) is the **Orchestrator / Lead Reviewer**. Codex CLI & teammate agents are **scoped Executors** assigned to isolated Git worktrees/branches via Task Packets in `docs/packets/`.

---

## 1. Non-Negotiable UC2 Domain Rules

Every line of code, prompt, schema, and export MUST obey these invariants:

1. **Three Strict Boundaries:**
   - **AI (LLM / VLM):** Suggests structured field extractions (with page/section citations) and drafts narrative prose grounded solely in verified fact IDs.
   - **Deterministic Python (`decimal.Decimal`):** Performs **all** numerical calculations, unit conversions, rounding (display-only; compute on unrounded inputs), policy checks, and conflict detection. **Zero LLM calls inside `backend/app/engine/`.**
   - **Human Reviewer:** Resolves every source conflict, overrides values with mandatory rationale, and approves outputs. **The system NEVER makes or executes an investment decision.**
2. **No Silent Conflict Resolution:** Source hierarchy (`RHP > Exchange/Issuer/BRLM > Anchor > Investment Policy > Public Snapshots > Previous Notes`) indicates precedence guidance only. Any material disagreement between sources MUST create an `ExceptionRecord` until resolved by a human.
3. **No Fabricated Data or Clause IDs:** Missing mandatory fields are stored as `null` and flagged `critical` or `non_critical` — never zeroed or guessed. Missing Investment Policy clause IDs (until the official redacted policy arrives in Prototype Phase) MUST remain `UNVERIFIED_CLAUSE` and evaluate to `manual_review` where rules/inputs are uncertain.
4. **Immutable Auditability (Zero Overwrites):** Original source documents and raw extractions are append-only/immutable. Reviewer edits create a new revision (`v1 -> v2`) plus an `AuditEvent` (`who, action, before, after, reason, source, timestamp, version`).
5. **100% Source Traceability:** Every material fact in the UI, Excel IPO Working, and Word/PDF Draft IC Note links to `document_id`, `file_name`, `page_number`, `section`, and `excerpt` / page-crop image.
6. **Evidence Separation:** Clearly tag every output item as `[EXTRACTED]`, `[CALCULATED]`, or `[AI NARRATIVE]`.
7. **Synthetic Data Honesty:** Clearly label synthetic test fixtures as `SYNTHETIC DEMO DATA`. Never present third-party portal previews or synthetic fixtures as AU Bank's official input pack.

---

## 2. Licensing & Legal Hygiene (Strict)

- **Zero AGPL / Unlicensed Code Copying:**
  - Do **NOT** use `PyMuPDF` (`fitz` — GNU AGPL v3.0). Use `pypdfium2` (Apache-2.0 / BSD-3-Clause) + `pdfplumber` (MIT) + `Docling` (MIT).
  - Do **NOT** use `surya-ocr` weights in commercial architecture (OpenRAIL-M revenue cap). Use `PaddleOCR` (Apache-2.0 code + weights) with optional cloud/local VLM fallback.
  - Do **NOT** copy source code from `rohanbeingsocial/ipo-radar` (no license) or `AkshatTm/Vidura-IPO-X-Ray` (unverified availability/license). Write clean, original, task-specific code.
- **Privacy:** Never commit personal WhatsApp exports (`chat.md`, `chat.txt`), invite links, personal emails, API keys, `.env` files, or confidential organiser datasets into any public repository.

---

## 3. Coding Style & Engineering Standards

- Prefer **short, readable code** with straightforward names and familiar idioms.
- Prioritise **correctness, type safety, and clarity** over clever compression or premature abstractions.
- Use `decimal.Decimal` (serialized as exact strings in JSON) for every monetary value, share count, price, ratio, and percentage — **never binary `float`** for financial math.
- Write task-specific, minimal solutions. Do not add unused frameworks, speculative plugins, or broad refactors outside your assigned Task Packet.
- Keep comments concise: explain *why* (policy edge case, unit rule), not *what*.

---

## 4. Strict Git & Identity Policy

- **Author / Committer (Lead pushes):**
  - `user.name`: `"Dev Kumar Sharma"`
  - `user.email`: `"devkumar31478@gmail.com"`
  - GitHub account: **`Lost-Alien`** (`https://github.com/Lost-Alien/<repo>.git`)
- **Copyright headers / manifests:** `Copyright (c) Dev Kumar Sharma` (team credit: `The Orchestrators`).
- **Branching:**
  - `main` is protected/stable — **never commit unreviewed code directly to `main`.**
  - Every executor works in its own branch & Git worktree:
    - `feat/ingestion-ocr` -> `backend/app/ingestion/`
    - `feat/extraction-rag` -> `backend/app/extraction/`
    - `feat/calc-policy` -> `backend/app/engine/`
    - `feat/exports` -> `backend/app/exports/`
    - `feat/frontend-ui` -> `frontend/`
    - `feat/eval-qa` -> `eval/` and `backend/tests/`
- **Frozen Contracts:** `backend/app/contracts/` and `docs/03_DATA_CONTRACTS_AND_SCHEMAS.md` may **only** be modified by the Orchestrator. If an executor needs a schema change, stop and report it in the packet output JSON.

---

## 5. Verification Gates (Must Pass Before Reporting Done)

When backend/frontend folders exist, every executor MUST run the relevant checks before marking a task complete:

- **Backend Python:**
  - `uv run ruff check backend/`
  - `uv run pytest backend/tests/ -q`
- **Frontend TypeScript:**
  - `npm --prefix frontend run typecheck` (or `npx tsc --noEmit`)
  - `npm --prefix frontend run build`
- **Determinism check (Lane 3 — `engine/`):** zero imports of `openai`, `anthropic`, `google.genai`, `boto3`, `ollama`, `httpx`, or `requests`.

---

## 6. Authoritative Documentation Map

Read these before writing code:
1. [00_MASTER_EXECUTION_PLAN.md](docs/00_MASTER_EXECUTION_PLAN.md) — Deadlines, sprint plans, team roles, risk register.
2. [01_PRD_AND_REQUIREMENTS.md](docs/01_PRD_AND_REQUIREMENTS.md) — Complete UC2 requirements matrix, SEBI/RBI context, rubric targets.
3. [02_ARCHITECTURE_AND_STACK.md](docs/02_ARCHITECTURE_AND_STACK.md) — System architecture, licenses, bilingual OCR, pluggable LLM, cascade DAG.
4. [03_DATA_CONTRACTS_AND_SCHEMAS.md](docs/03_DATA_CONTRACTS_AND_SCHEMAS.md) — Canonical schemas, formulas, policy YAML, synthetic fixture, API spec.
5. [04_ORCHESTRATION_MULTI_DEVICE.md](docs/04_ORCHESTRATION_MULTI_DEVICE.md) — Multi-device control, verified `codex exec` commands, packet template.
6. [05_PPT_MASTER_BLUEPRINT.md](docs/05_PPT_MASTER_BLUEPRINT.md) — 12-slide Idea Deck spec + HackerEarth submission copy.
7. [06_EVALUATION_AND_BENCHMARK_PLAN.md](docs/06_EVALUATION_AND_BENCHMARK_PLAN.md) — Gold benchmark & acceptance measurement harness.
8. [HACKEREARTH_PORTAL_SNAPSHOT.md](context/HACKEREARTH_PORTAL_SNAPSHOT.md) — Verified Dec 7 portal extraction.

---

## 7. Orchestrator Self-Audit & Limitation Guardrails (Mandatory Pre-Flight)

Every major deliverable (decks, submission copy, schemas, calculations, exports, and demo artifacts) MUST pass these 7 permanent anti-mistake checks before reporting "done":

1. **Zero Mental Math (Python `Decimal` Mandatory):** Never eyeball financial figures, lot-floored bid caps, headroom (`pre-bid available` vs `post-bid remaining`), date durations, or chart/SVG coordinates. Run a Python `decimal.Decimal` verification script first, and always **floor** strict-inequality caps (e.g., strict `< 1%` bank holding cap must NEVER round up to `1.0000%`).
2. **Cross-Artifact Consistency Check:** Before finalizing any multi-slide deck, spec, or export, run a script/grep checking that every filename, tab name, metric value, fault code, and source citation agrees 100% across all slides, speaker notes, forms, and code. Never collapse two distinct error codes onto one ambiguous arrow.
3. **Indian ECM & Banking Domain Sanity Check:** Verify regulatory and market facts before publishing examples:
   - Mainboard book-built RHPs omit the price band under SEBI ICDR; price bands originate from post-RHP statutory newspaper ads (*Financial Express* EN / *Jansatta* HI) and exchange filings.
   - Distinguish `DRHP` (draft) vs `RHP` (final Red Herring Prospectus used for IPO appraisal).
   - Scheduled banks never treat unregulated Grey Market Premium (GMP) as an approved data source.
4. **Mandatory Cold-Eyes Adversarial Audit:** Author self-review misses cross-slide contradictions and confirmation bias. Before final publish or milestone sign-off, run an independent read-only hostile auditor (`research` subagent or `codex exec --sandbox read-only`) explicitly instructed to break our math, logic, and domain claims with exact line citations.
5. **Anti-AI-Writing Gate (External Copy & Decks):** Audit all external-facing text against *Wikipedia: Signs of AI writing* — zero em dashes (`—`), zero AI buzzword puffery, no bold-colon bullet factories in prose, sentence-case headings, and plain technical language.
6. **Verify Rendered Outputs, Not Source Alone:** Visually inspect every modified slide PNG via `read_file`, run `pypdfium2` text/glyph/latency checks on rebuilt PDFs, recalculate `.xlsx` exports via headless LibreOffice (`soffice`) against the `Decimal` oracle, and verify browser claims strictly against `BROWSER_HOST_FACTS`.
7. **Windows PowerShell 5.1 Scripting Hygiene:** Never pass nested quotes inside `python -c "..."` or multiline quoted prompts as positional CLI arguments in PowerShell 5.1; always pipe via single-quoted here-strings (`@' ... '@ | python -`) or file stdin (`Get-Content $file -Raw | codex exec ... -`).
