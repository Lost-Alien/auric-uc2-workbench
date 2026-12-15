# Unseen public RHP generalization stress test

Executed on Saket node with Python 3.12.10 on 15 December 2026. This is public source data, not an AU Bank official input pack. The filing was unseen during initial parser development. Fixes were developed against this filing, so the final run is a regression measurement, not a second held-out trial.

## Filing and reproduction

Veritas Finance Limited, Red Herring Prospectus dated December 3, 2026. NBFC / financial services, Mainboard, mixed Fresh Issue + Offer for Sale.

[Official SEBI public URL supplied with the packet](https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1796963161800.pdf). The web fetch was unavailable in this session. Local metadata and contents were verified directly; no independent remote checksum verification is claimed.

Physical pages: 572. Bytes: 20,668,890. SHA-256: `621fb7a183d60673649ae79480f5d5c11232b4156366eeace015290a138525ac`.

The PDF remains outside the repository at `<CLEANROOM_WORKER_DIR>\public_rhp\Veritas_Finance_RHP_Dec2026.pdf`. No Git commands were run.

With `PYTHONPATH=backend`, run:

```powershell
<CLEANROOM_WORKER_DIR>\.venv\Scripts\python.exe eval/run_generalization_test.py --pdf <CLEANROOM_WORKER_DIR>\public_rhp\Veritas_Finance_RHP_Dec2026.pdf
```

Optional `--json-out` and `--md-out` write scorecards to caller-selected paths. Without them the CLI writes JSON to stdout only. JSON uses stable ordering, exact financial strings and no generated record IDs; timings vary. Empty extraction and invalid citations fail instead of counting as successful evidence.

## Measured before and after

The baseline ran before parser edits. Both runs call the actual router and parser, with crop rendering and bbox lookup disabled through temporary standard-library patches. Peer-table pdfplumber work remains enabled. These are text-path latencies, not complete crop/OCR ingestion times. Hashing and strict verification are outside parse latency. Single local runs and warm OS caches do not establish a speedup benchmark.

| Measurement | Before | After |
|---|---|---|
| TOC routing seconds | 0.343842 | 0.086973 |
| parse_rhp seconds, including its router call | 5.280567 | 5.043358 |
| Canonical chapters, excluding cover | 11/14 | 12/14 |
| Printed-to-physical offset | +5 | +5 |
| Routed start pages checked against physical headings | 11/11 | 12/12 |
| Non-null extracted records | 19 | 29 |
| Non-null core values, out of 20 fixed keys | 11 | 17 |
| Semantically accurate core values on source-page spot-check | 6 | 17 |
| Accurate core values also passing strict excerpt verification | 5 | 17 |
| Strict excerpt coverage, min_ratio=0.80 | 16/19 (84.210526%) | 29/29 (100.0%) |
| Decimal engine metrics returned | 38 | 38 |
| Reconciliation exceptions | 1 | 0 |
| Calculation exceptions | 1 | 1 |
| Unhandled parser or engine crashes | 0 | 0 |

The repository API is `compute_metrics`, not `compute_all_metrics`. The harness calls this full Decimal DAG plus `reconcile_fields`. A calculation exception remains for missing inputs. Zero crashes does not mean every metric is computable or that an investment is approved.

Offset checks examine actual headings on routed start pages. The initial diagnostic falsely marked four anchored headings absent by joining adjacent lines. Direct line-by-line rechecking confirms the original 11 starts; the retained raw baseline diagnostic below records the initial comparator output. Router output and baseline timings were not changed. Unresolved canonical types are contingent liabilities and promoters. This issuer instead discloses principal shareholders and no identifiable promoter. Restated summary statements now route to physical page 310.

## Source-page accuracy review

The 20-key core denominator is fixed in the CLI. Missing keys appear as null in the core map. The existing parser does not emit a placeholder record for every absent key; this is not a complete mandatory-field recall score.

Baseline accurate core values were issuer, CIN, face value, OFS shares, registrar and net worth. The registrar value was correct but its constructed excerpt failed strict matching. OFS_ONLY was wrong despite the Fresh Issue disclosure. BRLMs omitted ICICI. All five revenue records bound the following Interest income row rather than Total revenue from operations. Two interim periods shared one key. Strict failures were BRLM names, registrar and reordered objects excerpt. Risk aggregation included later physical pages under one citation.

Every final emitted value was spot-checked against text on its cited physical page. All final INR_CR values were independently checked using Decimal against disclosed row tokens: million / 10. Revenue here means Total revenue from operations; Total income is used only if a populated operating-revenue row is unavailable. PAT uses Profit for the period/year, excluding OCI. Net worth uses Total equity. Cash uses the closing cash-flow balance. Six-month periods are not annualized.

Final source-page checks cover issuer, CIN, promoter disclosure and face value on page 1; all four BRLMs and KFin registrar on page 2; registered office, incorporation year, mixed offer, fresh amount, OFS shares and three bidding dates on page 3; net worth on page 77; five revenue and five PAT columns on page 78; cash on page 80; objects on page 131; business overview on page 210; and the first disclosed risk on page 27. Exact values, units, periods, confidence and excerpts appear in the final telemetry and field table below.

## Generic parser changes

1. Recognize RESTATED SUMMARY STATEMENTS as a financial chapter alias. Scan up to 40 initial physical pages for a printed TOC and calibrate heading matches one line at a time. Synthetic tests cover bookmark-free routing through long Roman front matter with a +21 offset.
2. Require numeric continuation rows instead of stealing another named row. Preserve signed losses and wrapped period/year labels. Prefer Total revenue from operations, then populated Revenue from operations, then Total income. Accept non-prefixed Profit for the year/period and Net Worth as well as Total Equity. Million/lakh/crore conversions use Decimal.
3. Detect mixed Fresh Issue + OFS independently of unresolved share counts. Parse the fresh amount within its own component so an OFS amount cannot fill a fresh placeholder. Keep unknown counts missing. Do not emit arithmetic-derived total offer counts as extracted facts.
4. Accept registered and corporate office wording, wrapped addresses, was-incorporated wording and explicit no-identifiable-promoter disclosures. No promoter identity is guessed.
5. Parse intermediary tables with contact-person columns from their actual physical page. Keep contiguous source evidence instead of invented BRLM/registrar labels or reordered objects excerpts.
6. Give comparative interim periods distinct keys while preserving the latest revenue_stub / pat_stub interfaces. Limit risk aggregation to one cited physical page. These are source-layout and period rules with no issuer-name branches.

## Limitations and audit

- This single public filing demonstrates specific transfer behavior, not universal Mainboard/SME accuracy. No SME PDF was evaluated. Unusual layouts or nonconstant printed offsets still need human checks.
- EBITDA remains absent for this NBFC; it is not reconstructed from interest expense or depreciation. Fresh issue shares, total offer shares, post-issue shares and price band remain unresolved. Physical page 3 says the price band will be advertised later. No price or lot is inferred.
- Summary financial statements are used. No OCR, scanned-table or addendum completeness claim is made. Those require OCR and human review. Manufacturing and financial-services metrics need reviewer interpretation.
- Risk output covers the first cited risk page, not five complete risk factors. Business prose can end at the existing length limit. Objects retain the existing reordered display summary, with contiguous original evidence supplied separately.
- Strict coverage verifies bounds, metadata and excerpt-to-page similarity. It does not prove semantic accuracy. The baseline's incorrect offer structure demonstrates why separate accuracy checks matter.
- Independent read-only hostile audit found cross-component fresh amount capture, signed-number loss, raw OFS mismatch, invented derived-total evidence, invalid-citation crashes, empty-evidence success and Windows Unicode stdout failure. These were corrected and covered by synthetic probes or direct CLI verification.

## Verification

Ruff checks passed on all four Python files. Focused regression plus adversarial suite: 39 passed, 1 optional PDF test skipped. Final full non-official suite: 97 passed, 1 optional PDF test skipped, 3 official tests deselected. The focused suite was then run with AURIC_UNSEEN_RHP_PDF set: 40 passed, including the real PDF and all 24 adversarial cases. The direct CLI exited 0 with 29/29 strict citations. All checks used the supplied venv executables. Python bytecode and pytest cache writing were disabled. Existing tests were not edited.

## Exact telemetry

Captured baseline and final field rows, citations and engine counts follow. Confidence is the existing parser score, not a calibrated probability of accuracy.

Engine smoke-test context now uses the reconciled extracted offer structure. Unknown structure uses mixed only to avoid implying zero components, and is identified explicitly in JSON. The baseline smoke context was OFS_ONLY, matching its incorrect parser classification. Final audit also caught a fresh-only crash from an inferred zero OFS record; fresh-only and placeholder-OFS regression tests now cover it.

```json
{
  "before": {
    "file_name": "Veritas_Finance_RHP_Dec2026.pdf",
    "sha256": "621fb7a183d60673649ae79480f5d5c11232b4156366eeace015290a138525ac",
    "bytes": 20668890,
    "pages": 572,
    "timing_scope": "Text only; crop rendering and bbox lookup disabled",
    "toc_seconds": 0.343842,
    "parse_seconds": 5.280567,
    "chapters": {
      "risk_factors": {
        "title": "SECTION II \u2013 RISK FACTORS",
        "printed_start": 22,
        "physical_start": 27,
        "physical_end": 73,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "the_offer": {
        "title": "THE OFFER",
        "printed_start": 69,
        "physical_start": 74,
        "physical_end": 75,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "summary_financials": {
        "title": "SUMMARY OF FINANCIAL INFORMATION",
        "printed_start": 71,
        "physical_start": 76,
        "physical_end": 84,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "capital_structure": {
        "title": "CAPITAL STRUCTURE",
        "printed_start": 90,
        "physical_start": 95,
        "physical_end": 130,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "objects_of_offer": {
        "title": "OBJECTS OF THE OFFER",
        "printed_start": 126,
        "physical_start": 131,
        "physical_end": 136,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "basis_for_offer_price": {
        "title": "BASIS FOR OFFER PRICE",
        "printed_start": 132,
        "physical_start": 137,
        "physical_end": 152,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "industry_overview": {
        "title": "INDUSTRY OVERVIEW",
        "printed_start": 153,
        "physical_start": 158,
        "physical_end": 209,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "our_business": {
        "title": "OUR BUSINESS",
        "printed_start": 205,
        "physical_start": 210,
        "physical_end": 246,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "management": {
        "title": "OUR MANAGEMENT",
        "printed_start": 269,
        "physical_start": 274,
        "physical_end": 290,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "mdna": {
        "title": "MANAGEMENT\u2019S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS",
        "printed_start": 431,
        "physical_start": 436,
        "physical_end": 469,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "offer_structure": {
        "title": "OFFER STRUCTURE",
        "printed_start": 502,
        "physical_start": 507,
        "physical_end": 509,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "cover": {
        "title": "Cover Pages",
        "printed_start": null,
        "physical_start": 1,
        "physical_end": 4,
        "offset": 5,
        "method": "cover_default",
        "total_pages": 572
      }
    },
    "chapters_found": 11,
    "chapters_expected": 14,
    "chapter_heading_checks": {
      "risk_factors": true,
      "the_offer": false,
      "summary_financials": true,
      "capital_structure": false,
      "objects_of_offer": true,
      "basis_for_offer_price": true,
      "industry_overview": true,
      "our_business": true,
      "management": false,
      "mdna": true,
      "offer_structure": false
    },
    "non_null_fields": 19,
    "fields": [
      {
        "field_key": "issuer_name",
        "value": "Veritas Finance Limited",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 1,
        "confidence": 0.98,
        "section": "Cover Page",
        "excerpt": "VERITAS FINANCE LIMITED",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "cin",
        "value": "U65923TN2015PLC100328",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 1,
        "confidence": 0.98,
        "section": "Cover Page",
        "excerpt": "CORPORATE IDENTITY NUMBER: U65923TN2015PLC100328",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "face_value",
        "value": "10",
        "unit": "INR",
        "period": "ISSUE",
        "physical_page": 1,
        "confidence": 0.98,
        "section": "Cover Page",
        "excerpt": "face value of \u20b910 each",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "offer_structure",
        "value": "OFS_ONLY",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 1,
        "confidence": 0.98,
        "section": "Cover Page - Details of Offer",
        "excerpt": "(Please scan this QR code to view this Red Herring Prospectus and the Abridged Prospectus) RED HERRING PROSPECTUS Dated: December 3, 2026 Please read Section 32 of the Companies Act, 2013 100% Book Built Offer VERITAS FINANCE LIMITED CORPOR",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "ofs_shares",
        "value": "8078966",
        "unit": "SHARES",
        "period": "ISSUE",
        "physical_page": 1,
        "confidence": 0.98,
        "section": "Cover Page - Details of Offer",
        "excerpt": "OFS 8078966 Equity Shares",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "brlm_names",
        "value": "IIFL Capital Services Limited, JM Financial Limited, SBI Capital Markets Limited",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Intermediaries",
        "excerpt": "BRLMs: IIFL Capital Services Limited, JM Financial Limited, SBI Capital Markets Limited",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "registrar_name",
        "value": "KFin Technologies Limited",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Intermediaries",
        "excerpt": "Registrar: KFin Technologies Limited",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "anchor_date",
        "value": "2026-12-08",
        "unit": "DATE",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Bid/Offer Programme",
        "excerpt": "ANCHOR INVESTOR BIDDING DATE Tuesday, December 8, 2026",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "issue_open_date",
        "value": "2026-12-09",
        "unit": "DATE",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Bid/Offer Programme",
        "excerpt": "BID/ OFFER OPENS ON Wednesday, December 9, 2026",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "issue_close_date",
        "value": "2026-12-11",
        "unit": "DATE",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Bid/Offer Programme",
        "excerpt": "BID/ OFFER CLOSES ON Friday, December 11, 2026",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "objects_of_issue",
        "value": "Our Company will not receive any proceeds from the Offer for Sale and the proceeds received from the Offer for Sale will not form part of the Net Proceeds. The Offer comprises a fresh issue of up to [\u25cf] Equity Shares of face value of \u20b910 each aggregating up to \u20b9 9,000.00 million and an offer for sale of up to 8,078,966 Equity Shares of face value of \u20b910 each aggregating up to \u20b9 [\u25cf] million. For further details, see \u201cThe Offer\u201d beginning on page 69.",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 131,
        "confidence": 0.98,
        "section": "Objects of the Offer",
        "excerpt": "Our Company will not receive any proceeds from the Offer for Sale and the proceeds received from the Offer for Sale will not form part of the Net Proceeds. The Offer comprises a fresh issue of up to [\u25cf] Equity Shares of face value of \u20b910 each aggregating up to \u20b9 9,000.00 million and an offer for sale of up to 8,078,966 Equity Shares of face value of \u20b910 e...",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "net_worth_fy26",
        "value": "3126.878",
        "unit": "INR_CR",
        "period": "FY26",
        "physical_page": 77,
        "confidence": 0.98,
        "section": "Summary Restated Balance Sheet",
        "excerpt": "Total equity 33,367.08 29,211.49 31,268.78 27,831.75 23,295.54",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "revenue_stub",
        "value": "1053.662",
        "unit": "INR_CR",
        "period": "H1FY27",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Revenue from operations Interest income 10,536.62 8,386.84 17,583.87 14,744.61 10,570.64",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "revenue_stub",
        "value": "838.684",
        "unit": "INR_CR",
        "period": "H1FY26",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Revenue from operations Interest income 10,536.62 8,386.84 17,583.87 14,744.61 10,570.64",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "revenue_fy26",
        "value": "1758.387",
        "unit": "INR_CR",
        "period": "FY26",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Revenue from operations Interest income 10,536.62 8,386.84 17,583.87 14,744.61 10,570.64",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "revenue_fy25",
        "value": "1474.461",
        "unit": "INR_CR",
        "period": "FY25",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Revenue from operations Interest income 10,536.62 8,386.84 17,583.87 14,744.61 10,570.64",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "revenue_fy24",
        "value": "1057.064",
        "unit": "INR_CR",
        "period": "FY24",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Revenue from operations Interest income 10,536.62 8,386.84 17,583.87 14,744.61 10,570.64",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "business_overview",
        "value": "Established in 2015, we are a non-deposit taking non-banking financial company (\u201cNBFC\u201d) registered with the Reserve Bank of India (\u201cRBI\u201d), and under the scale-based regulations of the RBI, are classified as an \u2018NBFC-Middle Layer\u2019. As a diversified, retail-focused NBFC, we primarily provide small business loans to micro, small and medium enterprises (\u201cMSMEs\u201d) and self\ufffeemployed individuals, and over the years, have expanded our business to include home loans and used commercial vehicle loans. As of September 30, 2...",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 210,
        "confidence": 0.98,
        "section": "Our Business - Overview",
        "excerpt": "Established in 2015, we are a non-deposit taking non-banking financial company (\u201cNBFC\u201d) registered with the Reserve Bank of India (\u201cRBI\u201d), and under the scale-based regulations of the RBI, are classified as an \u2018NBFC-Middle Layer\u2019. As a diversified, retail-focused NBFC, we primarily provide small business loans to micro, small and medium enterprises (\u201cMSME...",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "top_risks",
        "value": "1. Our business involves exposure to high credit risk, first-time borrowers in under-served households and businesses in India (with such loans constituting 19.35% of our Loans (AUM) as of September 30, 2026). | 2. Non-payment or defaults by our borrowers may lead to increased levels of Gross Carrying Amount \u2013 Loans \u2013 Stage 3 (which aggregated to \u20b92,464.24 million, \u20b92,325.07 million, \u20b92,264.00 million, \u20b91,620.78 million and \u20b91,025.97 | 3. We require substantial funds for our business (our total borrowings as of September 30, 2026 were \u20b989,089.69 million) and any disruption in our sources of funds could adversely affect our business, financ...",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 27,
        "confidence": 0.98,
        "section": "Risk Factors",
        "excerpt": "1. Our business involves exposure to high credit risk, first-time borrowers in under-served households and businesses in India (with such loans constituting 19.35% of our Loans (AUM) as of September 30, 2026).",
        "evidence": "EXTRACTED"
      }
    ],
    "core_fields": {
      "issuer_name": "Veritas Finance Limited",
      "cin": "U65923TN2015PLC100328",
      "registered_office": null,
      "promoters": null,
      "face_value": "10",
      "brlm_names": "IIFL Capital Services Limited, JM Financial Limited, SBI Capital Markets Limited",
      "registrar_name": "KFin Technologies Limited",
      "offer_structure": "OFS_ONLY",
      "fresh_issue_cr": null,
      "fresh_issue_shares": null,
      "ofs_shares": "8078966",
      "total_offer_shares": null,
      "revenue_fy26": "1758.387",
      "revenue_fy25": "1474.461",
      "revenue_fy24": "1057.064",
      "pat_fy26": null,
      "pat_fy25": null,
      "pat_fy24": null,
      "net_worth_fy26": "3126.878",
      "ebitda_fy26": null
    },
    "traceability": {
      "total_material_fields": 19,
      "passed_count": 16,
      "coverage_pct": 84.21052631578947,
      "all_passed": false,
      "failures": [
        {
          "field_key": "brlm_names",
          "doc_id": "public-rhp",
          "page_number": 3,
          "reasons": [
            "EXCERPT_MISMATCH"
          ],
          "match_ratio": 0.5862
        },
        {
          "field_key": "registrar_name",
          "doc_id": "public-rhp",
          "page_number": 3,
          "reasons": [
            "EXCERPT_MISMATCH"
          ],
          "match_ratio": 0.7222
        },
        {
          "field_key": "objects_of_issue",
          "doc_id": "public-rhp",
          "page_number": 131,
          "reasons": [
            "EXCERPT_MISMATCH"
          ],
          "match_ratio": 0.674
        }
      ]
    },
    "engine": {
      "crashed": false,
      "api": "compute_metrics",
      "metrics": 38,
      "reconciliation_exceptions": 1,
      "calculation_exceptions": 1
    },
    "limitations": [
      "Traceability measures excerpt grounding, not semantic accuracy.",
      "Missing-input engine exceptions are expected, not crashes."
    ]
  },
  "after": {
    "file_name": "Veritas_Finance_RHP_Dec2026.pdf",
    "sha256": "621fb7a183d60673649ae79480f5d5c11232b4156366eeace015290a138525ac",
    "bytes": 20668890,
    "pages": 572,
    "timing_scope": "Text only; crop rendering and bbox lookup disabled",
    "toc_seconds": 0.086973,
    "parse_seconds": 5.043358,
    "chapters": {
      "risk_factors": {
        "title": "SECTION II \u2013 RISK FACTORS",
        "printed_start": 22,
        "physical_start": 27,
        "physical_end": 73,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "the_offer": {
        "title": "THE OFFER",
        "printed_start": 69,
        "physical_start": 74,
        "physical_end": 75,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "summary_financials": {
        "title": "SUMMARY OF FINANCIAL INFORMATION",
        "printed_start": 71,
        "physical_start": 76,
        "physical_end": 84,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "capital_structure": {
        "title": "CAPITAL STRUCTURE",
        "printed_start": 90,
        "physical_start": 95,
        "physical_end": 130,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "objects_of_offer": {
        "title": "OBJECTS OF THE OFFER",
        "printed_start": 126,
        "physical_start": 131,
        "physical_end": 136,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "basis_for_offer_price": {
        "title": "BASIS FOR OFFER PRICE",
        "printed_start": 132,
        "physical_start": 137,
        "physical_end": 152,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "industry_overview": {
        "title": "INDUSTRY OVERVIEW",
        "printed_start": 153,
        "physical_start": 158,
        "physical_end": 209,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "our_business": {
        "title": "OUR BUSINESS",
        "printed_start": 205,
        "physical_start": 210,
        "physical_end": 246,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "management": {
        "title": "OUR MANAGEMENT",
        "printed_start": 269,
        "physical_start": 274,
        "physical_end": 290,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "restated_financials": {
        "title": "RESTATED SUMMARY STATEMENTS",
        "printed_start": 305,
        "physical_start": 310,
        "physical_end": 431,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "mdna": {
        "title": "MANAGEMENT\u2019S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS",
        "printed_start": 431,
        "physical_start": 436,
        "physical_end": 469,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "offer_structure": {
        "title": "OFFER STRUCTURE",
        "printed_start": 502,
        "physical_start": 507,
        "physical_end": 509,
        "offset": 5,
        "method": "printed_toc",
        "total_pages": 572
      },
      "cover": {
        "title": "Cover Pages",
        "printed_start": null,
        "physical_start": 1,
        "physical_end": 4,
        "offset": 5,
        "method": "cover_default",
        "total_pages": 572
      }
    },
    "chapters_found": 12,
    "chapters_expected": 14,
    "chapter_heading_checks": {
      "risk_factors": true,
      "the_offer": true,
      "summary_financials": true,
      "capital_structure": true,
      "objects_of_offer": true,
      "basis_for_offer_price": true,
      "industry_overview": true,
      "our_business": true,
      "management": true,
      "restated_financials": true,
      "mdna": true,
      "offer_structure": true
    },
    "non_null_fields": 29,
    "fields": [
      {
        "field_key": "issuer_name",
        "value": "Veritas Finance Limited",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 1,
        "confidence": 0.98,
        "section": "Cover Page",
        "excerpt": "VERITAS FINANCE LIMITED",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "cin",
        "value": "U65923TN2015PLC100328",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 1,
        "confidence": 0.98,
        "section": "Cover Page",
        "excerpt": "CORPORATE IDENTITY NUMBER: U65923TN2015PLC100328",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "registered_office",
        "value": "SKCL Central Square 1, South and North Wing, 7th Floor, Unit # C28 - C35, CIPET Road, Thiru Vi Ka Industrial Estate, Guindy, Chennai 600 032, Tamil Nadu, India",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page",
        "excerpt": "Registered and Corporate Office: SKCL Central Square 1, South and North Wing, 7th Floor, Unit # C28 - C35, CIPET Road, Thiru Vi Ka Industrial Estate, Guindy, Chennai 600 032, Tamil Nadu, India",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "promoters",
        "value": "NO_IDENTIFIABLE_PROMOTER",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 1,
        "confidence": 0.98,
        "section": "Cover Page",
        "excerpt": "OUR COMPANY IS A PROFESSIONALLY MANAGED COMPANY AND DOES NOT HAVE AN IDENTIFIABLE PROMOTER",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "incorporation_year",
        "value": "2015",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page",
        "excerpt": "was incorporated as \u2018Veritas Finance Private Limited\u2019 at Chennai, Tamil Nadu as a private limited company under the Companies Act, 2013, pursuant to a certificate of incorporation dated April 30, 2015",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "face_value",
        "value": "10",
        "unit": "INR",
        "period": "ISSUE",
        "physical_page": 1,
        "confidence": 0.98,
        "section": "Cover Page",
        "excerpt": "face value of \u20b910 each",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "offer_structure",
        "value": "MIXED_FRESH_AND_OFS",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Details of Offer",
        "excerpt": "RED HERRING PROSPECTUS Dated: December 3, 2026 Please read Section 32 of the Companies Act, 2013 100% Book Built Offer VERITAS FINANCE LIMITED Our Company was incorporated as \u2018Veritas Finance Private Limited\u2019 at Chennai, Tamil Nadu as a private limited company under the Companies Act, 2013, pursuant to a certificate of incorporation dated April 30, 2015, issued by the RoC. The RBI had granted a certificate of registration dated October 15, 2015, allotting registration number N-07.00810, pursuant to which our Company was registered as an NBFC under Section 45-IA of the RBI Act. Further, we have been categorised as NBFC-Middle Layer as per the Scale Based Regulations. Subsequently, our Company was converted to a public limited company and the name of our Company changed to \u2018Veritas Finance Limited\u2019 pursuant to a Shareholder\u2019s resolution dated June 10, 2024 and a fresh certificate of incorporation dated October 23, 2024 was issued by the Registrar of Companies, Central Processing Centre and a fresh certificate of registration dated February 3, 2025 was issued by the RBI. For further details, see \u201cHistory and Certain Corporate Matters \u2013 Brief History of our Company\u201d on page 263. Registered and Corporate Office: SKCL Central Square 1, South and North Wing, 7th Floor, Unit # C28 - C35, CIPET Road, Thiru Vi Ka Industrial Estate, Guindy, Chennai 600 032, Tamil Nadu, India Tel: +91 044 \u2013 4615 0011; Website: www.veritasfin.in; Contact person: V. Aruna, Company Secretary and Compliance Officer; E-mail: cs@veritasfin.in Corporate Identity Number: U65923TN2015PLC100328 OUR COMPANY IS A PROFESSIONALLY MANAGED COMPANY AND DOES NOT HAVE AN IDENTIFIABLE PROMOTER INITIAL PUBLIC OFFERING OF UP TO [\u25cf] EQUITY SHARES OF FACE VALUE OF \u20b9 10 EACH (\u201cEQUITY SHARES\u201d) OF VERITAS FINANCE LIMITED (\u201cOUR COMPANY\u201d OR \u201cTHE COMPANY\u201d) FOR CASH AT A PRICE OF \u20b9[\u25cf] PER EQUITY SHARE (INCLUDING A SHARE PREMIUM OF \u20b9[\u25cf] PER EQUITY SHARE) (\u201cOFFER PRICE\u201d) AGGREGATING UP TO \u20b9 [\u25cf] MILLION COMPRISING A FRESH ISSUE OF UP TO [\u25cf] EQUITY SHARES OF FACE VALUE OF \u20b9 10 EACH AGGREGATING UP TO \u20b9 9,000.00 MILLION BY OUR COMPANY (\u201cFRESH ISSUE\u201d) AND AN OFFER FOR SALE OF UP TO 8,078,966 EQUITY SHARES OF FACE VALUE OF \u20b910 EACH AGGREGATING UP TO \u20b9[\u25cf] MILLION (\u201cOFFERED SHARES\u201d) BY THE SELLING SHAREHOLDERS, CONSISTING OF UP TO 4,518,057 EQUITY SHARES OF FACE VALUE OF \u20b910 EACH AGGREGATING UP TO \u20b9[\u25cf] MILLION BY LOK CAPITAL GROWTH FUND, UP TO 2,590,000 EQUITY SHARES OF FACE VALUE OF \u20b910 EACH AGGREGATING UP TO \u20b9[\u25cf] MILLION BY BRITISH INTERNATIONAL INVESTMENT PLC, UP TO 470,909 EQUITY SHARES OF FACE VALUE OF \u20b910 EACH AGGREGATING UP TO \u20b9[\u25cf] MILLION BY GROWTH CATALYST PARTNERS LLC, (COLLECTIVELY THE \u201cINVESTOR SELLING SHAREHOLDERS\u201d) AND UP TO 500,000 EQUITY SHARES OF FACE VALUE OF \u20b910 EACH AGGREGATING UP TO \u20b9[\u25cf] MILLION BY VIDYA ARULMANY (THE \u201cINDIVIDUAL SELLING SHAREHOLDER\u201d AND ALONG WITH THE INVESTOR SELLING SHAREHOLDERS AS THE \u201cSELLING SHAREHOLDERS\u201d) (\u201cOFFER FOR SALE\u201d, AND TOGETHER WITH THE FRESH ISSUE, THE \u201cOFFER\u201d). THE OFFER SHALL CONSTITUTE [\u25cf]% OF THE POST-OFFER PAID-UP EQUITY SHARE CAPITAL. THE FACE VALUE OF EQUITY SHARES IS \u20b910 EACH. THE OFFER PRICE IS [\u25cf] TIMES THE FACE VALUE OF THE EQUITY SHARES.THE PRICE BAND AND THE MINIMUM BID LOT WILL BE DECIDED BY OUR COMPANY, IN CONSULTATION WITH THE BOOK RUNNING LEAD MANAGERS AND WILL BE ADVERTISED IN ALL EDITIONS OF FINANCIAL EXPRESS, AN ENGLISH NATIONAL DAILY NEWSPAPER, ALL EDITIONS OF JANSATTA, A HINDI NATIONAL DAILY NEWSPAPER AND CHENNAI EDITION OF MAKKAL KURAL, A TAMIL DAILY NEWSPAPER (TAMIL BEING THE REGIONAL LANGUAGE OF TAMIL NADU, WHERE OUR REGISTEREDAND CORPORATEOFFICE IS LOCATED) EACH WITH WIDE CIRCULATION, AT LEAST TWO WORKING DAYS PRIOR TO THE BID/ OFFER OPENING DATE AND SHALL BE MADE AVAILABLE TO BSE AND NSE (TOGETHER WITH BSE, THE \u201cSTOCK EXCHANGES\u201d) FOR THE PURPOSE OF UPLOADING ON THEIR RESPECTIVE WEBSITES IN ACCORDANCE WITH THE SEBI ICDR REGULATIONS. In case of any revision in the Price Band, the Bid/ Offer Period will be extended by at least three additional Working Days after such revision in the Price Band, subject to the Bid/ Offer Period not exceeding 10 Working Days. In cases of force majeure, banking strike or unforeseen circumstances, our Company in consultation with the BRLMs, may for reasons to be recorded in writing, extend the Bid/ Offer Period for a minimum of one Working Day, subject to the Bid/ Offer Period not exceeding 10 Working Days. Any revision in the Price Band and the revised Bid/ Offer Period, if applicable, shall be widely disseminated by notification to the Stock Exchanges, by issuing a public notice, and also by indicating the change on the respective websites of the BRLMs and at the terminals of the Syndicate Members and intimation to Self-Certified Syndicate Banks (\u201cSCSBs\u201d), the Designated Intermediaries and the Sponsor Banks, as applicable. This Offer is being made in terms of Rule 19(2)(b) of the SCRR read with Regulation 31 of the SEBI ICDR Regulations. The Offer is being made through the Book Building Process and is in accordance with Regulation 6(1) of the SEBI ICDR Regulations wherein, not more than 50% of the Offer shall be available for allocation on a proportionate basis to Qualified Institutional Buyers (\u201cQIBs\u201d, and such portion, the \u201cQIB Portion\u201d) provided that our Company, in consultation with the BRLMs, may allocate up to 60% of the QIB Portion to Anchor Investors on a discretionary basis in accordance with the SEBI ICDR Regulations (\u201cAnchor Investor Portion\u201d), of which, up to 40% of the Anchor Investor Portion shall be reserved in the following manner: (i) 33.33% shall be reserved for domestic Mutual Funds; and (ii) 6.67% shall be reserved for Life Insurance Companies and Pension Funds, subject to valid Bids being received from domestic Mutual Funds, Life Insurance Companies and Pension Funds at or above the price at which Equity Shares will be allocated to Anchor Investors (\u201cAnchor Investor Allocation Price\u201d), in accordance with the SEBI ICDR Regulations. further, any under-subscription or non-allocation in the reserved category specified in clause (ii) above may be allocated to domestic Mutual Funds. In the event of under-subscription or non-allocation in the Anchor Investor Portion, the balance Equity Shares of face value of \u20b9 10 each shall be added to the remaining QIB Portion (\u201cNet QIB Portion\u201d). Further, 5% of the Net QIB Portion (excluding the Anchor Investor Portion) shall be available for allocation on a proportionate basis only to Mutual Funds and the remainder of the Net QIB Portion shall be available for allocation on a proportionate basis to all QIB Bidders (other than Anchor Investors) including Mutual Funds, subject to valid Bids being received at or above the Offer Price. However, if the aggregate demand from Mutual Funds is less than 5% of the Net QIB Portion, the balance Equity Shares available for allocation in the Mutual Fund Portion will be added to the remaining QIB Portion for proportionate allocation to QIBs. Further, not less than 15% of the Offer shall be available for allocation on a proportionate basis to Non-Institutional Bidders out of which (a) one-third of such portion shall be reserved for applicants with application size of more than \u20b9200,000 and up to \u20b91,000,000; and (b) two-third of such portion shall be reserved for applicants with application size of more than \u20b91,000,000, provided that the unsubscribed portion in either of such sub-categories may be allocated to applicants in the other sub-category of Non-Institutional Bidders and not less than 35% of the Offer shall be available for allocation to Retail Individual Bidders (\u201cRIBs\u201d) in accordance with the SEBI ICDR Regulations, subject to valid Bids being received from them at or above the Offer Price. All potential Bidders (except Anchor Investors) are required to mandatorily utilise the Application Supported by Blocked Amount (\u201cASBA\u201d) process by providing details of their respective bank accounts (including UPI ID for UPI Bidders using UPI Mechanism) (as defined hereinafter) in which the corresponding Bid Amount will be blocked by the SCSBs or the Sponsor Banks, as applicable, to participate in the Offer. Anchor Investors are not permitted to participate in the Anchor Investor Portion of the Offer through the ASBA process. For details, see \u201cOffer Procedure\u201d on page 505.",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "fresh_issue_cr",
        "value": "900",
        "unit": "INR_CR",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Fresh Issue",
        "excerpt": "FRESH ISSUE OF UP TO [\u25cf] EQUITY SHARES OF FACE VALUE OF \u20b9 10 EACH AGGREGATING UP TO \u20b9 9,000.00 MILLION",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "ofs_shares",
        "value": "8078966",
        "unit": "SHARES",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Details of Offer",
        "excerpt": "OFFER FOR SALE OF UP TO 8,078,966 EQUITY SHARES",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "brlm_names",
        "value": "ICICI Securities Limited, IIFL Capital Services Limited, JM Financial Limited, SBI Capital Markets Limited",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 2,
        "confidence": 0.98,
        "section": "Cover Page - Intermediaries",
        "excerpt": "BOOK RUNNING LEAD MANAGERS NAME AND LOGO OF THE BRLMS CONTACT PERSON TELEPHONE AND E-MAIL ICICI Securities Limited Ramesh Vaswana / Shri Subramanyam Tel: +91 22 6807 7100 E-mail: veritasfinance.ipo@icicisecurities.com IIFL Capital Services Limited Nishita Mody/Pawan Kumar Jain Tel: +91 22 4646 4728 E-mail: veritas.ipo@iiflcap.com JM Financial Limited Prachee Dhuri Tel: + 91 22 6630 3030 E-mail: veritas.ipo@jmfl.com SBI Capital Markets Limited Sylvia Mendonca / Prashant Patankar Tel: +91 22 4006 9807 E-mail: veritas.ipo@sbicaps.com REGISTRAR TO THE OFFER NAME OF THE REGISTRAR CONTACT PERSON E-MAIL AND TELEPHONE KFin Technologies Limited Williams R Tel: +91 40 6716 2222/ 18003094001 E-mail: veritas.ipo@kfintech.com BID/ OFFER PERIOD ANCHOR INVESTOR BIDDING DATE Tuesday, December 8, 2026 BID/OFFER OPENS ON Wednesday, December 9, 2026 BID/OFFER CLOSES ON Friday, December 11, 2026* * The UPI mandate end time and date shall be at 5:00 p.m. on Bid/Offer Closing Date.",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "registrar_name",
        "value": "KFin Technologies Limited",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 2,
        "confidence": 0.98,
        "section": "Cover Page - Intermediaries",
        "excerpt": "KFin Technologies Limited",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "anchor_date",
        "value": "2026-12-08",
        "unit": "DATE",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Bid/Offer Programme",
        "excerpt": "ANCHOR INVESTOR BIDDING DATE Tuesday, December 8, 2026",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "issue_open_date",
        "value": "2026-12-09",
        "unit": "DATE",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Bid/Offer Programme",
        "excerpt": "BID/ OFFER OPENS ON Wednesday, December 9, 2026",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "issue_close_date",
        "value": "2026-12-11",
        "unit": "DATE",
        "period": "ISSUE",
        "physical_page": 3,
        "confidence": 0.98,
        "section": "Cover Page - Bid/Offer Programme",
        "excerpt": "BID/ OFFER CLOSES ON Friday, December 11, 2026",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "objects_of_issue",
        "value": "Our Company will not receive any proceeds from the Offer for Sale and the proceeds received from the Offer for Sale will not form part of the Net Proceeds. The Offer comprises a fresh issue of up to [\u25cf] Equity Shares of face value of \u20b910 each aggregating up to \u20b9 9,000.00 million and an offer for sale of up to 8,078,966 Equity Shares of face value of \u20b910 each aggregating up to \u20b9 [\u25cf] million. For further details, see \u201cThe Offer\u201d beginning on page 69.",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 131,
        "confidence": 0.98,
        "section": "Objects of the Offer",
        "excerpt": "The Offer comprises a fresh issue of up to [\u25cf] Equity Shares of face value of \u20b910 each aggregating up to \u20b9 9,000.00 million and an offer for sale of up to 8,078,966 Equity Shares of face value of \u20b910 each aggregating up to \u20b9 [\u25cf] million. For further details, see \u201cThe Offer\u201d beginning on page 69. Offer for Sale The Selling Shareholders shall be entitled to their respective portion of the proceeds of the Offer for Sale after deducting their proportion of Offer expenses and relevant taxes thereon. Our Company will not receive any proceeds from the Offer for Sale and the proceeds received from the Offer for Sale will not form part of the Net Proceeds. For further details, see \u201c- Offer related expenses\u201d on page 128. The details of Selling Shareholders including the aggregate proceeds from Offer for Sale; the maximum number of Offered Shares and percentage of the pre-Offer paid-up Equity Share capital (%), have been set out below: Name of the Selling Shareholder Aggregate proceeds from Offer for Sale Maximum number of Offered Shares Percentage of the pre-Offer paid-up Equity Share capital on a fully diluted basis (%)* Investor Selling Shareholders Lok Capital Growth Fund Up to \u20b9 [\u25cf] million Up to 4,518,057 Equity Shares of face value of \u20b910 each 8.07 British International Investment plc Up to \u20b9 [\u25cf] million Up to 2,590,000 Equity Shares of face value of \u20b910 each 10.32 Growth Catalyst Partners LLC Up to \u20b9 [\u25cf] million Up to 470,909 Equity Shares of face value of \u20b910 each 0.84 Individual Selling Shareholder Vidya Arulmany Up to \u20b9 [\u25cf] million Up to 500,000 Equity Shares of face value of \u20b910 each 0.38 *The percentage of the Equity Share capital on a fully diluted basis has been calculated on the basis of total Equity Shares including Equity Shares which will result upon conversion of outstanding vested options under the ESOP Schemes, as applicable. The Fresh Issue Our Company proposes to utilise the Net Proceeds from the Fresh Issue towards augmenting our capital base to meet future business requirements of our Company towards onward lending (referred to herein as the \u201cObjects\u201d). The Objects were approved by the Board by way of their resolution dated December 3, 2026. The main objects and objects incidental and ancillary to the main objects set out in the Memorandum of Association enable us: (i) to undertake our existing business activities; and (ii) to undertake the activities proposed to be funded from the Net Proceeds. Further, our Company expects to receive the benefits of listing of the Equity Shares on the Stock Exchanges, including the enhancement of our brand name among our existing and potential customers and creation of a public market for the Equity Shares in India. Net Proceeds The details of the proceeds from the Fresh Issue are summarised in the following table: Particulars Estimated amount (\u20b9 in million) Gross Proceeds of the Fresh Issue 9,000.00 (Less) Offer related expenses to be borne by our Company in relation to the Fresh Issue ([\u25cf]) Net Proceeds(1) [\u25cf] 1. To be finalised upon determination of the Offer Price and updated in the Prospectus prior to filing with the RoC. For details in relation to the offer related expenses, see \u201cOffer related expenses\u201d on page 128. Requirement of Funds and Utilisation of Net Proceeds The Net Proceeds are proposed to be utilised in accordance with the details provided hereunder: (in \u20b9 million) Particulars Amount Augmenting our capital base to meet future business requirements of our Company towards onward lending [\u25cf] Proposed schedule of implementation and deployment of Net Proceeds (in \u20b9 million)",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "net_worth_fy26",
        "value": "3126.878",
        "unit": "INR_CR",
        "period": "FY26",
        "physical_page": 77,
        "confidence": 0.98,
        "section": "Summary Restated Balance Sheet",
        "excerpt": "Total equity 33,367.08 29,211.49 31,268.78 27,831.75 23,295.54",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "revenue_stub",
        "value": "1093.93",
        "unit": "INR_CR",
        "period": "H1FY27",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Total revenue from operations 10,939.30 8,687.99 18,442.11 15,506.79 11,112.03",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "revenue_h1fy26",
        "value": "868.799",
        "unit": "INR_CR",
        "period": "H1FY26",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Total revenue from operations 10,939.30 8,687.99 18,442.11 15,506.79 11,112.03",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "revenue_fy26",
        "value": "1844.211",
        "unit": "INR_CR",
        "period": "FY26",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Total revenue from operations 10,939.30 8,687.99 18,442.11 15,506.79 11,112.03",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "revenue_fy25",
        "value": "1550.679",
        "unit": "INR_CR",
        "period": "FY25",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Total revenue from operations 10,939.30 8,687.99 18,442.11 15,506.79 11,112.03",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "revenue_fy24",
        "value": "1111.203",
        "unit": "INR_CR",
        "period": "FY24",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Total revenue from operations 10,939.30 8,687.99 18,442.11 15,506.79 11,112.03",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "pat_stub",
        "value": "209.181",
        "unit": "INR_CR",
        "period": "H1FY27",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Profit for the period/year 2,091.81 1,293.05 3,303.95 2,951.12 2,450.52",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "pat_h1fy26",
        "value": "129.305",
        "unit": "INR_CR",
        "period": "H1FY26",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Profit for the period/year 2,091.81 1,293.05 3,303.95 2,951.12 2,450.52",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "pat_fy26",
        "value": "330.395",
        "unit": "INR_CR",
        "period": "FY26",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Profit for the period/year 2,091.81 1,293.05 3,303.95 2,951.12 2,450.52",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "pat_fy25",
        "value": "295.112",
        "unit": "INR_CR",
        "period": "FY25",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Profit for the period/year 2,091.81 1,293.05 3,303.95 2,951.12 2,450.52",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "pat_fy24",
        "value": "245.052",
        "unit": "INR_CR",
        "period": "FY24",
        "physical_page": 78,
        "confidence": 0.98,
        "section": "Summary Restated P&L",
        "excerpt": "Profit for the period/year 2,091.81 1,293.05 3,303.95 2,951.12 2,450.52",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "cash_equivalents_fy26",
        "value": "819.303",
        "unit": "INR_CR",
        "period": "FY26",
        "physical_page": 80,
        "confidence": 0.98,
        "section": "Summary Restated Cash Flows",
        "excerpt": "Cash and cash equivalents at the end of the period/year 9,526.26 8,909.51 8,193.03 5,382.19 4,774.49",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "business_overview",
        "value": "Established in 2015, we are a non-deposit taking non-banking financial company (\u201cNBFC\u201d) registered with the Reserve Bank of India (\u201cRBI\u201d), and under the scale-based regulations of the RBI, are classified as an \u2018NBFC-Middle Layer\u2019. As a diversified, retail-focused NBFC, we primarily provide small business loans to micro, small and medium enterprises (\u201cMSMEs\u201d) and self\ufffeemployed individuals, and over the years, have expanded our business to include home loans and used commercial vehicle loans. As of September 30, 2...",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 210,
        "confidence": 0.98,
        "section": "Our Business - Overview",
        "excerpt": "Established in 2015, we are a non-deposit taking non-banking financial company (\u201cNBFC\u201d) registered with the Reserve Bank of India (\u201cRBI\u201d), and under the scale-based regulations of the RBI, are classified as an \u2018NBFC-Middle Layer\u2019. As a diversified, retail-focused NBFC, we primarily provide small business loans to micro, small and medium enterprises (\u201cMSMEs\u201d) and self\ufffeemployed individuals, and over the years, have expanded our business to include home loans and used commercial vehicle loans. As of September 30, 2026 and March 31, 2026, our Loans (AUM) aggregated to \u20b9105,470.07 million and \u20b991,342.93 million, respectively, with our Loans (AUM) growing at a compounded annual growth rate (\u201cCAGR\u201d) of 26.33% for the period between the Financial Years 2024 to 2026 and by 33.50% between September 30, 2025 and September 30, 2026.",
        "evidence": "EXTRACTED"
      },
      {
        "field_key": "top_risks",
        "value": "1. Our business involves exposure to high credit risk, first-time borrowers in under-served households and businesses in India (with such loans constituting 19.35% of our Loans (AUM) as of September 30, 2026).",
        "unit": "TEXT",
        "period": "ISSUE",
        "physical_page": 27,
        "confidence": 0.98,
        "section": "Risk Factors",
        "excerpt": "22 SECTION II \u2013 RISK FACTORS An investment in the Equity Shares involves a high degree of risk. Prospective investors should carefully consider all the information in this Red Herring Prospectus and the Prospectus, including the risks and uncertainties described below, before making an investment in the Equity Shares. If any or some combination of the following risks actually occur, our business, prospects, financial condition, results of operations and cash flows could suffer, the trading price of the Equity Shares could decline, and prospective investors may lose all or part of their investment. We have described the risks and uncertainties that our management believes are material, but these risks and uncertainties may not be the only ones relevant to us or the Equity Shares and the industry in which we currently operate or propose to operate. Some risks may be unknown to us and other risks, currently believed to be immaterial, could be or become material. Unless specified or quantified in the relevant risk factors below, we are not in a position to quantify the financial or other implications of any of the risks described in this section. To obtain a complete understanding of our business, prospective investors should read this section in conjunction with the sections \u201cOur Business\u201d, \u201cIndustry Overview\u201d, \u201cKey Regulations and Policies\u201d, \u201cSelected Statistical Information\u201d, \u201cManagement\u2019s Discussion and Analysis of Financial Condition and Results of Operations\u201d, \u201cOutstanding Litigation and Material Developments\u201d and \u201cRestated Summary Statements\u201d on pages 205, 153, 242, 288, 431, 469 and 305, respectively, as well as the other financial and statistical information included elsewhere in this Red Herring Prospectus. Prospective investors should pay particular attention to the fact that our Company is incorporated under the laws of India and is subject to a legal and regulatory environment which may differ in certain respects from that of other countries. In making an investment decision, prospective investors must rely on their own examination of our business and the terms of the Offer, including the merits and risks involved. Prospective investors should also pay particular attention to the fact that we are subject to an extensive regulatory environment, which may differ significantly from one jurisdiction to another. Prospective investors should consult their tax, financial and legal advisors about the particular consequences to them of an investment in the Equity Shares. This Red Herring Prospectus contains forward-looking statements which refer to future events that involve known and unknown risks, uncertainties and other factors, many of which are beyond our control, which may cause the actual results to be materially different from those expressed or implied by the forward-looking statements. See \u201cForward-Looking Statements\u201d on page 21. Unless otherwise indicated, the industry and market-related information contained in this Red Herring Prospectus is derived from the report titled \u201cLoans and the financial services industry in India\u201d dated November 2026 (the \u201cCRISIL Report\u201d), which has been commissioned and paid for by our Company for an agreed fee for the purposes of confirming our understanding of the industry exclusively in connection with the Offer. We officially engaged CRISIL Intelligence, a division of CRISIL Limited (\u201cCRISIL\u201d), in connection with the preparation of the CRISIL Report pursuant to an engagement letter dated July 27, 2026. The CRISIL Report is available on the website of our Company at https://www.veritasfin.in/rhp.php and has also been included in \u201cMaterial Contracts and Documents for Inspection \u2013 Material Documents\u201d on page 553. The information included in this section includes excerpts from the CRISIL Report and may have been reordered by us for the purposes of presentation. There are no material parts, data or information (which may be relevant for the Offer), that have been left out or changed in any manner. For more information, see \u201c\u2014 Certain sections of this Red Herring Prospectus contain industry and market-related information from an industry report prepared by CRISIL Intelligence, a division of CRISIL Limited, which has been commissioned and paid for by us in connection with the Offer, and any reliance on such information in making an investment decision in the Offer is subject to inherent risks\u201d on page 57. Our Financial Year commences on April 1 and ends on March 31 of the subsequent year, and references to a particular Financial Year are to the 12 months ended March 31 of that year. Unless otherwise stated, or the context otherwise requires, the financial information used in this section is derived from our Restated Summary Statements included in this Red Herring Prospectus. Certain ratios for the six months period ended September 30, 2026 and September 30, 2025, namely, Loans written off as a percentage of Average Loans (Average AUM), Credit cost as a percentage of Average Loans (Average AUM), Average cost of borrowing, Yield on Average Loans (Average AUM), Spread, average yield on disbursements, Net interest margin, Finance Costs to Average Loans (Average AUM) and employee attrition rate, have been annualised, are not necessarily indicative of results for a full Financial Year and are not comparable with the corresponding figures for the Financial Years 2026, 2025 and 2024 and should be read with caution. All other period-based metrics for those periods (other than year-on\ufffeyear growth rates) have not been annualised and are not comparable with the corresponding figures for the Financial Years 2026, 2025 and 2024. INTERNAL RISK FACTORS 1. Our business involves exposure to high credit risk, first-time borrowers in under-served households and businesses in India (with such loans constituting 19.35% of our Loans (AUM) as of September 30, 2026). These borrowers may be adversely affected by economic and other factors that affect their income-earning capacity. Such factors could lead to increased customer defaults which could adversely affect our business, financial condition, results of operations and cash flows. We extend loans to relatively high credit risk borrowers in under-served households and businesses in India. Such borrowers are perceived as relatively high credit-risk to us and other financial institutions due to multiple factors, including vulnerability to adverse economic conditions, limited or lack of access to formal sources of credit due to low income, informal",
        "evidence": "EXTRACTED"
      }
    ],
    "core_fields": {
      "issuer_name": "Veritas Finance Limited",
      "cin": "U65923TN2015PLC100328",
      "registered_office": "SKCL Central Square 1, South and North Wing, 7th Floor, Unit # C28 - C35, CIPET Road, Thiru Vi Ka Industrial Estate, Guindy, Chennai 600 032, Tamil Nadu, India",
      "promoters": "NO_IDENTIFIABLE_PROMOTER",
      "face_value": "10",
      "brlm_names": "ICICI Securities Limited, IIFL Capital Services Limited, JM Financial Limited, SBI Capital Markets Limited",
      "registrar_name": "KFin Technologies Limited",
      "offer_structure": "MIXED_FRESH_AND_OFS",
      "fresh_issue_cr": "900",
      "fresh_issue_shares": null,
      "ofs_shares": "8078966",
      "total_offer_shares": null,
      "revenue_fy26": "1844.211",
      "revenue_fy25": "1550.679",
      "revenue_fy24": "1111.203",
      "pat_fy26": "330.395",
      "pat_fy25": "295.112",
      "pat_fy24": "245.052",
      "net_worth_fy26": "3126.878",
      "ebitda_fy26": null
    },
    "traceability": {
      "total_material_fields": 29,
      "passed_count": 29,
      "coverage_pct": 100.0,
      "all_passed": true,
      "failures": []
    },
    "engine": {
      "crashed": false,
      "extracted_offer_structure": "MIXED_FRESH_AND_OFS",
      "smoke_test_offer_structure": "MIXED_FRESH_AND_OFS",
      "api": "compute_metrics",
      "metrics": 38,
      "reconciliation_exceptions": 0,
      "calculation_exceptions": 1
    },
    "limitations": [
      "Traceability measures excerpt grounding, not semantic accuracy.",
      "Missing-input engine exceptions are expected, not crashes."
    ]
  }
}
```

## Final field scorecard

File: Veritas_Finance_RHP_Dec2026.pdf
SHA-256: 621fb7a183d60673649ae79480f5d5c11232b4156366eeace015290a138525ac
Pages: 572; chapters: 12/14
TOC: 0.086973 s; parse: 5.043358 s
Text only; crop rendering and bbox lookup disabled
Strict excerpt traceability: 100.00%

| Field [EXTRACTED] | Value | Unit | Period | Physical page | Confidence | Excerpt |
|---|---|---|---|---|---|---|
| issuer_name | Veritas Finance Limited | TEXT | ISSUE | 1 | 0.98 | VERITAS FINANCE LIMITED |
| cin | U65923TN2015PLC100328 | TEXT | ISSUE | 1 | 0.98 | CORPORATE IDENTITY NUMBER: U65923TN2015PLC100328 |
| registered_office | SKCL Central Square 1, South and North Wing, 7th Floor, Unit # C28 - C35, CIPET Road, Thiru Vi Ka Industrial Estate, Guindy, Chennai 600 032, Tamil Nadu, India | TEXT | ISSUE | 3 | 0.98 | Registered and Corporate Office: SKCL Central Square 1, South and North Wing, 7th Floor, Unit # C28 - C35, CIPET Road, Thiru Vi Ka Industrial Estate, Guindy, Ch |
| promoters | NO_IDENTIFIABLE_PROMOTER | TEXT | ISSUE | 1 | 0.98 | OUR COMPANY IS A PROFESSIONALLY MANAGED COMPANY AND DOES NOT HAVE AN IDENTIFIABLE PROMOTER |
| incorporation_year | 2015 | TEXT | ISSUE | 3 | 0.98 | was incorporated as ‘Veritas Finance Private Limited’ at Chennai, Tamil Nadu as a private limited company under the Companies Act, 2013, pursuant to a certifica |
| face_value | 10 | INR | ISSUE | 1 | 0.98 | face value of ₹10 each |
| offer_structure | MIXED_FRESH_AND_OFS | TEXT | ISSUE | 3 | 0.98 | RED HERRING PROSPECTUS Dated: December 3, 2026 Please read Section 32 of the Companies Act, 2013 100% Book Built Offer VERITAS FINANCE LIMITED Our Company was i |
| fresh_issue_cr | 900 | INR_CR | ISSUE | 3 | 0.98 | FRESH ISSUE OF UP TO [●] EQUITY SHARES OF FACE VALUE OF ₹ 10 EACH AGGREGATING UP TO ₹ 9,000.00 MILLION |
| ofs_shares | 8078966 | SHARES | ISSUE | 3 | 0.98 | OFFER FOR SALE OF UP TO 8,078,966 EQUITY SHARES |
| brlm_names | ICICI Securities Limited, IIFL Capital Services Limited, JM Financial Limited, SBI Capital Markets Limited | TEXT | ISSUE | 2 | 0.98 | BOOK RUNNING LEAD MANAGERS NAME AND LOGO OF THE BRLMS CONTACT PERSON TELEPHONE AND E-MAIL ICICI Securities Limited Ramesh Vaswana / Shri Subramanyam Tel: +91 22 |
| registrar_name | KFin Technologies Limited | TEXT | ISSUE | 2 | 0.98 | KFin Technologies Limited |
| anchor_date | 2026-12-08 | DATE | ISSUE | 3 | 0.98 | ANCHOR INVESTOR BIDDING DATE Tuesday, December 8, 2026 |
| issue_open_date | 2026-12-09 | DATE | ISSUE | 3 | 0.98 | BID/ OFFER OPENS ON Wednesday, December 9, 2026 |
| issue_close_date | 2026-12-11 | DATE | ISSUE | 3 | 0.98 | BID/ OFFER CLOSES ON Friday, December 11, 2026 |
| objects_of_issue | Our Company will not receive any proceeds from the Offer for Sale and the proceeds received from the Offer for Sale will not form part of the Net Proceeds. The Offer comprises a fresh issue of up to [●] Equity Shares of face value of ₹10 each aggregating up to ₹ 9,000.00 million and an offer for sale of up to 8,078,966 Equity Shares of face value of ₹10 each aggregating up to ₹ [●] million. For further details, see “The Offer” beginning on page 69. | TEXT | ISSUE | 131 | 0.98 | The Offer comprises a fresh issue of up to [●] Equity Shares of face value of ₹10 each aggregating up to ₹ 9,000.00 million and an offer for sale of up to 8,078 |
| net_worth_fy26 | 3126.878 | INR_CR | FY26 | 77 | 0.98 | Total equity 33,367.08 29,211.49 31,268.78 27,831.75 23,295.54 |
| revenue_stub | 1093.93 | INR_CR | H1FY27 | 78 | 0.98 | Total revenue from operations 10,939.30 8,687.99 18,442.11 15,506.79 11,112.03 |
| revenue_h1fy26 | 868.799 | INR_CR | H1FY26 | 78 | 0.98 | Total revenue from operations 10,939.30 8,687.99 18,442.11 15,506.79 11,112.03 |
| revenue_fy26 | 1844.211 | INR_CR | FY26 | 78 | 0.98 | Total revenue from operations 10,939.30 8,687.99 18,442.11 15,506.79 11,112.03 |
| revenue_fy25 | 1550.679 | INR_CR | FY25 | 78 | 0.98 | Total revenue from operations 10,939.30 8,687.99 18,442.11 15,506.79 11,112.03 |
| revenue_fy24 | 1111.203 | INR_CR | FY24 | 78 | 0.98 | Total revenue from operations 10,939.30 8,687.99 18,442.11 15,506.79 11,112.03 |
| pat_stub | 209.181 | INR_CR | H1FY27 | 78 | 0.98 | Profit for the period/year 2,091.81 1,293.05 3,303.95 2,951.12 2,450.52 |
| pat_h1fy26 | 129.305 | INR_CR | H1FY26 | 78 | 0.98 | Profit for the period/year 2,091.81 1,293.05 3,303.95 2,951.12 2,450.52 |
| pat_fy26 | 330.395 | INR_CR | FY26 | 78 | 0.98 | Profit for the period/year 2,091.81 1,293.05 3,303.95 2,951.12 2,450.52 |
| pat_fy25 | 295.112 | INR_CR | FY25 | 78 | 0.98 | Profit for the period/year 2,091.81 1,293.05 3,303.95 2,951.12 2,450.52 |
| pat_fy24 | 245.052 | INR_CR | FY24 | 78 | 0.98 | Profit for the period/year 2,091.81 1,293.05 3,303.95 2,951.12 2,450.52 |
| cash_equivalents_fy26 | 819.303 | INR_CR | FY26 | 80 | 0.98 | Cash and cash equivalents at the end of the period/year 9,526.26 8,909.51 8,193.03 5,382.19 4,774.49 |
| business_overview | Established in 2015, we are a non-deposit taking non-banking financial company (“NBFC”) registered with the Reserve Bank of India (“RBI”), and under the scale-based regulations of the RBI, are classified as an ‘NBFC-Middle Layer’. As a diversified, retail-focused NBFC, we primarily provide small business loans to micro, small and medium enterprises (“MSMEs”) and self￾employed individuals, and over the years, have expanded our business to include home loans and used commercial vehicle loans. As of September 30, 2... | TEXT | ISSUE | 210 | 0.98 | Established in 2015, we are a non-deposit taking non-banking financial company (“NBFC”) registered with the Reserve Bank of India (“RBI”), and under the scale-b |
| top_risks | 1. Our business involves exposure to high credit risk, first-time borrowers in under-served households and businesses in India (with such loans constituting 19.35% of our Loans (AUM) as of September 30, 2026). | TEXT | ISSUE | 27 | 0.98 | 22 SECTION II – RISK FACTORS An investment in the Equity Shares involves a high degree of risk. Prospective investors should carefully consider all the informat |

Core fields absent from extraction: fresh_issue_shares, total_offer_shares, ebitda_fy26

Engine: {"api": "compute_metrics", "calculation_exceptions": 1, "crashed": false, "extracted_offer_structure": "MIXED_FRESH_AND_OFS", "metrics": 38, "reconciliation_exceptions": 0, "smoke_test_offer_structure": "MIXED_FRESH_AND_OFS"}

Traceability measures excerpt grounding, not semantic accuracy.
Missing-input engine exceptions are expected, not crashes.
