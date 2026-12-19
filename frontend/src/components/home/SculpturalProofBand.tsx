"use client";

import { motion } from "motion/react";

const HERO_METRICS = [
  {
    figure: "35/35",
    label: "Tonbo reference case",
    scope: "13/13 metrics · 112/112 source links · 89.5% est. time saved",
  },
  {
    figure: "560",
    label: "Live Excel formulas",
    scope: "0 LibreOffice recalc errors · 10/10 Decimal oracle match",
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
    body: "35/35 public-gold fields, 13/13 calculated metrics, 112/112 clickable source links, 560 live formulas (0 LibreOffice errors), and 89.5% estimated analyst time reduction.",
  },
  {
    title: "11-RHP corpus and 6-holdout gold",
    body: "5,610 pages parsed with 0 crashes and 0 red flags. On 6 holdout RHPs (44 labels): 39/39 emitted precision and 39/44 exact with 5 abstentions (FY YYYY-YY refinement used holdout feedback).",
  },
  {
    title: "Zero-AGPL engineering bar",
    body: "Built on pypdfium2, pdfplumber, RapidOCR, openpyxl, and headless LibreOffice across 275 pytest tests and 5/5 GitHub Actions Ubuntu CI gates.",
  },
];

export default function SculpturalProofBand() {
  return (
    <section
      id="benchmarks"
      aria-labelledby="benchmarks-heading"
      className="scroll-mt-24 bg-[#F7F6F2] py-20 text-[#15121C] lg:py-28"
    >
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.15 }}
          transition={{ duration: 0.55, ease: [0.16, 1, 0.3, 1] }}
          className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end"
        >
          <div>
            <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-[#C2531A]">
              Verified Benchmarks
            </p>
            <h2
              id="benchmarks-heading"
              className="mt-3 font-serif-display text-3xl font-semibold tracking-[-0.03em] text-[#15121C] sm:text-4xl lg:text-5xl"
            >
              Measured on public SEBI filings.
            </h2>
          </div>
          <p className="max-w-xs font-mono text-[11px] text-[#5A5566]">
            Scoped strictly to public reference and holdout datasets. No private bank figures shown.
          </p>
        </motion.div>

        {/* Phenomenon-style 1px orthogonal hairline matrix */}
        <div className="mt-12 grid grid-cols-1 border-y border-[#D9D3C7] sm:grid-cols-2 lg:grid-cols-4">
          {HERO_METRICS.map((item, idx) => (
            <motion.div
              key={item.figure}
              initial={{ opacity: 0, y: 16 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.15 }}
              transition={{ duration: 0.5, delay: idx * 0.05, ease: [0.16, 1, 0.3, 1] }}
              className={`flex flex-col justify-between px-1 py-8 sm:px-6 ${
                idx > 0 ? "border-t border-[#D9D3C7] sm:border-t-0" : ""
              } ${idx % 2 === 1 ? "sm:border-l sm:border-[#D9D3C7]" : ""} ${
                idx >= 2 ? "lg:border-l lg:border-[#D9D3C7] sm:border-t lg:border-t-0" : ""
              }`}
            >
              <p className="font-serif-display text-5xl font-semibold tabular-nums tracking-[-0.03em] text-[#15121C] xl:text-6xl">
                {item.figure}
              </p>
              <div className="mt-5">
                <p className="text-sm font-semibold text-[#15121C]">{item.label}</p>
                <p className="mt-1 font-mono text-[11px] leading-relaxed text-[#5A5566]">
                  {item.scope}
                </p>
              </div>
            </motion.div>
          ))}
        </div>

        {/* Scoped honesty ledger */}
        <div className="mt-0 grid grid-cols-1 border-b border-[#D9D3C7] md:grid-cols-3">
          {LEDGER_COLUMNS.map((col, idx) => (
            <div
              key={col.title}
              className={`py-7 md:px-6 ${
                idx > 0 ? "border-t border-[#D9D3C7] md:border-l md:border-t-0" : "md:pl-1"
              } ${idx === 2 ? "md:pr-1" : ""}`}
            >
              <h3 className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-[#3B185F]">
                {col.title}
              </h3>
              <p className="mt-2.5 text-sm leading-relaxed text-[#474152]">{col.body}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
