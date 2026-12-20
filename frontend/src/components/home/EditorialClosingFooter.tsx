import Link from "next/link";
import { ArrowRight, ExternalLink, Lock, ShieldCheck } from "lucide-react";

const REPO_URL = "https://github.com/Lost-Alien/auric-uc2-workbench";
const GUIDE_URL =
  "https://github.com/Lost-Alien/auric-uc2-workbench/blob/main/docs/AURIC_COMPLETE_PROJECT_GUIDE.md";

export default function EditorialClosingFooter() {
  return (
    <footer
      id="governance"
      className="relative overflow-x-clip bg-[#0D0816] pb-12 pt-20 text-white lg:pt-28"
    >
      <div
        aria-hidden="true"
        className="auric-obsidian-grid pointer-events-none absolute inset-0 opacity-30"
      />
      <div
        aria-hidden="true"
        className="auric-obsidian-ambient pointer-events-none absolute inset-0 opacity-85"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-white/18 to-transparent"
      />

      <div className="relative mx-auto max-w-6xl px-5 sm:px-8">
        <div className="mx-auto max-w-4xl text-center">
          <p className="auric-glass-inset mx-auto mb-5 inline-flex items-center rounded-full px-3.5 py-1 font-mono text-[10px] tracking-[0.14em] text-[#F2B58F]/95 sm:text-[11px]">
            Decision-support only · Never executes trades
          </p>
          <h2 className="font-serif-display text-balance text-4xl font-semibold leading-[1.06] tracking-[-0.03em] text-white sm:text-5xl lg:text-6xl">
            Every figure traceable.
            <br />
            Every investment decision owned by a{" "}
            <span className="italic font-semibold text-[#F2B58F]">human</span>.
          </h2>

          <div className="mt-9 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link
              href="/workbench"
              className="auric-press inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-full bg-[#F7F6F2] px-7 py-3 text-sm font-semibold text-[#0D0816] shadow-[0_18px_46px_rgba(242,181,143,0.16)] hover:bg-[#F2B58F] sm:w-auto"
            >
              <span>Open AURIC Workbench</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>

            <a
              href={REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="auric-press auric-glass-btn-dark inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-full px-6 py-3 text-sm font-medium text-white/95 hover:border-white/30 hover:bg-white/[0.12] sm:w-auto"
            >
              <span>GitHub Repository</span>
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          </div>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-3 text-xs text-white/75">
            <span className="auric-glass-inset inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 font-mono text-[11px]">
              <Lock className="h-3.5 w-3.5 text-[#F2B58F]" aria-hidden="true" />
              Local-only routing for restricted documents
            </span>
            <span className="auric-glass-inset inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 font-mono text-[11px]">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-300" aria-hidden="true" />
              Prototype X-User-Role headers; Bank SSO in pilot
            </span>
            <span className="auric-glass-inset inline-flex items-center rounded-full px-3.5 py-1.5 font-mono text-[11px]">
              GMP excluded from valuation and compliance
            </span>
          </div>
        </div>

        <div className="mt-16 flex flex-col items-start justify-between gap-4 border-t border-white/10 pt-8 text-xs text-white/58 lg:flex-row lg:items-center">
          <p className="leading-relaxed">
            AURIC · Team The Orchestrators (Dev Kumar Sharma, Abhay Gupta, Ayushi Sehgal, Saket
            Jain) · AUreka Hackathon 2026 Track UC2 · Copyright (c) Dev Kumar Sharma
          </p>

          <div className="flex shrink-0 flex-wrap items-center gap-5">
            <Link href="/workbench" className="transition-colors hover:text-white">
              Live Workbench
            </Link>
            <a
              href={REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="transition-colors hover:text-white"
            >
              GitHub
            </a>
            <a
              href={GUIDE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="transition-colors hover:text-white"
            >
              Project Guide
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
