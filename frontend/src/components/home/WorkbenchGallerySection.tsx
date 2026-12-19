"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowRight, FileSpreadsheet, FileText, History, ShieldAlert } from "lucide-react";
import RevealSection from "./RevealSection";

type GalleryTab = "evidence" | "policy" | "cascade" | "exports";

export default function WorkbenchGallerySection() {
  const [tab, setTab] = useState<GalleryTab>("evidence");
  const [policyVariant, setPolicyVariant] = useState<"mainboard" | "sme">("mainboard");
  const [cascadeVariant, setCascadeVariant] = useState<"toast" | "diff">("toast");

  const activeImage =
    tab === "evidence"
      ? {
          src: "/screenshots/01_tonbo_3pane_300dpi_crop.png",
          alt: "Tonbo Imaging India Limited extracted facts beside the 300-DPI NSE source crop and SHA-256 hash",
          caption: "Tonbo official reference case · 10 documents · 554-page RHP · POSTANCHOR_PARAMETERS_TONBO.pdf p. 1",
          detail: "Click any fact row to open the physical page crop, verbatim excerpt, OCR parser tag, and deterministic Evidence Quality breakdown.",
        }
      : tab === "policy"
      ? policyVariant === "mainboard"
        ? {
            src: "/screenshots/02_tonbo_policy_bid_simulator.png",
            alt: "Tonbo Mainboard Sec. vi policy table displaying all six columns unclipped at 1280px width",
            caption: "Tonbo Mainboard · Sec. vi · 14 profile rules · All 6 columns visible at 1280px",
            detail: "FAIL, CONDITIONAL, and MANUAL_REVIEW rules appear first above the Bid Sizing simulator, with separate Pre-Bid Headroom and Post-Bid Headroom columns.",
          }
        : {
            src: "/screenshots/04_sme_sec_vii_track.png",
            alt: "NovaPrecision synthetic SME Sec. vii policy table showing Rs 292.50 Cr pre-bid and Rs 287.50 Cr post-bid headroom",
            caption: "NovaPrecision · Sec. vii SME · 6 rules · SYNTHETIC DEMO DATA (public ₹19,500 Cr baseline)",
            detail: "Separate SME policy track with lot 1,200, market-maker check, and exact Decimal headroom (₹292.50 Cr pre-bid, ₹287.50 Cr post-bid on a ₹5.00 Cr bid).",
          }
      : cascadeVariant === "toast"
      ? {
          src: "/screenshots/05_live_dag_cascade_toast.png",
          alt: "Live BFS cascade toast after selecting Jansatta Hindi ad Rs 99 cap price on BharatOptics",
          caption: "BharatOptics · SYNTHETIC DEMO DATA · Live BFS cascade toast (v1 -> v2)",
          detail: "Selecting Jansatta_Ad_HI.pdf (₹99) recomputes dependent metrics, flips market cap PASS -> FAIL, flags 7 affected IC sections, and preserves 2 unaffected sections.",
        }
      : {
          src: "/screenshots/03_synthetic_cascade_version_diff.png",
          alt: "Immutable v1 to v2 revision comparison showing Jansatta_Ad_HI.pdf bound in Source Evidence rail",
          caption: "BharatOptics · SYNTHETIC DEMO DATA · Immutable v1 -> v2 comparison",
          detail: "Side-by-side revision diff confirms the winning citation, excerpt, and crop point strictly to Jansatta_Ad_HI.pdf p. 1, with v1 retained in SQLite.",
        };

  return (
    <section id="workbench-preview" className="bg-white border-y border-[#E4E0D8] py-16 md:py-24">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <RevealSection>
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
            <div className="max-w-2xl">
              <div className="inline-flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-[#C2531A]">
                <span className="h-px w-6 bg-[#C2531A]" aria-hidden="true" />
                Live workbench preview · clean-room captures
              </div>
              <h2 className="mt-3 font-serif-display text-3xl sm:text-4xl lg:text-[42px] font-semibold tracking-[-0.02em] leading-[1.1] text-[#15121C]">
                Built for committee scrutiny,{" "}
                <em className="italic font-semibold text-[#3B185F]">not demo theater.</em>
              </h2>
            </div>
            <Link
              href="/workbench"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#3B185F] hover:text-[#C2531A] transition-colors shrink-0"
            >
              Open interactive workbench
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
          </div>
        </RevealSection>

        {/* Gallery tabs */}
        <div
          className="mt-8 flex flex-wrap items-center justify-between gap-3 border-b border-[#E4E0D8] pb-3"
        >
          <div className="flex flex-wrap gap-2" role="tablist" aria-label="Workbench preview views">
            {(
              [
                { id: "evidence" as const, label: "300-DPI Evidence" },
                { id: "policy" as const, label: "Mainboard & SME Policy" },
                { id: "cascade" as const, label: "Cascade & Diff" },
                { id: "exports" as const, label: "Auditable Exports" },
              ]
            ).map((item) => {
              const selected = tab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onClick={() => setTab(item.id)}
                  className={`rounded-md px-3.5 py-2 text-xs font-semibold transition-colors cursor-pointer ${
                    selected
                      ? "bg-[#3B185F] text-white"
                      : "bg-[#F7F6F2] text-[#5A5566] hover:bg-[#ECE8E0] hover:text-[#15121C]"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </div>

          {tab === "policy" && (
            <div className="inline-flex rounded-md border border-[#E4E0D8] bg-[#F7F6F2] p-0.5 text-[11px] font-medium">
              <button
                type="button"
                onClick={() => setPolicyVariant("mainboard")}
                className={`rounded px-2.5 py-1 cursor-pointer ${
                  policyVariant === "mainboard" ? "bg-white text-[#3B185F] shadow-xs" : "text-[#5A5566]"
                }`}
              >
                Tonbo Mainboard (14)
              </button>
              <button
                type="button"
                onClick={() => setPolicyVariant("sme")}
                className={`rounded px-2.5 py-1 cursor-pointer ${
                  policyVariant === "sme" ? "bg-white text-[#3B185F] shadow-xs" : "text-[#5A5566]"
                }`}
              >
                SME Sec. vii (6)
              </button>
            </div>
          )}

          {tab === "cascade" && (
            <div className="inline-flex rounded-md border border-[#E4E0D8] bg-[#F7F6F2] p-0.5 text-[11px] font-medium">
              <button
                type="button"
                onClick={() => setCascadeVariant("toast")}
                className={`rounded px-2.5 py-1 cursor-pointer ${
                  cascadeVariant === "toast" ? "bg-white text-[#3B185F] shadow-xs" : "text-[#5A5566]"
                }`}
              >
                Live Cascade Toast
              </button>
              <button
                type="button"
                onClick={() => setCascadeVariant("diff")}
                className={`rounded px-2.5 py-1 cursor-pointer ${
                  cascadeVariant === "diff" ? "bg-white text-[#3B185F] shadow-xs" : "text-[#5A5566]"
                }`}
              >
                Immutable v1 to v2 Diff
              </button>
            </div>
          )}
        </div>

        {/* Active preview */}
        {tab !== "exports" ? (
          <figure key={`${tab}-${policyVariant}-${cascadeVariant}`} className="mt-6 auric-pulse-once">
            <div className="overflow-hidden rounded-xl border border-[#D8D1C4] bg-[#F7F6F2] p-2 sm:p-3 shadow-[0_18px_46px_-30px_rgba(22,15,36,0.3)]">
              <img
                src={activeImage.src}
                alt={activeImage.alt}
                width={1920}
                height={1200}
                className="w-full h-auto rounded-lg border border-[#E4E0D8] bg-white"
              />
            </div>
            <figcaption className="mt-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
              <span className="font-mono text-[11px] font-semibold text-[#3B185F]">
                {activeImage.caption}
              </span>
              <span className="text-[#5A5566] max-w-xl sm:text-right">
                {activeImage.detail}
              </span>
            </figcaption>
          </figure>
        ) : (
          <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 auric-pulse-once">
            {[
              {
                icon: FileSpreadsheet,
                format: ".xlsx",
                title: "Excel IPO Working",
                stat: "560 live formulas",
                body: "Recalculated in headless LibreOffice with 0 errors and 10/10 configured Python Decimal oracle cells matched (SME demo: 288 formulas, 0 errors). Full Lineage sheet retained.",
                tag: "[CALCULATED]",
              },
              {
                icon: FileText,
                format: ".docx / .pdf",
                title: "Draft IC Note",
                stat: "10 tagged sections",
                body: "Separates [EXTRACTED], [CALCULATED], and [AI NARRATIVE] content. Unacknowledged unverified numeric prose blocks Word/PDF export with HTTP 409.",
                tag: "[AI NARRATIVE]",
              },
              {
                icon: ShieldAlert,
                format: ".csv",
                title: "Exceptions Register",
                stat: "Zero silent drops",
                body: "Preserves open and resolved conflicts, missing mandatory fields, stale snapshots, and policy breaches with severity, competing candidates, and rationale.",
                tag: "REVIEW REQUIRED",
              },
              {
                icon: History,
                format: ".csv / .json",
                title: "Audit Trail Ledger",
                stat: "Append-only history",
                body: "Records actor, role, action, target, before value, after value, rationale, source file, timestamp, and immutable revision ID. Restricted values masked for AUDITOR.",
                tag: "v1 PRESERVED",
              },
            ].map((card) => {
              const Icon = card.icon;
              return (
                <div
                  key={card.title}
                  className="rounded-xl border border-[#E4E0D8] bg-[#FAF9F5] p-5 flex flex-col"
                >
                  <div className="flex items-center justify-between gap-2">
                    <Icon className="w-5 h-5 text-[#3B185F]" aria-hidden="true" />
                    <span className="font-mono text-[10.5px] font-semibold text-[#C2531A]">
                      {card.format}
                    </span>
                  </div>
                  <h3 className="mt-4 text-base font-semibold text-[#15121C]">
                    {card.title}
                  </h3>
                  <div className="mt-1 font-mono text-lg font-semibold text-[#3B185F] tabular-nums">
                    {card.stat}
                  </div>
                  <p className="mt-2.5 text-[12.5px] leading-relaxed text-[#5A5566] flex-1">
                    {card.body}
                  </p>
                  <span className="mt-4 inline-flex w-fit rounded border border-[#E4E0D8] bg-white px-2 py-0.5 font-mono text-[9.5px] font-semibold text-[#5A5566]">
                    {card.tag}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
