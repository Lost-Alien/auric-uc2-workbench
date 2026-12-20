const HERO_METRICS = [
  {
    figure: "35/35",
    label: "Tonbo reference case",
    scope: "13/13 metrics · 112/112 source links · 89.5% est. time saved",
  },
  {
    figure: "560",
    label: "Live Excel formulas",
    scope: "0 LibreOffice errors · 10/10 Decimal oracle match",
  },
  {
    figure: "627/627",
    label: "Strict citation traces",
    scope: "11-RHP public SEBI corpus · 5,610 pages · 0 crashes",
  },
  {
    figure: "275",
    label: "Automated tests",
    scope: "5/5 Ubuntu CI gates green · Zero-AGPL core stack",
  },
];

const LEDGER_COLUMNS = [
  {
    title: "Tonbo reference case",
    body: "35/35 public-gold fields, 13/13 gold metrics, 112/112 source links, and 560 live Excel formulas (0 LibreOffice errors, 10/10 Decimal oracle match). Estimated 89.5% time reduction: 8.101s cached ingest + 3.745s export + est. 25.0m human review vs assumed 240.0m baseline (cold ingest: 78.828s).",
  },
  {
    title: "11-RHP public SEBI corpus",
    body: "5,610 pages parsed with 0 crashes, 0 red flags, and 627/627 strict source citation traces across real filings. Restricted bank documents stay on local-only processing routes.",
  },
  {
    title: "6-holdout gold benchmark",
    body: "Across 44 primary-source PDF labels: 39/39 (100.00%) emitted precision, 39/44 (88.64%) exact accuracy, 5 explicit abstentions, and 0 sign, scale, value, or period errors. The FY YYYY-YY fix used holdout feedback (pre-fix: 36/44).",
  },
  {
    title: "Zero-AGPL engineering bar",
    body: "Built on pypdfium2, pdfplumber, RapidOCR, openpyxl, and headless LibreOffice. Verified across 275 automated tests and 5/5 GitHub Actions Ubuntu CI gates.",
  },
];

export default function SculpturalProofBand() {
  return (
    <section
      id="benchmarks"
      aria-labelledby="benchmarks-heading"
      className="relative scroll-mt-24 overflow-x-clip bg-[#F7F6F2] py-20 text-[#15121C] lg:py-24"
    >
      <div
        aria-hidden="true"
        className="auric-ivory-ambient pointer-events-none absolute inset-0"
      />
      <div className="relative mx-auto max-w-6xl px-5 sm:px-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <h2
            id="benchmarks-heading"
            className="font-serif-display text-balance text-3xl font-semibold tracking-[-0.03em] text-[#15121C] sm:text-4xl lg:text-5xl"
          >
            Measured on public SEBI filings.
          </h2>
          <p className="max-w-xs text-xs leading-relaxed text-[#5A5566]">
            Public reference and holdout corpora only. No private bank baselines shown.
          </p>
        </div>

        {/* Frosted ceramic hairline matrix with lining numerals */}
        <div className="auric-glass-light mt-10 overflow-hidden rounded-3xl">
          <div className="grid grid-cols-1 border-b border-[#D9D3C7]/80 sm:grid-cols-2 lg:grid-cols-4">
            {HERO_METRICS.map((item, idx) => (
              <div
                key={item.figure}
                className={`flex flex-col justify-between px-6 py-8 ${
                  idx > 0 ? "border-t border-[#D9D3C7]/80 sm:border-t-0" : ""
                } ${idx % 2 === 1 ? "sm:border-l sm:border-[#D9D3C7]/80" : ""} ${
                  idx >= 2 ? "sm:border-t lg:border-l lg:border-t-0 lg:border-[#D9D3C7]/80" : ""
                }`}
              >
                <p className="font-serif-display tabular-nums text-5xl font-semibold leading-none tracking-[-0.03em] text-[#15121C] xl:text-6xl">
                  {item.figure}
                </p>
                <div className="mt-5">
                  <p className="text-sm font-semibold text-[#15121C]">{item.label}</p>
                  <p className="mt-1 font-mono text-[11px] leading-relaxed text-[#5A5566]">
                    {item.scope}
                  </p>
                </div>
              </div>
            ))}
          </div>

          {/* Scoped methodology ledger (2x2 on laptop/desktop for readable measure) */}
          <div className="grid grid-cols-1 md:grid-cols-2">
            {LEDGER_COLUMNS.map((col, idx) => (
              <div
                key={col.title}
                className={`px-6 py-7 ${
                  idx > 0 ? "border-t border-[#D9D3C7]/80" : ""
                } ${idx === 1 ? "md:border-l md:border-t-0" : ""} ${
                  idx === 3 ? "md:border-l" : ""
                }`}
              >
                <h3 className="text-xs font-semibold text-[#3B185F]">{col.title}</h3>
                <p className="mt-2 max-w-[60ch] text-sm leading-relaxed text-[#474152]">
                  {col.body}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
