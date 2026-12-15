# AURIC: Reproducible UC2 Evaluation Report

> **Reference Case:** Tonbo Imaging India Limited (Official AU Bank Pack) + NSE Emerge SME Profile + 15-Case Adversarial Fault Suite  
> **Author:** Dev Kumar Sharma (Team The Orchestrators · AUreka Hackathon 2026 · Track UC2)

## 1. Official 7-Criteria Rubric Scorecard

| Evaluation Area | Weight | Target | Measured Result | Status |
|---|---:|---|---|---|
| Extraction Accuracy | 20% | >= 95% | **100.0%** (35/35 public-gold Tonbo fields) | PASS |
| Numerical Accuracy | 20% | 100% | **100.0%** (13/13 formulas) · **560 live Excel `=` formulas**, LibreOffice errors: **0** | PASS |
| Source Traceability | 15% | 100% | **100.0%** (112/112 material facts with doc_id, page & excerpt) | PASS |
| Policy Compliance | 15% | All Limits | **100.0%** (12/12 real AU Bank clauses verified) | PASS |
| Output Completeness | 10% | >= 90% | **100.0%** (10/10 sections, prose numeric verified) · SME Excel (288 formulas, 0 errors) | PASS |
| Productivity | 10% | >= 60% faster | **89.5% reduction** (Cold: `78.828s`, Cached: `8.101s`, Export: `3.745s` + `25.0m` human review vs `240.0m` manual baseline) | PASS |
| Usability & Auditability | 10% | Full E2E | Cascade recompute **`8.9 ms`**, v1 immutable: **`True`**, pytest: **`54 passed, 1 warning in 140.78s (0:02:20)`** | PASS |

## 2. Generated Reference Artifacts (`eval/sample_outputs/`)
- Excel IPO Working (Mainboard Tonbo, live `=` formulas): `AURIC_TONBO_IPO_Working.xlsx` (560 formulas, LibreOffice verified: `True`)
- Draft IC Note (Mainboard Tonbo, tagged `.docx` & `.pdf`): `AURIC_TONBO_Draft_IC_Note.docx`, `AURIC_TONBO_Draft_IC_Note.pdf`
- Exception Report & Append-Only Audit Trail: `AURIC_TONBO_Exceptions.csv`, `AURIC_TONBO_AuditTrail.csv`
- SME Reusability Proof (NSE Emerge): `AURIC_SME_Demo_IPO_Working.xlsx` (288 formulas, LibreOffice verified: `True`), `AURIC_SME_Demo_Draft_IC_Note.docx`

## 3. Known Limitations & Disclosed Guardrails
- Scanned newspaper ads (`FE`, `Jansatta`) and the 13-page scanned Investment Policy rely on Apache-2.0 RapidOCR (PP-OCRv4) with `<0.75` confidence triage to our local multimodal LLM (`Qwen3.8-27B` on RTX 5070 Ti); degraded scans always retain a human crop verification flag.
- Unofficial market indicators (e.g., InvestorGain GMP) are accepted solely as timestamped supplementary snapshots with a mandatory non-reliance caveat and never drive compliance verdicts.
- Productivity reduction reports system compute time (`cached_rerun_sec + export_sec`) separately from estimated human DCM review time (`25 min`) against a typical 4-hour manual appraisal baseline.
- Local organiser pack directory (strictly gitignored). This published snapshot uses the prior benchmark results with the confidential extraction row removed. New benchmark reports and artifacts are stored in `eval/sample_outputs/` by default.
