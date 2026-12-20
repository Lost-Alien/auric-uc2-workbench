"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion, useReducedMotion, useScroll, useTransform } from "motion/react";
import { ArrowRight, CheckCircle2, FileCheck2, Lock, ShieldCheck } from "lucide-react";

type HeroCropKey = "en" | "hi";

const GAUGE_ARC = "M 33.82 110.18 A 54 54 0 1 1 110.18 110.18";

const HERO_CROPS: Record<
  HeroCropKey,
  {
    toggle: string;
    file: string;
    pageBadge: string;
    src: string;
    alt: string;
    width: number;
    height: number;
    valueLabel: string;
    value: string;
    meta: string;
    sourceNote: string;
  }
> = {
  en: {
    toggle: "EN",
    file: "POSTANCHOR_PARAMETERS_TONBO.pdf",
    pageBadge: "p. 1 · Verified",
    src: "/screenshots/tonbo_price_band_crop.png",
    alt: "300-DPI public NSE filing crop showing Tonbo Imaging price range Rs. 665 to Rs. 700 per Equity Share",
    width: 825,
    height: 160,
    valueLabel: "Extracted price band",
    value: "₹665 to ₹700",
    meta: "300 DPI · SHA-256",
    sourceNote: "NSE filing (pdfplumber)",
  },
  hi: {
    toggle: "HI",
    file: "TIIL_Price_Band_Ad_Jansatta.pdf",
    pageBadge: "p. 1 · 0.954 conf",
    src: "/screenshots/tonbo_jansatta_cap_crop.png",
    alt: "300-DPI public Jansatta price band crop showing At Cap Price of Rs. 700.00 per Equity Share",
    width: 529,
    height: 230,
    valueLabel: "Extracted cap price",
    value: "₹700.00 / sh",
    meta: "300 DPI · RapidOCR",
    sourceNote: "Jansatta Hindi notice",
  },
};

const TIMELINE_STEPS = [
  { label: "v1 preserved", sub: "Append-only snapshot", tone: "muted" as const },
  { label: "v2 minted · 8.9 ms", sub: "DAG recompute", tone: "amber" as const },
  { label: "Human sign-off required", sub: "REVIEWER authority", tone: "ivory" as const },
];

export default function ObsidianHeroStage() {
  const [heroCrop, setHeroCrop] = useState<HeroCropKey>("en");
  const sectionRef = useRef<HTMLElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const spotlightRef = useRef<HTMLDivElement>(null);
  const reduceMotion = useReducedMotion();

  const activeCrop = HERO_CROPS[heroCrop];

  const { scrollYProgress } = useScroll({
    target: stageRef,
    offset: ["start end", "end start"],
  });

  // Differential upward glide keeps stacked mobile cards cleanly separated.
  const cardAY = useTransform(scrollYProgress, [0, 1], [8, -14]);
  const cardBY = useTransform(scrollYProgress, [0, 1], [16, -20]);
  const cardCY = useTransform(scrollYProgress, [0, 1], [10, -10]);

  const handlePointerMove = (event: React.PointerEvent<HTMLElement>) => {
    if (reduceMotion || event.pointerType !== "mouse" || !spotlightRef.current || !sectionRef.current) {
      return;
    }
    const rect = sectionRef.current.getBoundingClientRect();
    const x = event.clientX - rect.left - 260;
    const y = event.clientY - rect.top - 260;
    spotlightRef.current.style.transform = `translate3d(${x}px, ${y}px, 0)`;
    spotlightRef.current.style.opacity = "1";
  };

  const handlePointerLeave = () => {
    if (!spotlightRef.current) return;
    spotlightRef.current.style.opacity = "0";
  };

  return (
    <section
      ref={sectionRef}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      aria-labelledby="hero-heading"
      className="relative flex min-h-[100svh] flex-col justify-center overflow-x-clip bg-[#0D0816] pb-12 pt-24 text-white lg:pb-14 lg:pt-24"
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
        className="auric-obsidian-ambient pointer-events-none absolute inset-0"
      />
      {/* Compositor-only mouse spotlight (zero React state updates) */}
      <div
        ref={spotlightRef}
        aria-hidden="true"
        className="pointer-events-none absolute left-0 top-0 hidden h-[520px] w-[520px] rounded-full opacity-0 transition-opacity duration-300 lg:block"
        style={{
          background:
            "radial-gradient(circle, rgba(194, 83, 26, 0.13) 0%, rgba(59, 24, 95, 0.08) 42%, transparent 72%)",
          transform: "translate3d(-9999px, -9999px, 0)",
        }}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-transparent via-white/14 to-transparent"
      />

      <div className="relative mx-auto w-full max-w-6xl px-5 sm:px-8">
        <div className="mx-auto max-w-4xl text-center">
          <motion.p
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.42, ease: [0.23, 1, 0.32, 1] }}
            className="auric-glass-inset mx-auto mb-5 inline-flex items-center rounded-full px-3.5 py-1 font-mono text-[10px] tracking-[0.14em] text-[#F2B58F]/95 sm:text-[11px]"
          >
            AU Small Finance Bank · DCM IPO Committee Workbench
          </motion.p>

          <h1
            id="hero-heading"
            className="font-serif-display text-balance text-[clamp(2.65rem,5.6vw,5.15rem)] font-semibold leading-[1.01] tracking-[-0.035em] text-white"
          >
            <span className="block overflow-hidden pb-0.5">
              <motion.span
                className="block"
                initial={{ y: 40, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                transition={{ type: "spring", stiffness: 200, damping: 26, delay: 0.04 }}
              >
                Every IPO figure
              </motion.span>
            </span>
            <span className="block overflow-hidden pb-2">
              <motion.span
                className="block"
                initial={{ y: 40, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                transition={{ type: "spring", stiffness: 200, damping: 26, delay: 0.11 }}
              >
                <span className="italic font-semibold text-[#F2B58F]">proven</span> before sign-off.
              </motion.span>
            </span>
          </h1>

          <motion.p
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.48, delay: 0.18, ease: [0.23, 1, 0.32, 1] }}
            className="mx-auto mt-3.5 max-w-[62ch] text-balance text-base leading-relaxed text-white/70 sm:text-[17px]"
          >
            Turn 550-page red herring filings into 300-DPI evidence crops, deterministic Decimal
            workings, and human-approved IC notes.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.48, delay: 0.24, ease: [0.23, 1, 0.32, 1] }}
            className="mt-5 flex flex-col items-center justify-center gap-3 sm:flex-row"
          >
            <Link
              href="/workbench"
              className="auric-press inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-full bg-[#C2531A] px-6 py-2.5 text-sm font-semibold text-white shadow-[0_14px_34px_rgba(194,83,26,0.3)] hover:bg-[#D46227] sm:w-auto"
            >
              <span>Launch Live Workbench</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>

            <a
              href="#cascade"
              className="auric-press auric-glass-btn-dark inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-full px-6 py-2.5 text-sm font-medium text-white/95 hover:border-white/30 hover:bg-white/[0.12] sm:w-auto"
            >
              <span>Run ₹102 → ₹99 Demo</span>
            </a>
          </motion.div>
        </div>

        {/* Scroll-linked SpendIQ floating bento stage */}
        <div
          ref={stageRef}
          className="relative mt-8 grid grid-cols-1 items-stretch gap-5 lg:mt-9 lg:grid-cols-12 lg:gap-4"
        >
          {/* Card A: Dual real 300-DPI public Tonbo crops (EN NSE & HI Jansatta) */}
          <motion.div
            style={{ y: cardAY }}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.28, ease: [0.23, 1, 0.32, 1] }}
            className="auric-glass-dark flex flex-col justify-between rounded-2xl p-4 lg:col-span-5"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex min-w-0 items-center gap-2">
                <FileCheck2 className="h-4 w-4 shrink-0 text-amber-300" aria-hidden="true" />
                <span className="truncate font-mono text-[11px] text-white/75">
                  {activeCrop.file}
                </span>
              </div>

              <div className="flex shrink-0 items-center gap-1.5">
                <div
                  role="tablist"
                  aria-label="Hero filing crop language"
                  className="auric-glass-inset inline-flex rounded-full p-0.5"
                >
                  {(["en", "hi"] as HeroCropKey[]).map((key) => {
                    const selected = heroCrop === key;
                    return (
                      <button
                        key={key}
                        type="button"
                        role="tab"
                        aria-selected={selected}
                        onClick={() => setHeroCrop(key)}
                        className={`auric-press relative rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold ${
                          selected ? "text-[#0B0712]" : "text-white/68 hover:text-white"
                        }`}
                      >
                        {selected ? (
                          <motion.span
                            layoutId="heroCropPill"
                            transition={{ type: "spring", stiffness: 380, damping: 32 }}
                            className="absolute inset-0 rounded-full bg-[#F7F6F2]"
                          />
                        ) : null}
                        <span className="relative z-10">{HERO_CROPS[key].toggle}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            <div className="mt-3 overflow-hidden rounded-xl border border-white/15 bg-white p-1.5 shadow-inner">
              <div className="relative flex h-[92px] w-full items-center justify-center overflow-hidden rounded-lg bg-white">
                <AnimatePresence mode="wait">
                  <motion.img
                    key={heroCrop}
                    src={activeCrop.src}
                    alt={activeCrop.alt}
                    width={activeCrop.width}
                    height={activeCrop.height}
                    fetchPriority="high"
                    initial={{ opacity: 0, filter: "blur(2px)" }}
                    animate={{ opacity: 1, filter: "blur(0px)" }}
                    exit={{ opacity: 0, filter: "blur(2px)" }}
                    transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
                    className="h-full w-full object-contain"
                  />
                </AnimatePresence>
                <div aria-hidden="true" className="auric-scan-beam" />
              </div>
            </div>

            <div className="mt-3 flex flex-col gap-2 border-t border-white/10 pt-3 sm:flex-row sm:items-end sm:justify-between">
              <div className="min-w-0">
                <p className="text-[11px] text-white/55">{activeCrop.valueLabel}</p>
                <p className="mt-0.5 whitespace-nowrap font-mono text-lg font-semibold tabular-nums text-white">
                  {activeCrop.value}
                </p>
              </div>
              <div className="text-left sm:text-right">
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/25 bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] font-medium text-emerald-300">
                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                  {activeCrop.pageBadge}
                </span>
                <p className="mt-1 font-mono text-[10px] text-white/50">
                  {activeCrop.meta} · {activeCrop.sourceNote}
                </p>
              </div>
            </div>
          </motion.div>

          {/* Card B: Live Headroom & Shareholding SVG arc gauge */}
          <motion.div
            style={{ y: cardBY }}
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.35, ease: [0.23, 1, 0.32, 1] }}
            className="auric-glass-dark flex flex-col justify-between rounded-2xl p-4 lg:col-span-4"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[10px] text-white/65">
                Shareholding cap (&lt; 1.00%)
              </span>
              <span className="rounded-full border border-emerald-400/25 bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-300">
                PASS
              </span>
            </div>

            <div className="relative mx-auto my-0.5 flex h-[132px] w-[132px] items-center justify-center">
              <svg
                viewBox="0 0 144 144"
                className="h-full w-full"
                role="img"
                aria-label="Shareholding gauge showing 0.5935 percent versus strict under 1.00 percent limit"
              >
                <defs>
                  <linearGradient id="auricGaugeGrad" x1="0%" y1="100%" x2="100%" y2="0%">
                    <stop offset="0%" stopColor="#0D6E4F" />
                    <stop offset="68%" stopColor="#34D399" />
                    <stop offset="100%" stopColor="#F2B58F" />
                  </linearGradient>
                </defs>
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
                  transition={{ duration: 1.0, delay: 0.45, ease: [0.23, 1, 0.32, 1] }}
                />
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center pt-1 text-center">
                <span className="font-mono text-2xl font-bold tabular-nums tracking-tight text-white">
                  0.5935%
                </span>
                <span className="mt-0.5 font-mono text-[10px] text-white/55">
                  limit &lt; 1.00%
                </span>
              </div>
            </div>

            <div className="auric-glass-inset grid grid-cols-2 gap-2.5 rounded-xl p-2.5">
              <div>
                <p className="text-[10px] text-white/55">Lot size</p>
                <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-white">
                  21 sh
                </p>
              </div>
              <div className="border-l border-white/10 pl-2.5">
                <p className="text-[10px] text-white/55">Illustrative bid</p>
                <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-white">
                  339,990 sh
                </p>
              </div>
            </div>
          </motion.div>

          {/* Card C: Immutable Audit & Human Gate Stack */}
          <motion.div
            style={{ y: cardCY }}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.42, ease: [0.23, 1, 0.32, 1] }}
            className="auric-glass-dark-amber flex flex-col justify-between rounded-2xl p-4 lg:col-span-3"
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-[10px] text-amber-300">Immutable revisions</span>
              <Lock className="h-3.5 w-3.5 text-amber-300/80" aria-hidden="true" />
            </div>

            <div className="relative my-2 space-y-2 pl-5">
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
                        ? "border-amber-200 bg-[#C2531A]"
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
                          ? "flex items-center gap-2 bg-[#F7F6F2]/95 text-[#0D0816] shadow-[inset_0_1px_0_rgba(255,255,255,0.95)]"
                          : "auric-glass-inset text-white/85"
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
                          step.tone === "ivory" ? "text-[#5A5566]" : "text-white/55"
                        }`}
                      >
                        {step.sub}
                      </p>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <p className="border-t border-white/10 pt-2.5 font-mono text-[10px] text-white/60">
              8 SQLite ABORT triggers · 0 LLM math
            </p>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
