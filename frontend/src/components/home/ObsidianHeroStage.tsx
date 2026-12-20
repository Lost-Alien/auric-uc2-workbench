"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion, useReducedMotion, useScroll, useTransform } from "motion/react";
import { ArrowRight, CheckCircle2, Lock, ShieldCheck } from "lucide-react";

type HeroCropKey = "en" | "hi";

const HERO_CROPS: Record<
  HeroCropKey,
  {
    toggle: string;
    heading: string;
    pageBadge: string;
    src: string;
    alt: string;
    width: number;
    height: number;
    valueLabel: string;
    value: string;
    meta: string;
  }
> = {
  en: {
    toggle: "EN",
    heading: "NSE Price-Band Filing",
    pageBadge: "p. 1 · Verified",
    src: "/screenshots/tonbo_price_band_crop.png",
    alt: "300-DPI public NSE filing crop showing Tonbo Imaging price range Rs. 665 to Rs. 700 per Equity Share",
    width: 825,
    height: 160,
    valueLabel: "Price band",
    value: "₹665 – ₹700",
    meta: "300 DPI · SHA-256 · pdfplumber",
  },
  hi: {
    toggle: "HI",
    heading: "Jansatta Hindi Notice",
    pageBadge: "p. 1 · 0.954 conf",
    src: "/screenshots/tonbo_jansatta_cap_crop.png",
    alt: "300-DPI public Jansatta price band crop showing At Cap Price of Rs. 700.00 per Equity Share",
    width: 529,
    height: 230,
    valueLabel: "Cap price",
    value: "₹700.00 / sh",
    meta: "300 DPI · RapidOCR · Devanagari",
  },
};

const RULER_TICKS = ["0%", "0.25%", "0.50%", "0.75%", "1.00%"];

export default function ObsidianHeroStage() {
  const [heroCrop, setHeroCrop] = useState<HeroCropKey>("en");
  const sectionRef = useRef<HTMLElement>(null);
  const dockRef = useRef<HTMLDivElement>(null);
  const spotlightRef = useRef<HTMLDivElement>(null);
  const reduceMotion = useReducedMotion();

  const activeCrop = HERO_CROPS[heroCrop];

  const { scrollYProgress } = useScroll({
    target: dockRef,
    offset: ["start end", "end start"],
  });

  const dockY = useTransform(scrollYProgress, [0, 1], [10, -10]);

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

        {/* Unified Obsidian Glass Institutional Dossier Dock */}
        <motion.div
          ref={dockRef}
          style={{ y: dockY }}
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, delay: 0.3, ease: [0.23, 1, 0.32, 1] }}
          className="auric-hero-dock mx-auto mt-9 max-w-[1080px] overflow-hidden rounded-3xl"
        >
          {/* Quiet unified dossier strip */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] bg-white/[0.02] px-5 py-2.5 sm:px-6">
            <span className="font-mono text-[10px] tracking-[0.06em] text-white/58">
              Tonbo Imaging India Ltd · Public Reference Dossier
            </span>
            <span className="hidden font-mono text-[10px] text-white/45 md:inline">
              300-DPI Evidence · Deterministic Decimal · Human Sign-Off
            </span>
          </div>

          <div className="grid grid-cols-1 divide-y divide-white/[0.08] lg:grid-cols-12 lg:divide-x lg:divide-y-0">
            {/* Pane 1: Archival Source Loupe (zero scan beam) */}
            <div className="flex flex-col justify-between p-5 sm:p-6 lg:col-span-5">
              <div className="flex items-center justify-between gap-3">
                <span className="text-[12px] font-medium text-white/75">
                  {activeCrop.heading}
                </span>

                <div
                  role="tablist"
                  aria-label="Hero filing crop language"
                  className="inline-flex shrink-0 rounded-full border border-white/12 bg-white/[0.05] p-0.5"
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
                        className={`auric-press relative rounded-full px-2.5 py-0.5 font-mono text-[10px] font-semibold transition-colors ${
                          selected ? "text-[#0D0816]" : "text-white/65 hover:text-white"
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

              {/* Feathered warm archival parchment loupe */}
              <div className="auric-doc-loupe mt-4 h-[100px] w-full rounded-xl p-1.5">
                <div className="flex h-full w-full items-center justify-center">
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
                </div>
              </div>

              <div className="mt-4 flex items-end justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-[11px] text-white/50">{activeCrop.valueLabel}</p>
                  <p className="mt-0.5 whitespace-nowrap font-mono text-xl font-semibold tabular-nums tracking-tight text-white">
                    {activeCrop.value}
                  </p>
                </div>
                <div className="text-right">
                  <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/25 bg-emerald-500/12 px-2.5 py-0.5 font-mono text-[10px] font-medium text-emerald-300">
                    <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />
                    {activeCrop.pageBadge}
                  </span>
                  <p className="mt-1 font-mono text-[10px] text-white/48">
                    {activeCrop.meta}
                  </p>
                </div>
              </div>
            </div>

            {/* Pane 2: Precision Swiss-Scale Shareholding Ruler */}
            <div className="flex flex-col justify-between p-5 sm:p-6 lg:col-span-4">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[12px] font-medium text-white/75">
                  Shareholding headroom
                </span>
                <span className="rounded-full border border-emerald-400/25 bg-emerald-500/12 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-300">
                  PASS
                </span>
              </div>

              <div className="my-5">
                <div className="flex items-baseline gap-2">
                  <span className="font-serif-display text-[2.35rem] font-semibold leading-none tracking-[-0.03em] text-white tabular-nums">
                    0.5935%
                  </span>
                  <span className="font-mono text-[11px] text-white/48">
                    / &lt; 1.00%
                  </span>
                </div>
                <p className="mt-1.5 font-mono text-[10.5px] text-emerald-300/90 tabular-nums">
                  0.4065% headroom below strict cap
                </p>

                {/* Calibrated horizontal instrument ruler */}
                <div
                  className="mt-5"
                  role="img"
                  aria-label="Shareholding ruler showing 0.5935 percent versus strict under 1.00 percent limit"
                >
                  <div className="relative h-2 w-full rounded-full bg-white/[0.08]">
                    <div
                      aria-hidden="true"
                      className="absolute -bottom-1.5 -top-1.5 right-0 z-20 w-[2px] rounded-full bg-[#F2B58F]"
                    />
                    <div className="h-full w-full overflow-hidden rounded-full">
                      <motion.div
                        className="h-full w-full origin-left rounded-full bg-gradient-to-r from-[#0D6E4F] via-[#34D399] to-[#6EE7B7]"
                        initial={{ scaleX: 0 }}
                        animate={{ scaleX: 0.5935 }}
                        transition={{ duration: 0.9, delay: 0.42, ease: [0.23, 1, 0.32, 1] }}
                      />
                    </div>
                    <motion.div
                      aria-hidden="true"
                      initial={{ opacity: 0, x: "0%" }}
                      animate={{ opacity: 1, x: "59.35%" }}
                      transition={{ duration: 0.9, delay: 0.42, ease: [0.23, 1, 0.32, 1] }}
                      className="pointer-events-none absolute inset-0 z-30 flex items-center"
                    >
                      <span className="h-3.5 w-3.5 -translate-x-1/2 rounded-full border-2 border-[#0D0816] bg-emerald-300 shadow-[0_0_0_3px_rgba(52,211,153,0.22)]" />
                    </motion.div>
                  </div>
                  <div className="mt-2 flex items-center justify-between font-mono text-[9.5px] tabular-nums text-white/42">
                    {RULER_TICKS.map((tick, idx) => (
                      <span
                        key={tick}
                        className={idx === RULER_TICKS.length - 1 ? "text-[#F2B58F]/85" : ""}
                      >
                        {tick}
                      </span>
                    ))}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4 border-t border-white/[0.08] pt-3.5">
                <div>
                  <p className="text-[10.5px] text-white/48">Lot size</p>
                  <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-white">
                    21 sh
                  </p>
                </div>
                <div className="border-l border-white/[0.08] pl-4">
                  <p className="text-[10.5px] text-white/48">Illustrative bid</p>
                  <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-white">
                    339,990 sh
                  </p>
                </div>
              </div>
            </div>

            {/* Pane 3: Cohesive Single-Plane Revision Ledger */}
            <div className="flex flex-col justify-between p-5 sm:p-6 lg:col-span-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[12px] font-medium text-white/75">
                  Revision ledger
                </span>
                <Lock className="h-3.5 w-3.5 text-white/45" aria-hidden="true" />
              </div>

              <ol className="my-3 divide-y divide-white/[0.07]">
                <li className="flex items-start gap-3 py-3">
                  <span
                    aria-hidden="true"
                    className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full border border-white/40"
                  />
                  <div className="min-w-0">
                    <p className="font-mono text-[11.5px] font-semibold text-white/90">
                      v1 preserved
                    </p>
                    <p className="mt-0.5 text-[11px] text-white/50">
                      Append-only snapshot
                    </p>
                  </div>
                </li>
                <li className="flex items-start gap-3 py-3">
                  <span
                    aria-hidden="true"
                    className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full bg-[#F2B58F] shadow-[0_0_0_3px_rgba(242,181,143,0.18)]"
                  />
                  <div className="min-w-0">
                    <p className="font-mono text-[11.5px] font-semibold text-[#F2B58F] tabular-nums">
                      v2 minted · 8.9 ms
                    </p>
                    <p className="mt-0.5 text-[11px] text-white/50">
                      Deterministic DAG recompute
                    </p>
                  </div>
                </li>
                <li className="flex items-start gap-3 py-3">
                  <span
                    aria-hidden="true"
                    className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-emerald-400/25 bg-emerald-500/15 text-emerald-300"
                  >
                    <ShieldCheck className="h-3 w-3" />
                  </span>
                  <div className="min-w-0">
                    <p className="font-mono text-[11.5px] font-semibold text-white">
                      Human sign-off
                    </p>
                    <p className="mt-0.5 text-[11px] text-white/50">
                      REVIEWER authority only
                    </p>
                  </div>
                </li>
              </ol>

              <p className="border-t border-white/[0.08] pt-3.5 font-mono text-[10px] text-white/48">
                8 SQLite ABORT triggers · 0 LLM math
              </p>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
