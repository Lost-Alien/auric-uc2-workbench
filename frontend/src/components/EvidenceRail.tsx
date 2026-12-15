"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpenCheck,
  Clock,
  Eye,
  FileWarning,
  Maximize2,
  ScanSearch,
  ShieldAlert,
} from "lucide-react";
import { buildCropImageUrl } from "@/lib/api";
import {
  confidentialityBadgeStyle,
  formatIsoTimestamp,
  hasGmpNotice,
  TIER_LABELS,
  validationBadgeStyle,
} from "@/lib/format";
import type { EvidenceSelection, SourceCitation } from "@/lib/types";

interface EvidenceRailProps {
  dealId: string | null;
  selection: EvidenceSelection | null;
  onOpenLightbox: (url: string, title: string, caption: string) => void;
  onSelectRelatedCitation: (citation: SourceCitation, title: string) => void;
}

export default function EvidenceRail({
  dealId,
  selection,
  onOpenLightbox,
  onSelectRelatedCitation,
}: EvidenceRailProps) {
  const [imgError, setImgError] = useState(false);

  const cropUrl =
    dealId && selection?.citation.crop_image_path
      ? buildCropImageUrl(dealId, selection.citation.crop_image_path)
      : null;

  useEffect(() => {
    setImgError(false);
  }, [cropUrl, selection?.citation.doc_id, selection?.citation.page_number]);

  if (!selection) {
    return (
      <aside
        aria-label="Click-to-Cite Source Evidence Pane"
        className="w-full lg:w-[316px] xl:w-[316px] shrink-0 bg-[#FFFFFF] border-l border-[#E3DACB] flex flex-col min-h-0"
      >
        <div className="px-4 py-3 border-b border-[#E3DACB] bg-[#FAF7F2] flex items-center gap-2">
          <ScanSearch className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
          <h2 className="font-serif-display text-sm font-bold text-[#180B29]">
            Click-to-Cite Source Evidence
          </h2>
        </div>
        <div className="flex-1 p-6 flex flex-col items-center justify-center text-center">
          <div className="w-12 h-12 rounded-full bg-[#F3EFFA] border border-[#3B185F]/20 flex items-center justify-center mb-3">
            <BookOpenCheck className="w-6 h-6 text-[#3B185F]" aria-hidden="true" />
          </div>
          <h3 className="text-sm font-semibold text-[#180B29]">
            100% Page-Level Traceability
          </h3>
          <p className="text-xs text-stone-600 mt-1.5 leading-relaxed max-w-[260px]">
            Click any extracted fact, deterministic metric input, conflict candidate,
            document, or IC note citation to view its exact 300-DPI page crop, OCR engine,
            confidence score, and verbatim excerpt.
          </p>
        </div>
      </aside>
    );
  }

  const { citation } = selection;
  const confStyle = selection.confidentiality
    ? confidentialityBadgeStyle(selection.confidentiality)
    : null;
  const valStyle = selection.validationStatus
    ? validationBadgeStyle(selection.validationStatus)
    : null;
  const confidencePct =
    selection.confidence !== undefined ? Math.round(selection.confidence * 100) : null;
  const isLowConf = selection.confidence !== undefined && selection.confidence < 0.75;
  const showGmpBanner =
    hasGmpNotice(selection.title) ||
    hasGmpNotice(selection.caveat) ||
    hasGmpNotice(citation.excerpt) ||
    hasGmpNotice(citation.section);

  const pageLabel =
    citation.page_number !== null && citation.page_number !== undefined
      ? `p. ${citation.page_number}`
      : "Doc-level";

  return (
    <aside
      aria-label="Click-to-Cite Source Evidence Pane"
      className="w-full lg:w-[316px] xl:w-[316px] shrink-0 bg-[#FFFFFF] border-l border-[#E3DACB] flex flex-col min-h-0"
    >
      {/* Header */}
      <div className="px-4 py-3 border-b border-[#E3DACB] bg-[#FAF7F2]">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <ScanSearch className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
            <h2 className="font-serif-display text-sm font-bold text-[#180B29]">
              Source Evidence
            </h2>
          </div>
          <span className="rounded bg-[#3B185F]/10 text-[#3B185F] font-mono text-[10px] font-bold px-2 py-0.5 uppercase">
            {selection.kind}
          </span>
        </div>
        <div className="mt-2">
          <div className="text-xs font-bold text-[#1D1528] leading-snug">
            {selection.title}
          </div>
          {selection.subtitle && (
            <div className="text-[11px] font-mono text-stone-600 mt-0.5 break-all">
              {selection.subtitle}
            </div>
          )}
        </div>
        {selection.valueDisplay && (
          <div className="mt-2 flex items-center justify-between gap-2 rounded-md bg-white border border-[#E3DACB] px-2.5 py-1.5">
            <span className="text-[10px] uppercase tracking-wider text-stone-500 font-semibold">
              Exact Value
            </span>
            <span className="font-mono text-xs font-bold text-[#180B29] tabular-nums">
              {selection.valueDisplay}
            </span>
          </div>
        )}
      </div>

      {/* Scrollable Evidence Body */}
      <div className="flex-1 overflow-y-auto auric-scroll p-3.5 space-y-3">
        {/* Provenance Metadata Grid */}
        <div className="rounded-lg border border-[#E3DACB] bg-[#FAF7F2] p-2.5 space-y-2 text-xs">
          <div className="flex items-start justify-between gap-2">
            <span className="font-semibold text-[#180B29] break-all leading-snug">
              {citation.file_name || "Unknown source"}
            </span>
            <span className="shrink-0 rounded bg-[#180B29] text-white font-mono text-[10px] font-bold px-1.5 py-0.5">
              {pageLabel}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {selection.sourceTier && (
              <span className="rounded bg-[#3B185F] text-white text-[10px] font-semibold px-1.5 py-0.5">
                {TIER_LABELS[selection.sourceTier]}
              </span>
            )}
            {confStyle && (
              <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${confStyle.classes}`}>
                {confStyle.label}
              </span>
            )}
            {valStyle && (
              <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${valStyle.classes}`}>
                {valStyle.label}
              </span>
            )}
          </div>

          <dl className="grid grid-cols-2 gap-x-2 gap-y-1.5 pt-1 border-t border-[#E6DFD1] text-[11px]">
            <div>
              <dt className="text-stone-500 text-[10px] uppercase">Section</dt>
              <dd className="font-medium text-[#1D1528] break-words">
                {citation.section || "—"}
              </dd>
            </div>
            <div>
              <dt className="text-stone-500 text-[10px] uppercase">OCR / Parser</dt>
              <dd className="font-mono text-[11px] text-[#1D1528]">
                {citation.ocr_engine || "pdfplumber"}
              </dd>
            </div>
            <div>
              <dt className="text-stone-500 text-[10px] uppercase">Confidence</dt>
              <dd
                className={`font-mono font-semibold tabular-nums ${
                  isLowConf ? "text-[#C2410C]" : "text-[#0D6E4F]"
                }`}
              >
                {confidencePct !== null ? `${confidencePct}%` : "N/A"}
                {isLowConf ? " (Review)" : ""}
              </dd>
            </div>
            <div>
              <dt className="text-stone-500 text-[10px] uppercase">Retrieved At</dt>
              <dd className="font-mono text-[10.5px] text-stone-700 inline-flex items-center gap-1">
                <Clock className="w-3 h-3 text-stone-400 shrink-0" aria-hidden="true" />
                {formatIsoTimestamp(citation.retrieved_at || selection.document?.retrieved_at)}
              </dd>
            </div>
          </dl>
        </div>

        {/* Stale Warning */}
        {selection.isStale && (
          <div
            role="status"
            className="rounded-lg bg-amber-50 border border-amber-400 p-2.5 flex items-start gap-2 text-xs text-[#9A3412]"
          >
            <AlertTriangle className="w-4 h-4 text-[#E5621B] shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <div className="font-bold">Stale Market Snapshot (&gt; 24h)</div>
              <div className="text-[11px] mt-0.5">
                Public market data exceeded freshness threshold. Verify live NSE/BSE feed before IC approval.
              </div>
            </div>
          </div>
        )}

        {/* GMP Non-Reliance Regulatory Caveat */}
        {showGmpBanner && (
          <div
            role="note"
            className="rounded-lg bg-rose-50 border border-rose-300 p-2.5 flex items-start gap-2 text-xs text-[#9E1F3A]"
          >
            <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <div className="font-bold">Unregulated GMP — Non-Reliance Caveat</div>
              <div className="text-[11px] mt-0.5">
                Scheduled banks NEVER rely on unofficial Grey Market Premium (GMP) as an approved investment input or valuation basis.
              </div>
            </div>
          </div>
        )}

        {/* General Field Caveat */}
        {selection.caveat && (
          <div className="rounded-lg bg-[#F3EFFA] border border-[#3B185F]/25 p-2.5 text-[11px] text-[#3B185F]">
            <span className="font-bold uppercase text-[10px] block mb-0.5">
              Governance Note / Caveat
            </span>
            {selection.caveat}
          </div>
        )}

        {/* 300-DPI Rendered Page Crop Viewer */}
        <div className="rounded-lg border border-[#E3DACB] overflow-hidden bg-[#FAF7F2]">
          <div className="px-2.5 py-1.5 bg-[#180B29] text-white flex items-center justify-between text-[11px]">
            <span className="inline-flex items-center gap-1.5 font-semibold">
              <Eye className="w-3.5 h-3.5 text-[#E5621B]" aria-hidden="true" />
              300-DPI Evidence Crop
            </span>
            {cropUrl && !imgError && (
              <button
                type="button"
                onClick={() =>
                  onOpenLightbox(
                    cropUrl,
                    `${citation.file_name} (${pageLabel})`,
                    citation.section || selection.title
                  )
                }
                className="inline-flex items-center gap-1 rounded bg-white/12 hover:bg-white/22 px-2 py-0.5 text-[10px] font-semibold transition-colors cursor-pointer"
              >
                <Maximize2 className="w-3 h-3" aria-hidden="true" />
                Zoom
              </button>
            )}
          </div>

          {cropUrl && !imgError ? (
            <button
              type="button"
              onClick={() =>
                onOpenLightbox(
                  cropUrl,
                  `${citation.file_name} (${pageLabel})`,
                  citation.section || selection.title
                )
              }
              aria-label={`Open zoomed 300-DPI page crop for ${citation.file_name} ${pageLabel}`}
              className="group relative block w-full bg-white p-2 cursor-zoom-in"
            >
              <img
                src={cropUrl}
                alt={`Evidence crop from ${citation.file_name} ${pageLabel}`}
                onError={() => setImgError(true)}
                className="w-full h-auto max-h-[260px] object-contain rounded border border-stone-200"
              />
              <span className="absolute bottom-3 right-3 rounded bg-[#180B29]/85 text-white text-[10px] font-semibold px-2 py-1 opacity-90 group-hover:opacity-100">
                Click to Zoom
              </span>
            </button>
          ) : (
            <div className="p-3.5 text-xs text-stone-600 bg-white flex items-start gap-2.5">
              <FileWarning className="w-4 h-4 text-[#3B185F] shrink-0 mt-0.5" aria-hidden="true" />
              <div>
                <div className="font-semibold text-[#1D1528]">
                  Structured Text-Only Citation
                </div>
                <p className="text-[11px] text-stone-600 mt-0.5 leading-relaxed">
                  {cropUrl
                    ? "Page crop image unavailable on backend crop store; showing verbatim source excerpt below."
                    : "Extracted from structured deck, JSON snapshot, or manual override record (no raster PDF crop)."}
                </p>
              </div>
            </div>
          )}
        </div>

        {/* Verbatim Excerpt */}
        <div className="rounded-lg border border-[#E3DACB] bg-white p-3">
          <div className="text-[10px] font-bold uppercase tracking-wider text-[#3B185F] mb-1.5">
            Verbatim Source Excerpt
          </div>
          <blockquote className="text-xs text-[#1D1528] leading-relaxed font-mono bg-[#FAF7F2] border-l-3 border-[#3B185F] pl-2.5 py-2 pr-2 rounded-r whitespace-pre-wrap break-words">
            {citation.excerpt || "No text excerpt captured for this record."}
          </blockquote>
        </div>

        {/* Document SHA-256 details when inspecting a DocumentRecord */}
        {selection.document && (
          <div className="rounded-lg border border-[#E3DACB] bg-[#FAF7F2] p-2.5 text-[11px] space-y-1">
            <div className="text-[10px] font-bold uppercase tracking-wider text-[#3B185F]">
              Cryptographic Hash (SHA-256)
            </div>
            <div className="font-mono text-[10px] text-stone-700 break-all">
              {selection.document.sha256}
            </div>
            <div className="text-stone-600">
              Owner: <span className="font-semibold">{selection.document.source_owner}</span> ·
              Version: <span className="font-semibold">{selection.document.version_or_date}</span>
            </div>
          </div>
        )}

        {/* Related Citations (when inspecting a Metric or IC Section) */}
        {selection.relatedCitations && selection.relatedCitations.length > 1 && (
          <div className="rounded-lg border border-[#E3DACB] bg-white p-2.5 space-y-1.5">
            <div className="text-[10px] font-bold uppercase tracking-wider text-[#3B185F]">
              All Linked Citations ({selection.relatedCitations.length})
            </div>
            <div className="space-y-1">
              {selection.relatedCitations.map((rc, idx) => (
                <button
                  key={`${rc.doc_id}-${rc.page_number}-${idx}`}
                  type="button"
                  onClick={() => onSelectRelatedCitation(rc, selection.title)}
                  className="w-full text-left rounded px-2 py-1.5 text-[11px] bg-[#FAF7F2] hover:bg-[#F3EFFA] border border-[#E8E0D2] flex items-center justify-between gap-2 cursor-pointer"
                >
                  <span className="truncate font-medium text-[#1D1528]">{rc.file_name}</span>
                  <span className="font-mono text-[10px] text-[#3B185F] shrink-0">
                    {rc.page_number ? `p.${rc.page_number}` : "doc"}
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
