# Multi-IPO benchmark

Parse time includes the parser's own TOC pass. Bounding boxes and PNG rendering are disabled.

| Group | PDFs | Pages | TOC p50/p95 (s) | Parse p50/p95 (s) | Sentinel p50 (%) | Strict trace (%) | Flags | Zero-crash rate (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 11 | 5610 | 2.561 / 3.142 | 7.557 / 16.621 | 83.33 | 100.00 | 0 | 100.00 |
| RHP | 11 | 5610 | 2.561 / 3.142 | 7.557 / 16.621 | 83.33 | 100.00 | 0 | 100.00 |
| PROSPECTUS | 0 | 0 | N/A / N/A | N/A / N/A | N/A | N/A | 0 | N/A |
| DRHP | 0 | 0 | N/A / N/A | N/A / N/A | N/A | N/A | 0 | N/A |
| UNKNOWN | 0 | 0 | N/A / N/A | N/A / N/A | N/A | N/A | 0 | N/A |
| RHP dev | 5 | 2528 | 2.479 / 3.142 | 7.990 / 14.618 | 88.89 | 100.00 | 0 | 100.00 |
| RHP holdout | 6 | 3082 | 2.621 / 2.868 | 7.374 / 16.621 | 77.78 | 100.00 | 0 | 100.00 |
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
| 14_three_m_paper_sme_rhp.pdf | RHP | N/A | holdout | 340 | 13/15 | 49 | 11/18 | 49/49 | 0 |  |
