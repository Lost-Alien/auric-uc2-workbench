# 06 · Evaluation & Benchmark Plan (UC2 Prototype Phase)

> **Honesty Rule:** Every metric below defines **how we will measure** once the Prototype Phase (`10–20 Dec 2026`) is built and the official Tonbo Imaging pack arrives. **Zero scores are claimed during Idea Phase.**

---

## 1. Benchmark Architecture (`eval/`)

When evaluating our system on **16–18 Dec 2026**, `eval/run_benchmark.py` executes cleanly against a frozen, human-verified **Gold Dataset** (`eval/gold/tonbo_gold.json`, gitignored if sourced from confidential pack; synthetic twin tracked at `eval/gold/synthetic_gold.json`) and outputs `eval/reports/scorecard.md` + `scorecard.json`.

| Brief Criterion | Weight | Official Target | Exact Measurement Formula |
|---|---:|---|---|
| **Extraction Accuracy** | **20%** | **≥ 95%** mandatory fields | `exact_or_tolerance_matches / total_mandatory_fields` (numeric tolerance `±0.01%` after unit normalization; exact string/date for metadata; **fabricated value on a missing field = double penalty error log**) |
| **Numerical Accuracy** | **20%** | **100%** formula calculations | `exact_decimal_matches / total_calculated_metrics` against independently computed spreadsheet oracle + zero `#REF! / #DIV/0! / #VALUE! / #NAME?` in exported `.xlsx` |
| **Source Traceability** | **15%** | **100%** material facts linked | `facts_with_valid_doc_id_page_and_excerpt / total_material_facts` (assert `1 <= page_number <= doc.page_count` and excerpt substring/OCR-fuzzy match ≥ 0.80 on cited page!) |
| **Policy Compliance** | **15%** | All applicable limits tested; breaches & uncertainty flagged | `100%` pass rate across **24 adversarial & boundary test cases** (below/at/above threshold for all 7 rules + CME exposure + missing input -> `MANUAL_REVIEW` + unverified policy version -> block auto-conclusion) |
| **Output Completeness** | **10%** | **≥ 90%** standard note sections | `populated_or_explicitly_marked_NA_sections / total_template_sections` across both **Mainboard** and **SME** templates |
| **Productivity** | **10%** | **≥ 60%** prep-time reduction | Stopwatch study comparing manual analyst extraction + Excel working + Word note drafting baseline vs end-to-end workbench run + human conflict review: `(T_manual - T_workbench) / T_manual × 100%` |
| **Usability & Auditability** | **10%** | Correct, approve, regenerate, inspect history | End-to-end Playwright / API checklist: override value with reason (reject blank reason), bump `v1 -> v2`, confirm `v1` & raw extract unchanged, export Excel/Word/Audit CSV, verify cascade stale flags |

---

## 2. Adversarial & Fault-Injection Suite (Owned by Saket)

| Test ID | Scenario Injected | Expected System Behavior |
|---|---|---|
| **FAULT-01** | Missing mandatory credit rating rationale | Field stored as `null` (`MISSING_CRITICAL`); `RULE_CREDIT_RATING` = **`MANUAL_REVIEW`** (never `PASS` or `FAIL`) |
| **FAULT-02** | Hindi *Jansatta* ad shows `₹690`, English *FE* ad shows `₹700` | Both saved with citations; **`CONFLICTING_VALUE` (`HIGH`)** raised; no silent auto-pick |
| **FAULT-03** | Lower band `₹1,950 Cr`, Upper band `₹2,050 Cr` | `RULE_MIN_MCAP_2000CR` = **`CONDITIONAL`** + explicit dual-band note |
| **FAULT-04** | Exact boundary `₹1,999.99999 Cr` vs `₹2,000.00000 Cr` | `1,999.99999` -> **`FAIL`**; `2,000.00000` -> **`PASS`** (unrounded precision proof!) |
| **FAULT-05** | Exact bank holding `1.00000%` vs `0.99999%` | `1.00000%` -> **`FAIL`** (rule is strictly `< 1%`); `0.99999%` -> **`PASS`** |
| **FAULT-06** | Loss-making FY0 (`PAT < 0`) | `pe_upper` = `None` (`NEG_DENOM`), `RULE_3YR_PROFITABILITY` = **`FAIL`**, export renders `"N/M (Negative PAT)"` |
| **FAULT-07** | Zero revenue (`rev == 0`) or zero debt (`equity <= 0`) | `DIV_BY_ZERO` / `NEG_DENOM` captured cleanly; zero Python crash; zero Excel `#DIV/0!` |
| **FAULT-08** | Comparing 6M `H1FY27` against 12M `FY26` | `PERIOD_MISMATCH` exception raised; YoY growth blocked unless explicit annualization policy |
| **FAULT-09** | Stale public snapshot (`retrieved_at` > 24h old) | `STALE_MARKET_DATA` warning displayed with exact retrieval timestamp |
| **FAULT-10** | 100% OFS issuer (zero fresh shares) | `fresh_issue_size = ₹0.00 Cr` (valid, not missing); Objects of Issue flags zero issuer proceeds |
| **FAULT-11** | Reviewer submits override with empty `reason: ""` | HTTP `422 Unprocessable Entity` — mutation rejected; no `AuditEvent` created |
| **FAULT-12** | Edit `offer_price: ₹102 -> ₹99` & regenerate `v2` | `v1` artifact byte-identical; downstream metrics/rules recomputed; only affected sections marked `NEEDS_RE_REVIEW` |
| **FAULT-13** | SME IPO profile with no anchor book + mandatory market maker | Anchor section marked `NOT APPLICABLE` cleanly; Market Maker section appears; `<₹2,000 Cr` breach flagged |
| **FAULT-14** | `AUDITOR` (read-only) attempts override or downloads restricted unmasked field | HTTP `403 Forbidden` on write; masked export returned |
| **FAULT-15** | Unverified `policy_version` (`PLACEHOLDER_BRIEF_V0`) | Automated final approval blocked (`MANUAL_REVIEW` banner shown) |

---

## 3. Productivity Timing Study Protocol

To report an **honest, defensible** time-reduction figure (avoiding inflated fake claims):
1. Time 1–2 team members manually reading a scoped subset (e.g., 25 mandatory fields + 10 ratios + 7 policy checks + 1 exception + Excel/Word formatting) using a stopwatch (`T_manual_subset`), noting team background (non-banker baseline).
2. Run the exact same inputs through **IPO Committee Review Workbench** (`T_ingest + T_extract + T_human_review_and_export = T_workbench`).
3. Report **both** components separately (compute latency **plus** human verification time — never hide human review time!) and extrapolate transparently with explicit assumptions & limitations.
