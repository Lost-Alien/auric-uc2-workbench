"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion, useScroll, useTransform } from "motion/react";
import { ArrowRight } from "lucide-react";

interface GalleryItem {
  id: string;
  label: string;
  tag: string;
  src: string;
  alt: string;
  caption: string;
}

const GALLERY_ITEMS: GalleryItem[] = [
  {
    id: "evidence",
    label: "300-DPI Evidence",
    tag: "[EXTRACTED]",
    src: "/screenshots/01_tonbo_3pane_300dpi_crop.png",
    alt: "AURIC three-pane workbench displaying Tonbo Imaging extracted facts and a 300-DPI price band page crop with SHA-256 hash",
    caption: "Click any figure to inspect its 300-DPI page crop, verbatim excerpt, and SHA-256 hash.",
  },
  {
    id: "policy",
    label: "Policy & Bid",
    tag: "[CALCULATED]",
    src: "/screenshots/02_tonbo_policy_bid_simulator.png",
    alt: "AURIC risk-first Mainboard policy compliance ledger and lot-floored bid sizing simulator",
    caption: "Risk-first Mainboard rules with pre-bid headroom, post-bid headroom, and lot-floored bid sizing.",
  },
  {
    id: "cascade",
    label: "Live Cascade",
    tag: "[CALCULATED]",
    src: "/screenshots/05_live_dag_cascade_toast.png",
    alt: "AURIC live DAG cascade notification after updating a material IPO pricing input",
    caption: "8.9 ms DAG recomputation rippling a price change through valuation, policy verdict, and IC sections.",
  },
  {
    id: "diff",
    label: "v1 -> v2 Diff",
    tag: "[AUDIT TRAIL]",
    src: "/screenshots/03_synthetic_cascade_version_diff.png",
    alt: "AURIC side-by-side revision diff preserving v1 while minting v2 with reviewer rationale",
    caption: "Side-by-side revision diff preserving v1 intact while minting v2 with bound source rationale.",
  },
  {
    id: "sme",
    label: "SME Track",
    tag: "[CALCULATED]",
    src: "/screenshots/04_sme_sec_vii_track.png",
    alt: "AURIC Sec. vii SME IPO policy evaluation screen showing per-issue and 5 percent stake limits",
    caption: "Dedicated Sec. vii SME ruleset enforcing per-issue and 5% post-issue stake limits.",
  },
];

export default function FramedWorkbenchGallery() {
  const [activeId, setActiveId] = useState<string>(GALLERY_ITEMS[0].id);
  const frameRef = useRef<HTMLDivElement>(null);
  const active = GALLERY_ITEMS.find((item) => item.id === activeId) ?? GALLERY_ITEMS[0];

  const { scrollYProgress } = useScroll({
    target: frameRef,
    offset: ["start end", "center center"],
  });
  const frameY = useTransform(scrollYProgress, [0, 1], [28, 0]);
  const frameScale = useTransform(scrollYProgress, [0, 1], [0.97, 1]);

  return (
    <section
      id="workbench-preview"
      aria-labelledby="gallery-heading"
      className="scroll-mt-24 overflow-x-clip bg-[#0D0816] py-20 text-white lg:py-28"
    >
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <div className="flex flex-col items-start gap-6">
          <div className="max-w-2xl">
            <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-[#F2B58F]">
              Live Workbench
            </p>
            <h2
              id="gallery-heading"
              className="mt-3 font-serif-display text-3xl font-semibold tracking-[-0.03em] text-white sm:text-4xl lg:text-5xl"
            >
              Inspect the actual review screens.
            </h2>
          </div>

          {/* Scrollable segmented layoutId tabs (all 5 visible at desktop widths) */}
          <div
            role="tablist"
            aria-label="Workbench screen previews"
            className="flex max-w-full shrink-0 gap-1 overflow-x-auto rounded-full border border-white/12 bg-white/[0.04] p-1 [scrollbar-width:none]"
          >
            {GALLERY_ITEMS.map((item) => {
              const selected = item.id === active.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onClick={() => setActiveId(item.id)}
                  className={`relative shrink-0 whitespace-nowrap rounded-full px-3.5 py-1.5 font-mono text-[11px] font-medium transition-colors ${
                    selected ? "text-[#0D0816]" : "text-white/68 hover:text-white"
                  }`}
                >
                  {selected ? (
                    <motion.span
                      layoutId="galleryTabPill"
                      transition={{ type: "spring", stiffness: 360, damping: 32 }}
                      className="absolute inset-0 rounded-full bg-[#F7F6F2]"
                    />
                  ) : null}
                  <span className="relative z-10">{item.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Browser-framed showcase with scroll elevation */}
        <motion.div
          ref={frameRef}
          style={{ y: frameY, scale: frameScale }}
          className="mt-10 overflow-hidden rounded-2xl border border-white/14 bg-[#161024] shadow-[0_32px_90px_rgba(0,0,0,0.62)] lg:rounded-3xl"
        >
          {/* Chrome top bar */}
          <div className="flex items-center justify-between gap-3 border-b border-white/10 bg-[#120C1E] px-4 py-3 sm:px-5">
            <div className="flex items-center gap-1.5" aria-hidden="true">
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
            </div>

            <div className="hidden rounded-full border border-white/10 bg-white/[0.04] px-4 py-1 font-mono text-[11px] text-white/60 sm:block">
              auric.local/workbench
            </div>

            <span className="rounded-full border border-emerald-400/25 bg-emerald-500/12 px-2.5 py-0.5 font-mono text-[10px] text-emerald-300">
              Clean-Room Public Data
            </span>
          </div>

          {/* Zero-jump fixed aspect ratio screenshot viewport */}
          <div className="relative aspect-[16/10] w-full bg-[#100A1B]">
            <AnimatePresence mode="wait">
              <motion.img
                key={active.id}
                src={active.src}
                alt={active.alt}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.28, ease: [0.16, 1, 0.3, 1] }}
                className="h-full w-full object-cover object-top"
              />
            </AnimatePresence>
          </div>

          {/* Sharp bottom caption bar */}
          <div className="flex flex-col justify-between gap-3 border-t border-white/10 bg-[#120C1E] px-5 py-4 sm:flex-row sm:items-center sm:px-6">
            <div className="flex min-w-0 flex-wrap items-center gap-2.5">
              <span className="shrink-0 rounded-full border border-amber-300/30 bg-[#C2531A]/20 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-amber-200">
                {active.tag}
              </span>
              <p className="text-xs leading-relaxed text-white/78 sm:text-sm">{active.caption}</p>
            </div>

            <Link
              href="/workbench"
              className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap font-mono text-xs font-semibold text-[#F2B58F] transition-colors hover:text-white"
            >
              <span>Open in Workbench</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
