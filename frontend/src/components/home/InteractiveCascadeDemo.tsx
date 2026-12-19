"use client";

import React, { useState } from "react";
import Link from "next/link";
import { AlertTriangle, ArrowRight, CheckCircle2, FileText, GitCommit, XCircle } from "lucide-react";
import RevealSection from "./RevealSection";

type CascadeChoice = "dispute" | "fe_102" | "jansatta_99";

interface CascadeState {
  label: string;
  priceDisplay: string;
  fieldStatus: string;
  sourceFile: string;
  sourcePage: string;
  excerpt: string;
  ocrBadge: string;
  mcapDisplay: string;
  mcapDelta: string;
  verdict: "BLOCKED" | "PASS" | "FAIL";
  verdictLabel: string;
  ceilingDisplay: string;
  revisionLabel: string;
  impactSummary: string;
  strokeColor: string;
  badgeClasses: string;
  noteClasses: string;
}

const STATES: Record<CascadeChoice, CascadeState> = {
  dispute: {
    label: "Open dispute (v1)",
    priceDisplay: "₹102 vs ₹99",
    fieldStatus: "CONFLICT",
    sourceFile: "FE_PriceBand_EN.pdf vs Jansatta_Ad_HI.pdf",
    sourcePage: "Tier 2 · p. 1 (both)",
    excerpt: "Material disagreement detected on offer_price_upper. Precedence guides display only; never resolved silently.",
    ocrBadge: "Human gate open",
    mcapDisplay: "Disputed",
    mcapDelta: "Cannot compute reliably",
    verdict: "BLOCKED",
    verdictLabel: "BLOCKED PENDING REVIEW",
    ceilingDisplay: "₹0 (Blocked)",
    revisionLabel: "v1 immutable · waiting on REVIEWER",
    impactSummary: "Dependent sizing withheld until one authoritative source is selected with rationale.",
    strokeColor: "#E09145",
    badgeClasses: "border-amber-400/50 bg-amber-500/15 text-amber-200",
    noteClasses: "border-amber-400/30 bg-amber-500/10 text-amber-100",
  },
  fe_102: {
    label: "Select Financial Express (₹102)",
    priceDisplay: "₹102.00",
    fieldStatus: "OVERRIDDEN",
    sourceFile: "FE_PriceBand_EN.pdf",
    sourcePage: "p. 1 · Price Band Ad (EN)",
    excerpt: "Cap Price: Rs. 102.00 per equity share",
    ocrBadge: "selected_field_id bound",
    mcapDisplay: "₹2,040.00 Cr",
    mcapDelta: "20 Cr shares × ₹102.00",
    verdict: "PASS",
    verdictLabel: "PASS (>= ₹2,000 Cr)",
    ceilingDisplay: "Subject to rating gate",
    revisionLabel: "v1 preserved -> v2 minted · 8.9 ms",
    impactSummary: "RULE_MIN_MCAP_2000CR evaluates PASS; missing credit rating stays MANUAL_REVIEW (never fabricated).",
    strokeColor: "#34D399",
    badgeClasses: "border-emerald-400/50 bg-emerald-500/15 text-emerald-200",
    noteClasses: "border-emerald-400/30 bg-emerald-500/10 text-emerald-100",
  },
  jansatta_99: {
    label: "Select Jansatta Hindi Ad (₹99)",
    priceDisplay: "₹99.00",
    fieldStatus: "OVERRIDDEN",
    sourceFile: "Jansatta_Ad_HI.pdf",
    sourcePage: "p. 1 · Corrigendum Ad (HI)",
    excerpt: "Revised Price Band: Rs. 95 to Rs. 99 per share (Jansatta)",
    ocrBadge: "rapidocr_hi · selected_field_id bound",
    mcapDisplay: "₹1,980.00 Cr",
    mcapDelta: "₹2,040 Cr -> ₹1,980 Cr (-₹60 Cr)",
    verdict: "FAIL",
    verdictLabel: "PASS -> FAIL (< ₹2,000 Cr)",
    ceilingDisplay: "₹0 (Ineligible)",
    revisionLabel: "v1 preserved -> v2 minted · 8.9 ms",
    impactSummary: "Active citation binds strictly to Jansatta p. 1 (no FE leak). 7 IC sections flagged NEEDS_RE_REVIEW; 2 preserved.",
    strokeColor: "#FB7185",
    badgeClasses: "border-rose-400/50 bg-rose-500/15 text-rose-200",
    noteClasses: "border-rose-400/30 bg-rose-500/10 text-rose-100",
  },
};

export default function InteractiveCascadeDemo() {
  const [choice, setChoice] = useState<CascadeChoice>("dispute");
  const st = STATES[choice];

  return (
    <section
      id="cascade"
      className="relative bg-[#160F24] text-[#FAF8F4] auric-obsidian-grid border-y border-white/10 py-16 md:py-24"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <RevealSection>
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6">
            <div className="max-w-2xl">
              <div className="inline-flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-amber-300/90">
                <span className="h-px w-6 bg-[#C2531A]" aria-hidden="true" />
                Signature innovation · SYNTHETIC DEMO DATA
              </div>
              <h2 className="mt-3 font-serif-display text-3xl sm:text-4xl lg:text-[42px] font-semibold tracking-[-0.02em] leading-[1.1] text-white">
                One price correction.{" "}
                <em className="italic font-semibold text-amber-300">Every dependency rechecked.</em>
              </h2>
              <p className="mt-3 text-[15px] leading-relaxed text-[#CFC4DC]">
                BharatOptics Ltd. (synthetic 20 Cr share Mainboard case) arrives with two competing Tier 2 statutory price-band ads. Click a source below to see how AURIC refuses silent resolution, binds the winning citation, and recomputes downstream limits in 8.9 ms.
              </p>
            </div>
            <Link
              href="/workbench"
              className="inline-flex items-center justify-center gap-2 rounded-md border border-white/20 bg-white/8 hover:bg-white/14 px-4 py-2.5 text-xs font-semibold text-white transition-colors shrink-0 w-fit"
            >
              Run this live in /workbench
              <ArrowRight className="w-3.5 h-3.5 text-amber-300" aria-hidden="true" />
            </Link>
          </div>
        </RevealSection>

        {/* Source selection controls */}
        <RevealSection delayMs={60} className="mt-9">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3" role="group" aria-label="Select BharatOptics authoritative source">
            {(
              [
                {
                  id: "dispute" as const,
                  kicker: "Initial state · v1",
                  title: "Open dispute (₹102 vs ₹99)",
                  meta: "Sizing blocked until REVIEWER decides",
                },
                {
                  id: "fe_102" as const,
                  kicker: "English statutory ad · Tier 2",
                  title: "Financial Express (₹102)",
                  meta: "FE_PriceBand_EN.pdf · p. 1",
                },
                {
                  id: "jansatta_99" as const,
                  kicker: "Hindi corrigendum ad · Tier 2",
                  title: "Jansatta (₹99)",
                  meta: "Jansatta_Ad_HI.pdf · p. 1 · Flips PASS to FAIL",
                },
              ]
            ).map((opt) => {
              const selected = choice === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => setChoice(opt.id)}
                  className={`text-left rounded-lg border px-4 py-3.5 transition-all duration-200 cursor-pointer ${
                    selected
                      ? opt.id === "jansatta_99"
                        ? "border-rose-400 bg-rose-500/12 ring-1 ring-rose-400/50"
                        : opt.id === "fe_102"
                        ? "border-emerald-400 bg-emerald-500/12 ring-1 ring-emerald-400/50"
                        : "border-amber-400 bg-amber-500/12 ring-1 ring-amber-400/50"
                      : "border-white/15 bg-white/[0.04] hover:border-white/30 hover:bg-white/[0.07]"
                  }`}
                >
                  <span className="block font-mono text-[10px] uppercase tracking-wider text-[#BDB0CC]">
                    {opt.kicker}
                  </span>
                  <span className="mt-1 block text-sm font-semibold text-white">
                    {opt.title}
                  </span>
                  <span className="mt-0.5 block font-mono text-[11px] text-[#CFC4DC]">
                    {opt.meta}
                  </span>
                </button>
              );
            })}
          </div>
        </RevealSection>

        {/* Animated 4-node DAG connector bar (desktop) */}
        <div className="hidden lg:block mt-6 mb-2" aria-hidden="true">
          <svg viewBox="0 0 1120 26" className="w-full h-6" fill="none">
            <line x1="140" y1="13" x2="395" y2="13" stroke={st.strokeColor} strokeWidth="1.75" className="auric-flow-dash" />
            <circle cx="140" cy="13" r="4" fill={st.strokeColor} />
            <line x1="420" y1="13" x2="675" y2="13" stroke={st.strokeColor} strokeWidth="1.75" className="auric-flow-dash" />
            <circle cx="420" cy="13" r="4" fill={st.strokeColor} />
            <line x1="700" y1="13" x2="965" y2="13" stroke={st.strokeColor} strokeWidth="1.75" className="auric-flow-dash" />
            <circle cx="700" cy="13" r="4" fill={st.strokeColor} />
            <circle cx="965" cy="13" r="4" fill={st.strokeColor} />
          </svg>
        </div>

        {/* 4-node live cascade readout */}
        <div
          key={choice}
          className="mt-4 lg:mt-0 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 auric-pulse-once"
        >
          {/* Node 1 */}
          <div className="rounded-lg border border-white/15 bg-[#201633] p-4 min-w-0">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[10px] uppercase tracking-wider text-[#BDB0CC]">
                1 · Source citation
              </span>
              <FileText className="w-3.5 h-3.5 text-[#BDB0CC] shrink-0" aria-hidden="true" />
            </div>
            <div className="mt-2 font-mono text-xl font-semibold tabular-nums text-white">
              {st.priceDisplay}
            </div>
            <div className="mt-1 font-mono text-[10.5px] text-amber-200/90 break-words">
              {st.sourceFile}
            </div>
            <div className="mt-1 text-[11px] text-[#BDB0CC]">{st.sourcePage}</div>
            <span className={`mt-2.5 inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[9.5px] font-semibold ${st.badgeClasses}`}>
              {st.fieldStatus} · {st.ocrBadge}
            </span>
          </div>

          {/* Node 2 */}
          <div className="rounded-lg border border-white/15 bg-[#201633] p-4 min-w-0">
            <span className="font-mono text-[10px] uppercase tracking-wider text-[#BDB0CC]">
              2 · Decimal Market Cap
            </span>
            <div className="mt-2 font-mono text-xl font-semibold tabular-nums text-white">
              {st.mcapDisplay}
            </div>
            <div className="mt-1 font-mono text-[11px] text-[#CFC4DC] tabular-nums">
              {st.mcapDelta}
            </div>
            <div className="mt-3 border-t border-white/10 pt-2 text-[11px] text-[#BDB0CC]">
              Exact Python <code className="font-mono text-white/90">Decimal</code> on unrounded post-issue shares.
            </div>
          </div>

          {/* Node 3 */}
          <div className="rounded-lg border border-white/15 bg-[#201633] p-4 min-w-0">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[10px] uppercase tracking-wider text-[#BDB0CC]">
                3 · Policy gate
              </span>
              {st.verdict === "PASS" ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-300 shrink-0" aria-hidden="true" />
              ) : st.verdict === "FAIL" ? (
                <XCircle className="w-4 h-4 text-rose-300 shrink-0" aria-hidden="true" />
              ) : (
                <AlertTriangle className="w-4 h-4 text-amber-300 shrink-0" aria-hidden="true" />
              )}
            </div>
            <div className="mt-2">
              <span className={`inline-flex items-center rounded border px-2 py-1 font-mono text-[11px] font-semibold ${st.badgeClasses}`}>
                {st.verdictLabel}
              </span>
            </div>
            <div className="mt-2 font-mono text-[10.5px] text-[#CFC4DC]">
              RULE_MIN_MCAP_2000CR
            </div>
            <div className="mt-1 text-[11px] text-[#BDB0CC]">
              Mainboard Sec. vi eligibility check runs before headroom sizing.
            </div>
          </div>

          {/* Node 4 */}
          <div className="rounded-lg border border-white/15 bg-[#201633] p-4 min-w-0">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[10px] uppercase tracking-wider text-[#BDB0CC]">
                4 · Ceiling &amp; Revision
              </span>
              <GitCommit className="w-4 h-4 text-amber-300 shrink-0" aria-hidden="true" />
            </div>
            <div className="mt-2 font-mono text-xl font-semibold tabular-nums text-white">
              {st.ceilingDisplay}
            </div>
            <div className="mt-1 font-mono text-[10.5px] text-amber-200/90 tabular-nums">
              {st.revisionLabel}
            </div>
            <div className="mt-3 border-t border-white/10 pt-2 text-[11px] text-[#BDB0CC]">
              {choice === "jansatta_99"
                ? "7 sections NEEDS_RE_REVIEW · 2 preserved"
                : choice === "fe_102"
                ? "v1 dispute retained immutably in SQLite"
                : "No export emits PASS on a disputed input"}
            </div>
          </div>
        </div>

        {/* Bound citation excerpt & governance footer strip */}
        <div className={`mt-4 rounded-lg border px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${st.noteClasses}`}>
          <p className="text-xs leading-relaxed">
            <span className="font-mono font-semibold mr-2">VERBATIM EXCERPT:</span>
            &ldquo;{st.excerpt}&rdquo;
          </p>
          <span className="text-[11px] text-white/80 shrink-0 max-w-md">
            {st.impactSummary}
          </span>
        </div>
      </div>
    </section>
  );
}
