"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Binary, FileSpreadsheet, Layers, ShieldCheck, Sparkles } from "lucide-react";

type PlaneKey = "ai" | "decimal" | "human";
type TrackKey = "mainboard" | "sme";
type OcrLang = "en" | "hi";
type ExportKey = "xlsx" | "docx" | "pdf" | "csv" | "json";

const PLANES: Record<
  PlaneKey,
  {
    label: string;
    badge: string;
    summary: string;
    activeNodes: number[];
    guard: string;
  }
> = {
  ai: {
    label: "AI Plane",
    badge: "Advisory Only",
    summary: "Suggests structured extractions and grounded IC prose bound to exact fact IDs.",
    activeNodes: [0, 1],
    guard: "Zero writes to policy verdicts or bid caps",
  },
  decimal: {
    label: "Decimal Plane",
    badge: "0 LLM Imports",
    summary: "Runs unrounded Python Decimal math, unit conversions, and compliance rules.",
    activeNodes: [2, 3],
    guard: "AST-verified offline in CI on every commit",
  },
  human: {
    label: "Human Governance",
    badge: "8 ABORT Triggers",
    summary: "REVIEWER resolves conflicts, logs rationale, and owns every approval decision.",
    activeNodes: [4],
    guard: "Append-only SQLite revisions preserve history",
  },
};

const FLOW_NODES = [
  { id: "rhp", label: "RHP", sub: "T1 Filing" },
  { id: "crop", label: "300-DPI Crop", sub: "bbox + SHA" },
  { id: "decimal", label: "Decimal", sub: "0 LLM" },
  { id: "policy", label: "Policy", sub: "Sec vi / vii" },
  { id: "gate", label: "Human Gate", sub: "REVIEWER" },
];

const TRACK_DATA: Record<
  TrackKey,
  {
    label: string;
    subtitle: string;
    bars: { label: string; value: string; limit: string; pct: number; tone: "emerald" | "plum" | "amber" }[];
  }
> = {
  mainboard: {
    label: "Mainboard · 14",
    subtitle: "Sec. vi ruleset · Illustrative public ₹19,500 Cr NW baseline",
    bars: [
      { label: "Single-Issuer Cap (1.5% NW)", value: "₹292.50 Cr", limit: "Ceiling", pct: 76, tone: "plum" },
      { label: "Shareholding Limit (< 1.00%)", value: "0.5935%", limit: "Strict < 1%", pct: 59, tone: "emerald" },
      { label: "Mkt Cap Floor (>= ₹2,000 Cr)", value: "₹4,009.75 Cr", limit: "2.0x Floor", pct: 92, tone: "emerald" },
    ],
  },
  sme: {
    label: "SME · 6",
    subtitle: "Sec. vii ruleset · Dedicated SME per-issue and stake caps",
    bars: [
      { label: "Per-Issue Cap (<= ₹10 Cr)", value: "₹4.80 Cr", limit: "48% used", pct: 48, tone: "plum" },
      { label: "Post-Issue Stake (<= 5.00%)", value: "2.40%", limit: "48% used", pct: 48, tone: "emerald" },
      { label: "Deterministic Rules Active", value: "6 / 6", limit: "0 LLM calls", pct: 100, tone: "amber" },
    ],
  },
};

const EXPORT_FORMATS: Record<ExportKey, { ext: string; title: string; detail: string }> = {
  xlsx: {
    ext: ".xlsx",
    title: "9-tab formula-linked IPO working",
    detail: "560 live Excel formulas, source-linked cells, 0 LibreOffice errors.",
  },
  docx: {
    ext: ".docx",
    title: "10-section draft IC note",
    detail: "Tags every claim as [EXTRACTED], [CALCULATED], or [AI NARRATIVE].",
  },
  pdf: {
    ext: ".pdf",
    title: "1-page IC brief plus full pack",
    detail: "Decision state, blockers, and weakest inputs placed first for committee review.",
  },
  csv: {
    ext: ".csv",
    title: "Open exception register",
    detail: "Lists conflicts, missing mandatory fields, and unresolved clause flags.",
  },
  json: {
    ext: ".json",
    title: "Immutable audit ledger",
    detail: "Captures who, action, before, after, rationale, source, and revision version.",
  },
};

const OCR_SAMPLES: Record<
  OcrLang,
  {
    langLabel: string;
    imgSrc: string;
    imgAlt: string;
    source: string;
    token: string;
    quality: string;
    status: string;
  }
> = {
  en: {
    langLabel: "EN",
    imgSrc: "/screenshots/tonbo_price_band_crop.png",
    imgAlt: "300-DPI public NSE filing crop showing Rs. 665 to Rs. 700 price range",
    source: "NSE Security Parameters · p. 1",
    token: "Rs. 665 to Rs. 700",
    quality: "83.85 / 100",
    status: "Verified · pdfplumber",
  },
  hi: {
    langLabel: "HI",
    imgSrc: "/screenshots/tonbo_jansatta_cap_crop.png",
    imgAlt: "300-DPI public Jansatta price band crop showing At Cap Price of Rs. 700.00 per Equity Share",
    source: "TIIL_Price_Band_Ad_Jansatta · p. 1",
    token: "At Cap Price of ₹700.00",
    quality: "0.954 conf",
    status: "Verified · RapidOCR (flags < 0.75)",
  },
};

export default function AsymmetricBentoShowcase() {
  const [plane, setPlane] = useState<PlaneKey>("decimal");
  const [track, setTrack] = useState<TrackKey>("mainboard");
  const [ocrLang, setOcrLang] = useState<OcrLang>("en");
  const [exportFmt, setExportFmt] = useState<ExportKey>("xlsx");

  const activePlane = PLANES[plane];
  const activeTrack = TRACK_DATA[track];
  const activeOcr = OCR_SAMPLES[ocrLang];
  const activeExport = EXPORT_FORMATS[exportFmt];

  return (
    <section
      id="architecture"
      aria-labelledby="architecture-heading"
      className="scroll-mt-24 bg-[#F7F6F2] py-20 text-[#15121C] lg:py-28"
    >
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.15 }}
          transition={{ duration: 0.55, ease: [0.16, 1, 0.3, 1] }}
          className="max-w-2xl"
        >
          <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-[#3B185F]">
            Architecture
          </p>
          <h2
            id="architecture-heading"
            className="mt-3 font-serif-display text-3xl font-semibold tracking-[-0.03em] text-[#15121C] sm:text-4xl lg:text-5xl"
          >
            Three strict planes. Zero silent overrides.
          </h2>
        </motion.div>

        <div className="mt-10 grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* Tile 1 (Wide Obsidian): Interactive 3-Plane Trust Architecture */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.1 }}
            transition={{ duration: 0.55, ease: [0.16, 1, 0.3, 1] }}
            className="flex flex-col justify-between rounded-3xl border border-white/10 bg-[#0D0816] p-6 text-white shadow-[0_22px_60px_rgba(13,8,22,0.18)] lg:col-span-7 lg:p-7"
          >
            <div>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className="inline-flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.16em] text-[#F2B58F]">
                  <Layers className="h-3.5 w-3.5" aria-hidden="true" />
                  3-Plane Separation
                </span>
                <span className="rounded-full border border-white/14 bg-white/[0.06] px-2.5 py-0.5 font-mono text-[10px] text-white/80">
                  {activePlane.badge}
                </span>
              </div>

              {/* Segmented layoutId switcher */}
              <div
                role="tablist"
                aria-label="Trust architecture planes"
                className="mt-5 inline-flex flex-wrap gap-1 rounded-2xl border border-white/12 bg-white/[0.04] p-1 sm:rounded-full"
              >
                {(Object.keys(PLANES) as PlaneKey[]).map((key) => {
                  const active = plane === key;
                  return (
                    <button
                      key={key}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      onClick={() => setPlane(key)}
                      className={`relative rounded-xl px-3.5 py-1.5 font-mono text-[11px] font-medium transition-colors sm:rounded-full ${
                        active ? "text-[#0D0816]" : "text-white/65 hover:text-white"
                      }`}
                    >
                      {active ? (
                        <motion.span
                          layoutId="planeTabPill"
                          transition={{ type: "spring", stiffness: 380, damping: 32 }}
                          className="absolute inset-0 rounded-xl bg-[#F7F6F2] sm:rounded-full"
                        />
                      ) : null}
                      <span className="relative z-10 flex items-center gap-1.5">
                        {key === "ai" ? (
                          <Sparkles className="h-3 w-3" aria-hidden="true" />
                        ) : key === "decimal" ? (
                          <Binary className="h-3 w-3" aria-hidden="true" />
                        ) : (
                          <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                        )}
                        {PLANES[key].label}
                      </span>
                    </button>
                  );
                })}
              </div>

              <AnimatePresence mode="wait">
                <motion.p
                  key={plane}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.2 }}
                  className="mt-5 max-w-xl text-sm leading-relaxed text-white/75"
                >
                  {activePlane.summary}
                </motion.p>
              </AnimatePresence>
            </div>

            {/* Animated SVG signal-pulse flow diagram */}
            <div className="mt-7 rounded-2xl border border-white/10 bg-[#150E22] p-4 sm:p-5">
              <div className="relative grid grid-cols-2 gap-2.5 sm:grid-cols-5 sm:gap-2">
                <svg
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-x-6 top-1/2 hidden h-1 w-[calc(100%-3rem)] -translate-y-1/2 sm:block"
                  viewBox="0 0 400 4"
                  preserveAspectRatio="none"
                >
                  <line
                    x1="0"
                    y1="2"
                    x2="400"
                    y2="2"
                    stroke="rgba(242,181,143,0.45)"
                    strokeWidth="2"
                    className="auric-flow-dash"
                  />
                </svg>

                {FLOW_NODES.map((node, idx) => {
                  const isActive = activePlane.activeNodes.includes(idx);
                  return (
                    <motion.div
                      key={node.id}
                      animate={{
                        borderColor: isActive
                          ? "rgba(242, 181, 143, 0.8)"
                          : "rgba(255, 255, 255, 0.14)",
                        backgroundColor: isActive ? "#2D1821" : "#0F091A",
                      }}
                      transition={{ duration: 0.28 }}
                      className={`relative z-10 rounded-xl border px-2.5 py-3 text-center ${
                        idx === FLOW_NODES.length - 1 ? "col-span-2 sm:col-span-1" : ""
                      }`}
                    >
                      <p
                        className={`font-mono text-[11px] font-semibold ${
                          isActive ? "text-amber-100" : "text-white/75"
                        }`}
                      >
                        {node.label}
                      </p>
                      <p className="mt-0.5 font-mono text-[9px] text-white/50">{node.sub}</p>
                    </motion.div>
                  );
                })}
              </div>

              <div className="mt-4 flex flex-col gap-1 border-t border-white/10 pt-3 font-mono text-[10px] text-white/55 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
                <span>Enforcement</span>
                <span className="text-amber-300/90 sm:text-right">{activePlane.guard}</span>
              </div>
            </div>
          </motion.div>

          {/* Tile 2 (Medium Ceramic): Bilingual EN + HI OCR Lens */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.1 }}
            transition={{ duration: 0.55, delay: 0.06, ease: [0.16, 1, 0.3, 1] }}
            className="flex flex-col justify-between rounded-3xl border border-[#E4E0D8] bg-white p-6 shadow-[0_14px_40px_rgba(21,18,28,0.05)] lg:col-span-5 lg:p-7"
          >
            <div>
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-serif-display text-2xl font-semibold tracking-[-0.02em] text-[#15121C]">
                  Bilingual EN + HI OCR lens.
                </h3>
                <div className="inline-flex rounded-full border border-[#E4E0D8] bg-[#F7F6F2] p-0.5">
                  {(["en", "hi"] as OcrLang[]).map((lang) => (
                    <button
                      key={lang}
                      type="button"
                      onClick={() => setOcrLang(lang)}
                      aria-pressed={ocrLang === lang}
                      className={`relative rounded-full px-2.5 py-1 font-mono text-[10px] font-semibold transition-colors ${
                        ocrLang === lang ? "text-white" : "text-[#5A5566]"
                      }`}
                    >
                      {ocrLang === lang ? (
                        <motion.span
                          layoutId="ocrLangPill"
                          transition={{ type: "spring", stiffness: 380, damping: 32 }}
                          className="absolute inset-0 rounded-full bg-[#3B185F]"
                        />
                      ) : null}
                      <span className="relative z-10">{OCR_SAMPLES[lang].langLabel}</span>
                    </button>
                  ))}
                </div>
              </div>
              <p className="mt-2 text-sm text-[#5A5566]">
                RapidOCR extracts English and Devanagari notices and flags &lt; 0.75 confidence.
              </p>
            </div>

            <div className="mt-6 space-y-3">
              <div className="relative h-[88px] overflow-hidden rounded-xl border border-[#E4E0D8] bg-[#FAF9F6] p-2">
                <AnimatePresence mode="wait">
                  <motion.img
                    key={ocrLang}
                    src={activeOcr.imgSrc}
                    alt={activeOcr.imgAlt}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.2 }}
                    className="h-full w-full rounded-md object-contain"
                  />
                </AnimatePresence>
                <div
                  aria-hidden="true"
                  className="auric-scan-hairline pointer-events-none absolute inset-x-0 top-0"
                />
              </div>

              <AnimatePresence mode="wait">
                <motion.div
                  key={ocrLang}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.2 }}
                  className="rounded-xl border border-[#E4E0D8] bg-[#F7F6F2] p-3.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-mono text-[10px] text-[#5A5566]">
                      {activeOcr.source}
                    </span>
                    <span className="shrink-0 rounded-full bg-emerald-100 px-2 py-0.5 font-mono text-[10px] font-semibold text-[#0D6E4F]">
                      {activeOcr.quality}
                    </span>
                  </div>
                  <p className="mt-1.5 font-mono text-sm font-semibold text-[#15121C]">
                    {activeOcr.token}
                  </p>
                  <p className="mt-1 font-mono text-[10px] text-[#5A5566]">{activeOcr.status}</p>
                </motion.div>
              </AnimatePresence>
            </div>
          </motion.div>

          {/* Tile 3 (Medium Ceramic): Mainboard Sec. vi vs SME Sec. vii */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.1 }}
            transition={{ duration: 0.55, delay: 0.1, ease: [0.16, 1, 0.3, 1] }}
            className="flex flex-col justify-between rounded-3xl border border-[#E4E0D8] bg-white p-6 shadow-[0_14px_40px_rgba(21,18,28,0.05)] lg:col-span-5 lg:p-7"
          >
            <div>
              <h3 className="font-serif-display text-2xl font-semibold tracking-[-0.02em] text-[#15121C]">
                Mainboard and SME policy rails.
              </h3>
              <p className="mt-2 text-sm text-[#5A5566]">
                Switch between Sec. vi (14 rules) and Sec. vii (6 rules) with lot-floored headroom.
              </p>

              <div
                role="tablist"
                aria-label="Policy ruleset track"
                className="mt-5 inline-flex rounded-full border border-[#E4E0D8] bg-[#F7F6F2] p-1"
              >
                {(["mainboard", "sme"] as TrackKey[]).map((key) => {
                  const active = track === key;
                  return (
                    <button
                      key={key}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      onClick={() => setTrack(key)}
                      className={`relative rounded-full px-3.5 py-1.5 font-mono text-[11px] font-semibold transition-colors ${
                        active ? "text-white" : "text-[#5A5566] hover:text-[#15121C]"
                      }`}
                    >
                      {active ? (
                        <motion.span
                          layoutId="trackToggle"
                          transition={{ type: "spring", stiffness: 380, damping: 32 }}
                          className="absolute inset-0 rounded-full bg-[#15121C]"
                        />
                      ) : null}
                      <span className="relative z-10">{TRACK_DATA[key].label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="mt-6 space-y-4">
              <p className="font-mono text-[10px] uppercase tracking-[0.12em] text-[#5A5566]">
                {activeTrack.subtitle}
              </p>

              <AnimatePresence mode="wait">
                <motion.div
                  key={track}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.22 }}
                  className="space-y-3.5"
                >
                  {activeTrack.bars.map((bar) => (
                    <div key={bar.label}>
                      <div className="flex items-baseline justify-between gap-2">
                        <span className="text-xs font-medium text-[#15121C]">{bar.label}</span>
                        <span className="font-mono text-xs font-semibold tabular-nums text-[#15121C]">
                          {bar.value}
                        </span>
                      </div>
                      <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-[#EFECE5]">
                        <motion.div
                          initial={{ width: 0 }}
                          animate={{ width: `${bar.pct}%` }}
                          transition={{ duration: 0.55, ease: [0.16, 1, 0.3, 1] }}
                          className={`h-full rounded-full ${
                            bar.tone === "emerald"
                              ? "bg-[#0D6E4F]"
                              : bar.tone === "amber"
                                ? "bg-[#C2531A]"
                                : "bg-[#3B185F]"
                          }`}
                        />
                      </div>
                    </div>
                  ))}
                </motion.div>
              </AnimatePresence>
            </div>
          </motion.div>

          {/* Tile 4 (Wide Deep Plum-Obsidian): Dual-Oracle Output Pack */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.1 }}
            transition={{ duration: 0.55, delay: 0.14, ease: [0.16, 1, 0.3, 1] }}
            className="flex flex-col justify-between rounded-3xl border border-white/10 bg-[#170E28] p-6 text-white shadow-[0_22px_60px_rgba(13,8,22,0.18)] lg:col-span-7 lg:p-7"
          >
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
              <div>
                <span className="inline-flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.16em] text-[#F2B58F]">
                  <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
                  Dual-Oracle Committee Pack
                </span>
                <h3 className="mt-2 font-serif-display text-2xl font-semibold tracking-[-0.02em] text-white sm:text-3xl">
                  Formula-verified exports with citations.
                </h3>
                <p className="mt-2 text-sm text-white/68">
                  Every export recalculates live formulas and binds each figure to its source page.
                </p>
              </div>

              <div className="shrink-0 rounded-2xl border border-white/12 bg-white/[0.05] px-4 py-3 text-left sm:text-right">
                <p className="font-serif-display text-4xl font-semibold tabular-nums leading-none text-white">
                  560
                </p>
                <p className="mt-1 font-mono text-[10px] text-emerald-300">
                  live formulas · 0 errors
                </p>
              </div>
            </div>

            <div className="mt-7">
              <div className="flex flex-wrap gap-2">
                {(Object.keys(EXPORT_FORMATS) as ExportKey[]).map((key) => {
                  const active = exportFmt === key;
                  return (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setExportFmt(key)}
                      aria-pressed={active}
                      className={`relative rounded-xl border px-3.5 py-2 font-mono text-xs font-semibold transition-colors ${
                        active
                          ? "border-amber-300/60 text-[#0D0816]"
                          : "border-white/12 bg-white/[0.04] text-white/75 hover:text-white"
                      }`}
                    >
                      {active ? (
                        <motion.span
                          layoutId="exportChip"
                          transition={{ type: "spring", stiffness: 380, damping: 32 }}
                          className="absolute inset-0 rounded-xl bg-[#F2B58F]"
                        />
                      ) : null}
                      <span className="relative z-10">{EXPORT_FORMATS[key].ext}</span>
                    </button>
                  );
                })}
              </div>

              <AnimatePresence mode="wait">
                <motion.div
                  key={exportFmt}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.2 }}
                  className="mt-4 flex flex-col justify-between gap-2 rounded-2xl border border-white/10 bg-[#0D0816]/80 px-4 py-3.5 sm:flex-row sm:items-center"
                >
                  <div>
                    <p className="font-mono text-xs font-semibold text-white">
                      {activeExport.ext} · {activeExport.title}
                    </p>
                    <p className="mt-0.5 text-xs text-white/62">{activeExport.detail}</p>
                  </div>
                  <span className="shrink-0 rounded-full border border-emerald-400/25 bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[10px] text-emerald-300">
                    10/10 oracle match
                  </span>
                </motion.div>
              </AnimatePresence>
            </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
