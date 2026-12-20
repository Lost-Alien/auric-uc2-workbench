"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion, useScroll, useTransform } from "motion/react";
import { ArrowRight, Maximize2, X } from "lucide-react";

interface GalleryItem {
  id: string;
  label: string;
  tag: string;
  src: string;
  alt: string;
  headline: string;
  metric: string;
}

const GALLERY_ITEMS: GalleryItem[] = [
  {
    id: "evidence",
    label: "300-DPI Evidence",
    tag: "[EXTRACTED]",
    src: "/screenshots/01_tonbo_3pane_300dpi_crop.png",
    alt: "AURIC three-pane workbench displaying Tonbo Imaging extracted facts and a 300-DPI price band page crop with SHA-256 hash",
    headline: "300-DPI page crop beside every extracted fact.",
    metric: "112/112 source links",
  },
  {
    id: "policy",
    label: "Risk-First Policy & Bid",
    tag: "[CALCULATED]",
    src: "/screenshots/02_tonbo_policy_bid_simulator.png",
    alt: "AURIC risk-first Mainboard policy compliance ledger and lot-floored bid sizing simulator",
    headline: "Pre-bid and post-bid headroom with lot-floored caps.",
    metric: "14 Mainboard rules",
  },
  {
    id: "cascade",
    label: "Live Cascade Toast",
    tag: "[CALCULATED]",
    src: "/screenshots/05_live_dag_cascade_toast.png",
    alt: "AURIC live DAG cascade notification after updating a material IPO pricing input",
    headline: "Material input edit ripples through downstream policy and IC sections.",
    metric: "8.9 ms recompute",
  },
  {
    id: "diff",
    label: "Immutable v1 → v2 Diff",
    tag: "[AUDIT TRAIL]",
    src: "/screenshots/03_synthetic_cascade_version_diff.png",
    alt: "AURIC side-by-side revision diff preserving v1 while minting v2 with reviewer rationale",
    headline: "Preserves v1 intact while recording reviewer rationale and winning source.",
    metric: "Zero overwrites",
  },
  {
    id: "sme",
    label: "SME Sec. vii Track",
    tag: "[CALCULATED]",
    src: "/screenshots/04_sme_sec_vii_track.png",
    alt: "AURIC Sec. vii SME IPO policy evaluation screen showing per-issue and 5 percent stake limits",
    headline: "Dedicated SME compliance track with 1.5% NW and < 5% stake checks.",
    metric: "6 SME rules",
  },
];

export default function FramedWorkbenchGallery() {
  const [activeIndex, setActiveIndex] = useState(0);
  const frameRef = useRef<HTMLDivElement>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const active = GALLERY_ITEMS[activeIndex] ?? GALLERY_ITEMS[0];

  const { scrollYProgress } = useScroll({
    target: frameRef,
    offset: ["start end", "center center"],
  });
  const frameY = useTransform(scrollYProgress, [0, 1], [22, 0]);
  const frameScale = useTransform(scrollYProgress, [0, 1], [0.975, 1]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    const handleBackdropClick = (event: MouseEvent) => {
      if (event.target === dialog) {
        dialog.close();
      }
    };
    dialog.addEventListener("click", handleBackdropClick);
    return () => dialog.removeEventListener("click", handleBackdropClick);
  }, []);

  const handleTabKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      setActiveIndex((prev) => (prev + 1) % GALLERY_ITEMS.length);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      setActiveIndex((prev) => (prev - 1 + GALLERY_ITEMS.length) % GALLERY_ITEMS.length);
    } else if (event.key === "Home") {
      event.preventDefault();
      setActiveIndex(0);
    } else if (event.key === "End") {
      event.preventDefault();
      setActiveIndex(GALLERY_ITEMS.length - 1);
    }
  };

  return (
    <section
      id="workbench-preview"
      aria-labelledby="gallery-heading"
      className="relative scroll-mt-24 overflow-x-clip bg-[#0D0816] py-20 text-white lg:py-24"
    >
      <div
        aria-hidden="true"
        className="auric-obsidian-grid pointer-events-none absolute inset-0 opacity-35"
      />
      <div
        aria-hidden="true"
        className="auric-obsidian-ambient pointer-events-none absolute inset-0"
      />
      <div className="relative mx-auto max-w-6xl px-5 sm:px-8">
        <div className="flex flex-col items-start gap-5">
          <h2
            id="gallery-heading"
            className="font-serif-display text-balance text-3xl font-semibold tracking-[-0.03em] text-white sm:text-4xl lg:text-5xl"
          >
            Inspect the live review screens.
          </h2>

          {/* Keyboard-navigable segmented layoutId tabs (all 5 visible at desktop) */}
          <div
            role="tablist"
            aria-label="Workbench screen previews"
            onKeyDown={handleTabKeyDown}
            className="auric-glass-inset flex max-w-full shrink-0 gap-1 overflow-x-auto rounded-full p-1 [scrollbar-width:none]"
          >
            {GALLERY_ITEMS.map((item, idx) => {
              const selected = idx === activeIndex;
              return (
                <button
                  key={item.id}
                  type="button"
                  role="tab"
                  tabIndex={selected ? 0 : -1}
                  aria-selected={selected}
                  onClick={() => setActiveIndex(idx)}
                  className={`auric-press relative min-h-9 shrink-0 whitespace-nowrap rounded-full px-3.5 py-1.5 font-mono text-[11px] font-medium transition-colors ${
                    selected ? "text-[#0B0712]" : "text-white/70 hover:text-white"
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

        {/* Frosted glass browser-framed showcase */}
        <motion.div
          ref={frameRef}
          style={{ y: frameY, scale: frameScale }}
          className="auric-glass-dark mx-auto mt-8 max-w-5xl overflow-hidden rounded-2xl lg:rounded-3xl"
        >
          <div className="flex items-center justify-between gap-3 border-b border-white/12 bg-white/[0.04] px-4 py-2.5 backdrop-blur-md sm:px-5">
            <div className="flex items-center gap-1.5" aria-hidden="true">
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
            </div>

            <div className="hidden rounded-full border border-white/10 bg-white/[0.04] px-4 py-0.5 font-mono text-[11px] text-white/65 sm:block">
              auric.local/workbench
            </div>

            <div className="flex items-center gap-2">
              <span className="hidden rounded-full border border-emerald-400/25 bg-emerald-500/12 px-2.5 py-0.5 font-mono text-[10px] text-emerald-300 sm:inline-flex">
                Clean-room public data
              </span>
              <button
                type="button"
                onClick={() => dialogRef.current?.showModal()}
                aria-label="Inspect full-resolution screenshot"
                className="auric-press auric-glass-btn-dark inline-flex h-8 w-8 items-center justify-center rounded-full text-white/85 hover:bg-white/[0.16] hover:text-white"
              >
                <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>

          <button
            type="button"
            onClick={() => dialogRef.current?.showModal()}
            aria-label={`Zoom ${active.label} screenshot`}
            className="group relative block aspect-[16/10] max-h-[540px] w-full cursor-zoom-in overflow-hidden bg-[#100A1B] text-left"
          >
            <AnimatePresence mode="wait">
              <motion.img
                key={active.id}
                src={active.src}
                alt={active.alt}
                width={2160}
                height={1350}
                initial={{ opacity: 0, scale: 0.985, filter: "blur(3px)" }}
                animate={{ opacity: 1, scale: 1, filter: "blur(0px)" }}
                exit={{ opacity: 0, scale: 0.99, filter: "blur(3px)" }}
                transition={{ duration: 0.24, ease: [0.23, 1, 0.32, 1] }}
                className="h-full w-full object-cover object-top"
              />
            </AnimatePresence>
            <span
              aria-hidden="true"
              className="pointer-events-none absolute bottom-3 right-3 rounded-full border border-white/20 bg-[#0B0712]/80 px-3 py-1 font-mono text-[10px] text-white opacity-0 backdrop-blur-md transition-opacity duration-150 group-hover:opacity-100"
            >
              Click to zoom
            </span>
          </button>

          {/* Single sharp frosted annotation bar */}
          <div className="flex flex-col justify-between gap-3 border-t border-white/12 bg-white/[0.04] px-5 py-3.5 backdrop-blur-md sm:flex-row sm:items-center sm:px-6">
            <div className="flex min-w-0 flex-wrap items-center gap-2.5">
              <span className="shrink-0 rounded-full border border-amber-300/30 bg-[#C2531A]/20 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-amber-200">
                {active.tag}
              </span>
              <p className="text-xs text-white/85 sm:text-sm">{active.headline}</p>
              <span className="font-mono text-[11px] font-semibold text-emerald-300">
                {active.metric}
              </span>
            </div>

            <Link
              href="/workbench"
              className="auric-press inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap font-mono text-xs font-semibold text-[#F2B58F] hover:text-white"
            >
              <span>Open in Workbench</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </motion.div>
      </div>

      {/* Native accessible lightbox dialog */}
      <dialog
        ref={dialogRef}
        aria-label={`${active.label} full-resolution preview`}
        className="auric-lightbox auric-glass-dark overflow-hidden rounded-2xl text-white backdrop:backdrop-blur-md"
      >
        <div className="flex items-center justify-between gap-3 border-b border-white/12 px-4 py-3">
          <div className="min-w-0">
            <p className="truncate font-mono text-xs font-semibold text-white">{active.label}</p>
            <p className="truncate text-[11px] text-white/60">{active.headline}</p>
          </div>
          <button
            type="button"
            onClick={() => dialogRef.current?.close()}
            aria-label="Close full-resolution preview"
            className="auric-press inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-white/15 bg-white/[0.06] text-white hover:bg-white/[0.14]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div className="overflow-auto bg-[#100A1B] p-2 sm:p-4" style={{ overscrollBehavior: "contain" }}>
          <img
            src={active.src}
            alt={active.alt}
            width={2160}
            height={1350}
            className="block h-auto max-h-[80vh] w-full rounded-lg object-contain"
          />
        </div>
      </dialog>
    </section>
  );
}
