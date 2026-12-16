"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpenCheck,
  Clock,
  Eye,
  FileWarning,
  Maximize2,
  ScanSearch,
  PanelRightClose,
  PanelRightOpen,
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
  collapsed?: boolean;
  onToggleCollapsed?: () => void;
  dealId: string | null;
  selection: EvidenceSelection | null;
  onOpenLightbox: (url: string, title: string, caption: string) => void;
  onSelectRelatedCitation: (citation: SourceCitation, title: string) => void;
}

export const evidenceQualityDescription =
  "Deterministic evidence score based on available signals and parser defaults. It does not estimate the probability that a value is correct.";

export function EvidenceQualityBadge({ score }: { score: number }) {
  const reviewRequired = score <= 0.49;
  const needsReview = score < 0.75;
  const classes = reviewRequired
    ? "bg-rose-50 text-[#9E1F3A] border-rose-200/80"
    : needsReview
      ? "bg-amber-50/70 text-[#92400E] border-amber-200/80"
      : "bg-stone-100 text-stone-700 border-stone-200";

  return (
    <span className={`auric-quality inline-flex flex-wrap items-center gap-1 rounded-md border px-2 py-0.5 text-[10.5px] font-semibold ${classes}`}>
      {needsReview && <AlertTriangle className="w-3 h-3 shrink-0" aria-hidden="true" />}
      <span className="font-mono tabular-nums">
        {(score * 100).toLocaleString("en-IN", { maximumFractionDigits: 2 })}/100
      </span>
      {reviewRequired ? "Review Required" : needsReview ? "Review" : null}
    </span>
  );
}

export default function EvidenceRail({
  collapsed = false,
  onToggleCollapsed,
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

  const collapseButton = <button type="button" onClick={onToggleCollapsed} aria-label="Collapse source evidence" aria-expanded={true} title="Collapse source evidence" className="p-1 rounded hover:bg-[#F1EFE9] text-[#5A5566]"><PanelRightClose className="w-4 h-4" aria-hidden="true" /></button>;
  if (collapsed) return (
    <aside aria-label="Source evidence collapsed" className="w-11 shrink-0 bg-white border-l border-[#E4E0D8] flex justify-center pt-3">
      <button type="button" onClick={onToggleCollapsed} aria-label="Expand source evidence" aria-expanded={false} title="Expand source evidence" className="p-1.5 h-fit rounded hover:bg-[#F1EFE9] text-[#5A5566]"><PanelRightOpen className="w-4 h-4" aria-hidden="true" /></button>
    </aside>
  );

  if (!selection) {
    return (
      <aside
        aria-label="Click-to-Cite Source Evidence Pane"
        className="w-full lg:w-[300px] shrink-0 bg-[#FFFFFF] border-l border-[#E4E0D8] flex flex-col min-h-0"
      >
        <div className="px-4 py-3 border-b border-[#E4E0D8] bg-[#F7F6F2] flex items-center gap-2">
          <ScanSearch className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
          <h2 className="font-sans text-xs font-semibold text-[#5A5566]">
            Source Evidence
          </h2>
          <span className="ml-auto">{collapseButton}</span>
        </div>
        <div className="flex-1 p-6 flex flex-col items-center justify-center text-center">
          <div className="w-12 h-12 rounded-full bg-[#F3EFFA] border border-[#3B185F]/20 flex items-center justify-center mb-3">
            <BookOpenCheck className="w-6 h-6 text-[#3B185F]" aria-hidden="true" />
          </div>
          <h3 className="text-sm font-semibold text-[#180B29]">
            Page-Level Evidence Inspector
          </h3>
          <p className="text-xs text-stone-600 mt-1.5 leading-relaxed max-w-[260px]">
            Select a fact, metric input, or citation to see its source details and any available excerpt or page crop.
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
  const isOverride = selection.validationStatus === "OVERRIDDEN";
  const hasPage = citation.page_number != null && citation.page_number > 0;
  const showGmpBanner =
    hasGmpNotice(selection.title) ||
    hasGmpNotice(selection.caveat) ||
    hasGmpNotice(citation.excerpt) ||
    hasGmpNotice(citation.section);

  const pageLabel = hasPage ? `p. ${citation.page_number}` : "No page cited";

  return (
    <aside
      aria-label="Click-to-Cite Source Evidence Pane"
      className="w-full lg:w-[300px] shrink-0 bg-[#FFFFFF] border-l border-[#E4E0D8] flex flex-col min-h-0"
    >
      {/* Header */}
      <div className="px-4 py-3 border-b border-[#E4E0D8] bg-[#F7F6F2]">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <ScanSearch className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
            <h2 className="font-sans text-xs font-semibold text-[#5A5566]">
              Source Evidence
            </h2>
          </div>
          {collapseButton}
        </div>
        <div className="mt-2">
          <div className="text-xs font-semibold text-[#15121C] leading-snug">
            {selection.title}
          </div>
          {selection.subtitle && (
            <div className="text-[11px] font-mono text-stone-600 mt-0.5 break-all">
              {selection.subtitle}
            </div>
          )}
        </div>
        {selection.valueDisplay && (
          <div className="mt-2 flex items-center justify-between gap-2 rounded-md bg-white border border-[#E4E0D8] px-2.5 py-1.5">
            <span className="text-[10px] uppercase tracking-wider text-stone-500 font-semibold shrink-0">
              Exact Value
            </span>
            <span className="font-mono text-xs font-semibold text-[#15121C] tabular-nums min-w-0 [overflow-wrap:anywhere] text-right">
              {selection.valueDisplay}
            </span>
          </div>
        )}
      </div>

      {/* Scrollable Evidence Body */}
      <div className="flex-1 overflow-y-auto auric-scroll p-3.5 space-y-3">
        {/* Provenance Metadata Grid */}
        <div className="rounded-lg border border-[#E4E0D8] bg-[#F7F6F2] p-2.5 space-y-2 text-xs">
          <div className="flex items-start justify-between gap-2">
            <span className="font-semibold text-[#180B29] break-all leading-snug">
              {citation.file_name || "Unknown source"}
            </span>
            <span className="shrink-0 rounded bg-white text-[#5A5566] border-b border-[#E4E0D8] font-mono text-[10px] font-semibold px-1.5 py-0.5">
              {pageLabel}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {selection.sourceTier && citation.doc_id && (
              <span className="rounded bg-[#F1EFE9] text-[#5A5566] text-[10px] font-semibold px-1.5 py-0.5">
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

          <dl className="grid grid-cols-2 gap-x-2 gap-y-1.5 pt-1 border-t border-[#E4E0D8] text-[11px]">
            <div>
              <dt className="text-stone-500 text-[10px] uppercase">Section</dt>
              <dd className="font-medium text-[#15121C] break-words">
                {citation.section || "—"}
              </dd>
            </div>
            <div>
              <dt className="text-stone-500 text-[10px] uppercase">OCR / Parser</dt>
              <dd className="font-mono text-[11px] text-[#15121C]">
                {citation.ocr_engine || "Unavailable"}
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

        {(selection.confidence !== undefined || selection.caveat) && (
          <div className="rounded-lg border border-[#E4E0D8] bg-white p-2.5 space-y-1.5 text-[11px]">
            {selection.confidence !== undefined && (
              <>
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <h3 className="font-semibold text-[#180B29]">Evidence Quality</h3>
                  {isOverride ? (
                    <span className="font-medium text-stone-600">Reviewer override</span>
                  ) : (
                    <EvidenceQualityBadge score={selection.confidence} />
                  )}
                </div>
                <p className="text-stone-600">
                  {isOverride
                    ? "The reviewer supplied this value. Any linked original citation shows the source evidence before the override."
                    : evidenceQualityDescription}
                </p>
              </>
            )}
            {selection.caveat && (
              <p className="whitespace-pre-line text-[#3B185F]">{selection.caveat}</p>
            )}
          </div>
        )}

        {/* Stale Warning */}
        {selection.isStale && (
          <div
            role="status"
            className="rounded-lg bg-amber-50 border border-amber-200/80 p-2.5 flex items-start gap-2 text-xs text-[#9A3412]"
          >
            <AlertTriangle className="w-4 h-4 text-[#C2531A] shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <div className="font-semibold">Stale Market Snapshot (&gt; 24h)</div>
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
            className="rounded-lg bg-rose-50 border border-rose-200/80 p-2.5 flex items-start gap-2 text-xs text-[#9E1F3A]"
          >
            <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <div className="font-semibold">Unregulated GMP — Non-Reliance Caveat</div>
              <div className="text-[11px] mt-0.5">
                Scheduled banks NEVER rely on unofficial Grey Market Premium (GMP) as an approved investment input or valuation basis.
              </div>
            </div>
          </div>
        )}

        {/* 300-DPI Rendered Page Crop Viewer */}
        <div className="rounded-lg border border-[#E4E0D8] overflow-hidden bg-[#F7F6F2]">
          <div className="px-2.5 py-1.5 bg-white text-[#5A5566] border-b border-[#E4E0D8] flex items-center justify-between text-[11px]">
            <span className="inline-flex items-center gap-1.5 font-semibold">
              <Eye className="w-3.5 h-3.5 text-[#C2531A]" aria-hidden="true" />
              Page Crop · {pageLabel}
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
                className="inline-flex items-center gap-1 rounded bg-white hover:bg-[#F1EFE9] border border-[#E4E0D8] px-2 py-0.5 text-[10px] font-semibold transition-colors cursor-pointer"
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
              aria-label={`Open evidence crop for ${citation.file_name} ${pageLabel}`}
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
                <div className="font-semibold text-[#15121C]">
                  {hasPage ? "Page cited, crop unavailable" : "Page and crop unavailable"}
                </div>
                <p className="text-[11px] text-stone-600 mt-0.5 leading-relaxed">
                  {imgError
                    ? "The linked image could not be loaded."
                    : "A page crop is unavailable for this citation."}
                </p>
              </div>
            </div>
          )}
        </div>

        {/* Verbatim Excerpt */}
        <div className="rounded-lg border border-[#E4E0D8] bg-white p-3">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-[#3B185F] mb-1.5">
            Verbatim Source Excerpt
          </div>
          <blockquote className="text-xs text-[#15121C] leading-relaxed font-mono bg-[#F7F6F2] border-l-3 border-[#3B185F] pl-2.5 py-2 pr-2 rounded-r whitespace-pre-wrap break-words">
            {citation.excerpt || "No text excerpt captured for this record."}
          </blockquote>
        </div>

        {/* Document SHA-256 details when inspecting a DocumentRecord */}
        {selection.document && (
          <div className="rounded-lg border border-[#E4E0D8] bg-[#F7F6F2] p-2.5 text-[11px] space-y-1">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#3B185F]">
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
          <div className="rounded-lg border border-[#E4E0D8] bg-white p-2.5 space-y-1.5">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#3B185F]">
              All Linked Citations ({selection.relatedCitations.length})
            </div>
            <div className="space-y-1">
              {selection.relatedCitations.map((rc, idx) => (
                <button
                  key={`${rc.doc_id}-${rc.page_number}-${idx}`}
                  type="button"
                  onClick={() => onSelectRelatedCitation(rc, selection.title)}
                  className="w-full text-left rounded px-2 py-1.5 text-[11px] bg-[#F7F6F2] hover:bg-[#F3EFFA] border border-[#E4E0D8] flex items-center justify-between gap-2 cursor-pointer"
                >
                  <span className="truncate font-medium text-[#15121C]">{rc.file_name}</span>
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
