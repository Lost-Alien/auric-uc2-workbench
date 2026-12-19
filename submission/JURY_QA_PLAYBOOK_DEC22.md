# Dec 22 jury Q&A playbook

AURIC | AUreka Hackathon 2026 | Track UC2 | The Orchestrators

Use the three-sentence answers below, then open the cited evidence if challenged. Results are scoped to the supplied benchmarks; avoid claiming bank certification or investment approval. Shared-screen actions use SYNTHETIC DEMO DATA and public example baselines only.

## Twelve anticipated questions

### 1. DCM Head: Why would my analyst use this instead of Excel and a summary

IC Brief shows the review gates and identifies the synthetic Rs 102 / Rs 99 dispute that blocks sizing. A REVIEWER compares the Jansatta excerpt and crop, selects the Rs 99 cap and records a reason. Upper-band market cap moves from Rs 2,040 Cr to Rs 1,980 Cr, the eligibility verdict flips from PASS to FAIL, and the audit preserves v1 alongside v2.

Evidence: deck slide 6; README.md, architectural boundaries; eval/EVALUATION_REPORT.md, 8.9 ms deterministic cascade.

### 2. Credit: Is the 100% extraction claim just one favourable issuer

The 100.0% extraction result applies only to 35/35 public-gold Tonbo fields. Across 11 public RHPs and 5,610 pages, median 18-sentinel coverage is 83.33%, while 6-holdout semantic gold gives 100.00% emitted precision (39/39) and 88.64% exact accuracy (39/44), with 5 explicit missing abstentions. The FY YYYY-YY fix used holdout feedback, moving exact accuracy from 36/44 to 39/44 and emitted precision from 36/39 to 39/39.

Evidence: eval/MULTI_IPO_BENCHMARK_REPORT.md, filing and semantic-gold tables; P13, pre-fix baseline. Six holdouts cover 5 Mainboard and 1 SME RHP with 44 primary-source PDF labels; there is zero issuer-specific branching.

### 3. Engineering: A citation can point to the wrong number; what did you actually test

The 11 filing rows sum to 627/627 strict excerpt and signed numeric token traces, not the packet's provisional 631/631. Those checks establish page evidence, while the separate 44-label semantic audit checks normalized value, sign, unit scale and reporting period. The 39 emitted gold fields have 0 sign, scale, value or wrong-period errors, while the 5 missing fields remain visible for human review.

Evidence: eval/MULTI_IPO_BENCHMARK_REPORT.md, strict-trace definition and holdout gold. Zero red flags means only the 5 defined categories: flat confidence collapse, OFS disclaimer in mixed objects, registered-office contact leak, excerpt mismatch and invalid calendar date.

### 4. Credit: Does Evidence Quality mean a 92% chance the number is correct

No: Evidence Quality is a weighted Decimal score of 6 extraction signals, not a calibrated probability of correctness. Observed scores span 0.49 to 0.9227 with 8 unique values and 0 flat filings, and ambiguous or unverified bindings are capped at 0.49 while OCR-only lines are capped at 0.74. The reviewer inspects the excerpt or crop and uses semantic gold results separately from that score.

Evidence: eval/MULTI_IPO_BENCHMARK_REPORT.md, confidence spread; P13, confidence.py and review caps. The earlier flat default has been replaced.

### 5. Compliance: Which source wins when the RHP and a Hindi notice disagree

No source wins automatically: every material disagreement creates an ExceptionRecord until a reviewer selects evidence and records a rationale. Source hierarchy guides review order; a missing RHP price band stays pending until the statutory advertisement or exchange evidence is supplied, while degraded English or Hindi scans retain crop verification. GMP never drives valuation or compliance, and a missing mandatory value stays null with an exception.

Evidence: README.md, conflict and missing-field rules; eval/EVALUATION_REPORT.md, scan limitations; deck slide 5. Use RHP for appraisal and distinguish DRHP; [SEBI-hosted advertisement example](https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1797222052386.pdf) supports the separate price-band evidence path without asserting universal RHP omission.

### 6. Engineering: How do I know Excel and the language model agree on arithmetic

All financial arithmetic runs in Python decimal.Decimal on unrounded inputs, and the engine excludes LLM and network imports. Tonbo's reported 13/13 gold metrics match, 560 live Excel = formulas recalculate with 0 LibreOffice errors and 10/10 configured cells match the Decimal oracle; this is not a claim that all 560 cells were individually compared to Decimal. The SME workbook independently has 288 live formulas and 0 LibreOffice errors, while the note separates [EXTRACTED], [CALCULATED] and [AI NARRATIVE] content.

Evidence: eval/EVALUATION_REPORT.md; README.md, numerical scorecard and engine-purity-check.

### 7. DCM Head: Does 12/12 policy compliance mean the deal is cleared

It means 12/12 expected clause verdicts matched the gold set, including MANUAL_REVIEW; it does not clear a deal. Coverage spans 14 Mainboard Section vi rules, 6 SME Section vii rules, Section VI Stop-Loss and Section V Delegated Authority, with separate profiles and no invented clause IDs. Missing inputs or uncertain clauses produce MANUAL_REVIEW, stop-loss depends on acquisition price, and the approving human retains authority.

Evidence: README.md, policy scope; eval/EVALUATION_REPORT.md, 12/12 gold verdicts; deck slide 8. Policy profile counts and verdict counts are different denominators.

### 8. DCM Head: Can a bid pass headroom and still be ineligible

Yes: eligibility gates apply before headroom, so the synthetic market-cap breach clamps the ceiling to Rs 0 even when another limit has room. Eligible cases use Decimal and floor to valid lots, keeping strict holding below 1% and separating expected allotment from application amount. We show public example baselines of Rs 20,000 Cr, Rs 19,500 Cr and Rs 900 Cr only, with pre-bid available and post-bid remaining headroom labelled separately.

Evidence: deck slides 6 and 8; README.md, Decimal boundary; P13, public baseline allowlist. Do not derive bank inputs from a displayed headroom result.

### 9. IT Security: Can I deploy this with real bank documents tomorrow

The prototype routes restricted documents locally or through offline_mock, but caller-selected role headers are not production authentication. A bank pilot requires SSO, trusted role assignment, bank security review and approved data routing, retention and key management; the proposed AWS VPC is not a completed deployment. Core dependencies exclude AGPL, while model weights, bundled notices and distribution terms require separate review.

Evidence: README.md, routing, role limitations and license table; deck slides 4 and 12. Local routing alone is not proof of physical air-gap isolation, and public synthetic demos need no confidential pack.

### 10. Compliance: Can an analyst hide a correction or export invented prose

Reviewer edits create a new revision and AuditEvent recording who, action, before, after, reason, source, timestamp and version, while SQLite BEFORE UPDATE and BEFORE DELETE triggers protect original records and history. AUDITOR mutations return HTTP 403, unacknowledged unverified numeric prose blocks Word/PDF export with HTTP 409, and blank rationale returns HTTP 422. A REVIEWER may acknowledge prose with a written reason, creating an immutable PROSE_OVERRIDE_ACKNOWLEDGED event and an exported override callout, so this remains a visible human exception rather than proof that the prose is true.

Evidence: README.md, governance and acknowledgement endpoint. Database triggers operate within the prototype database trust boundary and do not establish protection against a privileged database administrator.

### 11. DCM Head: Have you actually saved a banker 89.5% of their time

The 89.5% is an assumption-based estimate: 8.101s cached rerun plus 3.745s export plus estimated 25.0m human review against an assumed 240.0m manual baseline. Cold ingest is 78.828s and reported separately; the 8.9 ms cascade is deterministic recomputation, not total review or model latency. We need a timed study with bank analysts and representative exception-heavy packs before making a staffing or operating-cost claim.

Evidence: eval/EVALUATION_REPORT.md, productivity methodology; Decimal preflight reproduces the cached-path percentage. No timed banker study is claimed.

### 12. Engineering: What breaks on an unseen filing or if the network fails

The 11-RHP benchmark completed 11/11 without crashes; the separate packet-reported stress set covers 24 unique real filings and 16,209 pages including 15 final-prospectus negative controls, which tests resilience rather than extraction accuracy. P14/P15 reports 275 local pytest tests (271 clean-room CI plus 3 official-pack plus 1 unseen Veritas test), ruff and tsc at 0 errors, a passing production build and 5/5 Ubuntu CI gates green. If live services fail, we explicitly switch to prepared synthetic outputs or a labelled recording, and offline_mock demonstrates fixtures rather than fresh model extraction on an unseen document.

Evidence: eval/MULTI_IPO_BENCHMARK_REPORT.md; P13 verified Dec 17 state; README.md, offline_mock and five CI gates. Negative controls are not additional RHP accuracy results, and corpus scopes must not be added as disjoint counts.

## Seven-minute Teams live demo runbook

Dev presents and operates; Abhay handles ingestion questions, Ayushi governance/exports and Saket numerical and benchmark challenges. Rehearse the handoffs before the call. The nine intervals below total exactly 07:00; stop at each boundary and leave jury Q&A outside that timed slot.

Before screen share, start the full repository's prepared local stack, confirm the UI and API documentation load, and check that the selected bank baselines are the public example values. Use a clean browser window with notifications suppressed, readable zoom and no file explorer, terminal history or private tabs on screen. Confirm BharatOptics is at the seeded pre-correction state using a prepared disposable demo instance, not deletion or overwriting of audit history. Pre-open the NovaPrecision profile, multi-IPO report, approved public Tonbo scorecard and prepared synthetic Excel, Word/PDF and audit outputs. Confirm cached dependencies, LibreOffice and any local model are available before disconnecting from the internet.

| Elapsed | Owner | Live action and exact checkpoint | Spoken point / fallback |
|---|---|---|---|
| 00:00-00:35 | Dev | Select BharatOptics and stop on IC Brief with SYNTHETIC DEMO DATA visible. | Read the blocker, mandatory-field and citation counts, then the human decision request. Declare fixture-backed offline_mock if active. |
| 00:35-01:20 | Dev | Expand Document Vault and Source Evidence rails; select a cited field and show document ID, filename, physical page, section and excerpt/crop. | Evidence is inspectable; no missing price band is guessed. If crop rendering stalls, use the corresponding prepared capture and label it recorded evidence. |
| 01:20-02:00 | Dev; Abhay on call | Open Evidence Quality; explain 6 signals and caps at 0.49 / 0.74. | Score is not correctness probability; missing values remain null. Do not claim a live unseen OCR run from cached data. |
| 02:00-03:10 | Dev | Show BLOCKED PENDING REVIEW in bid sizing. As REVIEWER, open Exceptions, compare source values, read Jansatta_Ad_HI.pdf p. 1 and inspect its excerpt and crop. Select This Source and save with rationale. | Point to the upper-band market-cap change from Rs 2,040 Cr to Rs 1,980 Cr, the PASS to FAIL policy row, the Rs 0 ceiling and NEEDS_RE_REVIEW. If mutation fails, stop retrying and use the prepared v1/v2 recording without editing audit history. |
| 03:10-03:55 | Dev; Ayushi on call | Open version comparison and AuditEvent; show v1 preserved and the reason recorded for v2. | Show Jansatta bound across the active fact, resolution, and audit log (with Financial Express preserved in immutable v1). Both API and UI enforce REVIEWER-only conflict resolution, field overrides, and section sign-off (HTTP 403 for ANALYST and AUDITOR). |
| 03:55-04:45 | Dev; Saket on call | Switch to NovaPrecision, SYNTHETIC DEMO DATA; open policy and light-surface Bid Sizing & CME Headroom. | Show the 6-rule SME profile and lot flooring; compare the 14-rule Mainboard profile. Read pre-bid available and post-bid remaining labels without exposing confidential baselines. |
| 04:45-05:35 | Dev | Generate the v2 synthetic workbook and note. Compare their revised values and policy text with the review screen, then open the workbook Lineage and audit CSV. | The audit, active fact, and workbook Lineage all record the selected Jansatta citation (page, excerpt, and crop). If generation fails, show labelled prepared outputs and distinguish the separate Tonbo oracle. |
| 05:35-06:25 | Dev; Saket on call | Show multi-IPO filing table and semantic-gold aggregate, then supplied CI evidence. | Say 11 RHPs / 5,610 pages, 627/627 strict traces and five abstentions. The FY YYYY-YY fix used holdout feedback (36/44 to 39/44 exact, 39/39 emitted precision after the fix). Then show 275 local tests and 5/5 CI gates. |
| 06:25-07:00 | Dev | Show public scorecard and close on review ownership. | State 89.5% assumption-based saving, separate cold ingest and pilot SSO/security work. End at 07:00: Every investment decision remains human. |

## Offline and failure fallback

Prepare the exact 4-minute recording from HACKEREARTH_PROTOTYPE_COPY.md, a local deck with its unchanged screenshot directory, and the synthetic output files before Dec 22. Test video playback and Teams window sharing locally; do not depend on a cloud video link. A recording and prepared exports are fallback artefacts, not evidence that live ingestion succeeded in the call. Keep the 7-minute clock running through the switch and use the remaining time for the same checkpoints.

For internet loss with Teams still connected, keep the prebuilt localhost stack running; cached data, local models and offline_mock require no external document provider. For an unavailable local model, announce fixture mode and demonstrate deterministic correction, audit and exports. For a crashed stack or blocked export tool, use the prepared recording and outputs with their provenance stated; do not change providers to send restricted files externally. For complete Teams loss, the lead rejoins and uses the prepared local recording if the panel permits; any organiser submission or message remains a separate human action.

The HTML requests Google-hosted fonts, so rehearse offline font fallback and inspect all 12 slides with the final screenshots before the call. This Dell packet lacks the five source PNGs and therefore cannot certify screenshot privacy, refreshed pixels or complete final rendering. Do not expose the HR worksheet or infer confidential bank capital or pipeline figures from a simulator capture.

## Evidence discipline

Use the Dec 17 P13 verified update for current tests, CI, UI, broader stress corpus and pre-fix semantic baseline. Use eval/MULTI_IPO_BENCHMARK_REPORT.md for the 11-RHP filing table and post-fix 44-label gold; use eval/EVALUATION_REPORT.md for Tonbo results and README.md for setup and governance. Older 54-test and 160-test snapshots do not replace the current 220-test count. These are supplied results, not fresh Dell application runs.

Copyright (c) Dev Kumar Sharma. Team The Orchestrators.
