"use client";

import Link from "next/link";
import { motion } from "motion/react";
import { ArrowUpRight } from "lucide-react";

const NAV_LINKS = [
  { label: "Cascade", href: "#cascade" },
  { label: "Architecture", href: "#architecture" },
  { label: "Workbench", href: "#workbench-preview" },
  { label: "Benchmarks", href: "#benchmarks" },
];

export default function FloatingPillNav() {
  return (
    <motion.header
      initial={{ y: -20, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ type: "spring", stiffness: 220, damping: 26 }}
      className="fixed inset-x-0 top-4 z-50 px-3 sm:px-5"
    >
      <nav
        aria-label="Primary navigation"
        className="mx-auto flex max-w-4xl items-center justify-between gap-2 rounded-full border border-white/15 bg-[#0D0816]/90 px-2.5 py-2 shadow-[0_14px_44px_rgba(6,3,12,0.52)] backdrop-blur-xl sm:gap-4 sm:px-3.5"
      >
        <Link
          href="/"
          className="flex shrink-0 items-center gap-2.5 rounded-full py-0.5 pl-1 pr-2 text-white transition-opacity hover:opacity-90"
        >
          <span
            aria-hidden="true"
            className="flex h-7 w-7 items-center justify-center rounded-full border border-amber-300/35 bg-gradient-to-br from-[#3B185F] to-[#C2531A] font-serif-display text-sm font-bold text-white shadow-inner"
          >
            A
          </span>
          <span className="font-serif-display text-base font-semibold tracking-[0.06em] text-white">
            AURIC
          </span>
        </Link>

        <div className="hidden items-center gap-6 md:flex">
          {NAV_LINKS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="text-xs font-medium tracking-[0.01em] text-white/68 transition-colors hover:text-white"
            >
              {item.label}
            </a>
          ))}
        </div>

        <motion.div whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.98 }}>
          <Link
            href="/workbench"
            className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full bg-[#F7F6F2] px-3.5 py-1.5 text-xs font-semibold text-[#0D0816] transition-colors hover:bg-[#F2B58F] sm:px-4 sm:py-2"
          >
            <span>Launch Workbench</span>
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </motion.div>
      </nav>
    </motion.header>
  );
}
