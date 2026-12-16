# Multi-IPO benchmark

Parse time includes the parser's own TOC pass. Bounding boxes and PNG rendering are disabled.

| Group | PDFs | Pages | TOC p50/p95 (s) | Parse p50/p95 (s) | Sentinel p50 (%) | Strict trace (%) | Flags | Zero-crash rate (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 11 | 5610 | 1.280 / 1.567 | 3.517 / 8.033 | 83.33 | 100.00 | 0 | 100.00 |
| RHP | 11 | 5610 | 1.280 / 1.567 | 3.517 / 8.033 | 83.33 | 100.00 | 0 | 100.00 |
| PROSPECTUS | 0 | 0 | N/A / N/A | N/A / N/A | N/A | N/A | 0 | N/A |
| DRHP | 0 | 0 | N/A / N/A | N/A / N/A | N/A | N/A | 0 | N/A |
| UNKNOWN | 0 | 0 | N/A / N/A | N/A / N/A | N/A | N/A | 0 | N/A |
| RHP dev | 5 | 2528 | 1.481 / 1.533 | 3.905 / 6.854 | 88.89 | 100.00 | 0 | 100.00 |
| RHP holdout | 6 | 3082 | 1.226 / 1.567 | 3.467 / 8.033 | 77.78 | 100.00 | 0 | 100.00 |
| RHP unassigned | 0 | 0 | N/A / N/A | N/A / N/A | N/A | N/A | 0 | N/A |

Sentinel coverage counts populated fields. Revenue, PAT, net worth, total debt, cash equivalents and diluted EPS each use the latest extracted full fiscal year.
Strict traceability checks excerpt similarity and signed numeric token presence on the cited page. Normalized values, source rows and reporting periods require separate verification. Semantic accuracy and confidence calibration require human-verified labels.
Latency uses successful stage samples and nearest-rank p95. Zero-crash rate uses all PDFs attempted.

## Confidence spread and red flags

| Group | Min | Median | Max | Unique values | Flat filings |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 0.49 | 0.8896 | 0.9227 | 8 | 0 |
| RHP | 0.49 | 0.8896 | 0.9227 | 8 | 0 |
| PROSPECTUS | N/A | N/A | N/A | 0 | 0 |
| DRHP | N/A | N/A | N/A | 0 | 0 |
| UNKNOWN | N/A | N/A | N/A | 0 | 0 |
| RHP dev | 0.49 | 0.8968 | 0.9227 | 7 | 0 |
| RHP holdout | 0.49 | 0.8896 | 0.9227 | 6 | 0 |
| RHP unassigned | N/A | N/A | N/A | 0 | 0 |

| Red flag | Count |
| --- | ---: |
| FLAT_CONFIDENCE_COLLAPSE | 0 |
| OFS_DISCLAIMER_IN_MIXED_OBJECTS | 0 |
| REGISTER_OFFICE_CONTACT_LEAK | 0 |
| EXCERPT_MISMATCH | 0 |
| INVALID_CALENDAR_DATE | 0 |

## Filings

| File | Cover | Expected | Split | Pages | TOC chapters | Fields | Sentinels | Strict trace | Flags | Errors |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 01_atomberg_rhp.pdf | RHP | N/A | dev | 581 | 14/15 | 84 | 18/18 | 84/84 | 0 |  |
| 02_veritas_rhp.pdf | RHP | N/A | dev | 572 | 14/15 | 77 | 18/18 | 77/77 | 0 |  |
| 04_swiggy_rhp.pdf | RHP | N/A | dev | 541 | 13/15 | 61 | 16/18 | 61/61 | 0 |  |
| 05_bajaj_housing_finance_rhp.pdf | RHP | N/A | dev | 547 | 14/15 | 58 | 15/18 | 58/58 | 0 |  |
| 07_concord_biotech_rhp.pdf | RHP | N/A | holdout | 380 | 15/15 | 49 | 14/18 | 49/49 | 0 |  |
| 09_tata_technologies_rhp.pdf | RHP | N/A | holdout | 504 | 13/15 | 55 | 15/18 | 55/55 | 0 |  |
| 10_turtlemint_fintech_rhp.pdf | RHP | N/A | holdout | 708 | 14/15 | 49 | 14/18 | 49/49 | 0 |  |
| 11_encube_ethicals_rhp.pdf | RHP | N/A | holdout | 570 | 14/15 | 65 | 14/18 | 65/65 | 0 |  |
| 12_swara_baby_rhp.pdf | RHP | N/A | holdout | 580 | 14/15 | 66 | 16/18 | 66/66 | 0 |  |
| 13_sar_televenture_sme_rhp.pdf | RHP | N/A | dev | 287 | 8/15 | 18 | 8/18 | 18/18 | 0 |  |
| 14_three_m_paper_sme_rhp.pdf | RHP | N/A | holdout | 340 | 13/15 | 45 | 11/18 | 45/45 | 0 |  |

## Holdout semantic accuracy

Only labeled fields in attempted gold filings are scored; unlabeled fields are excluded.
[CALCULATED] Results compare [EXTRACTED] facts with cited primary-source gold labels.
Percentages are weighted by gold field count. Conflicting duplicate facts fail the label.
Numeric tolerance is 0.01, or 0.005 INR_CR from million/lakh sources; face value and counts are exact.
Scale errors allow 1% relative distance from 10x, 100x, 0.1x or 0.01x. Wrong-period matches use conflicting period metadata, an equal value emitted under another period, or a unique matching other gold period on the cited page.

| Filing | Gold fields | Emitted | Exact | Accuracy (%) | Precision (%) | Sign | Scale | Value | Missing | Wrong period |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 07_concord_biotech_rhp.pdf | 6 | 6 | 6 | 100.00 | 100.00 | 0 | 0 | 0 | 0 | 0 |
| 09_tata_technologies_rhp.pdf | 6 | 6 | 6 | 100.00 | 100.00 | 0 | 0 | 0 | 0 | 0 |
| 10_turtlemint_fintech_rhp.pdf | 7 | 6 | 6 | 85.71 | 100.00 | 0 | 0 | 0 | 1 | 0 |
| 11_encube_ethicals_rhp.pdf | 6 | 5 | 5 | 83.33 | 100.00 | 0 | 0 | 0 | 1 | 0 |
| 12_swara_baby_rhp.pdf | 10 | 9 | 9 | 90.00 | 100.00 | 0 | 0 | 0 | 1 | 0 |
| 14_three_m_paper_sme_rhp.pdf | 9 | 7 | 7 | 77.78 | 100.00 | 0 | 0 | 0 | 2 | 0 |
| Aggregate | 44 | 39 | 39 | 88.64 | 100.00 | 0 | 0 | 0 | 5 | 0 |

| Filing | Field | Result | Expected | Actual candidates | Gold PDF page | Source note |
| --- | --- | --- | --- | --- | ---: | --- |
| 10_turtlemint_fintech_rhp.pdf | issuer_name | missing | Turtlemint Fintech Solutions Limited TEXT | absent | 1 | holdout_6rhp_evidence_dump.md, physical PDF page 1. Omitted bid dates: programme absent from raw excerpts. Omitted annual financial labels: p98 lacks years; p329 has three annual dates above five value columns with incomplete interim headers, so alignment is not independently unambiguous. Excerpt: TURTLEMINT FINTECH SOLUTIONS LIMITED |
| 11_encube_ethicals_rhp.pdf | offer_structure | missing | OFS_ONLY TEXT | offer_structure=None TEXT (ISSUE) | 1 | holdout_6rhp_evidence_dump.md, physical PDF page 1. Explicit cover or capital/objects issue type mapped to canonical structure. Excerpt: Offer for Sale Not applicable |
| 12_swara_baby_rhp.pdf | issuer_name | missing | Swara Baby Products Limited TEXT | absent | 1 | holdout_6rhp_evidence_dump.md, physical PDF page 1. Omitted balance-sheet annual labels and EPS: p93 and p362 lack year headers. Revenue and PAT use the fully dated p480 table instead. Excerpt: SWARA BABY PRODUCTS LIMITED |
| 14_three_m_paper_sme_rhp.pdf | offer_structure | missing | FRESH_ISSUE TEXT | offer_structure=None TEXT (ISSUE) | 1 | holdout_6rhp_evidence_dump.md, physical PDF page 1. Explicit cover or capital/objects issue type mapped to canonical structure. Excerpt: Fresh Issue Fresh Issue of up to 57,72,000 Equity Shares aggregating up to ₹ [●] lakhs Nil |
| 14_three_m_paper_sme_rhp.pdf | fresh_issue_shares | missing | 5772000 SHARES | absent | 1 | holdout_6rhp_evidence_dump.md, physical PDF page 1. Excerpt: Fresh Issue Fresh Issue of up to 57,72,000 Equity Shares |
