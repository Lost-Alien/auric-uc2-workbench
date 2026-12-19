"use client";

import Link from "next/link";
import { motion } from "motion/react";
import { ArrowRight, Lock, ShieldCheck } from "lucide-react";

const GUIDE_URL =
  "https://github.com/Lost-Alien/auric-uc2-workbench/blob/main/docs/AURIC_COMPLETE_PROJECT_GUIDE.md";

export default function EditorialClosingFooter() {
  return (
    <footer
      id="governance"
      className="relative overflow-x-clip bg-[#0D0816] pb-12 pt-24 text-white lg:pt-32"
    >
      <div
        aria-hidden="true"
        className="auric-obsidian-grid pointer-events-none absolute inset-0 opacity-30"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-white/15 to-transparent"
      />

      <div className="relative mx-auto max-w-6xl px-5 sm:px-8">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.15 }}
          transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
          className="mx-auto max-w-4xl text-center"
        >
          <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-[#F2B58F]/85">
            Decision-Support Only · Never Executes Trades
          </p>
          <h2 className="mt-5 font-serif-display text-4xl font-semibold leading-[1.06] tracking-[-0.03em] text-white sm:text-5xl lg:text-6xl">
            Every figure traceable.
            <br />
            Every investment decision owned by a{" "}
            <span className="italic font-semibold text-[#F2B58F]">human</span>.
          </h2>

          <div className="mt-10 flex justify-center">
            <motion.div whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.98 }}>
              <Link
                href="/workbench"
                className="inline-flex min-h-14 items-center gap-2.5 rounded-full bg-[#F7F6F2] px-8 py-4 text-sm font-semibold text-[#0D0816] shadow-[0_18px_46px_rgba(242,181,143,0.18)] transition-colors hover:bg-[#F2B58F]"
              >
                <span>Open AURIC Workbench</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </motion.div>
          </div>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/12 bg-white/[0.04] px-3.5 py-1.5 font-mono text-[11px] text-white/70">
              <Lock className="h-3 w-3 text-[#F2B58F]" aria-hidden="true" />
              Local-only routing for restricted files
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/12 bg-white/[0.04] px-3.5 py-1.5 font-mono text-[11px] text-white/70">
              <ShieldCheck className="h-3 w-3 text-emerald-300" aria-hidden="true" />
              Prototype X-User-Role headers; Bank SSO in pilot
            </span>
          </div>
        </motion.div>

        <div className="mt-20 flex flex-col items-start justify-between gap-4 border-t border-white/10 pt-8 text-xs text-white/55 md:flex-row md:items-center">
          <p>
            AURIC · Team The Orchestrators · AUreka Hackathon 2026 Track UC2 · Copyright (c) Dev
            Kumar Sharma
          </p>

          <div className="flex flex-wrap items-center gap-6">
            <Link href="/workbench" className="transition-colors hover:text-white">
              Live Workbench
            </Link>
            <a
              href={GUIDE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="transition-colors hover:text-white"
            >
              Complete Project Guide
            </a>
            <a href="/sitemap.xml" className="transition-colors hover:text-white">
              Sitemap
            </a>
          </div>
        </div>
      </div>
    </footer>
  );
}
