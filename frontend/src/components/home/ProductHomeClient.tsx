"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, Lock, Scale, ShieldCheck } from "lucide-react";
import ArchitecturePlanesSection from "./ArchitecturePlanesSection";
import HeroPipelineVisual from "./HeroPipelineVisual";
import InteractiveCascadeDemo from "./InteractiveCascadeDemo";
import RevealSection from "./RevealSection";
import WorkbenchGallerySection from "./WorkbenchGallerySection";

const TEAM = [
  { name: "Dev Kumar Sharma", role: "Lead · Architecture, UI & integration" },
  { name: "Abhay Gupta", role: "Ingestion, OCR & extraction" },
  { name: "Ayushi Sehgal", role: "API, audit storage & exports" },
  { name: "Saket Jain", role: "Engine QA, formulas & benchmarking" },
];

export default function ProductHomeClient() {
  return (
    <div className="min-h-screen bg-[#F7F6F2] text-[#15121C] flex flex-col">
      {/* Sticky executive header matching /workbench */}
      <header className="sticky top-0 z-40 h-14 bg-[#160F24]/95 backdrop-blur-sm border-b border-white/10 text-white">
        <div className="mx-auto max-w-7xl h-full px-5 sm:px-8 flex items-center justify-between gap-4">
          <Link href="/" className="flex items-center gap-2.5 shrink-0">
            <img
              src="/auric-icon.png"
              alt=""
              width={26}
              height={26}
              className="rounded object-contain"
            />
            <span className="font-semibold tracking-tight text-sm">AURIC</span>
            <span className="hidden sm:inline font-mono text-[10px] text-white/55 border-l border-white/15 pl-2.5">
              AUreka 2026 · Track UC2
            </span>
          </Link>

          <nav className="hidden lg:flex items-center gap-6 text-xs text-white/75" aria-label="Primary">
            <a href="#cascade" className="hover:text-white transition-colors">
              Live Cascade
            </a>
            <a href="#architecture" className="hover:text-white transition-colors">
              Architecture
            </a>
            <a href="#workbench-preview" className="hover:text-white transition-colors">
              Workbench
            </a>
            <a href="#benchmarks" className="hover:text-white transition-colors">
              Benchmarks
            </a>
            <a href="#governance" className="hover:text-white transition-colors">
              Governance
            </a>
          </nav>

          <Link
            href="/workbench"
            className="inline-flex items-center gap-1.5 rounded-md bg-[#C2531A] hover:bg-[#A94615] text-white text-xs font-semibold px-3.5 py-2 transition-colors shrink-0"
          >
            <span>Launch Live Workbench</span>
            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
          </Link>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero section */}
        <section className="relative auric-ledger-bg border-b border-[#E4E0D8] py-14 sm:py-20 lg:py-24 overflow-x-clip">
          <div className="mx-auto max-w-7xl px-5 sm:px-8 grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
            <div className="lg:col-span-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#D8D1C4] bg-white px-3 py-1 font-mono text-[10.5px] font-medium text-[#3B185F]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#0D6E4F]" aria-hidden="true" />
                AU Small Finance Bank · DCM Review Workbench
              </div>

              <h1 className="mt-5 font-serif-display text-4xl sm:text-5xl lg:text-[56px] font-semibold tracking-[-0.025em] leading-[1.05] text-[#15121C]">
                Auditable IPO workings.{" "}
                <em className="italic font-semibold text-[#3B185F]">Built for committee review.</em>
              </h1>

              <p className="mt-5 text-[16px] leading-[1.65] text-[#4C4658] max-w-[54ch]">
                AURIC turns an IPO document pack into cited facts, exact Python Decimal calculations, segment-specific policy checks, and a tagged draft IC note. Every source conflict stays blocked for a human reviewer, and every revision remains immutable.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link
                  href="/workbench"
                  className="inline-flex items-center gap-2 rounded-md bg-[#C2531A] hover:bg-[#A94615] text-white text-sm font-semibold px-5 py-3 shadow-sm transition-colors"
                >
                  Launch Live Workbench
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </Link>
                <a
                  href="#architecture"
                  className="inline-flex items-center gap-2 rounded-md border border-[#CBC3B6] bg-white hover:bg-[#FAF9F5] text-[#15121C] text-sm font-semibold px-5 py-3 transition-colors"
                >
                  Inspect Architecture
                </a>
              </div>

              <dl className="mt-9 grid grid-cols-3 gap-4 border-t border-[#DDD7CB] pt-5 font-mono tabular-nums">
                <div>
                  <dt className="text-[10px] uppercase tracking-wider text-[#5A5566]">Tonbo ref. case</dt>
                  <dd className="mt-1 text-sm sm:text-lg font-semibold text-[#15121C] whitespace-nowrap">560 formulas</dd>
                  <dd className="text-[10.5px] text-[#0D6E4F]">0 LibreOffice errors</dd>
                </div>
                <div>
                  <dt className="text-[10px] uppercase tracking-wider text-[#5A5566]">11-RHP corpus</dt>
                  <dd className="mt-1 text-sm sm:text-lg font-semibold text-[#15121C] whitespace-nowrap">627/627</dd>
                  <dd className="text-[10.5px] text-[#5A5566]">strict traces</dd>
                </div>
                <div>
                  <dt className="text-[10px] uppercase tracking-wider text-[#5A5566]">CI verified</dt>
                  <dd className="mt-1 text-sm sm:text-lg font-semibold text-[#15121C] whitespace-nowrap">275 tests</dd>
                  <dd className="text-[10.5px] text-[#0D6E4F]">5/5 Ubuntu gates</dd>
                </div>
              </dl>
            </div>

            <div className="lg:col-span-6 min-w-0">
              <HeroPipelineVisual />
            </div>
          </div>
        </section>

        {/* Interactive Signature Innovation Demo */}
        <InteractiveCascadeDemo />

        {/* Three Strict Architectural Planes */}
        <ArchitecturePlanesSection />

        {/* Live Workbench Preview Gallery */}
        <WorkbenchGallerySection />

        {/* Strictly Scoped Proof & Benchmark Strip */}
        <section id="benchmarks" className="bg-[#F7F6F2] py-16 md:py-24">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <RevealSection>
              <div className="max-w-2xl">
                <div className="inline-flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-[#C2531A]">
                  <span className="h-px w-6 bg-[#C2531A]" aria-hidden="true" />
                  Scoped evidence and benchmarks
                </div>
                <h2 className="mt-3 font-serif-display text-3xl sm:text-4xl lg:text-[42px] font-semibold tracking-[-0.02em] leading-[1.1] text-[#15121C]">
                  Measured results,{" "}
                  <em className="italic font-semibold text-[#3B185F]">with stated denominators.</em>
                </h2>
                <p className="mt-3 text-[15px] leading-relaxed text-[#5A5566]">
                  Every figure below carries its exact dataset scope and disclosure. These are scoped evaluation results, not independent bank validation.
                </p>
              </div>
            </RevealSection>

            <div className="mt-10 grid grid-cols-1 lg:grid-cols-3 gap-5">
              {/* Card 1: Tonbo reference case */}
              <RevealSection delayMs={0} className="rounded-xl border border-[#DDD7CB] bg-white p-6 flex flex-col">
                <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#3B185F]">
                  Tonbo reference case · official pack
                </div>
                <div className="mt-2 font-serif-display text-3xl font-semibold text-[#15121C] tabular-nums">
                  35/35 · 13/13 · 112/112
                </div>
                <p className="mt-1 text-xs text-[#5A5566]">
                  Public-gold fields, gold metrics, and material source links.
                </p>
                <dl className="mt-5 space-y-2.5 border-t border-[#E4E0D8] pt-4 text-xs flex-1">
                  <div className="flex justify-between gap-3">
                    <dt className="text-[#5A5566]">Excel IPO Working</dt>
                    <dd className="font-mono font-semibold text-[#0D6E4F] text-right tabular-nums">
                      560 formulas · 0 errors
                    </dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-[#5A5566]">Decimal oracle match</dt>
                    <dd className="font-mono font-semibold text-[#15121C] tabular-nums">10/10 configured cells</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-[#5A5566]">Policy &amp; IC note</dt>
                    <dd className="font-mono font-semibold text-[#15121C] tabular-nums">12/12 clauses · 10/10 sections</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-[#5A5566]">Estimated time reduction</dt>
                    <dd className="font-mono font-semibold text-[#3B185F] tabular-nums">89.5% (cached path)</dd>
                  </div>
                </dl>
                <p className="mt-4 border-t border-[#E4E0D8] pt-3 text-[11px] leading-relaxed text-[#5A5566]">
                  89.5% uses 8.101s cached rerun + 3.745s export + estimated 25.0m human review vs assumed 240.0m baseline. Cold ingest is separately 78.828s.
                </p>
              </RevealSection>

              {/* Card 2: 11-RHP public SEBI corpus */}
              <RevealSection delayMs={70} className="rounded-xl border border-[#DDD7CB] bg-white p-6 flex flex-col">
                <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#0D6E4F]">
                  11-RHP public SEBI corpus · 5,610 pages
                </div>
                <div className="mt-2 font-serif-display text-3xl font-semibold text-[#15121C] tabular-nums">
                  39/39 emitted · 39/44 exact
                </div>
                <p className="mt-1 text-xs text-[#5A5566]">
                  6-holdout gold set (44 primary-source PDF labels; 5 explicit abstentions).
                </p>
                <dl className="mt-5 space-y-2.5 border-t border-[#E4E0D8] pt-4 text-xs flex-1">
                  <div className="flex justify-between gap-3">
                    <dt className="text-[#5A5566]">Zero-crash rate</dt>
                    <dd className="font-mono font-semibold text-[#0D6E4F] tabular-nums">11/11 (100.00%)</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-[#5A5566]">Strict excerpt traces</dt>
                    <dd className="font-mono font-semibold text-[#15121C] tabular-nums">627/627 · 0 red flags</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-[#5A5566]">Emitted precision</dt>
                    <dd className="font-mono font-semibold text-[#0D6E4F] tabular-nums">100.00% (0 sign/scale errors)</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-[#5A5566]">Exact accuracy</dt>
                    <dd className="font-mono font-semibold text-[#3B185F] tabular-nums">88.64% (pre-fix 36/44)</dd>
                  </div>
                </dl>
                <p className="mt-4 border-t border-[#E4E0D8] pt-3 text-[11px] leading-relaxed text-[#5A5566]">
                  Disclosure: the universal FY YYYY-YY fix used holdout feedback (moving 36/44 to 39/44 exact). Missing mandatory values stay null for review.
                </p>
              </RevealSection>

              {/* Card 3: Engineering verification & zero-AGPL stack */}
              <RevealSection delayMs={140} className="rounded-xl border border-[#DDD7CB] bg-white p-6 flex flex-col">
                <div className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#C2531A]">
                  Engineering verification &amp; licensing
                </div>
                <div className="mt-2 font-serif-display text-3xl font-semibold text-[#15121C] tabular-nums">
                  275 tests · 5/5 CI green
                </div>
                <p className="mt-1 text-xs text-[#5A5566]">
                  Zero-AGPL core dependency stack with automated license and privacy gates.
                </p>
                <dl className="mt-5 space-y-2.5 border-t border-[#E4E0D8] pt-4 text-xs flex-1">
                  <div className="flex justify-between items-baseline gap-3">
                    <dt className="text-[#5A5566] shrink-0">PDF &amp; OCR</dt>
                    <dd className="font-mono font-semibold text-[#15121C] text-right">pypdfium2 · RapidOCR</dd>
                  </div>
                  <div className="flex justify-between items-baseline gap-3">
                    <dt className="text-[#5A5566] shrink-0">Exports</dt>
                    <dd className="font-mono font-semibold text-[#15121C] text-right">openpyxl · LibreOffice</dd>
                  </div>
                  <div className="flex justify-between items-baseline gap-3">
                    <dt className="text-[#5A5566] shrink-0">Ubuntu CI</dt>
                    <dd className="font-mono font-semibold text-[#0D6E4F] text-right whitespace-nowrap">5/5 gates green</dd>
                  </div>
                  <div className="flex justify-between items-baseline gap-3">
                    <dt className="text-[#5A5566] shrink-0">Engine purity</dt>
                    <dd className="font-mono font-semibold text-[#0D6E4F] text-right whitespace-nowrap">AST (0 LLM imports)</dd>
                  </div>
                </dl>
                <p className="mt-4 border-t border-[#E4E0D8] pt-3 text-[11px] leading-relaxed text-[#5A5566]">
                  Core library selections avoid PyMuPDF/fitz and surya-ocr weights. Third-party notices and model weights require separate bank license review.
                </p>
              </RevealSection>
            </div>
          </div>
        </section>
      </main>

      {/* Trust Boundary, Deployment Path & Team Footer */}
      <footer id="governance" className="bg-[#160F24] text-[#FAF8F4] border-t border-white/10 py-14">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 pb-10 border-b border-white/10">
            <div className="rounded-lg border border-white/12 bg-white/[0.04] p-5">
              <div className="flex items-center gap-2 text-amber-300 font-mono text-[10.5px] uppercase tracking-wider">
                <Lock className="w-3.5 h-3.5" aria-hidden="true" />
                Local trust boundary
              </div>
              <p className="mt-2.5 text-xs leading-relaxed text-[#CFC4DC]">
                RESTRICTED and INTERNAL_REDACTED files route solely to local GPU inference or deterministic offline_mock. Known bank baselines and pre_bid_headroom are masked for AUDITOR views and exports.
              </p>
            </div>

            <div className="rounded-lg border border-white/12 bg-white/[0.04] p-5">
              <div className="flex items-center gap-2 text-emerald-300 font-mono text-[10.5px] uppercase tracking-wider">
                <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                Honest pilot path
              </div>
              <p className="mt-2.5 text-xs leading-relaxed text-[#CFC4DC]">
                Prototype RBAC uses caller-selected X-User-Role headers. Production bank deployment replaces headers with bank SSO, trusted role assignment, and VPC infrastructure (ECS, RDS PostgreSQL, KMS, private Bedrock or local GPU).
              </p>
            </div>

            <div className="rounded-lg border border-white/12 bg-white/[0.04] p-5">
              <div className="flex items-center gap-2 text-rose-200 font-mono text-[10.5px] uppercase tracking-wider">
                <Scale className="w-3.5 h-3.5" aria-hidden="true" />
                Human decision mandate
              </div>
              <p className="mt-2.5 text-xs leading-relaxed text-[#CFC4DC]">
                AURIC is decision-support software. Unregulated GMP never drives valuation or compliance. Every investment decision, override, conflict resolution, and IC sign-off belongs to a human reviewer.
              </p>
            </div>
          </div>

          <div className="mt-8 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-x-6 gap-y-3">
              {TEAM.map((m) => (
                <div key={m.name}>
                  <div className="text-xs font-semibold text-white">{m.name}</div>
                  <div className="text-[11px] text-[#BDB0CC]">{m.role}</div>
                </div>
              ))}
            </div>

            <Link
              href="/workbench"
              className="inline-flex items-center justify-center gap-2 rounded-md bg-[#C2531A] hover:bg-[#A94615] text-white text-xs font-semibold px-4 py-2.5 transition-colors w-fit shrink-0"
            >
              Launch Live Workbench
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
          </div>

          <div className="mt-8 pt-6 border-t border-white/10 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[11px] text-[#BDB0CC]">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" aria-hidden="true" />
              <span>Team The Orchestrators · AUreka Hackathon 2026 · Track UC2 · Decision-support only</span>
            </div>
            <span>Copyright (c) Dev Kumar Sharma</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
