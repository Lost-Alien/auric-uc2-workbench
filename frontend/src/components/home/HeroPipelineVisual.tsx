"use client";

import React, { useEffect, useState } from "react";
import { Calculator, FileSearch, ShieldCheck } from "lucide-react";

type PipelineStageId = "extract" | "calculate" | "approve";

const STAGES: {
  id: PipelineStageId;
  index: string;
  tag: string;
  tagTone: string;
  title: string;
  sourceLabel: string;
  icon: typeof FileSearch;
}[] = [
  {
    id: "extract",
    index: "01",
    tag: "[EXTRACTED]",
    tagTone: "bg-[#F3EFFA] text-[#3B185F] border-[#D8CCE8]",
    title: "554-page RHP and NSE parameters",
    sourceLabel: "POSTANCHOR_PARAMETERS_TONBO.pdf · p. 1",
    icon: FileSearch,
  },
  {
    id: "calculate",
    index: "02",
    tag: "[CALCULATED]",
    tagTone: "bg-emerald-50 text-[#0D6E4F] border-emerald-200",
    title: "Python Decimal valuation and lot floor",
    sourceLabel: "calculator.py · policy.py · 0 LLM imports",
    icon: Calculator,
  },
  {
    id: "approve",
    index: "03",
    tag: "HUMAN GATE",
    tagTone: "bg-amber-50 text-[#9A3412] border-amber-200",
    title: "Immutable revision and reviewer sign-off",
    sourceLabel: "SQLite 8 ABORT triggers · REVIEWER-only",
    icon: ShieldCheck,
  },
];

export default function HeroPipelineVisual() {
  const [active, setActive] = useState<PipelineStageId>("extract");
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    if (
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches
    ) {
      return;
    }
    const order: PipelineStageId[] = ["extract", "calculate", "approve"];
    const timer = window.setInterval(() => {
      setActive((curr) => order[(order.indexOf(curr) + 1) % order.length]);
    }, 3600);
    return () => window.clearInterval(timer);
  }, [paused]);

  return (
    <div
      className="relative rounded-xl border border-[#DDD7CB] bg-white shadow-[0_18px_50px_-24px_rgba(22,15,36,0.28)] overflow-hidden"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
    >
      {/* Top chrome bar */}
      <div className="flex items-center justify-between gap-2 border-b border-[#E4E0D8] bg-[#FAF9F5] px-4 py-2.5">
        <div className="flex items-center gap-2 min-w-0">
          <span className="h-2 w-2 rounded-full bg-[#C2531A] shrink-0" aria-hidden="true" />
          <span className="font-mono text-[10.5px] font-medium text-[#5A5566] truncate">
            TONBO REFERENCE CASE · MAINBOARD · OFS ONLY
          </span>
        </div>
        <span className="font-mono text-[10px] font-semibold text-[#0D6E4F] shrink-0">
          112/112 CITED
        </span>
      </div>

      {/* Stage selector strip */}
      <div className="grid grid-cols-3 border-b border-[#E4E0D8] bg-[#F7F6F2]" role="tablist" aria-label="Evidence pipeline stages">
        {STAGES.map((stage) => {
          const isActive = active === stage.id;
          return (
            <button
              key={stage.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => setActive(stage.id)}
              className={`px-3 py-2.5 text-left transition-colors border-b-2 cursor-pointer ${
                isActive
                  ? "border-[#C2531A] bg-white text-[#15121C]"
                  : "border-transparent text-[#5A5566] hover:bg-white/70 hover:text-[#15121C]"
              }`}
            >
              <span className="block font-mono text-[10px] tabular-nums text-[#C2531A]">
                {stage.index}
              </span>
              <span className="block text-[11px] font-semibold leading-tight mt-0.5 truncate">
                {stage.id === "extract"
                  ? "Extract & Cite"
                  : stage.id === "calculate"
                  ? "Decimal Math"
                  : "Human Sign-Off"}
              </span>
            </button>
          );
        })}
      </div>

      {/* Animated stage ledger stack */}
      <div className="p-4 space-y-2.5">
        {/* Stage 1: Extracted */}
        <button
          type="button"
          onClick={() => setActive("extract")}
          className={`w-full text-left rounded-lg border p-3.5 transition-all duration-300 cursor-pointer ${
            active === "extract"
              ? "border-[#3B185F] bg-[#FBF9FD] ring-1 ring-[#3B185F]/15"
              : "border-[#E4E0D8] bg-white hover:border-[#CBC3B6]"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold px-2 py-0.5 rounded border bg-[#F3EFFA] text-[#3B185F] border-[#D8CCE8]">
              <FileSearch className="w-3 h-3" aria-hidden="true" />
              [EXTRACTED]
            </span>
            <span className="font-mono text-[10px] text-[#5A5566] tabular-nums">
              Quality 83.85/100
            </span>
          </div>
          <p className="mt-2 font-mono text-[11px] text-[#15121C] font-medium truncate">
            POSTANCHOR_PARAMETERS_TONBO.pdf · p. 1
          </p>
          <div className="mt-1.5 flex items-center justify-between gap-3">
            <blockquote className="border-l-2 border-[#3B185F]/40 pl-2.5 text-[11.5px] text-[#3B3447] leading-snug">
              &ldquo;Rs. 665 to Rs. 700 per Equity Share&rdquo;
            </blockquote>
            <span className="font-mono text-[10px] text-[#5A5566] shrink-0">
              #57ce4638
            </span>
          </div>
          {active === "extract" && (
            <div className="mt-2.5 overflow-hidden rounded border border-[#E4E0D8] bg-[#F7F6F2] p-1 auric-pulse-once">
              <img
                src="/screenshots/01_tonbo_3pane_300dpi_crop.png"
                alt="Tonbo Imaging extracted fact row beside 300-DPI NSE source crop"
                width={640}
                height={400}
                className="w-full h-28 object-cover object-[85%_68%] rounded-xs"
              />
            </div>
          )}
        </button>

        {/* Flow connector 1 */}
        <div className="flex items-center justify-center h-4" aria-hidden="true">
          <svg width="24" height="16" viewBox="0 0 24 16" fill="none">
            <line
              x1="12"
              y1="0"
              x2="12"
              y2="13"
              stroke={active === "calculate" ? "#0D6E4F" : "#C9C0B1"}
              strokeWidth="1.5"
              className="auric-flow-dash"
            />
            <path d="M8.5 11.5L12 15L15.5 11.5" stroke={active === "calculate" ? "#0D6E4F" : "#C9C0B1"} strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>

        {/* Stage 2: Calculated */}
        <button
          type="button"
          onClick={() => setActive("calculate")}
          className={`w-full text-left rounded-lg border p-3.5 transition-all duration-300 cursor-pointer ${
            active === "calculate"
              ? "border-[#0D6E4F] bg-[#F6FBF9] ring-1 ring-[#0D6E4F]/15"
              : "border-[#E4E0D8] bg-white hover:border-[#CBC3B6]"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold px-2 py-0.5 rounded border bg-emerald-50 text-[#0D6E4F] border-emerald-200">
              <Calculator className="w-3 h-3" aria-hidden="true" />
              [CALCULATED]
            </span>
            <span className="font-mono text-[10px] text-[#0D6E4F] font-semibold">
              Python Decimal · 0 LLM
            </span>
          </div>
          <div className="mt-2.5 grid grid-cols-2 gap-2 font-mono tabular-nums">
            <div className="rounded border border-[#E4E0D8] bg-white px-2.5 py-1.5">
              <span className="block text-[9.5px] uppercase tracking-wider text-[#5A5566]">Market cap</span>
              <span className="block text-[13px] font-semibold text-[#15121C]">₹4,009.75 Cr</span>
            </div>
            <div className="rounded border border-[#E4E0D8] bg-white px-2.5 py-1.5">
              <span className="block text-[9.5px] uppercase tracking-wider text-[#5A5566]">Net offer</span>
              <span className="block text-[13px] font-semibold text-[#15121C]">₹852.09222 Cr</span>
            </div>
            <div className="rounded border border-[#E4E0D8] bg-white px-2.5 py-1.5">
              <span className="block text-[9.5px] uppercase tracking-wider text-[#5A5566]">EV / EBITDA · P/E</span>
              <span className="block text-[12px] font-semibold text-[#3B185F]">39.07x · 78.81x</span>
            </div>
            <div className="rounded border border-[#E4E0D8] bg-white px-2.5 py-1.5">
              <span className="block text-[9.5px] uppercase tracking-wider text-[#5A5566]">Lot 21 floor</span>
              <span className="block text-[12px] font-semibold text-[#0D6E4F]">339,990 sh · 0.5935%</span>
            </div>
          </div>
        </button>

        {/* Flow connector 2 */}
        <div className="flex items-center justify-center h-4" aria-hidden="true">
          <svg width="24" height="16" viewBox="0 0 24 16" fill="none">
            <line
              x1="12"
              y1="0"
              x2="12"
              y2="13"
              stroke={active === "approve" ? "#C2531A" : "#C9C0B1"}
              strokeWidth="1.5"
              className="auric-flow-dash"
            />
            <path d="M8.5 11.5L12 15L15.5 11.5" stroke={active === "approve" ? "#C2531A" : "#C9C0B1"} strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>

        {/* Stage 3: Human Gate */}
        <button
          type="button"
          onClick={() => setActive("approve")}
          className={`w-full text-left rounded-lg border p-3.5 transition-all duration-300 cursor-pointer ${
            active === "approve"
              ? "border-[#C2531A] bg-[#FFF8F4] ring-1 ring-[#C2531A]/15"
              : "border-[#E4E0D8] bg-white hover:border-[#CBC3B6]"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold px-2 py-0.5 rounded border bg-amber-50 text-[#9A3412] border-amber-200">
              <ShieldCheck className="w-3 h-3" aria-hidden="true" />
              HUMAN GATE
            </span>
            <span className="font-mono text-[10px] text-[#9A3412] font-semibold">
              8 ABORT triggers
            </span>
          </div>
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#3B3447]">
            <span>REVIEWER-only sign-off · HTTP 403 for ANALYST/AUDITOR</span>
            <span className="font-mono text-[10px] font-semibold text-[#15121C]">
              560 Excel formulas
            </span>
          </div>
        </button>
      </div>
    </div>
  );
}
