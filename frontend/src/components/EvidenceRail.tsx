"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpenCheck,
  Check,
  Clock,
  Copy,
  Eye,
  FileWarning,
  Maximize2,
  PanelRightClose,
  PanelRightOpen,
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
      ? "bg-amber-50 text-[#92400E] border-amber-200/80"
      : "bg-stone-100 text-[#3A3545] border-stone-200";

  return (
    <span className={`auric-quality inline-flex flex-wrap items-center gap-1 rounded-full border px-2 py-0.5 text-[10.5px] font-semibold ${classes}`}>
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
  const [copiedHash, setCopiedHash] = useState(false);

  const cropUrl =
    dealId && selection?.citation.crop_image_path
      ? buildCropImageUrl(dealId, selection.citation.crop_image_path)
      : null;

  useEffect(() => {
    setImgError(false);
    setCopiedHash(false);
  }, [cropUrl, selection?.citation.doc_id, selection?.citation.page_number]);

  const collapseButton = (
    <button
      type="button"
      onClick={onToggleCollapsed}
      aria-label="Collapse source evidence"
      aria-expanded={true}
      title="Collapse source evidence"
      className="auric-press p-1 rounded-lg hover:bg-white text-[#5A5566] cursor-pointer"
    >
      <PanelRightClose className="w-4 h-4" aria-hidden="true" />
    </button>
  );

  if (collapsed) {
    return (
      <aside aria-label="Source evidence collapsed" className="auric-wb-rail w-11 shrink-0 border-l border-[#E4DFD4] flex justify-center pt-3">
        <button
          type="button"
          onClick={onToggleCollapsed}
          aria-label="Expand source evidence"
          aria-expanded={false}
          title="Expand source evidence"
          className="auric-press p-1.5 h-fit rounded-lg hover:bg-white text-[#5A5566] cursor-pointer"
        >
          <PanelRightOpen className="w-4 h-4" aria-hidden="true" />
        </button>
      </aside>
    );
  }

  if (!selection) {
    return (
      <aside
        aria-label="Click-to-Cite Source Evidence Pane"
        className="auric-wb-rail w-full lg:w-[320px] shrink-0 border-l border-[#E4DFD4] flex flex-col min-h-0"
      >
        <div className="px-4 py-3.5 border-b border-[#E6E1D8] flex items-center gap-2">
          <ScanSearch className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
          <h2 className="font-sans text-[11px] font-semibold tracking-wide text-[#3A3545]">
            Source Evidence
          </h2>
          <span className="ml-auto">{collapseButton}</span>
        </div>
        <div className="flex-1 p-6 flex flex-col items-center justify-center text-center">
          <div className="w-12 h-12 rounded-2xl bg-[#F3EFFA] border border-[#3B185F]/15 flex items-center justify-center mb-3 shadow-xs">
            <BookOpenCheck className="w-6 h-6 text-[#3B185F]" aria-hidden="true" />
          </div>
          <h3 className="text-sm font-semibold text-[#15121C]">
            Page-Level Evidence Inspector
          </h3>
          <p className="text-xs text-[#5A5566] mt-1.5 leading-relaxed max-w-[240px]">
            Select any fact, metric input, or citation to view its physical page crop and verbatim excerpt.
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
  const qualityPct = selection.confidence !== undefined
    ? Math.max(0, Math.min(100, selection.confidence * 100))
    : null;
  const qualityBarTone =
    selection.confidence !== undefined && selection.confidence <= 0.49
      ? "bg-[#9E1F3A]"
      : selection.confidence !== undefined && selection.confidence < 0.75
        ? "bg-[#C2531A]"
        : "bg-[#0D6E4F]";

  async function handleCopySha() {
    if (!selection?.document?.sha256) return;
    try {
      await navigator.clipboard.writeText(selection.document.sha256);
      setCopiedHash(true);
      setTimeout(() => setCopiedHash(false), 1800);
    } catch {
      /* Clipboard unavailable in non-secure context */
    }
  }

  return (
    <aside
      aria-label="Click-to-Cite Source Evidence Pane"
      className="auric-wb-rail w-full lg:w-[320px] shrink-0 border-l border-[#E4DFD4] flex flex-col min-h-0"
    >
      {/* Header & Hero Exact Value Card */}
      <div className="px-4 py-3.5 border-b border-[#E6E1D8] bg-gradient-to-b from-[#F5F1FA]/80 to-[#FBFAF7]/90">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <ScanSearch className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
            <h2 className="font-sans text-[11px] font-semibold tracking-wide text-[#3A3545]">
              Source Evidence
            </h2>
          </div>
          {collapseButton}
        </div>
        <div className="mt-2.5">
          <div className="text-[13px] font-semibold text-[#15121C] leading-snug">
            {selection.title}
          </div>
          {selection.subtitle && (
            <div className="text-[10.5px] font-mono text-[#6B6577] mt-0.5 break-all">
              {selection.subtitle}
            </div>
          )}
        </div>
        {selection.valueDisplay && (
          <div className="mt-3 rounded-xl bg-white border border-[#E2DCD1] shadow-[0_2px_10px_rgba(21,18,28,0.04)] px-3 py-2.5">
            <div className="text-[9.5px] uppercase tracking-wider text-[#6B6577] font-semibold">
              Exact Value
            </div>
            <div className="mt-0.5 font-mono text-lg font-bold text-[#15121C] tabular-nums [overflow-wrap:anywhere]">
              {selection.valueDisplay}
            </div>
          </div>
        )}
      </div>

      {/* Scrollable Evidence Body */}
      <div className="flex-1 overflow-y-auto auric-scroll p-3.5 space-y-3">
        {/* 300-DPI Rendered Page Crop Viewer (clean, unobstructed at rest) */}
        <div className="auric-wb-card overflow-hidden">
          <div className="px-3 py-2 border-b border-[#ECE7DD] flex items-center justify-between text-[11px]">
            <span className="inline-flex items-center gap-1.5 font-semibold text-[#3A3545]">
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
                className="auric-press inline-flex items-center gap-1 rounded-full bg-[#F6F4EE] hover:bg-[#ECE7DD] border border-[#E2DCD1] px-2.5 py-0.5 text-[10px] font-semibold text-[#3B185F] transition-colors cursor-pointer"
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
              className="group relative block w-full p-2 cursor-zoom-in text-left"
            >
              <div className="auric-doc-loupe rounded-lg p-1.5">
                <img
                  src={cropUrl}
                  alt={`Evidence crop from ${citation.file_name} ${pageLabel}`}
                  onError={() => setImgError(true)}
                  className="w-full h-auto max-h-[240px] object-contain"
                />
              </div>
              <span
                aria-hidden="true"
                className="pointer-events-none absolute bottom-4 right-4 rounded-full border border-white/20 bg-[#0D0816]/80 px-2.5 py-1 text-[10px] font-medium text-white opacity-0 backdrop-blur-md transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100"
              >
                Click to zoom
              </span>
            </button>
          ) : (
            <div className="p-3.5 text-xs text-[#5A5566] flex items-start gap-2.5">
              <FileWarning className="w-4 h-4 text-[#3B185F] shrink-0 mt-0.5" aria-hidden="true" />
              <div>
                <div className="font-semibold text-[#15121C]">
                  {hasPage ? "Page cited, crop unavailable" : "Page and crop unavailable"}
                </div>
                <p className="text-[11px] text-[#5A5566] mt-0.5 leading-relaxed">
                  {imgError
                    ? "The linked image could not be loaded."
                    : "A page crop is unavailable for this citation."}
                </p>
              </div>
            </div>
          )}
        </div>

        {/* Provenance Metadata Card */}
        <div className="auric-wb-card p-3 space-y-2.5 text-xs">
          <div className="flex items-start justify-between gap-2">
            <span className="font-semibold text-[#15121C] break-all leading-snug text-[11.5px]">
              {citation.file_name || "Unknown source"}
            </span>
            <span className="shrink-0 rounded-full bg-[#F6F4EE] text-[#3B185F] border border-[#E2DCD1] font-mono text-[10px] font-semibold px-2 py-0.5">
              {pageLabel}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {selection.sourceTier && citation.doc_id && (
              <span className="rounded-full bg-[#F3EFFA] text-[#3B185F] text-[10px] font-semibold px-2 py-0.5">
                {TIER_LABELS[selection.sourceTier]}
              </span>
            )}
            {confStyle && (
              <span className={`px-2 py-0.5 text-[10px] font-semibold ${confStyle.classes}`}>
                {confStyle.label}
              </span>
            )}
            {valStyle && (
              <span className={`px-2 py-0.5 text-[10px] font-semibold ${valStyle.classes}`}>
                {valStyle.label}
              </span>
            )}
          </div>

          <dl className="grid grid-cols-2 gap-x-2 gap-y-2 pt-2 border-t border-[#ECE7DD] text-[11px]">
            <div>
              <dt className="text-[#6B6577] text-[9.5px] uppercase tracking-wider">Section</dt>
              <dd className="font-medium text-[#15121C] break-words mt-0.5">
                {citation.section || "-"}
              </dd>
            </div>
            <div>
              <dt className="text-[#6B6577] text-[9.5px] uppercase tracking-wider">Parser / OCR</dt>
              <dd className="font-mono text-[10.5px] text-[#15121C] mt-0.5">
                {citation.ocr_engine || "Unavailable"}
              </dd>
            </div>
            <div className="col-span-2">
              <dt className="text-[#6B6577] text-[9.5px] uppercase tracking-wider">Retrieved</dt>
              <dd className="font-mono text-[10.5px] text-[#474152] inline-flex items-center gap-1 mt-0.5">
                <Clock className="w-3 h-3 text-[#8E8799] shrink-0" aria-hidden="true" />
                {formatIsoTimestamp(citation.retrieved_at || selection.document?.retrieved_at)}
              </dd>
            </div>
          </dl>
        </div>

        {/* Visual Evidence Quality Meter */}
        {(selection.confidence !== undefined || selection.caveat) && (
          <div className="auric-wb-card p-3 space-y-2 text-[11px]">
            {selection.confidence !== undefined && (
              <>
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <h3 className="font-semibold text-[#15121C]">Evidence Quality</h3>
                  {isOverride ? (
                    <span className="rounded-full bg-[#F3EFFA] px-2 py-0.5 text-[10px] font-semibold text-[#3B185F]">
                      Reviewer override
                    </span>
                  ) : (
                    <EvidenceQualityBadge score={selection.confidence} />
                  )}
                </div>
                {!isOverride && qualityPct !== null && (
                  <div className="pt-0.5" title={evidenceQualityDescription}>
                    <div className="relative h-1.5 w-full rounded-full bg-[#ECE7DD]">
                      <div
                        aria-hidden="true"
                        className="absolute -bottom-0.5 -top-0.5 left-3/4 z-10 w-[1.5px] bg-[#C2531A]"
                        title="75 review threshold"
                      />
                      <div
                        className={`h-full rounded-full ${qualityBarTone}`}
                        style={{ width: `${qualityPct}%` }}
                      />
                    </div>
                    <div className="mt-1 flex items-center justify-between text-[9.5px] text-[#6B6577]">
                      <span>Deterministic parser score (not probability)</span>
                      <span className="font-mono text-[#9A3412]">75 gate</span>
                    </div>
                  </div>
                )}
                {isOverride && (
                  <p className="text-[#5A5566] leading-relaxed">
                    Reviewer-supplied value; linked citation preserves the prior source evidence.
                  </p>
                )}
              </>
            )}
            {selection.caveat && (
              <p className="whitespace-pre-line text-[10.5px] text-[#4B2D6E] bg-[#F6F2FB] rounded-lg px-2.5 py-1.5 leading-relaxed">
                {selection.caveat}
              </p>
            )}
          </div>
        )}

        {/* Stale Warning */}
        {selection.isStale && (
          <div
            role="status"
            className="rounded-2xl bg-amber-50 border border-amber-200/80 p-3 flex items-start gap-2 text-xs text-[#9A3412]"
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
            className="rounded-2xl bg-rose-50 border border-rose-200/80 p-3 flex items-start gap-2 text-xs text-[#9E1F3A]"
          >
            <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <div className="font-semibold">Unregulated GMP: Non-Reliance Caveat</div>
              <div className="text-[11px] mt-0.5">
                Scheduled banks never rely on unofficial Grey Market Premium (GMP) as an approved investment input or valuation basis.
              </div>
            </div>
          </div>
        )}

        {/* Verbatim Excerpt */}
        <div className="auric-wb-card p-3">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-[#3B185F] mb-1.5">
            Verbatim Source Excerpt
          </div>
          <blockquote className="text-[11.5px] text-[#15121C] leading-relaxed font-mono bg-[#F6F4EE] border-l-2 border-[#3B185F] pl-2.5 py-2 pr-2 rounded-r-lg whitespace-pre-wrap break-words">
            {citation.excerpt || "No text excerpt captured for this record."}
          </blockquote>
        </div>

        {/* Document SHA-256 details with 1-click copy */}
        {selection.document && (
          <div className="auric-wb-card p-3 text-[11px] space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-[#3B185F]">
                SHA-256 Fingerprint
              </span>
              <button
                type="button"
                onClick={() => void handleCopySha()}
                className="auric-press inline-flex items-center gap-1 rounded-full bg-[#F6F4EE] hover:bg-[#ECE7DD] px-2 py-0.5 text-[10px] font-semibold text-[#3B185F] transition-colors cursor-pointer"
              >
                {copiedHash ? (
                  <>
                    <Check className="w-3 h-3 text-[#0D6E4F]" aria-hidden="true" />
                    Copied
                  </>
                ) : (
                  <>
                    <Copy className="w-3 h-3" aria-hidden="true" />
                    Copy
                  </>
                )}
              </button>
            </div>
            <div className="font-mono text-[10px] text-[#474152] break-all rounded-lg bg-[#F6F4EE] px-2 py-1.5">
              {selection.document.sha256}
            </div>
            <div className="text-[10.5px] text-[#5A5566]">
              Owner: <span className="font-semibold text-[#15121C]">{selection.document.source_owner}</span> ·
              Version: <span className="font-semibold text-[#15121C]">{selection.document.version_or_date}</span>
            </div>
          </div>
        )}

        {/* Related Citations */}
        {selection.relatedCitations && selection.relatedCitations.length > 1 && (
          <div className="auric-wb-card p-3 space-y-1.5">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#3B185F]">
              All Linked Citations ({selection.relatedCitations.length})
            </div>
            <div className="space-y-1">
              {selection.relatedCitations.map((rc, idx) => (
                <button
                  key={`${rc.doc_id}-${rc.page_number}-${idx}`}
                  type="button"
                  onClick={() => onSelectRelatedCitation(rc, selection.title)}
                  className="auric-press w-full text-left rounded-xl px-2.5 py-1.5 text-[11px] bg-[#F6F4EE] hover:bg-[#F3EFFA] border border-[#E6E1D8] flex items-center justify-between gap-2 transition-colors cursor-pointer"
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
