# 02 · System Architecture & Commercial-Safe Tech Stack

> **Core Design Law:** *Models reason and extract. Pure Python (`Decimal`) computes and enforces policy. Humans resolve conflicts and approve.*

---

## 1. End-to-End 7-Stage Pipeline

```mermaid
flowchart LR
  S1["1. Ingestion & Registry\n(SHA-256, Metadata,\nConfidentiality Tier)"]
  S2["2. Parse & Hybrid OCR\n(pypdfium2 + pdfplumber +\nDocling + EN/HI PaddleOCR)"]
  S3["3. Cited Field Extraction\n(Indian Unit Normalizer +\nPage/Section/BBox Refs)"]
  S4["4. Source Conflict Gate\n(6-Tier Hierarchy ->\nNEVER Silent Auto-Pick)"]
  S5["5. Deterministic Engine\n(Decimal Formula DAG +\nYAML Policy Rules +\nLive Bid Headroom)"]
  S6["6. Reviewer Workbench\n(Split-Pane PDF Crop,\nOverride + Rationale,\nDependency Cascade)"]
  S7["7. Versioned Exports\n(Live '=' Excel, Tagged\nWord/PDF IC Note,\nExceptions, Audit Log)"]

  S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7
  S6 -- "Edit creates v(N+1)\n+ AuditEvent\n(zero overwrite)" --> S5
```

---

## 2. Three Strict Architectural Planes

| Plane | Code Boundary | Allowed Operations | Forbidden Operations |
|---|---|---|---|
| **AI Plane** | `backend/app/extraction/` | Structured field extraction with page/excerpt citations; narrative synthesis strictly referencing `fact_id` tokens; optional VLM fallback on low-confidence scans | Computing ratios/sums; silently picking between conflicting sources; writing policy pass/fail verdicts |
| **Deterministic Plane** | `backend/app/engine/` | Pure Python `decimal.Decimal` arithmetic, unit conversion, formula DAG evaluation, stale-node cascade invalidation, 6-tier conflict detection, YAML policy evaluation | **ZERO** LLM/network imports (`openai`, `boto3`, `google.genai`, `ollama`, `httpx`, `requests`) |
| **Governance / Control Plane** | `backend/app/api/` + `backend/app/storage/` | SHA-256 deduplication, append-only `AuditEvent` store, immutable raw extraction versions, role-based confidentiality masking, mandatory rationale enforcement | Overwriting original source records or deleting audit history |

---

## 3. Zero-AGPL, 100% Commercial-Safe Banking Stack

> **Why this matters for AU Bank PoC/incubation:** Many hackathon PDF pipelines import `PyMuPDF` (`fitz`, **GNU AGPL v3.0** — triggers network copyleft disclosure unless commercially licensed) or `surya-ocr` weights (**OpenRAIL-M**, commercial cap above $5M revenue/funding). Our entire core stack uses **100% permissive MIT / Apache-2.0 / BSD licenses**.

| Layer | Selected Tool / Library | License | Why Chosen |
|---|---|---|---|
| **Backend API** | **FastAPI** + Uvicorn + Pydantic v2 | MIT | Fast async API, strict runtime schema enforcement, matches team skills |
| **Package / Env** | **Python 3.11+** via `uv` | Apache-2.0 / MIT | Reproducible lockfiles, fast Windows & Linux installs |
| **PDF Render & Text** | **`pypdfium2`** (PDFium) | Apache-2.0 / BSD-3 | Ultra-fast 300 DPI page PNG rendering & bbox cropping for citation viewer — **zero AGPL** |
| **Table Extraction** | **`pdfplumber`** + **`Docling`** (IBM) | MIT (code) · Apache-2.0 / CDLA-P-2.0 (weights) | Coordinate-accurate financial tables + complex multi-row header recovery |
| **Bilingual OCR (EN + HI)** | **`PaddleOCR`** (`lang='en'`, `lang='hi'`) | **Apache-2.0** (code + weights) | Strong Devanagari conjuncts/matras for *Jansatta* Hindi ad + 13-pg scanned policy; GPU-accelerated on RTX 5070 Ti |
| **Compute Engine** | Python **`decimal.Decimal`** + `PyYAML` | PSF / MIT | Unrounded arbitrary-precision banking arithmetic; zero float drift |
| **Storage (MVP)** | **SQLite** (WAL mode, append-only audit tables) | Public Domain | Zero-ops local reproducibility; clean SQLAlchemy layer swap-ready to **PostgreSQL** |
| **Excel Export** | **`openpyxl`** | MIT | Generates **live Excel `=` formulas**, multi-tab formatting, cell comments/citations, conditional badges |
| **Word / PDF Export** | **`python-docx`** (+ LibreOffice/headless print optional) | MIT | Institutional `.docx` templates supporting Mainboard & SME profiles |
| **Frontend UI** | **Next.js (App Router)** + TypeScript + Tailwind CSS | MIT | Split-pane reviewer workbench, instant client interactivity, matches Dev's stack |
| **Testing & Lint** | `pytest` + `ruff` + `tsc --noEmit` | MIT / Apache-2.0 | Automated CI verification on every branch/PR |

### Explicitly Rejected Dependencies
- `PyMuPDF` / `fitz` — AGPL v3.0 copyleft risk.
- `surya-ocr` — OpenRAIL-M commercial revenue cap on model weights.
- `tesseract` as primary newspaper OCR — poor on faded multi-column Devanagari newsprint.
- `rohanbeingsocial/ipo-radar` — no license (`null`); do not copy code.
- `AkshatTm/Vidura-IPO-X-Ray` — unverified public index/license; do not copy code.

---

## 4. Bilingual Hybrid OCR Router (Scanned Policy + Hindi/English Ads)

```text
PDF Page
  ├── Digital text layer dense & clean (>80 chars, low glyph noise)
  │     └── Fast path: pdfplumber (tables + word bboxes) / Docling (complex multi-row tables)
  │
  └── Scanned / image-heavy page (13-pg Policy Extract, Financial Express EN, Jansatta HI)
        ├── Step 1: Render at 300 DPI (pypdfium2) -> OpenCV deskew + adaptive contrast denoise
        ├── Step 2: Script/column check -> PaddleOCR (en or hi/Devanagari) with line bbox + confidence
        ├── Step 3: Confidence Gate
        │     ├── line_conf >= 0.75 -> accept OCR text + attach page crop
        │     └── line_conf <  0.75 -> route crop to optional Multimodal VLM (if enabled)
        │                              AND ALWAYS flag `LOW_CONFIDENCE` exception with image crop
        └── Step 4: Cross-Lingual Reconciliation (e.g., Jansatta Hindi price band vs Financial Express EN vs RHP)
              └── Any mismatch -> `CONFLICTING_VALUE` exception for human resolution
```

**554-Page Speed Strategy:** Never run heavy table/VLM parsing on all 554 pages synchronously during a live demo.
1. First parse **bookmarks / printed TOC / Schedule VI chapter headers** (<2 seconds via `pypdfium2`).
2. Deep-extract the **★ priority chapters** (~45–65 pages: Cover, Summary, The Issue, Capital Structure, Objects, Basis for Issue Price, Restated Financials, Risk Factors, Litigation).
3. Cache parsed pages keyed by **`file_sha256`**, and lazily full-text index remaining pages (SQLite FTS5) for instant evidence search.

---

## 5. Pluggable `LLMProvider` Architecture (Local + OpenAI + AWS Bedrock)

Directly aligns with **both** AU Bank data confidentiality **and** the hackathon's official banner sponsors (`Supported by OpenAI | aws`):

```python
class LLMProvider(Protocol):
    def extract_structured(self, prompt: str, schema: type[BaseModel], images: list[bytes] | None = None) -> BaseModel: ...
    def draft_narrative(self, section: str, verified_facts_json: str) -> NarrativeDraft: ...
```

| Mode | Backend | Data Leaves Premise? | When Used |
|---|---|---|---|
| **`local_airgapped`** | Ollama / vLLM on local **RTX 5070 Ti** (16 GB VRAM) | **No (100% air-gapped)** | Redacted internal Investment Policy, confidential CME exposure sheet, offline Jaipur finale safety |
| **`openai`** | Official OpenAI API (`gpt-5` / `gpt-4o-mini` structured outputs) | External (enterprise DPA) | Fast cloud prototyping when sanctioned for public RHP filings |
| **`aws_bedrock`** | Amazon Bedrock (VPC endpoint, IAM-scoped) | Inside AU Bank AWS VPC | Production bank cloud deployment path (ECS/Fargate + RDS PostgreSQL + S3 KMS) |
| **`offline_mock`** | Deterministic fixture provider | **No** | Automated CI tests & zero-latency cascade demos |

> **Data-tier routing rule:** By policy toggle, documents tagged `INTERNAL_REDACTED` or `RESTRICTED` default to **`local_airgapped`** (or private VPC Bedrock), preventing external leakage of internal bank policy or exposure tables.

---

## 6. Reactive Dependency-Cascade Engine (Signature Differentiator)

Traditional pipelines are **linear and static** — fixing one figure forces a full manual re-check. Our engine maintains an explicit **Directed Acyclic Graph (DAG)** of dependencies:

```text
[offer_price_upper] (Fact)
   ├──> [post_issue_market_cap_upper] (Metric: shares × price)
   │       ├──> [RULE_MIN_MCAP_2000CR] (Policy Check)
   │       ├──> [pe_multiple_fy0_upper] (Metric: mcap / pat_fy0)
   │       └──> [XLSX: Valuation!C14, Summary!D8] + [IC Note: §1 Exec Summary, §7 Valuation, §9 Compliance]
   ├──> [stop_loss_trigger_price] (Metric: price × 0.95)
   │       └──> [RULE_STOP_LOSS_5PCT] (Conditional Covenant)
   └──> [proposed_bid_shares] (Metric: bid_amount / price)
           └──> [bank_holding_pct] -> [RULE_BANK_HOLDING_LT_1PCT]
```

When a reviewer edits **one single fact** (`offer_price: ₹102 -> ₹99`):
1. Engine saves original extraction intact, mints `Revision v2`, writes `AuditEvent`.
2. Engine performs BFS over the dependency graph from `offer_price`.
3. Every downstream `CalculatedMetricRecord` recomputes immediately with exact `Decimal` math.
4. Every downstream `ComplianceTestRecord` re-evaluates (`PASS -> FAIL` on `₹2,040 Cr -> ₹1,980 Cr`).
5. Every downstream **Excel cell address** and **IC Note section** is flipped to `review_status = "NEEDS_RE_REVIEW"` with a visual diff banner (`v1` vs `v2`). **Untouched sections stay `APPROVED`!**

---

## 7. Security, Access Control & Confidentiality Masking

- **Document Confidentiality Tiers:** `PUBLIC` (RHP, NSE, press ads) · `INTERNAL_REDACTED` (Investment Policy, CME summary) · `RESTRICTED` (internal reviewer rationale / proprietary limit tables).
- **Roles (MVP Simulated RBAC Header/Toggle):**
  - `ANALYST` — upload, trigger extraction, draft comments, propose corrections.
  - `REVIEWER` (DCM VP / Approver) — resolve conflicts, approve/reject overrides, sign off IC Note sections, export approved packs.
  - `AUDITOR` (Read-Only) — view revision diffs, download immutable Audit Trail & Exception Reports; cannot edit.
- **Masking:** Pattern-based PII/credential scrubber removes unrequired phone numbers, personal PAN/email fields, and masks restricted internal account identifiers before display or export to lower-privilege roles.

---

## 8. Target Repository Layout (Initialized in Wave 0)

```text
<AURIC_REPO_ROOT>\
├── AGENTS.md                       # Repository constitution (auto-read by Codex)
├── README.md                       # Setup, architecture, benchmark scorecard
├── docker-compose.yml              # One-command backend + frontend run
├── context/                        # Immutable brief PDFs, portal snapshot, research cache
├── docs/                           # Master planning docs (00–06) + Task Packets
│   └── packets/                    # Copy-paste / headless Codex executor specs
├── config/
│   ├── policy_rules.placeholder.yaml  # Pre-pack configurable rules (no fake clauses)
│   └── profiles/                   # mainboard.yaml & sme.yaml template switches
├── data/
│   ├── synthetic/                  # Tracked synthetic fixtures (clearly labeled!)
│   └── official_pack/              # GITIGNORED! Organiser files from Dec 10 onward
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py                 # FastAPI entrypoint
│   │   ├── contracts/              # FROZEN schemas.py + api models (Orchestrator-only!)
│   │   ├── storage/                # SQLite schema, append-only audit repo
│   │   ├── ingestion/              # Lane 1: registry, TOC splitter, Docling, EN/HI OCR
│   │   ├── extraction/             # Lane 2: field extractor, unit normalizer, LLMProvider
│   │   ├── engine/                 # Lane 3: pure-Python Decimal DAG, policy, conflicts
│   │   ├── exports/                # Lane 4: openpyxl live Excel, python-docx IC note, CSV
│   │   └── api/                    # REST routes
│   └── tests/                      # Unit, boundary, cascade, export verification tests
├── frontend/                       # Lane 4/5: Next.js + TS + Tailwind Review Workbench
├── eval/                           # Gold-label benchmark scripts & honest scorecards
└── submission/                     # Idea PPT (HTML/PDF/PPTX) & demo video assets
```
