"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { AlertTriangle, CheckCircle2, FileText, Lock, RotateCcw, ShieldAlert } from "lucide-react";

type CascadeStateKey = "fe102" | "ja99" | "dispute";

interface CascadeStateConfig {
  id: CascadeStateKey;
  mcapDisplay: string;
  mcapNumeric: number | null;
  mcapDelta: string;
  verdictLabel: string;
  verdictTone: "pass" | "fail" | "blocked";
  bidCeiling: string;
  bidNote: string;
  revisionLabel: string;
  winningCitation: string;
  winningPage: string;
  winningExcerpt: string;
  icSections: string;
  barPct: number;
}

const STATES: Record<CascadeStateKey, CascadeStateConfig> = {
  fe102: {
    id: "fe102",
    mcapDisplay: "₹2,040.00 Cr",
    mcapNumeric: 2040,
    mcapDelta: "+₹40.00 Cr above floor",
    verdictLabel: "PASS",
    verdictTone: "pass",
    bidCeiling: "₹12.00 Cr",
    bidNote: "Illustrative lot-floored cap",
    revisionLabel: "v1 active",
    winningCitation: "FinancialExpress_Ad_EN.pdf",
    winningPage: "p. 1 · Tier 2",
    winningExcerpt: "Upper Band: Rs. 102 per equity share",
    icSections: "9/9 sections clean",
    barPct: 70,
  },
  ja99: {
    id: "ja99",
    mcapDisplay: "₹1,980.00 Cr",
    mcapNumeric: 1980,
    mcapDelta: "-₹20.00 Cr below floor",
    verdictLabel: "PASS -> FAIL",
    verdictTone: "fail",
    bidCeiling: "₹0 (Blocked)",
    bidNote: "Breaches ₹2,000 Cr floor",
    revisionLabel: "v1 preserved · v2 minted · 8.9 ms",
    winningCitation: "Jansatta_Ad_HI.pdf",
    winningPage: "p. 1 · Tier 2",
    winningExcerpt: "अधिकतम मूल्य: ₹99 प्रति इक्विटी शेयर",
    icSections: "7 flagged / 2 preserved",
    barPct: 40,
  },
  dispute: {
    id: "dispute",
    mcapDisplay: "Blocked",
    mcapNumeric: null,
    mcapDelta: "₹102 vs ₹99 disputed",
    verdictLabel: "BLOCKED",
    verdictTone: "blocked",
    bidCeiling: "₹0 (Blocked)",
    bidNote: "Pending human source choice",
    revisionLabel: "v1 blocked · Open Conflict",
    winningCitation: "No winner selected",
    winningPage: "2 conflicting Tier 2 ads",
    winningExcerpt: "Sizing halts until REVIEWER binds one verified source.",
    icSections: "Sizing locked · human review required",
    barPct: 50,
  },
};

export default function InteractiveCascadeStudio() {
  const [mode, setMode] = useState<CascadeStateKey>("fe102");
  const current = STATES[mode];

  return (
    <section
      id="cascade"
      aria-labelledby="cascade-heading"
      className="scroll-mt-24 border-b border-[#E4E0D8] bg-[#F7F6F2] py-20 text-[#15121C] lg:py-28"
    >
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
          <div className="max-w-2xl">
            <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-[#C2531A]">
              Interactive Cascade · Synthetic Demo Data · BharatOptics
            </p>
            <h2
              id="cascade-heading"
              className="mt-3 font-serif-display text-3xl font-semibold tracking-[-0.03em] text-[#15121C] sm:text-4xl lg:text-5xl"
            >
              One disputed rupee flips the bid ceiling.
            </h2>
            <p className="mt-3 text-base leading-relaxed text-[#5A5566]">
              Select the Hindi newspaper notice to watch AURIC recalculate market cap, fail the
              ₹2,000 Cr floor, and mint revision v2.
            </p>
          </div>
          <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-[#D9D3C7] bg-white px-3.5 py-1.5 font-mono text-[11px] font-medium text-[#3B185F]">
            <Lock className="h-3 w-3" aria-hidden="true" />
            REVIEWER role required
          </span>
        </div>

        <div className="mt-10 grid grid-cols-1 items-stretch gap-6 lg:grid-cols-12 lg:gap-7">
          {/* Left pane: Competing sources */}
          <div className="flex flex-col justify-between rounded-3xl border border-[#E4E0D8] bg-white p-6 shadow-[0_18px_50px_rgba(21,18,28,0.06)] lg:col-span-5">
            <div>
              <div className="flex items-center justify-between border-b border-[#EFECE5] pb-4">
                <div>
                  <p className="font-mono text-[10px] uppercase tracking-[0.15em] text-[#5A5566]">
                    Source Conflict
                  </p>
                  <p className="mt-0.5 font-mono text-sm font-semibold text-[#15121C]">
                    offer_price_upper
                  </p>
                </div>
                <span className="rounded-full bg-[#F3EFFA] px-2.5 py-1 font-mono text-[10px] font-semibold text-[#3B185F]">
                  Tier 2 Ads
                </span>
              </div>

              <div className="mt-5 space-y-3.5" role="group" aria-label="Competing price band sources">
                {/* Financial Express EN */}
                <button
                  type="button"
                  onClick={() => setMode("fe102")}
                  aria-pressed={mode === "fe102"}
                  className="relative w-full rounded-2xl border border-[#E4E0D8] bg-[#FAF9F6] p-4 text-left transition-colors hover:border-[#3B185F]/45"
                >
                  {mode === "fe102" ? (
                    <motion.span
                      layoutId="cascadeSourceRing"
                      transition={{ type: "spring", stiffness: 360, damping: 32 }}
                      className="pointer-events-none absolute inset-0 rounded-2xl border-2 border-[#0D6E4F] bg-emerald-50/45"
                    />
                  ) : null}
                  <div className="relative z-10">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-[#15121C]">
                          Financial Express (EN)
                        </p>
                        <p className="mt-0.5 font-mono text-[11px] text-[#5A5566]">
                          FinancialExpress_Ad_EN.pdf · p. 1
                        </p>
                      </div>
                      <span className="font-mono text-2xl font-bold tabular-nums text-[#15121C]">
                        ₹102
                      </span>
                    </div>
                    <p className="mt-3 rounded-lg bg-white/85 px-2.5 py-1.5 font-mono text-[11px] text-[#474152]">
                      &ldquo;Upper Band: Rs. 102 per equity share&rdquo;
                    </p>
                    <div className="mt-3 flex items-center justify-between">
                      <span className="font-mono text-[10px] text-[#5A5566]">
                        OCR / native PDF
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-semibold ${
                          mode === "fe102"
                            ? "bg-[#0D6E4F] text-white"
                            : "bg-[#EFECE5] text-[#474152]"
                        }`}
                      >
                        {mode === "fe102" ? "Active Selection" : "Select Source"}
                      </span>
                    </div>
                  </div>
                </button>

                {/* Jansatta HI */}
                <button
                  type="button"
                  onClick={() => setMode("ja99")}
                  aria-pressed={mode === "ja99"}
                  className="relative w-full rounded-2xl border border-[#E4E0D8] bg-[#FAF9F6] p-4 text-left transition-colors hover:border-[#C2531A]/55"
                >
                  {mode === "ja99" ? (
                    <motion.span
                      layoutId="cascadeSourceRing"
                      transition={{ type: "spring", stiffness: 360, damping: 32 }}
                      className="pointer-events-none absolute inset-0 rounded-2xl border-2 border-[#C2531A] bg-orange-50/55"
                    />
                  ) : null}
                  <div className="relative z-10">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-[#15121C]">
                          Jansatta (HI · Devanagari OCR)
                        </p>
                        <p className="mt-0.5 font-mono text-[11px] text-[#5A5566]">
                          Jansatta_Ad_HI.pdf · p. 1
                        </p>
                      </div>
                      <span className="font-mono text-2xl font-bold tabular-nums text-[#C2531A]">
                        ₹99
                      </span>
                    </div>
                    <p className="mt-3 rounded-lg bg-white/85 px-2.5 py-1.5 font-mono text-[11px] text-[#474152]">
                      &ldquo;अधिकतम मूल्य: ₹99 प्रति इक्विटी शेयर&rdquo;
                    </p>
                    <div className="mt-3 flex items-center justify-between">
                      <span className="font-mono text-[10px] text-[#5A5566]">
                        RapidOCR · Bilingual
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-semibold ${
                          mode === "ja99"
                            ? "bg-[#C2531A] text-white"
                            : "bg-[#FFF1EA] text-[#C2531A]"
                        }`}
                      >
                        {mode === "ja99" ? "Selected · v2" : "Select Source ->"}
                      </span>
                    </div>
                  </div>
                </button>
              </div>
            </div>

            <button
              type="button"
              onClick={() => setMode(mode === "dispute" ? "fe102" : "dispute")}
              className={`mt-5 flex w-full items-center justify-center gap-2 rounded-xl border px-4 py-2.5 font-mono text-[11px] font-semibold transition-colors ${
                mode === "dispute"
                  ? "border-amber-500/60 bg-amber-50 text-amber-900"
                  : "border-[#E4E0D8] bg-[#F7F6F2] text-[#474152] hover:border-[#3B185F]/40 hover:text-[#15121C]"
              }`}
            >
              {mode === "dispute" ? (
                <>
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  Restore Resolved Preview (₹102)
                </>
              ) : (
                <>
                  <AlertTriangle className="h-3.5 w-3.5 text-[#C2531A]" aria-hidden="true" />
                  Preview Open Dispute (Unresolved v1)
                </>
              )}
            </button>
          </div>

          {/* Right pane: Live reactive dark fintech dashboard */}
          <div className="flex flex-col justify-between rounded-3xl border border-white/10 bg-[#0D0816] p-6 text-white shadow-[0_24px_70px_rgba(13,8,22,0.22)] lg:col-span-7 lg:p-8">
            <div>
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-4">
                <div>
                  <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-white/50">
                    BharatOptics · 20 Cr Post-Issue Shares
                  </p>
                  <p className="mt-1 font-mono text-xs font-medium text-amber-300">
                    {current.revisionLabel}
                  </p>
                </div>

                <AnimatePresence mode="wait">
                  <motion.span
                    key={current.verdictLabel}
                    initial={{ opacity: 0, y: -6, scale: 0.96 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 6, scale: 0.96 }}
                    transition={{ duration: 0.22 }}
                    className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1 font-mono text-xs font-semibold ${
                      current.verdictTone === "pass"
                        ? "border-emerald-400/35 bg-emerald-500/15 text-emerald-300"
                        : current.verdictTone === "fail"
                          ? "border-rose-400/40 bg-rose-500/15 text-rose-300"
                          : "border-amber-400/40 bg-amber-500/15 text-amber-300"
                    }`}
                  >
                    {current.verdictTone === "pass" ? (
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    {current.verdictLabel}
                  </motion.span>
                </AnimatePresence>
              </div>

              {/* 3 SpendIQ inset KPI cards */}
              <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="min-w-0 rounded-2xl border border-white/10 bg-white/[0.04] p-4">
                  <p className="truncate font-mono text-[10px] uppercase tracking-[0.14em] text-white/50">
                    Market Cap
                  </p>
                  <AnimatePresence mode="wait">
                    <motion.p
                      key={current.mcapDisplay}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -8 }}
                      transition={{ duration: 0.22 }}
                      className="mt-2 whitespace-nowrap font-mono text-lg font-bold tabular-nums text-white xl:text-[1.18rem]"
                    >
                      {current.mcapDisplay}
                    </motion.p>
                  </AnimatePresence>
                  <p
                    className={`mt-1.5 font-mono text-[10px] leading-snug ${
                      current.verdictTone === "pass"
                        ? "text-emerald-300"
                        : current.verdictTone === "fail"
                          ? "text-rose-300"
                          : "text-amber-300"
                    }`}
                  >
                    {current.mcapDelta}
                  </p>
                </div>

                <div className="min-w-0 rounded-2xl border border-white/10 bg-white/[0.04] p-4">
                  <p className="truncate font-mono text-[10px] uppercase tracking-[0.14em] text-white/50">
                    RULE_MCAP_2000CR
                  </p>
                  <AnimatePresence mode="wait">
                    <motion.p
                      key={`rule-${current.verdictLabel}`}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -8 }}
                      transition={{ duration: 0.22 }}
                      className={`mt-2 whitespace-nowrap font-mono text-lg font-bold xl:text-[1.18rem] ${
                        current.verdictTone === "pass"
                          ? "text-emerald-300"
                          : current.verdictTone === "fail"
                            ? "text-rose-300"
                            : "text-amber-300"
                      }`}
                    >
                      {current.verdictLabel}
                    </motion.p>
                  </AnimatePresence>
                  <p className="mt-1.5 font-mono text-[10px] leading-snug text-white/55">
                    Floor: ₹2,000.00 Cr
                  </p>
                </div>

                <div className="min-w-0 rounded-2xl border border-white/10 bg-white/[0.04] p-4">
                  <p className="truncate font-mono text-[10px] uppercase tracking-[0.14em] text-white/50">
                    Bid Ceiling
                  </p>
                  <AnimatePresence mode="wait">
                    <motion.p
                      key={`bid-${current.bidCeiling}`}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -8 }}
                      transition={{ duration: 0.22 }}
                      className="mt-2 whitespace-nowrap font-mono text-lg font-bold tabular-nums text-white xl:text-[1.18rem]"
                    >
                      {current.bidCeiling}
                    </motion.p>
                  </AnimatePresence>
                  <p className="mt-1.5 font-mono text-[10px] leading-snug text-white/55">
                    {current.bidNote}
                  </p>
                </div>
              </div>

              {/* Animated Threshold Capsule Gauge */}
              <div className="mt-7 rounded-2xl border border-white/10 bg-[#150E22] p-5">
                <div className="flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.14em] text-white/55">
                  <span>₹1,900 Cr</span>
                  <span className="text-amber-300">₹2,000 Cr Hard Floor</span>
                  <span>₹2,100 Cr</span>
                </div>

                <div className="relative mt-3.5 h-6 w-full rounded-full bg-white/[0.07] p-1">
                  {/* Floor vertical marker at exact 50% */}
                  <div
                    aria-hidden="true"
                    className="absolute -bottom-2 -top-2 left-1/2 z-20 w-0.5 -translate-x-1/2 bg-amber-300"
                  />

                  <motion.div
                    className={`h-full rounded-full ${
                      current.verdictTone === "pass"
                        ? "bg-gradient-to-r from-[#0D6E4F] to-[#34D399]"
                        : current.verdictTone === "fail"
                          ? "bg-gradient-to-r from-[#9E1F3A] to-[#FB7185]"
                          : "auric-dispute-stripes"
                    }`}
                    initial={false}
                    animate={{ width: `${current.barPct}%` }}
                    transition={{ type: "spring", stiffness: 210, damping: 26 }}
                  />

                  <motion.div
                    aria-hidden="true"
                    initial={false}
                    animate={{ left: `${current.barPct}%` }}
                    transition={{ type: "spring", stiffness: 210, damping: 26 }}
                    className={`absolute top-1/2 z-30 h-5 w-5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-[#0D0816] shadow-lg ${
                      current.verdictTone === "pass"
                        ? "bg-emerald-300"
                        : current.verdictTone === "fail"
                          ? "bg-rose-400"
                          : "bg-amber-400"
                    }`}
                  />
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-xs text-white/62">
                  <span className="font-mono text-[11px]">
                    Formula: <code className="text-white/90">price * 200,000,000 / 10^7</code>
                  </span>
                  <span className="rounded-full bg-white/[0.06] px-2.5 py-0.5 font-mono text-[10px] text-white/75">
                    [CALCULATED · Decimal]
                  </span>
                </div>
              </div>
            </div>

            {/* Bottom bound provenance & IC section ripple */}
            <div className="mt-6 flex flex-col justify-between gap-4 border-t border-white/10 pt-5 sm:flex-row sm:items-center">
              <div className="flex min-w-0 items-start gap-2.5">
                <FileText className="mt-0.5 h-4 w-4 shrink-0 text-[#F2B58F]" aria-hidden="true" />
                <div className="min-w-0">
                  <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-white/48">
                    Bound Winning Citation
                  </p>
                  <p className="mt-0.5 truncate font-mono text-xs font-semibold text-white">
                    {current.winningCitation}{" "}
                    <span className="font-normal text-white/55">({current.winningPage})</span>
                  </p>
                </div>
              </div>

              <span className="inline-flex w-fit shrink-0 items-center rounded-full border border-white/14 bg-white/[0.06] px-3 py-1 font-mono text-[11px] text-white/85">
                {current.icSections}
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
