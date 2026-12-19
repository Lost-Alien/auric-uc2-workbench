"use client";

import React, { useState } from "react";
import { Calculator, ShieldCheck, Sparkles } from "lucide-react";
import RevealSection from "./RevealSection";

type PlaneId = "ai" | "decimal" | "governance";

const PLANES: {
  id: PlaneId;
  num: string;
  title: string;
  tagline: string;
  badge: string;
  accent: string;
  borderActive: string;
  modules: string[];
  allowed: string[];
  blocked: string[];
  icon: typeof Sparkles;
}[] = [
  {
    id: "ai",
    num: "01",
    title: "AI plane",
    tagline: "Proposes cited extractions and drafts grounded committee prose.",
    badge: "PUBLIC / LOCAL GUARD",
    accent: "text-[#3B185F]",
    borderActive: "border-[#3B185F] ring-1 ring-[#3B185F]/15",
    modules: [
      "backend/app/extraction/pipeline.py",
      "backend/app/ingestion/ocr_cropper.py",
      "backend/app/llm/provider.py",
    ],
    allowed: [
      "Propose structured fields with physical page, section, and verbatim excerpt.",
      "Run local Apache-2.0 RapidOCR on English and Hindi scans (< 0.75 flagged for human review).",
      "Draft 10-section IC note prose referencing verified fact IDs only.",
    ],
    blocked: [
      "Never computes valuation multiples, shareholding caps, or bid headroom.",
      "Never routes INTERNAL_REDACTED or RESTRICTED files to external cloud APIs.",
      "Never resolves competing source values silently.",
    ],
    icon: Sparkles,
  },
  {
    id: "decimal",
    num: "02",
    title: "Deterministic Python Decimal plane",
    tagline: "Executes all financial math, policy rules, and BFS dependency cascades.",
    badge: "0 LLM / 0 NETWORK",
    accent: "text-[#0D6E4F]",
    borderActive: "border-[#0D6E4F] ring-1 ring-[#0D6E4F]/15",
    modules: [
      "backend/app/engine/calculator.py",
      "backend/app/engine/policy.py",
      "backend/app/engine/cascade.py",
    ],
    allowed: [
      "Compute unrounded Decimal metrics (net offer, M-Cap, EV, EV/EBITDA, unrounded P/E).",
      "Evaluate Mainboard Sec. vi (14 profile rules) and SME Sec. vii (6 profile rules).",
      "Floor strict < 1% / < 5% caps to integer lots (ROUND_FLOOR) and compute pre-bid / post-bid headroom.",
    ],
    blocked: [
      "Zero LLM, HTTP, or socket imports permitted (enforced by CI AST check).",
      "Zero binary float arithmetic for money, share counts, prices, or ratios.",
      "Zero cross-period stub-vs-FY growth calculations (blocked as PERIOD_MISMATCH).",
    ],
    icon: Calculator,
  },
  {
    id: "governance",
    num: "03",
    title: "Human governance and audit plane",
    tagline: "Enforces reviewer authority, immutable history, and export integrity.",
    badge: "8 SQLITE TRIGGERS",
    accent: "text-[#C2531A]",
    borderActive: "border-[#C2531A] ring-1 ring-[#C2531A]/15",
    modules: [
      "backend/app/storage/db.py",
      "backend/app/api/main.py",
      "backend/app/exports/audit_exporter.py",
    ],
    allowed: [
      "Protect document_records, deal_revisions, audit_events, and reviewer_comments via ABORT triggers.",
      "Bind conflict resolution winners via selected_field_id (exact page, excerpt, crop, OCR metadata).",
      "Export role-masked workbooks and audit trails (pre_bid_headroom masked for AUDITOR).",
    ],
    blocked: [
      "Blocks ANALYST and AUDITOR from overrides, conflict resolution, and sign-off (HTTP 403).",
      "Blocks Word/PDF export if unverified numeric prose is unacknowledged (HTTP 409).",
      "Rejects blank rationales and malformed/negative/boolean bid inputs (HTTP 422).",
    ],
    icon: ShieldCheck,
  },
];

export default function ArchitecturePlanesSection() {
  const [activeId, setActiveId] = useState<PlaneId>("decimal");
  const active = PLANES.find((p) => p.id === activeId) ?? PLANES[1];

  return (
    <section id="architecture" className="bg-[#F7F6F2] auric-ledger-bg py-16 md:py-24">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <RevealSection>
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-[#C2531A]">
              <span className="h-px w-6 bg-[#C2531A]" aria-hidden="true" />
              System architecture
            </div>
            <h2 className="mt-3 font-serif-display text-3xl sm:text-4xl lg:text-[42px] font-semibold tracking-[-0.02em] leading-[1.1] text-[#15121C]">
              Three strict planes.{" "}
              <em className="italic font-semibold text-[#3B185F]">No hidden crossover.</em>
            </h2>
            <p className="mt-3 text-[15px] leading-relaxed text-[#5A5566]">
              Language models read text and draft prose. Python Decimal does the arithmetic. Human reviewers hold approval authority. Select a plane to inspect its exact modules and guardrails.
            </p>
          </div>
        </RevealSection>

        <div className="mt-10 grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Selector cards */}
          <div className="lg:col-span-5 flex flex-col gap-3" role="tablist" aria-label="Architectural planes">
            {PLANES.map((plane) => {
              const Icon = plane.icon;
              const isSelected = plane.id === activeId;
              return (
                <button
                  key={plane.id}
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
                  onClick={() => setActiveId(plane.id)}
                  className={`text-left rounded-xl border bg-white p-5 transition-all duration-200 cursor-pointer ${
                    isSelected
                      ? plane.borderActive
                      : "border-[#E4E0D8] hover:border-[#CBC3B6]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <span className={`font-mono text-xs font-semibold tabular-nums ${plane.accent}`}>
                        {plane.num}
                      </span>
                      <Icon className={`w-4 h-4 ${plane.accent}`} aria-hidden="true" />
                    </div>
                    <span className="rounded bg-[#F1EFE9] px-2 py-0.5 font-mono text-[9.5px] font-semibold text-[#5A5566]">
                      {plane.badge}
                    </span>
                  </div>
                  <h3 className="mt-2.5 text-base font-semibold text-[#15121C]">
                    {plane.title}
                  </h3>
                  <p className="mt-1 text-[13px] leading-relaxed text-[#5A5566]">
                    {plane.tagline}
                  </p>
                </button>
              );
            })}
          </div>

          {/* Detail panel */}
          <div
            key={active.id}
            className="lg:col-span-7 rounded-xl border border-[#DDD7CB] bg-white p-6 sm:p-7 shadow-[0_12px_36px_-28px_rgba(22,15,36,0.3)] auric-pulse-once"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E4E0D8] pb-4">
              <div>
                <span className={`font-mono text-[10.5px] font-semibold uppercase tracking-wider ${active.accent}`}>
                  Plane {active.num} · {active.badge}
                </span>
                <h3 className="mt-1 font-serif-display text-2xl font-semibold text-[#15121C]">
                  {active.title}
                </h3>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {active.modules.map((mod) => (
                  <code
                    key={mod}
                    className="rounded border border-[#E4E0D8] bg-[#F7F6F2] px-2 py-1 font-mono text-[10px] text-[#3B185F]"
                  >
                    {mod.replace("backend/app/", "")}
                  </code>
                ))}
              </div>
            </div>

            <div className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-5">
              <div>
                <h4 className="font-mono text-[10.5px] font-semibold uppercase tracking-wider text-[#0D6E4F]">
                  Permitted responsibilities
                </h4>
                <ul className="mt-2.5 space-y-2.5 text-[13px] leading-relaxed text-[#2C2636]">
                  {active.allowed.map((item) => (
                    <li key={item} className="flex gap-2">
                      <span className="mt-2 h-1.5 w-1.5 rounded-full bg-[#0D6E4F] shrink-0" aria-hidden="true" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <h4 className="font-mono text-[10.5px] font-semibold uppercase tracking-wider text-[#9E1F3A]">
                  Hard boundaries enforced
                </h4>
                <ul className="mt-2.5 space-y-2.5 text-[13px] leading-relaxed text-[#2C2636]">
                  {active.blocked.map((item) => (
                    <li key={item} className="flex gap-2">
                      <span className="mt-2 h-1.5 w-1.5 rounded-full bg-[#9E1F3A] shrink-0" aria-hidden="true" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
