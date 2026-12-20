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
    badge: "Advisory only",
    summary: "Suggests structured extractions and grounded IC prose bound to verified fact IDs.",
    activeNodes: [0, 1],
    guard: "Zero writes to policy verdicts or bid caps",
  },
  decimal: {
    label: "Decimal Engine",
    badge: "0 LLM imports",
    summary: "Runs unrounded Python Decimal math, unit conversions, and compliance rules.",
    activeNodes: [2, 3],
    guard: "AST-verified offline in CI on every commit",
  },
  human: {
    label: "Human Governance",
    badge: "8 ABORT triggers",
    summary: "REVIEWER resolves conflicts, logs rationale, and owns every approval decision.",
    activeNodes: [4],
    guard: "Append-only SQLite revisions preserve history",
  },
};

const FLOW_NODES = [
  { id: "rhp", label: "RHP", sub: "T1 filing" },
  { id: "crop", label: "300-DPI Crop", sub: "bbox + SHA" },
  { id: "decimal", label: "Decimal", sub: "0 LLM" },
  { id: "policy", label: "Policy", sub: "Sec vi / vii" },
  { id: "gate", label: "Human Gate", sub: "REVIEWER" },
];

// Public illustrative baseline from config/local_baselines.example.yaml: Net Worth Rs. 19,500 Cr
const TRACK_DATA: Record<
  TrackKey,
  {
    label: string;
    subtitle: string;
    bars: {
      label: string;
      value: string;
      scale: number;
      tone: "emerald" | "plum" | "amber";
    }[];
  }
> = {
  mainboard: {
    label: "Mainboard · 14 rules",
    subtitle: "Sec. vi · Illustrative public ₹19,500 Cr net worth baseline",
    bars: [
      { label: "Total Mainboard limit (15% NW)", value: "₹2,925.00 Cr", scale: 1, tone: "plum" },
      { label: "Single-IPO limit (10% NW)", value: "₹1,950.00 Cr", scale: 0.67, tone: "plum" },
      { label: "Bank holding limit (< 1.00%)", value: "0.5935%", scale: 0.59, tone: "emerald" },
      { label: "Market cap floor (>= ₹2,000 Cr)", value: "₹4,009.75 Cr", scale: 0.92, tone: "emerald" },
    ],
  },
  sme: {
    label: "SME · 6 rules",
    subtitle: "Sec. vii · Illustrative public ₹19,500 Cr net worth baseline",
    bars: [
      { label: "Total SME limit (1.5% NW)", value: "₹292.50 Cr", scale: 0.85, tone: "amber" },
      { label: "Post-issue stake (< 5.00%)", value: "2.40%", scale: 0.48, tone: "emerald" },
      { label: "SME free float (>= 20.0%)", value: "26.50%", scale: 0.72, tone: "emerald" },
      { label: "Deterministic SME rules", value: "6 / 6 active", scale: 1, tone: "plum" },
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
    ext: "Exceptions.csv",
    title: "Open exception register",
    detail: "Lists conflicts, missing mandatory fields, and unresolved clause flags.",
  },
  json: {
    ext: "AuditTrail.json",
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
    width: number;
    height: number;
    source: string;
    token: string;
    quality: string;
    status: string;
    confScale: number;
  }
> = {
  en: {
    langLabel: "EN",
    imgSrc: "/screenshots/tonbo_price_band_crop.png",
    imgAlt: "300-DPI public NSE filing crop showing Rs. 665 to Rs. 700 price range",
    width: 825,
    height: 160,
    source: "NSE Security Parameters · p. 1",
    token: "Rs. 665 to Rs. 700",
    quality: "83.85 / 100",
    status: "Verified · pdfplumber",
    confScale: 0.84,
  },
  hi: {
    langLabel: "HI",
    imgSrc: "/screenshots/tonbo_jansatta_cap_crop.png",
    imgAlt: "300-DPI public Jansatta price band crop showing At Cap Price of Rs. 700.00 per Equity Share",
    width: 529,
    height: 230,
    source: "TIIL_Price_Band_Ad_Jansatta · p. 1",
    token: "At Cap Price of ₹700.00",
    quality: "0.954 conf",
    status: "Verified · RapidOCR",
    confScale: 0.954,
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
      className="relative scroll-mt-24 overflow-x-clip bg-[#F7F6F2] py-20 text-[#15121C] lg:py-24"
    >
      <div
        aria-hidden="true"
        className="auric-ivory-ambient pointer-events-none absolute inset-0"
      />
      <div className="relative mx-auto max-w-6xl px-5 sm:px-8">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.15 }}
          transition={{ duration: 0.5, ease: [0.23, 1, 0.32, 1] }}
          className="max-w-3xl"
        >
          <h2
            id="architecture-heading"
            className="font-serif-display text-balance text-3xl font-semibold tracking-[-0.03em] text-[#15121C] sm:text-4xl lg:text-5xl"
          >
            Three architectural planes between filings and bid sizing.
          </h2>
        </motion.div>

        <div className="mt-10 grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* Tile 1 (Wide Obsidian Glass): Interactive 3-Plane Trust Architecture */}
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.1 }}
            transition={{ duration: 0.5, ease: [0.23, 1, 0.32, 1] }}
            className="relative flex flex-col justify-between overflow-hidden rounded-3xl bg-[#0D0816] p-6 text-white shadow-[0_24px_66px_rgba(13,8,22,0.24)] lg:col-span-7 lg:p-7"
          >
            <div
              aria-hidden="true"
              className="auric-obsidian-ambient pointer-events-none absolute inset-0 opacity-90"
            />
            <div className="auric-glass-dark pointer-events-none absolute inset-0 rounded-3xl" />
            <div className="relative z-10">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className="inline-flex items-center gap-2 text-xs font-medium text-[#F2B58F]">
                  <Layers className="h-3.5 w-3.5" aria-hidden="true" />
                  3-plane separation
                </span>
                <span className="rounded-full border border-white/14 bg-white/[0.06] px-2.5 py-0.5 font-mono text-[10px] text-white/85">
                  {activePlane.badge}
                </span>
              </div>

              {/* Segmented layoutId switcher */}
              <div
                role="tablist"
                aria-label="Trust architecture planes"
                className="auric-glass-inset mt-5 inline-flex flex-wrap gap-1 rounded-2xl p-1 sm:rounded-full"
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
                      className={`auric-press relative min-h-9 rounded-xl px-3.5 py-1.5 font-mono text-[11px] font-medium transition-colors sm:rounded-full ${
                        active ? "text-[#0B0712]" : "text-white/70 hover:text-white"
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
                  initial={{ opacity: 0, y: 5, filter: "blur(2px)" }}
                  animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                  exit={{ opacity: 0, y: -5, filter: "blur(2px)" }}
                  transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
                  className="mt-5 max-w-[54ch] text-sm leading-relaxed text-white/78"
                >
                  {activePlane.summary}
                </motion.p>
              </AnimatePresence>
            </div>

            {/* Opaque-node SVG signal-pulse flow diagram */}
            <div className="auric-glass-inset relative z-10 mt-7 rounded-2xl p-4 sm:p-5">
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
                    stroke="rgba(242,181,143,0.48)"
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
                          ? "rgba(242, 181, 143, 0.85)"
                          : "rgba(255, 255, 255, 0.14)",
                        backgroundColor: isActive ? "#2D1821" : "#0F091A",
                      }}
                      transition={{ duration: 0.24, ease: [0.23, 1, 0.32, 1] }}
                      className={`relative z-10 rounded-xl border px-2.5 py-3 text-center ${
                        idx === FLOW_NODES.length - 1 ? "col-span-2 sm:col-span-1" : ""
                      }`}
                    >
                      <p
                        className={`font-mono text-[11px] font-semibold ${
                          isActive ? "text-amber-100" : "text-white/80"
                        }`}
                      >
                        {node.label}
                      </p>
                      <p className="mt-0.5 font-mono text-[9px] text-white/55">{node.sub}</p>
                    </motion.div>
                  );
                })}
              </div>

              <div className="mt-4 flex flex-col gap-1 border-t border-white/10 pt-3 font-mono text-[10px] text-white/60 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
                <span>Enforcement</span>
                <span className="text-amber-300 sm:text-right">{activePlane.guard}</span>
              </div>
            </div>
          </motion.div>

          {/* Tile 2 (Medium Frosted Ceramic): Bilingual EN + HI 300-DPI Evidence Lens */}
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.1 }}
            transition={{ duration: 0.5, delay: 0.05, ease: [0.23, 1, 0.32, 1] }}
            className="auric-glass-light flex flex-col justify-between rounded-3xl p-6 lg:col-span-5 lg:p-7"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <h3 className="font-serif-display text-2xl font-semibold tracking-[-0.02em] text-[#15121C]">
                  Bilingual EN + HI OCR lens
                </h3>
                <div
                  role="tablist"
                  aria-label="OCR evidence sample language"
                  className="inline-flex shrink-0 rounded-full border border-[#E4E0D8] bg-[#F7F6F2] p-0.5"
                >
                  {(["en", "hi"] as OcrLang[]).map((lang) => (
                    <button
                      key={lang}
                      type="button"
                      role="tab"
                      aria-selected={ocrLang === lang}
                      onClick={() => setOcrLang(lang)}
                      className={`auric-press relative rounded-full px-3 py-1 font-mono text-[10px] font-semibold transition-colors ${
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
                RapidOCR extracts English and Hindi notices and flags scans below 0.75 confidence.
              </p>
            </div>

            <div className="mt-5 space-y-3">
              <div className="auric-doc-loupe h-[96px] rounded-xl p-2">
                <div className="flex h-full w-full items-center justify-center">
                  <AnimatePresence mode="wait">
                    <motion.img
                      key={ocrLang}
                      src={activeOcr.imgSrc}
                      alt={activeOcr.imgAlt}
                      width={activeOcr.width}
                      height={activeOcr.height}
                      loading="lazy"
                      initial={{ opacity: 0, filter: "blur(2px)" }}
                      animate={{ opacity: 1, filter: "blur(0px)" }}
                      exit={{ opacity: 0, filter: "blur(2px)" }}
                      transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
                      className="h-full w-full rounded-md object-contain"
                    />
                  </AnimatePresence>
                </div>
              </div>

              <div className="rounded-xl border border-[#E4E0D8] bg-[#F7F6F2] p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono text-[10px] text-[#5A5566]">
                    {activeOcr.source}
                  </span>
                  <span className="shrink-0 rounded-full bg-emerald-100 px-2 py-0.5 font-mono text-[10px] font-semibold text-[#0D6E4F]">
                    {activeOcr.quality}
                  </span>
                </div>
                <p className="mt-1.5 font-mono text-sm font-semibold tabular-nums text-[#15121C]">
                  {activeOcr.token}
                </p>

                {/* Confidence bar with 0.75 manual-review gate tick */}
                <div className="mt-2.5">
                  <div className="relative h-1.5 w-full rounded-full bg-[#E4E0D8]">
                    <div
                      aria-hidden="true"
                      className="absolute -bottom-1 -top-1 left-3/4 z-10 w-0.5 bg-[#C2531A]"
                    />
                    <motion.div
                      initial={false}
                      animate={{ scaleX: activeOcr.confScale }}
                      transition={{ type: "spring", stiffness: 260, damping: 28 }}
                      className="h-full w-full origin-left rounded-full bg-[#0D6E4F]"
                    />
                  </div>
                  <div className="mt-1.5 flex items-center justify-between font-mono text-[10px] text-[#5A5566]">
                    <span>{activeOcr.status}</span>
                    <span className="text-[#9E4212]">0.75 review gate</span>
                  </div>
                </div>
              </div>
            </div>
          </motion.div>

          {/* Tile 3 (Medium Frosted Ceramic): Mainboard Sec. vi (14) vs SME Sec. vii (6) */}
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.1 }}
            transition={{ duration: 0.5, delay: 0.08, ease: [0.23, 1, 0.32, 1] }}
            className="auric-glass-light flex flex-col justify-between rounded-3xl p-6 lg:col-span-5 lg:p-7"
          >
            <div>
              <h3 className="font-serif-display text-2xl font-semibold tracking-[-0.02em] text-[#15121C]">
                Mainboard and SME policy rails
              </h3>
              <p className="mt-2 text-sm text-[#5A5566]">
                Switch rulesets using the public illustrative ₹19,500 Cr net worth baseline.
              </p>

              <div
                role="tablist"
                aria-label="Policy ruleset track"
                className="mt-4 inline-flex flex-wrap gap-1 rounded-full border border-[#E4E0D8] bg-[#F7F6F2] p-1"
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
                      className={`auric-press relative min-h-8 rounded-full px-3.5 py-1 font-mono text-[11px] font-semibold transition-colors ${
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

            <div className="mt-5 space-y-3.5">
              <p className="font-mono text-[10px] text-[#5A5566]">{activeTrack.subtitle}</p>

              <AnimatePresence mode="wait">
                <motion.div
                  key={track}
                  initial={{ opacity: 0, y: 5 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -5 }}
                  transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
                  className="space-y-3"
                >
                  {activeTrack.bars.map((bar) => (
                    <div key={bar.label}>
                      <div className="flex items-baseline justify-between gap-2">
                        <span className="text-xs font-medium text-[#15121C]">{bar.label}</span>
                        <span className="shrink-0 font-mono text-xs font-semibold tabular-nums text-[#15121C]">
                          {bar.value}
                        </span>
                      </div>
                      <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-[#EFECE5]">
                        <motion.div
                          initial={{ scaleX: 0 }}
                          animate={{ scaleX: bar.scale }}
                          transition={{ duration: 0.45, ease: [0.23, 1, 0.32, 1] }}
                          className={`h-full w-full origin-left rounded-full ${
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

          {/* Tile 4 (Wide Deep Plum-Amber Glass): Dual-Oracle Deliverable Pack with Fanned Sheets */}
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.1 }}
            transition={{ duration: 0.5, delay: 0.12, ease: [0.23, 1, 0.32, 1] }}
            className="relative flex flex-col justify-between overflow-hidden rounded-3xl bg-[#120A22] p-6 text-white shadow-[0_24px_66px_rgba(13,8,22,0.24)] lg:col-span-7 lg:p-7"
          >
            <div
              aria-hidden="true"
              className="auric-obsidian-ambient pointer-events-none absolute inset-0"
            />
            <div className="auric-glass-dark-amber pointer-events-none absolute inset-0 rounded-3xl" />
            <div className="relative z-10 flex flex-col justify-between gap-6 sm:flex-row sm:items-start">
              <div className="max-w-sm">
                <span className="inline-flex items-center gap-2 text-xs font-medium text-[#F2B58F]">
                  <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
                  Dual-oracle deliverable pack
                </span>
                <h3 className="mt-2 font-serif-display text-2xl font-semibold tracking-[-0.02em] text-white sm:text-3xl">
                  Formula-verified exports with page links.
                </h3>
                <p className="mt-2 text-sm text-white/70">
                  Recalculates 560 live Excel formulas with 0 LibreOffice errors and 10/10 Decimal
                  oracle match.
                </p>
              </div>

              {/* Tactile stacked sheet deck with pointer-fine fan-out */}
              <div
                aria-hidden="true"
                className="auric-sheet-stack relative mx-auto h-28 w-44 shrink-0 sm:mx-0"
              >
                <div className="auric-sheet-1 absolute inset-x-3 top-3 h-22 rounded-xl border border-white/14 bg-[#26183D] p-2.5 shadow-xl">
                  <p className="font-mono text-[9px] text-white/60">AuditTrail.json</p>
                  <div className="mt-2 space-y-1.5">
                    <div className="h-1.5 w-4/5 rounded bg-white/15" />
                    <div className="h-1.5 w-3/5 rounded bg-white/10" />
                  </div>
                </div>
                <div className="auric-sheet-2 absolute inset-x-2 top-1.5 h-22 rounded-xl border border-amber-300/25 bg-[#311A33] p-2.5 shadow-xl">
                  <p className="font-mono text-[9px] text-amber-200/85">IC_Note_10sec.docx</p>
                  <div className="mt-2 space-y-1.5">
                    <div className="h-1.5 w-5/6 rounded bg-amber-200/25" />
                    <div className="h-1.5 w-2/3 rounded bg-white/15" />
                  </div>
                </div>
                <div className="auric-sheet-3 absolute inset-x-0 top-0 h-22 rounded-xl border border-emerald-400/35 bg-[#F7F6F2] p-2.5 text-[#0B0712] shadow-2xl">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[9px] font-semibold">IPO_Working.xlsx</span>
                    <span className="rounded bg-[#0D6E4F]/15 px-1 font-mono text-[8px] font-semibold text-[#0D6E4F]">
                      0 ERR
                    </span>
                  </div>
                  <p className="mt-2 font-serif-display text-2xl font-semibold tabular-nums leading-none text-[#0B0712]">
                    560
                  </p>
                  <p className="mt-0.5 font-mono text-[8px] text-[#5A5566]">live formulas</p>
                </div>
              </div>
            </div>

            <div className="relative z-10 mt-6">
              <div
                role="tablist"
                aria-label="Export deliverable formats"
                className="flex flex-wrap gap-2"
              >
                {(Object.keys(EXPORT_FORMATS) as ExportKey[]).map((key) => {
                  const active = exportFmt === key;
                  return (
                    <button
                      key={key}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      onClick={() => setExportFmt(key)}
                      className={`auric-press relative min-h-9 rounded-xl border px-3 py-1.5 font-mono text-[11px] font-semibold transition-colors ${
                        active
                          ? "border-amber-300/60 text-[#0B0712]"
                          : "border-white/14 bg-white/[0.04] text-white/75 hover:text-white"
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
                  initial={{ opacity: 0, y: 5, filter: "blur(2px)" }}
                  animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                  exit={{ opacity: 0, y: -5, filter: "blur(2px)" }}
                  transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
                  className="auric-glass-inset mt-4 flex flex-col justify-between gap-2 rounded-2xl px-4 py-3.5 sm:flex-row sm:items-center"
                >
                  <div>
                    <p className="font-mono text-xs font-semibold text-white">
                      {activeExport.ext} · {activeExport.title}
                    </p>
                    <p className="mt-0.5 text-xs text-white/65">{activeExport.detail}</p>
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
