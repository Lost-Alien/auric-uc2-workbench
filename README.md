# AURIC: IPO Committee Review Workbench

AUreka Hackathon 2026, AU Small Finance Bank | Track UC2: AI-Powered IPO Note and Investment Working Automation

AURIC (Auditable Unified RHP Ingestion and Compliance) turns an IPO document pack into cited facts, deterministic financial workings, policy checks and a draft Investment Committee (IC) note. Outputs include live-formula Excel workings, tagged Word/PDF notes, exception reports and audit exports.

AURIC is decision-support software. Human reviewers resolve every material source conflict, record reasons for overrides and approve outputs. Every investment decision belongs to a human.

| Team The Orchestrators | Responsibility |
|---|---|
| Dev Kumar Sharma, lead | Architecture, workbench UI, deployment and integration |
| Abhay Gupta | Ingestion, OCR and extraction |
| Ayushi Sehgal | API, audit storage and exports |
| Saket Jain | Engine QA, formula audit and benchmarking |

Author and maintainer: Dev Kumar Sharma <devkumar31478@gmail.com>, GitHub [Lost-Alien](https://github.com/Lost-Alien). Repository: [auric-uc2-workbench](https://github.com/Lost-Alien/auric-uc2-workbench).

## Three strict architectural planes

| Plane | Responsibility and boundary |
|---|---|
| AI Plane | Proposes structured extractions with citations and drafts narrative grounded in verified fact IDs. It does not calculate financial results or resolve conflicts. |
| Deterministic Decimal Plane | Python `decimal.Decimal` performs calculations, unit conversions, conflict checks and YAML policy evaluation on unrounded inputs. Rounding is for display. The engine has no LLM or network imports. |
| Governance & Audit Plane | Reviewers resolve exceptions with mandatory rationale, create immutable revisions and approve outputs. SQLite protects original records and history; role controls mask restricted information. |

```text
1 Register documents -> 2 Parse/OCR -> 3 Cite fields -> 4 Conflict gate
                                                           |
5 Decimal compute <- human resolution of material conflicts +
        |
6 Human review -> 7 Export working, draft note, exceptions and audit

AI trust boundary: PUBLIC documents may use configured public providers.
INTERNAL_REDACTED / RESTRICTED -> local GPU or offline_mock only.
Decimal boundary: verified inputs -> deterministic results, no LLM calls.
Approval boundary: only human reviewers approve investment outputs.
```

Source precedence guides review order; it never silently settles disagreements. Missing mandatory values stay `null` with an exception. Unverified policy clauses stay `UNVERIFIED_CLAUSE` and require `MANUAL_REVIEW`. Material facts carry document ID, filename, physical page, section and excerpt or evidence crop. Outputs separate `[EXTRACTED]`, `[CALCULATED]` and `[AI NARRATIVE]` content.

See the [complete project guide](docs/AURIC_COMPLETE_PROJECT_GUIDE.md) (plain-English walkthrough of every module, formula, API route, trigger, and jury Q&A), [architecture](docs/02_ARCHITECTURE_AND_STACK.md), and [data contracts](docs/03_DATA_CONTRACTS_AND_SCHEMAS.md).

## Commercial-safe zero-AGPL stack

These are core dependency selections, not a bank certification. Distribution notices, bundled components and model-weight licenses require their own review.

| Component | License | Use |
|---|---|---|
| `fastapi` | MIT | Typed HTTP API |
| `pypdfium2` | Apache-2.0 / BSD-3-Clause, with PDFium notices | PDF evidence rendering and verification |
| `pdfplumber` | MIT | PDF text and tables |
| `rapidocr-onnxruntime` | Apache-2.0 | Local scanned-document OCR |
| `openpyxl` | MIT | Live-formula Excel workings |
| `python-docx` | MIT | Tagged draft IC notes |
| `python-pptx` | MIT | Presentation packaging and speaker notes |
| LibreOffice | MPL-2.0, with bundled notices | Spreadsheet recalculation and document conversion |
| `decimal.Decimal` | PSF | Exact financial calculations |
| `sqlite3` | PSF Python wrapper; SQLite public domain | Revision and audit storage |
| Next.js 15 | MIT | Reviewer workbench |
| Chromium / Edge, Pillow | Browser distribution terms; Pillow HPND | Vector PDF printing and slide rasterization |

## Quick start

Run commands from the repository root. The local paths below need Python 3.12, [uv](https://docs.astral.sh/uv/), Node.js 20+ and npm. Docker needs Docker Compose instead. Install [LibreOffice](https://www.libreoffice.org/) for Excel recalculation and IC-note PDF export.

### Option A: Windows one-command launcher

```powershell
.\start_auric.ps1
```

The [launcher](start_auric.ps1) creates a backend environment, installs missing dependencies and opens backend and frontend terminals. Use the synthetic demos without configuring a model server. To select the deterministic mock explicitly before launching:

```powershell
$env:AURIC_LLM_PROVIDER = "offline_mock"
```

### Option B: One-command Docker stack

```sh
docker compose up --build
```

The [Compose stack](docker-compose.yml) serves the workbench at [localhost:3000](http://localhost:3000) and API at [localhost:8000](http://localhost:8000). `AURIC_LLM_MODE=offline_mock` is the default; Compose passes it to the backend as `AURIC_LLM_PROVIDER`. Config is mounted read-only and runtime storage uses a named volume. This default stack runs public synthetic demos; official-pack access requires an explicit local bind mount and container-side pack path.

### Option C: Manual Python and Node terminals

Backend, PowerShell:

```powershell
uv venv backend\.venv --python 3.12
uv pip install --python backend\.venv\Scripts\python.exe -e "backend[dev]"
$env:AURIC_LLM_PROVIDER = "offline_mock"
backend\.venv\Scripts\uvicorn.exe app.api.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Frontend, a separate terminal:

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open [localhost:3000](http://localhost:3000) for the product overview and [localhost:3000/workbench](http://localhost:3000/workbench) for the interactive review workbench. API documentation is at [localhost:8000/docs](http://localhost:8000/docs).

## Local bank baselines and official pack setup

Public clones use synthetic defaults in [policy_rules.au_v1.yaml](config/policy_rules.au_v1.yaml). Choose the built-in Synthetic Cascade (BharatOptics) or SME (NovaPrecision) demo in the workbench. Both are **SYNTHETIC DEMO DATA**, not AU Bank's official input pack. No confidential file or model credential is needed for these demos.

Authorized local evaluators can supply confidential baselines separately:

```powershell
Copy-Item config/local_baselines.example.yaml config/local_baselines.yaml
$env:AURIC_OFFICIAL_PACK_DIR = "<absolute-path-to-authorized-local-pack>"
```

Edit the copied YAML locally before starting the backend. The [example template](config/local_baselines.example.yaml) contains safe public defaults; `config/local_baselines.yaml` is gitignored. Never commit internal capital, CME or pipeline amounts, original official-pack files, private transcripts, credentials or generated confidential outputs. Keep the official pack outside tracked directories. The public extraction gold set excludes the confidential CME baseline; authorized local overrides remain private.

## Reproducible evaluation and five-gate CI

The scorecard below reports the supplied [evaluation report](eval/EVALUATION_REPORT.md), not a new run on this checkout. Percentages apply to the stated denominators.

| Criterion | Weight | Reported result |
|---|---:|---|
| Extraction accuracy | 20% | 100.0%, 35/35 public-gold Tonbo fields |
| Numerical accuracy | 20% | 100.0%, 13/13 gold metrics; 560 live Excel `=` formulas, 0 LibreOffice errors; 10/10 configured Decimal oracle cells matched |
| Source traceability | 15% | 100.0%, 112/112 material facts linked to document, page and excerpt |
| Policy compliance | 15% | 100.0%, 12/12 expected real AU Bank clause verdicts |
| Output completeness | 10% | 100.0%, 10/10 tagged IC-note sections; SME workbook: 288 live formulas, 0 LibreOffice errors |
| Productivity | 10% | 89.5% reduction; cached rerun 8.101s, export 3.745s, estimated human review 25.0m versus assumed manual baseline 240.0m; cold ingest 78.828s |
| Usability and auditability | 10% | 8.9 ms BFS revision cascade; immutable `v1 -> v2`; original report records 54 tests passing |

Policy coverage spans Mainboard Sec. vi (14 profile rules), SME Sec. vii (6 profile rules), Sec. VI Stop-Loss and Sec. V Delegated Authority. These profile counts are distinct from the 12 gold clause verdicts. Correctly returning `MANUAL_REVIEW` counts as a correct verdict, not investment clearance.

Integrated verification state: 275 pytest tests passing locally (271 clean-room CI tests plus 3 official-pack tests plus 1 unseen public SEBI RHP test), including the [governance and bid integrity suite](backend/tests/test_governance_bid_integrity.py), [24-case adversarial suite](backend/tests/test_adversarial_24.py), [parser hardening suite](backend/tests/test_parser_hardening.py), [upload governance suite](backend/tests/test_upload_governance_hardening.py), [multi-IPO benchmark tests](backend/tests/test_multi_ipo_benchmark.py), [prose and traceability gate tests](backend/tests/test_prose_traceability_gates.py), [generalization regression suite](backend/tests/test_generalization.py), and AST zero-LLM engine guard; ruff 0 errors, `tsc --noEmit` 0 errors, and Next.js production build passing.

Multi-IPO public RHP benchmark ([benchmark report](eval/MULTI_IPO_BENCHMARK_REPORT.md), independent 6-holdout gold [public_rhp_holdout_gold.json](eval/public_rhp_holdout_gold.json), portable runner [run_multi_ipo_benchmark.py](eval/run_multi_ipo_benchmark.py), and curated 16-RHP manifest [sebi_rhp_manifest.example.json](eval/sebi_rhp_manifest.example.json)): evaluated across 11 genuine public SEBI Mainboard and SME RHPs (5,610 pages: 5 dev plus 6 locked holdout issuers) with zero issuer-specific branching. Median 18-sentinel coverage reached 83.33% overall (88.89% dev, 77.78% holdout), strict excerpt and signed numeric token traceability reached 100.00% (627/627), red flags dropped to 0 across all 5 anomaly categories, and zero-crash rate was 100.00%. Against 44 independently verified primary-source PDF labels across the 6 holdout RHPs, emitted precision reached 100.00% (39/39) with 0 sign, scale, value, or period errors and 88.64% exact accuracy (39/44, with 5 explicit abstentions). The FY YYYY-YY fix used holdout feedback. Exact accuracy moved from 36/44 (81.82%) to 39/44, and emitted precision moved from 36/39 (92.31%) to 39/39. Deterministic evidence quality scoring ([confidence.py](backend/app/ingestion/confidence.py)) replaced the legacy flat 0.98 parser default with component-weighted scores (0.49 to 0.9227, 8 unique values, 0 flat filings) and review caps for ambiguous or unverified bindings.

Submission materials

- [Prototype deck](submission/prototype_deck.html)
- [Slide manifest](submission/PROTOTYPE_SLIDE_MANIFEST.md)
- [HackerEarth submission copy](submission/HACKEREARTH_PROTOTYPE_COPY.md)
- [Dec 22 jury Q&A playbook](submission/JURY_QA_PLAYBOOK_DEC22.md)

Run `python submission/render_prototype_deck.py` to build the PDF and PPTX locally.

Unseen public SEBI Mainboard RHP stress test ([generalization report](eval/GENERALIZATION_REPORT.md) and portable CLI [run_generalization_test.py](eval/run_generalization_test.py)): evaluated against the 572-page Veritas Finance Limited Red Herring Prospectus (dated December 3, 2026; NBFC, professionally managed, mixed Fresh Issue + OFS). Generic SEBI ICDR improvements lifted semantically accurate core fields from 6/20 to 17/20, accurate strictly verified fields from 5/20 to 17/20, and strict PDF excerpt coverage from 84.21% (16/19) to 100.0% (29/29) with zero issuer-specific branching and zero crashes; NBFC EBITDA legitimately remains `null` where absent from standard P&L and is captured when explicitly reconciled.

The strict [traceability validator](backend/app/ingestion/traceability.py) checks document identity, page range and non-empty excerpt, and is exposed live at `GET /api/deals/{deal_id}/traceability` and wired into [run_benchmark.py](eval/run_benchmark.py). With cited PDF page text supplied, it requires an excerpt match ratio of at least 0.80.

> Limitations: These are scoped benchmark results, not independent bank validation. Productivity includes estimated human review and an assumed manual baseline; the 89.5% result uses the cached path, with cold ingest disclosed separately (78.8s rounded). Evidence quality scores measure deterministic extraction signals rather than calibrated error probabilities until human-labelled holdout audits are run. OCR confidence below 0.75 retains human crop review. Caller-selected role headers are not production authentication. GMP never drives valuation or compliance.

All five jobs are defined in [ci.yml](.github/workflows/ci.yml):

| Automated gate | Check |
|---|---|
| `engine-purity-check` | AST rejects LLM and network imports, including relative imports, in the deterministic engine |
| `license-check` | Scans dependency manifests for prohibited packages |
| `privacy-guard` | Rejects tracked confidential paths, personal workspace paths and confidential decimal tokens by SHA-256 comparison |
| `backend-lint-test` | `ruff check backend eval` and `pytest backend/tests/ -q` |
| `frontend-check` | `npm --prefix frontend ci`, typecheck and production build |

After installing backend development dependencies as above, run locally:

```powershell
uv run --python backend\.venv\Scripts\python.exe ruff check backend/ eval/
uv run --python backend\.venv\Scripts\python.exe pytest backend/tests/ -q
npm --prefix frontend run typecheck
npm --prefix frontend run build
backend\.venv\Scripts\python.exe eval/run_benchmark.py
backend\.venv\Scripts\python.exe eval/run_multi_ipo_benchmark.py --corpus-dir tmp/sebi_rhp_corpus --fetch-manifest --md-out eval/MULTI_IPO_BENCHMARK_REPORT.md
```

The full Tonbo benchmark requires the authorized official pack and LibreOffice. Public-only QA can use `pytest backend/tests/ -k "not official" -q` in the installed backend environment. New benchmark reports and generated artifacts default to ignored `eval/sample_outputs/`; review them locally before sharing.

## Governance and role controls

`X-User-Role` accepts `ANALYST`, `REVIEWER` and `AUDITOR`. The prototype enforces the `AUDITOR` read-only boundary (`HTTP 403` on mutation), enforces a strict numeric-prose export blocker (`HTTP 409` on `/export/docx` and `/export/pdf` for unacknowledged unverified narrative tokens), and restricts `POST /api/deals/{deal_id}/sections/{section_key}/acknowledge-prose` strictly to `REVIEWER` (`HTTP 403` for `ANALYST` and `AUDITOR`, `HTTP 422` for blank rationale, creating an immutable revision and `PROSE_OVERRIDE_ACKNOWLEDGED` audit event). Blank override or resolution rationale returns `HTTP 422`. Headers are caller-selected and default to `REVIEWER`; a bank pilot needs authentication and trusted role assignment.

`GET /api/config/baselines` returns role-filtered configuration with `Cache-Control: no-store`. `AUDITOR` receives masked amounts while the baseline date remains visible. Export controls mask known restricted values. `scrub_pii_text` redacts supported email, phone and credential patterns in prose; it is a scoped helper, not a guarantee of universal PII detection.

SQLite `BEFORE UPDATE` and `BEFORE DELETE` triggers raise `ABORT` for protected `audit_events`, `document_records` and `deal_revisions`. Original documents and raw extractions are immutable. Reviewer changes create a new revision and audit event recording who, action, before, after, reason, source, timestamp and version.

## Prototype deck reproduction

Use Python 3.12 with `pypdfium2`, Pillow and `python-pptx` (included in the backend dependencies), plus installed Chrome, Chromium or Edge. Run in that Python environment:

```sh
python submission/render_prototype_deck.py
```

The renderer prints [prototype_deck.html](submission/prototype_deck.html) to `submission/AURIC_AUreka_UC2_Prototype_Deck.pdf`, verifies 12 pages and text privacy/glyph checks, then builds `submission/AURIC_AUreka_UC2_Prototype_Deck.pptx`. The PDF retains browser vector text and shapes; screenshots remain images. PPTX slides are full-bleed PNGs in 16:9 format, with all 12 speaker-note bodies copied from the [manifest](submission/PROTOTYPE_SLIDE_MANIFEST.md). Slide text in the PPTX is rasterized.

Set `CHROME_PATH` for a browser outside standard locations. Use `--pdf-only` to skip PPTX, or `--png-dir <directory>` to retain inspection images. Without that flag, PNGs are temporary and cleaned up. Run `python submission/render_prototype_deck.py --help` for input and output paths. The HTML uses Google-hosted fonts with local fallbacks; font availability can change layout. Inspect every rendered slide before publishing. PDF text checks cannot detect confidential text inside screenshots.

Copyright (c) Dev Kumar Sharma.
