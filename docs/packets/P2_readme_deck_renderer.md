# Packet P2 - Public Evaluator README & Reproducible Prototype Deck Renderer

- **Branch:** `feat/readme-deck-renderer`
- **Executor Node:** `Dell` (`<CLEANROOM_WIN10_NODE>`, `<CLEANROOM_DECK_DIR>\repo`, Codex Plus CLI)
- **Allowed Paths (WRITE ONLY HERE):**
  - `README.md`
  - `submission/render_prototype_deck.py`
- **Forbidden Paths (NEVER EDIT):**
  - Everything inside `backend/`, `frontend/`, `config/`, `eval/`, `docs/`, `AGENTS.md`, `.github/`, `docker-compose.yml`, `submission/prototype_deck.html`, `submission/PROTOTYPE_SLIDE_MANIFEST.md`, `submission/deck_v4.html`, `submission/render_deck_v4.py`.

## Objective
1. Upgrade `README.md` into a crisp, institutional-grade public repository guide ready for AU Bank DCM judges and external HackerEarth reviewers when `https://github.com/Lost-Alien/auric-uc2-workbench` goes Public on Dec 20.
2. Author `submission/render_prototype_deck.py` modeled directly on `submission/render_deck_v4.py` so PC #1 (or any evaluator) can reproducibly build BOTH `submission/AURIC_AUreka_UC2_Prototype_Deck.pdf` (feather-light vector PDF) and `submission/AURIC_AUreka_UC2_Prototype_Deck.pptx` (16:9 widescreen PPTX with all 12 speaker notes parsed verbatim from `submission/PROTOTYPE_SLIDE_MANIFEST.md`) using zero-AGPL libraries (`Chromium/Edge headless` + `pypdfium2` + `Pillow` + `python-pptx`).

## Strict Rules (Read First!)
- **ZERO Confidential Literals:** NEVER put AU Bank's internal capital, CME, or pipeline figures anywhere in `README.md` or `submission/render_prototype_deck.py`. In `render_prototype_deck.py`, validate zero confidential literals by comparing SHA-256 hashes of decimal tokens (same clean pattern as `.github/workflows/ci.yml`), NEVER writing plaintext internal values in code!
- **ZERO Personal Paths:** Never write `<LOCAL_WORKSPACE>\...` or personal usernames/local machine paths anywhere.
- **Anti-AI Writing Gate (`AGENTS.md` §7 Rule 5):** ZERO em dashes (`—` / `\u2014`) anywhere in `README.md` or `render_prototype_deck.py` docstrings/comments! Plain technical English, sentence-case headings, zero marketing puffery ("delve", "game-changer", "seamless", "holistic", "revolutionize").
- **ONLY Verified Measured Numbers (`eval/EVALUATION_REPORT.md` + Wave 1 merged state):**
  - Extraction Accuracy: `100.0%` (`35/35` public-gold Tonbo fields; confidential CME baseline kept in gitignored local override)
  - Numerical Accuracy: `100.0%` (`13/13` gold metrics) + `560` live Excel `=` formulas (`0` LibreOffice errors; `10/10` Python `Decimal` oracle cells matched)
  - Source Traceability: `100.0%` (`112/112` material facts linked to document, page & excerpt; plus strict `backend/app/ingestion/traceability.py` page-range & `>= 0.80` excerpt check)
  - Policy Compliance: `100.0%` (`12/12` real AU Bank clauses across Mainboard Sec. vi 14 rules + SME Sec. vii 6 rules + Sec. VI Stop-Loss + Sec. V Delegated Authority)
  - Output Completeness: `100.0%` (`10/10` tagged IC Note sections) + SME Demo workbook (`288` live Excel `=` formulas, `0` LibreOffice errors)
  - Productivity: `89.5%` time reduction (`8.10s` cached rerun + `3.75s` export + `25.0m` estimated human DCM review vs `240.0m` manual baseline; cold ingest `78.8s` disclosed transparently)
  - Test Suite & Live Cascade: `8.9 ms` BFS revision cascade (`v1 -> v2` immutable), `85` pytest tests passing locally (`82` clean-room CI tests + `3` official-pack tests; includes 24-case adversarial QA suite `test_adversarial_24.py` and AST zero-LLM engine guard), `ruff` `0` errors, `tsc --noEmit` `0` errors.

## Required Deliverables

### 1. `README.md`
Inspect existing `README.md`, `docker-compose.yml`, `.github/workflows/ci.yml`, `config/local_baselines.example.yaml`, `eval/EVALUATION_REPORT.md`, and `eval/P4_CLEANROOM_QA_REPORT.md`. Structure `README.md` cleanly with:
- Title, AUreka Hackathon 2026 Track UC2 subtitle, Team The Orchestrators roster, Author/Maintainer (`Dev Kumar Sharma <devkumar31478@gmail.com>`, GitHub `Lost-Alien`), and core non-negotiable governance statement (decision-support only, humans own every investment decision).
- **Three Strict Architectural Planes** (`AI Plane` / `Deterministic Decimal Plane` / `Governance & Audit Plane`) with a concise ASCII/text or Mermaid diagram showing the 7-stage pipeline and trust boundaries (`INTERNAL_REDACTED`/`RESTRICTED` pinned to local GPU/offline mock).
- **Commercial-Safe Zero-AGPL Stack Table** (`fastapi`, `pypdfium2`, `pdfplumber`, `rapidocr-onnxruntime`, `openpyxl`, `python-docx`, `python-pptx`, LibreOffice, `decimal.Decimal`, `sqlite3`, `Next.js 15`).
- **Quick Start (Two Clean Paths):**
  - Option A: Windows One-Command Launcher (`.\start_auric.ps1`)
  - Option B: One-Command Docker Stack (`docker compose up --build`, explaining `AURIC_LLM_MODE=offline_mock` default and ports `3000` / `8000`)
  - Option C: Manual Python `uv` + Node terminals
- **Local Bank Baselines & Official Pack Setup (Confidentiality-Safe):**
  - Explain clearly how external clones run immediately on synthetic public defaults (`config/policy_rules.au_v1.yaml` + built-in Synthetic Cascade `BharatOptics` & SME `NovaPrecision` demos), while AU Bank / local evaluators drop confidential files into gitignored `config/local_baselines.yaml` (copied from `config/local_baselines.example.yaml`) and set `AURIC_OFFICIAL_PACK_DIR`.
- **Reproducible Evaluation & 5-Gate Automated CI:**
  - Exact verified scorecard table (matching `eval/EVALUATION_REPORT.md` 100%) with honest limitations box.
  - Table of all 5 `.github/workflows/ci.yml` automated gates (`engine-purity-check`, `license-check`, `privacy-guard`, `backend-lint-test`, `frontend-check`) + exact local commands (`ruff`, `pytest`, `typecheck`, `build`, `eval/run_benchmark.py`).
- **Governance, RBAC & Prototype Deck Reproduction:**
  - Document `X-User-Role` (`ANALYST` / `REVIEWER` / `AUDITOR`), `GET /api/config/baselines` role masking, `scrub_pii_text`, immutable SQLite `ABORT` triggers, and one-command deck generation (`python submission/render_prototype_deck.py`).
- Footer: `Copyright (c) Dev Kumar Sharma.`

### 2. `submission/render_prototype_deck.py`
Inspect `submission/render_deck_v4.py` and `submission/PROTOTYPE_SLIDE_MANIFEST.md` first! Implement a clean, self-contained zero-AGPL Python 3.12 CLI script:
- `parse_speaker_notes(manifest_path: Path) -> list[str]`: parses all 12 slide notes (`### Slide 01:` through `### Slide 12:`) from `submission/PROTOTYPE_SLIDE_MANIFEST.md`, stripping markdown heading syntax and returning a 12-item list (asserting `len(notes) == 12`).
- `find_browser() -> Path`: searches standard Windows/Linux/macOS Chrome/Chromium/Edge paths (`CHROME_PATH` env var override supported).
- `render_vector_pdf(browser: Path, html_path: Path, pdf_path: Path) -> None`: headless Chromium `--print-to-pdf` with `--no-pdf-header-footer --run-all-compositor-stages-before-draw --virtual-time-budget=12000`.
- `verify_pdf(pdf_path: Path, expected_pages: int = 12) -> None`: uses `pypdfium2` to verify exact page count (`12`), zero replacement glyphs (`\ufffd`), zero em dashes (`\u2014`), zero personal paths (`<LOCAL_WORKSPACE>`), and zero confidential baseline hashes (exact same 6 SHA-256 hashes from `.github/workflows/ci.yml`).
- `render_slides_and_pptx(pdf_path: Path, pptx_path: Path, notes: list[str], png_dir: Path | None = None, scale: float = 2.0) -> None`: uses `pypdfium2` + `Pillow` + `python-pptx` to produce a crisp 16:9 (`13.333 in x 7.5 in`) widescreen PPTX (`submission/AURIC_AUreka_UC2_Prototype_Deck.pptx`) embedding each rendered slide PNG full-bleed with its corresponding speaker note attached in `slide.notes_slide.notes_text_frame.text`.
- CLI flags via `argparse`: `--html` (default `submission/prototype_deck.html`), `--manifest` (default `submission/PROTOTYPE_SLIDE_MANIFEST.md`), `--pdf-out` (default `submission/AURIC_AUreka_UC2_Prototype_Deck.pdf`), `--pptx-out` (default `submission/AURIC_AUreka_UC2_Prototype_Deck.pptx`), `--png-dir` (optional; if omitted uses `tempfile.TemporaryDirectory()` so no stray PNG folders pollute the repo), `--pdf-only` (optional).
- Zero AGPL imports (`pymupdf`/`fitz` strictly forbidden).

## Done Gate (Run via Python inside `<CLEANROOM_DECK_DIR>\repo` before exiting)
1. Assert `README.md` and `submission/render_prototype_deck.py` pass syntax/compile (`py_compile`), contain **ZERO em dashes (`\u2014`)**, **ZERO `<LOCAL_WORKSPACE>` strings**, **ZERO `pymupdf`/`fitz` tokens**, and **ZERO confidential baseline hashes** (exact same 6 SHA-256 hashes from `.github/workflows/ci.yml`).
2. Test `parse_speaker_notes(Path("submission/PROTOTYPE_SLIDE_MANIFEST.md"))` directly in Python and assert it returns exactly `12` non-empty speaker notes (`len(notes) == 12`, each `>= 100` chars).
3. Verify every markdown relative link in `README.md` (`[...](path)`) resolves to an actual file in `<CLEANROOM_DECK_DIR>\repo` (ignoring `http://`/`https://` URLs).
4. Write valid JSON matching `docs/packets/packet_result.schema.json` to `-o` output path (note cleanly in `blockers` if Chrome/pypdfium2/python-pptx are not installed on Dell so PC #1 will run the full render immediately upon retrieval).
