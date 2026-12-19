"use client";

import { useRef } from "react";
import Link from "next/link";
import { motion, useScroll, useTransform } from "motion/react";
import { ArrowRight, CheckCircle2, FileCheck2, Lock, ShieldCheck } from "lucide-react";

const GAUGE_ARC = "M 33.82 110.18 A 54 54 0 1 1 110.18 110.18";

const TIMELINE_STEPS = [
  { label: "v1 preserved", sub: "Append-only snapshot", tone: "muted" as const },
  { label: "v2 minted · 8.9 ms", sub: "DAG recompute", tone: "amber" as const },
  { label: "Human Sign-Off Required", sub: "REVIEWER authority", tone: "ivory" as const },
];

export default function ObsidianHeroStage() {
  const stageRef = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({
    target: stageRef,
    offset: ["start end", "end start"],
  });

  // Differential upward glide keeps stacked mobile cards cleanly separated.
  const cardAY = useTransform(scrollYProgress, [0, 1], [10, -14]);
  const cardBY = useTransform(scrollYProgress, [0, 1], [22, -20]);
  const cardCY = useTransform(scrollYProgress, [0, 1], [14, -10]);

  return (
    <section
      aria-labelledby="hero-heading"
      className="relative overflow-x-clip bg-[#0D0816] pb-16 pt-24 text-white lg:pb-20 lg:pt-28"
    >
      <div
        aria-hidden="true"
        className="auric-obsidian-grid pointer-events-none absolute inset-0 opacity-45"
      />
      <div
        aria-hidden="true"
        className="auric-hero-spotlight pointer-events-none absolute inset-0"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-transparent via-white/14 to-transparent"
      />

      <div className="relative mx-auto max-w-6xl px-5 sm:px-8">
        <div className="mx-auto max-w-4xl text-center">
          <motion.p
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
            className="font-mono text-[11px] uppercase tracking-[0.2em] text-[#F2B58F]/85"
          >
            AU Small Finance Bank · DCM IPO Committee Workbench
          </motion.p>

          <h1
            id="hero-heading"
            className="mt-4 font-serif-display text-[clamp(2.6rem,5.4vw,4.75rem)] font-semibold leading-[1.03] tracking-[-0.035em] text-white"
          >
            <span className="block overflow-hidden pb-1">
              <motion.span
                className="block"
                initial={{ y: 48, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                transition={{ type: "spring", stiffness: 180, damping: 24, delay: 0.06 }}
              >
                Every IPO figure
              </motion.span>
            </span>
            <span className="block overflow-hidden pb-2">
              <motion.span
                className="block"
                initial={{ y: 48, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                transition={{ type: "spring", stiffness: 180, damping: 24, delay: 0.14 }}
              >
                <span className="italic font-semibold text-[#F2B58F]">proven</span> before sign-off.
              </motion.span>
            </span>
          </h1>

          <motion.p
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.24, ease: [0.16, 1, 0.3, 1] }}
            className="mx-auto mt-4 max-w-2xl text-base leading-relaxed text-white/68 sm:text-[17px]"
          >
            Turn 550-page red herring filings into 300-DPI evidence crops, deterministic Python
            Decimal workings, and human-approved committee notes.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.32, ease: [0.16, 1, 0.3, 1] }}
            className="mt-6 flex flex-col items-center justify-center gap-3 sm:flex-row"
          >
            <motion.div whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}>
              <Link
                href="/workbench"
                className="inline-flex min-h-11 items-center gap-2 rounded-full bg-[#C2531A] px-6 py-2.5 text-sm font-semibold text-white shadow-[0_14px_34px_rgba(194,83,26,0.34)] transition-colors hover:bg-[#D46227]"
              >
                <span>Launch Live Workbench</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </motion.div>

            <motion.div whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}>
              <a
                href="#cascade"
                className="inline-flex min-h-11 items-center gap-2 rounded-full border border-white/15 bg-white/[0.04] px-6 py-2.5 text-sm font-medium text-white/90 transition-colors hover:border-white/30 hover:bg-white/[0.09]"
              >
                <span>Try Live Cascade</span>
              </a>
            </motion.div>
          </motion.div>
        </div>

        {/* Floating SpendIQ-inspired fintech bento stage */}
        <div
          ref={stageRef}
          className="relative mt-10 grid grid-cols-1 items-stretch gap-5 lg:mt-11 lg:grid-cols-12 lg:gap-5"
        >
          {/* Card A: Real 300-DPI NSE Price Band crop */}
          <motion.div
            style={{ y: cardAY }}
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65, delay: 0.36, ease: [0.16, 1, 0.3, 1] }}
            className="flex flex-col justify-between rounded-2xl border border-white/12 bg-[#150E22]/90 p-5 shadow-[0_24px_60px_rgba(0,0,0,0.52)] backdrop-blur-md lg:col-span-5"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex min-w-0 items-center gap-2">
                <FileCheck2 className="h-4 w-4 shrink-0 text-amber-300" aria-hidden="true" />
                <span className="truncate font-mono text-[11px] text-white/70">
                  POSTANCHOR_PARAMETERS_TONBO.pdf
                </span>
              </div>
              <span className="inline-flex shrink-0 items-center gap-1 rounded-full border border-emerald-400/25 bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[10px] font-medium text-emerald-300">
                <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                p. 1 · Verified
              </span>
            </div>

            <div className="mt-4 overflow-hidden rounded-xl border border-white/15 bg-white p-2 shadow-inner">
              <div className="relative overflow-hidden rounded-lg">
                <img
                  src="/screenshots/tonbo_price_band_crop.png"
                  alt="300-DPI public NSE filing crop showing Tonbo Imaging price range Rs. 665 to Rs. 700 per Equity Share"
                  className="block h-auto w-full object-contain"
                />
                <div
                  aria-hidden="true"
                  className="auric-scan-hairline pointer-events-none absolute inset-x-0 top-0"
                />
              </div>
            </div>

            <div className="mt-4 flex items-end justify-between border-t border-white/10 pt-3.5">
              <div>
                <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-white/48">
                  Extracted Price Band
                </p>
                <p className="mt-0.5 font-mono text-xl font-semibold tabular-nums text-white">
                  ₹665 to ₹700
                </p>
              </div>
              <div className="text-right">
                <p className="font-mono text-[10px] text-amber-300/90">300 DPI · SHA-256</p>
                <p className="font-mono text-[10px] text-white/45">Public NSE Filing</p>
              </div>
            </div>
          </motion.div>

          {/* Card B: Live Headroom & Shareholding SVG arc gauge */}
          <motion.div
            style={{ y: cardBY }}
            initial={{ opacity: 0, y: 28 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65, delay: 0.44, ease: [0.16, 1, 0.3, 1] }}
            className="flex flex-col justify-between rounded-2xl border border-white/12 bg-[#150E22]/90 p-5 shadow-[0_24px_60px_rgba(0,0,0,0.52)] backdrop-blur-md lg:col-span-4"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-white/60">
                Shareholding Cap · &lt; 1.00%
              </span>
              <span className="rounded-full border border-emerald-400/25 bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-300">
                PASS
              </span>
            </div>

            <div className="relative mx-auto my-1 flex h-[138px] w-[138px] items-center justify-center">
              <svg
                viewBox="0 0 144 144"
                className="h-full w-full"
                role="img"
                aria-label="Shareholding gauge showing 0.5935 percent versus strict under 1.00 percent limit"
              >
                <path
                  d={GAUGE_ARC}
                  fill="none"
                  stroke="rgba(255,255,255,0.1)"
                  strokeWidth="10"
                  strokeLinecap="round"
                />
                <motion.path
                  d={GAUGE_ARC}
                  fill="none"
                  stroke="url(#auricGaugeGrad)"
                  strokeWidth="10"
                  strokeLinecap="round"
                  initial={{ pathLength: 0 }}
                  animate={{ pathLength: 0.5935 }}
                  transition={{ duration: 1.15, delay: 0.55, ease: [0.16, 1, 0.3, 1] }}
                />
                <defs>
                  <linearGradient id="auricGaugeGrad" x1="0%" y1="100%" x2="100%" y2="0%">
                    <stop offset="0%" stopColor="#0D6E4F" />
                    <stop offset="65%" stopColor="#34D399" />
                    <stop offset="100%" stopColor="#F2B58F" />
                  </linearGradient>
                </defs>
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center pt-1 text-center">
                <span className="font-mono text-2xl font-bold tabular-nums tracking-tight text-white">
                  0.5935%
                </span>
                <span className="mt-0.5 font-mono text-[10px] text-white/50">
                  limit &lt; 1.00%
                </span>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2.5 rounded-xl border border-white/8 bg-white/[0.04] p-3">
              <div>
                <p className="font-mono text-[10px] uppercase tracking-[0.12em] text-white/48">
                  Lot Size
                </p>
                <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-white">
                  21 sh
                </p>
              </div>
              <div className="border-l border-white/10 pl-2.5">
                <p className="font-mono text-[10px] uppercase tracking-[0.12em] text-white/48">
                  Illustrative Bid
                </p>
                <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-white">
                  339,990 sh
                </p>
              </div>
            </div>
          </motion.div>

          {/* Card C: Immutable Audit & Human Gate Stack */}
          <motion.div
            style={{ y: cardCY }}
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65, delay: 0.52, ease: [0.16, 1, 0.3, 1] }}
            className="flex flex-col justify-between rounded-2xl border border-amber-400/22 bg-gradient-to-b from-[#1D1230]/95 to-[#130C20]/95 p-5 shadow-[0_24px_60px_rgba(0,0,0,0.52)] backdrop-blur-md lg:col-span-3"
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-amber-300">
                Immutable Revision
              </span>
              <Lock className="h-3.5 w-3.5 text-amber-300/80" aria-hidden="true" />
            </div>

            <div className="relative my-3 space-y-2.5 pl-5">
              <svg
                aria-hidden="true"
                className="pointer-events-none absolute left-[7px] top-3 h-[calc(100%-24px)] w-0.5"
                viewBox="0 0 2 100"
                preserveAspectRatio="none"
              >
                <line
                  x1="1"
                  y1="0"
                  x2="1"
                  y2="100"
                  stroke="rgba(242,181,143,0.45)"
                  strokeWidth="2"
                  className="auric-flow-dash"
                />
              </svg>

              {TIMELINE_STEPS.map((step) => (
                <div key={step.label} className="relative">
                  <span
                    aria-hidden="true"
                    className={`absolute -left-5 top-3 h-2.5 w-2.5 rounded-full border ${
                      step.tone === "amber"
                        ? "border-amber-200 bg-[#C2531A] shadow-[0_0_10px_rgba(232,117,57,0.75)]"
                        : step.tone === "ivory"
                          ? "border-white bg-[#F7F6F2]"
                          : "border-white/35 bg-[#2A1B42]"
                    }`}
                  />
                  <div
                    className={`rounded-xl px-3 py-2 text-left ${
                      step.tone === "amber"
                        ? "border border-amber-400/35 bg-[#C2531A]/20 text-amber-100"
                        : step.tone === "ivory"
                          ? "flex items-center gap-2 bg-[#F7F6F2] text-[#0D0816]"
                          : "border border-white/10 bg-white/[0.04] text-white/75"
                    }`}
                  >
                    {step.tone === "ivory" ? (
                      <ShieldCheck className="h-4 w-4 shrink-0 text-[#3B185F]" aria-hidden="true" />
                    ) : null}
                    <div className="min-w-0">
                      <p className="font-mono text-[11px] font-semibold leading-tight">
                        {step.label}
                      </p>
                      <p
                        className={`mt-0.5 text-[10px] ${
                          step.tone === "ivory" ? "text-[#5A5566]" : "text-white/50"
                        }`}
                      >
                        {step.sub}
                      </p>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <p className="border-t border-white/10 pt-3 font-mono text-[10px] text-white/55">
              8 SQLite ABORT triggers · 0 LLM math
            </p>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
