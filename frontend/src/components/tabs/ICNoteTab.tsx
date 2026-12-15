"use client";

import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Eye,
  Flag,
  Lock,
  MessageSquarePlus,
  Send,
  ShieldCheck,
  Sparkles,
  UserCheck,
} from "lucide-react";
import { AuricApiError } from "@/lib/api";
import {
  formatExactFieldValue,
  formatIntegerGrouping,
  formatIsoTimestamp,
  sectionStatusBadgeStyle,
} from "@/lib/format";
import type {
  AnchorInvestorRow,
  CalculatedMetricRecord,
  ExtractedFieldRecord,
  ICNoteSection,
  PeerCompanyRow,
  ReviewerComment,
  SectionReviewStatus,
  SourceCitation,
  UserRole,
} from "@/lib/types";

interface ICNoteTabProps {
  sections: ICNoteSection[];
  fields: ExtractedFieldRecord[];
  metrics: CalculatedMetricRecord[];
  comments: ReviewerComment[];
  anchorRows: AnchorInvestorRow[];
  peerRows: PeerCompanyRow[];
  role: UserRole;
  isHistoricalView: boolean;
  onInspectField: (field: ExtractedFieldRecord) => void;
  onInspectMetric: (metric: CalculatedMetricRecord) => void;
  onInspectCitation: (citation: SourceCitation, sectionName: string) => void;
  onUpdateSectionStatus: (
    sectionKey: string,
    status: SectionReviewStatus,
    reason: string
  ) => Promise<void>;
  onAcknowledgeProse: (sectionKey: string, reason: string) => Promise<void>;
  onAddComment: (sectionKey: string, body: string) => Promise<void>;
}

export default function ICNoteTab({
  sections,
  fields,
  metrics,
  comments,
  anchorRows,
  peerRows,
  role,
  isHistoricalView,
  onInspectField,
  onInspectMetric,
  onInspectCitation,
  onUpdateSectionStatus,
  onAcknowledgeProse,
  onAddComment,
}: ICNoteTabProps) {
  const [busySectionKey, setBusySectionKey] = useState<string | null>(null);
  const [sectionErrors, setSectionErrors] = useState<Record<string, string>>({});
  const [proseReasons, setProseReasons] = useState<Record<string, string>>({});
  const [commentDrafts, setCommentDrafts] = useState<Record<string, string>>({});
  const [commentBusy, setCommentBusy] = useState<string | null>(null);

  // Human-Only IC Sign-Off state (explicitly uninitialized / never pre-selected)
  const [humanSignoffName, setHumanSignoffName] = useState("");
  const [humanSignoffRemarks, setHumanSignoffRemarks] = useState("");

  const isAuditor = role === "AUDITOR";

  const fieldsById = useMemo(() => {
    const map = new Map<string, ExtractedFieldRecord>();
    for (const f of fields) map.set(f.field_id, f);
    return map;
  }, [fields]);

  const metricsById = useMemo(() => {
    const map = new Map<string, CalculatedMetricRecord>();
    for (const m of metrics) map.set(m.metric_id, m);
    return map;
  }, [metrics]);

  const commentsBySection = useMemo(() => {
    const map = new Map<string, ReviewerComment[]>();
    for (const c of comments) {
      if (c.target_type === "SECTION") {
        const list = map.get(c.target_key) || [];
        list.push(c);
        map.set(c.target_key, list);
      }
    }
    return map;
  }, [comments]);

  const sortedSections = useMemo(
    () => [...sections].sort((a, b) => a.order_index - b.order_index),
    [sections]
  );

  async function handleProseAcknowledgement(event: React.FormEvent, sec: ICNoteSection) {
    event.preventDefault();
    const reason = proseReasons[sec.section_id]?.trim();
    if (!reason || busySectionKey || role !== "REVIEWER" || isHistoricalView) return;

    setBusySectionKey(sec.section_key);
    setSectionErrors((prev) => ({ ...prev, [sec.section_key]: "" }));
    try {
      await onAcknowledgeProse(sec.section_key, reason);
      setProseReasons((prev) => ({ ...prev, [sec.section_id]: "" }));
    } catch (err) {
      const message = err instanceof Error ? err.message : "Unable to acknowledge the prose override.";
      setSectionErrors((prev) => ({ ...prev, [sec.section_key]: message }));
    } finally {
      setBusySectionKey(null);
    }
  }

  async function handleStatusAction(
    sectionKey: string,
    status: SectionReviewStatus
  ) {
    setBusySectionKey(sectionKey);
    setSectionErrors((prev) => ({ ...prev, [sectionKey]: "" }));
    try {
      const reason =
        status === "APPROVED"
          ? "Reviewer verified extracted facts, deterministic calculations, and citations."
          : "Flagged by reviewer for factual or narrative revision before IC circulation.";
      await onUpdateSectionStatus(sectionKey, status, reason);
    } catch (err) {
      const msg =
        err instanceof AuricApiError
          ? `HTTP ${err.status}: ${err.detail}`
          : err instanceof Error
          ? err.message
          : "Status update failed.";
      setSectionErrors((prev) => ({ ...prev, [sectionKey]: msg }));
    } finally {
      setBusySectionKey(null);
    }
  }

  async function handleCommentSubmit(e: React.FormEvent, sectionKey: string) {
    e.preventDefault();
    const body = (commentDrafts[sectionKey] || "").trim();
    if (!body) return;
    setCommentBusy(sectionKey);
    setSectionErrors((prev) => ({ ...prev, [sectionKey]: "" }));
    try {
      await onAddComment(sectionKey, body);
      setCommentDrafts((prev) => ({ ...prev, [sectionKey]: "" }));
    } catch (err) {
      const msg =
        err instanceof AuricApiError
          ? `HTTP ${err.status}: ${err.detail}`
          : err instanceof Error
          ? err.message
          : "Failed to post comment.";
      setSectionErrors((prev) => ({ ...prev, [sectionKey]: msg }));
    } finally {
      setCommentBusy(null);
    }
  }

  const approvedCount = sortedSections.filter((s) => s.reviewer_status === "APPROVED").length;
  const staleCount = sortedSections.filter((s) => s.reviewer_status === "NEEDS_RE_REVIEW").length;

  return (
    <div className="space-y-4">
      {/* IC Note Evidence Tag Legend & Progress Header */}
      <div className="rounded-lg bg-white border border-[#E3DACB] p-3.5 flex flex-wrap items-center justify-between gap-3 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
            <h2 className="font-serif-display text-base font-bold text-[#180B29]">
              Draft Investment Committee Note (10 Standard Sections)
            </h2>
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px]">
            <span className="inline-flex items-center rounded bg-indigo-50 border border-indigo-200 px-2 py-0.5 font-mono text-[10px] font-bold text-[#3A3EA3]">
              [EXTRACTED]
            </span>
            <span className="inline-flex items-center rounded bg-emerald-50 border border-emerald-200 px-2 py-0.5 font-mono text-[10px] font-bold text-[#0D6E4F]">
              [CALCULATED]
            </span>
            <span className="inline-flex items-center rounded bg-[#F3EFFA] border border-[#3B185F]/25 px-2 py-0.5 font-mono text-[10px] font-bold text-[#3B185F]">
              [AI NARRATIVE]
            </span>
            <span className="text-stone-500">
              Click any fact, metric, or citation pill to verify its source page crop.
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <span className="rounded-md bg-emerald-50 border border-emerald-200 px-2.5 py-1 font-mono font-bold text-[#0D6E4F] tabular-nums">
            {approvedCount} / {sortedSections.length} Approved
          </span>
          {staleCount > 0 && (
            <span className="rounded-md bg-amber-100 border border-amber-400 px-2.5 py-1 font-mono font-bold text-[#B45309] tabular-nums">
              {staleCount} Needs Re-Review
            </span>
          )}
        </div>
      </div>

      {/* 10 Standard IC Sections */}
      {sortedSections.map((sec) => {
        const statusStyle = sectionStatusBadgeStyle(sec.reviewer_status);
        const linkedFields = sec.verified_facts
          .map((id) => fieldsById.get(id))
          .filter((f): f is ExtractedFieldRecord => Boolean(f));
        const linkedMetrics = sec.calculated_facts
          .map((id) => metricsById.get(id))
          .filter((m): m is CalculatedMetricRecord => Boolean(m));
        const secComments = commentsBySection.get(sec.section_key) || [];
        const isBusy = busySectionKey === sec.section_key;
        const proseBlocked = sec.is_applicable && !sec.prose_numeric_verified &&
          !sec.prose_override_acknowledged && sec.unverified_tokens.length > 0;
        const proseReason = proseReasons[sec.section_id] ?? "";

        return (
          <article
            key={sec.section_id}
            className={`rounded-xl bg-white border shadow-xs overflow-hidden ${
              sec.reviewer_status === "NEEDS_RE_REVIEW"
                ? "border-amber-400 ring-1 ring-amber-300"
                : sec.reviewer_status === "APPROVED"
                ? "border-emerald-200"
                : "border-[#E3DACB]"
            }`}
          >
            {/* Section Title Bar */}
            <div className="px-4 py-3 bg-[#FAF7F2] border-b border-[#E3DACB] flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="w-6 h-6 rounded bg-[#180B29] text-white font-mono text-xs font-bold flex items-center justify-center shrink-0 tabular-nums">
                  {String(sec.order_index).padStart(2, "0")}
                </span>
                <div className="min-w-0">
                  <h3 className="font-serif-display text-sm font-bold text-[#180B29] truncate">
                    {sec.section_name}
                  </h3>
                  <span className="font-mono text-[10px] text-stone-500">
                    {sec.section_key} · rev v{sec.revision_id}
                  </span>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {!sec.is_applicable && (
                  <span className="rounded bg-stone-200 border border-stone-300 px-2 py-0.5 font-mono text-[10px] font-bold text-stone-700">
                    NOT APPLICABLE
                  </span>
                )}

                <span
                  className={`rounded px-2 py-0.5 text-[10px] font-bold tracking-wide ${statusStyle.classes}`}
                >
                  {statusStyle.label}
                </span>

                <button
                  type="button"
                  disabled={isAuditor || isHistoricalView || isBusy}
                  onClick={() => void handleStatusAction(sec.section_key, "APPROVED")}
                  title={isAuditor ? "AUDITOR role is strictly read-only" : "Mark section approved"}
                  className="inline-flex items-center gap-1 rounded-md bg-[#0D6E4F] hover:bg-[#09553c] disabled:opacity-45 disabled:cursor-not-allowed text-white px-2.5 py-1 text-[11px] font-semibold transition-colors cursor-pointer"
                >
                  {isAuditor ? (
                    <Lock className="w-3 h-3" aria-hidden="true" />
                  ) : (
                    <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                  )}
                  Approve Section
                </button>

                <button
                  type="button"
                  disabled={isAuditor || isHistoricalView || isBusy}
                  onClick={() => void handleStatusAction(sec.section_key, "REJECTED")}
                  title={isAuditor ? "AUDITOR role is strictly read-only" : "Flag section for revision"}
                  className="inline-flex items-center gap-1 rounded-md border border-rose-300 bg-white hover:bg-rose-50 disabled:opacity-45 disabled:cursor-not-allowed text-[#9E1F3A] px-2.5 py-1 text-[11px] font-semibold transition-colors cursor-pointer"
                >
                  <Flag className="w-3 h-3" aria-hidden="true" />
                  Flag for Revision
                </button>
              </div>
            </div>

            {/* Cascade Stale Re-Review Banner */}
            {sec.reviewer_status === "NEEDS_RE_REVIEW" && (
              <div
                role="status"
                className="px-4 py-2.5 bg-amber-50 border-b border-amber-300 flex items-start gap-2 text-xs text-[#9A3412]"
              >
                <AlertTriangle className="w-4 h-4 text-[#E5621B] shrink-0 mt-0.5" aria-hidden="true" />
                <div>
                  <span className="font-bold">Selectively Invalidated by DAG Cascade: </span>
                  <span>
                    {sec.stale_reason ||
                      "Upstream fact or metric changed in the latest revision. Re-verify before re-approving."}
                  </span>
                </div>
              </div>
            )}

            {sectionErrors[sec.section_key] && (
              <div role="alert" className="px-4 py-2 bg-rose-50 border-b border-rose-200 text-xs text-[#9E1F3A] font-medium">
                {sectionErrors[sec.section_key]}
              </div>
            )}

            {/* Section Evidence Body */}
            <div className="p-4 space-y-3 text-xs">
              {/* [EXTRACTED] Block */}
              {linkedFields.length > 0 && (
                <div className="rounded-lg bg-indigo-50/55 border border-indigo-200/80 p-3 space-y-2">
                  <div className="text-[10px] font-mono font-bold uppercase tracking-wider text-[#3A3EA3]">
                    [EXTRACTED] Verified Source Facts ({linkedFields.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {linkedFields.map((f) => (
                      <button
                        key={f.field_id}
                        type="button"
                        onClick={() => onInspectField(f)}
                        className="inline-flex items-center gap-1.5 rounded-md bg-white hover:bg-indigo-50 border border-indigo-200 px-2.5 py-1 text-[11px] text-[#1D1528] shadow-2xs cursor-pointer"
                      >
                        <span className="text-stone-600">{f.field_name}:</span>
                        <span className="font-mono font-bold text-[#3A3EA3] tabular-nums">
                          {formatExactFieldValue(f.value, f.unit)}
                        </span>
                        {f.citation.page_number !== null && (
                          <span className="font-mono text-[9.5px] text-stone-400">
                            [p.{f.citation.page_number}]
                          </span>
                        )}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* [CALCULATED] Block */}
              {linkedMetrics.length > 0 && (
                <div className="rounded-lg bg-emerald-50/55 border border-emerald-200/80 p-3 space-y-2">
                  <div className="text-[10px] font-mono font-bold uppercase tracking-wider text-[#0D6E4F]">
                    [CALCULATED] Deterministic Python Decimal Outputs ({linkedMetrics.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {linkedMetrics.map((m) => (
                      <button
                        key={m.metric_id}
                        type="button"
                        onClick={() => onInspectMetric(m)}
                        className="inline-flex items-center gap-1.5 rounded-md bg-white hover:bg-emerald-50 border border-emerald-200 px-2.5 py-1 text-[11px] text-[#1D1528] shadow-2xs cursor-pointer"
                      >
                        <span className="text-stone-600">{m.metric_name}:</span>
                        <span className="font-mono font-bold text-[#0D6E4F] tabular-nums">
                          {m.display_value}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* [AI NARRATIVE] Block */}
              <div className="rounded-lg bg-[#F3EFFA]/65 border border-[#3B185F]/20 p-3.5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[10px] font-mono font-bold uppercase tracking-wider text-[#3B185F]">
                    <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                    [AI NARRATIVE] Grounded Drafting Plane
                  </span>

                  {sec.prose_numeric_verified ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-300 px-2 py-0.5 text-[10px] font-bold text-[#0D6E4F]">
                      <ShieldCheck className="w-3 h-3" aria-hidden="true" />
                      Prose Numbers Verified
                    </span>
                  ) : sec.prose_override_acknowledged && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 border border-amber-400 px-2 py-0.5 text-[10px] font-bold text-[#B45309]">
                      <AlertTriangle className="w-3 h-3" aria-hidden="true" />
                      Prose Override Acknowledged
                    </span>
                  )}
                </div>

                <p className="text-[12.5px] text-[#1D1528] leading-relaxed whitespace-pre-line">
                  {sec.narrative || "No narrative drafted for this section."}
                </p>

                {!sec.prose_numeric_verified && sec.prose_override_acknowledged && sec.prose_override_rationale && (
                  <p className="whitespace-pre-wrap rounded border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-[11px] text-[#9A3412]">
                    {role === "REVIEWER" ? sec.prose_override_rationale : "Reviewer rationale is restricted."}
                  </p>
                )}

                {proseBlocked && (
                  <div className="space-y-2 rounded border border-rose-300 bg-rose-50 px-2.5 py-2 text-[11px] text-[#9E1F3A]">
                    <div>
                      <p className="font-bold">Export Blocked - Unverified Tokens ({sec.unverified_tokens.length})</p>
                      <p className="break-words font-mono">
                        {isAuditor ? "Flagged tokens are masked for AUDITOR." : sec.unverified_tokens.join(", ")}
                      </p>
                    </div>
                    {role === "REVIEWER" && !isHistoricalView ? (
                      <form onSubmit={(event) => void handleProseAcknowledgement(event, sec)} className="space-y-1.5">
                        <label className="block font-semibold">
                          Mandatory rationale
                          <textarea
                            required
                            rows={2}
                            value={proseReason}
                            onChange={(event) => setProseReasons({ ...proseReasons, [sec.section_id]: event.target.value })}
                            className="mt-1 block w-full rounded border border-rose-300 bg-white px-2 py-1 text-stone-900"
                          />
                        </label>
                        <button
                          type="submit"
                          disabled={busySectionKey !== null || !proseReason.trim()}
                          className="rounded bg-[#9E1F3A] px-2.5 py-1 font-semibold text-white disabled:opacity-50"
                        >
                          Acknowledge Override
                        </button>
                      </form>
                    ) : (
                      <p>{isHistoricalView && role === "REVIEWER"
                        ? "Switch to the latest revision to acknowledge flagged prose."
                        : "Only REVIEWER can unblock Word/PDF export."}</p>
                    )}
                  </div>
                )}
              </div>

              {/* Clickable Inline Citations */}
              {sec.sources.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 pt-1">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-stone-500 mr-1">
                    Citations:
                  </span>
                  {sec.sources.map((src, idx) => (
                    <button
                      key={`${src.doc_id}-${src.page_number}-${idx}`}
                      type="button"
                      onClick={() => onInspectCitation(src, sec.section_name)}
                      className="inline-flex items-center gap-1 rounded-full bg-[#FAF7F2] hover:bg-[#F3EFFA] border border-[#D9CEBC] px-2.5 py-0.5 text-[10.5px] font-medium text-[#3B185F] cursor-pointer"
                    >
                      <Eye className="w-3 h-3 shrink-0" aria-hidden="true" />
                      <span className="truncate max-w-[190px]">{src.file_name}</span>
                      {src.page_number !== null && (
                        <span className="font-mono font-bold">p.{src.page_number}</span>
                      )}
                    </button>
                  ))}
                </div>
              )}

              {/* Reviewer Comments Thread (REQ-17) */}
              <div className="pt-3 border-t border-[#EFE9DD] space-y-2">
                <div className="flex items-center gap-1.5 text-[11px] font-bold text-stone-700">
                  <MessageSquarePlus className="w-3.5 h-3.5 text-[#3B185F]" aria-hidden="true" />
                  Reviewer Comments ({secComments.length})
                </div>

                {secComments.length > 0 && (
                  <div className="space-y-1.5">
                    {secComments.map((cmt) => (
                      <div
                        key={cmt.comment_id}
                        className="rounded-lg bg-[#FAF7F2] border border-[#E8E0D2] px-3 py-2 text-[11.5px]"
                      >
                        <div className="flex items-center justify-between gap-2 text-[10.5px] text-stone-500">
                          <span>
                            <strong className="text-[#180B29]">{cmt.author}</strong>{" "}
                            <span className="font-mono uppercase text-[#3B185F]">
                              [{cmt.author_role}]
                            </span>{" "}
                            · rev v{cmt.revision_id}
                          </span>
                          <span className="font-mono">{formatIsoTimestamp(cmt.created_at)}</span>
                        </div>
                        <p className="mt-1 text-[#1D1528]">{cmt.body}</p>
                      </div>
                    ))}
                  </div>
                )}

                {!isAuditor && !isHistoricalView && (
                  <form
                    onSubmit={(e) => void handleCommentSubmit(e, sec.section_key)}
                    className="flex items-center gap-2"
                  >
                    <label htmlFor={`cmt-${sec.section_key}`} className="sr-only">
                      Add reviewer comment for {sec.section_name}
                    </label>
                    <input
                      id={`cmt-${sec.section_key}`}
                      type="text"
                      value={commentDrafts[sec.section_key] || ""}
                      onChange={(e) =>
                        setCommentDrafts((prev) => ({
                          ...prev,
                          [sec.section_key]: e.target.value,
                        }))
                      }
                      placeholder="Add committee review note without overwriting extracted facts..."
                      className="flex-1 rounded-md border border-[#D4C9B8] bg-white px-2.5 py-1.5 text-xs text-[#1D1528]"
                    />
                    <button
                      type="submit"
                      disabled={commentBusy === sec.section_key}
                      className="inline-flex items-center gap-1 rounded-md bg-[#3B185F] hover:bg-[#2a1045] disabled:opacity-50 text-white px-3 py-1.5 text-xs font-semibold cursor-pointer"
                    >
                      <Send className="w-3 h-3" aria-hidden="true" />
                      Post
                    </button>
                  </form>
                )}
              </div>
            </div>
          </article>
        );
      })}

      {/* Optional Anchor Book & Peer Comparison Reference Tables */}
      {anchorRows.length > 0 && (
        <section className="rounded-xl bg-white border border-[#E3DACB] p-4 shadow-xs space-y-2.5">
          <h3 className="font-serif-display text-sm font-bold text-[#180B29]">
            Extracted Anchor Investor Allocation Book ({anchorRows.length} Investors)
          </h3>
          <div className="auric-table-wrapper auric-scroll max-h-64 border border-[#EFE9DD] rounded-lg">
            <table className="auric-table text-left text-xs">
              <thead className="bg-[#FAF7F2] text-[10px] uppercase text-stone-600">
                <tr>
                  <th className="px-3 py-2 border-b border-[#E3DACB]">#</th>
                  <th className="px-3 py-2 border-b border-[#E3DACB]">Anchor Investor</th>
                  <th className="px-3 py-2 border-b border-[#E3DACB]">Category</th>
                  <th className="px-3 py-2 text-right border-b border-[#E3DACB]">Shares</th>
                  <th className="px-3 py-2 text-right border-b border-[#E3DACB]">% Anchor</th>
                  <th className="px-3 py-2 text-right border-b border-[#E3DACB]">Amount (₹)</th>
                  <th className="px-3 py-2 text-right border-b border-[#E3DACB]">Pg</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFE9DD]">
                {anchorRows.map((row) => (
                  <tr key={`${row.sr_no}-${row.investor_name}`}>
                    <td className="px-3 py-1.5 font-mono text-stone-500">{row.sr_no}</td>
                    <td className="px-3 py-1.5 font-medium text-[#1D1528]">{row.investor_name}</td>
                    <td className="px-3 py-1.5 font-mono text-[10px] text-[#3B185F]">{row.category}</td>
                    <td className="px-3 py-1.5 text-right font-mono tabular-nums">
                      {formatIntegerGrouping(String(row.shares_allocated))}
                    </td>
                    <td className="px-3 py-1.5 text-right font-mono tabular-nums">
                      {row.pct_of_anchor}%
                    </td>
                    <td className="px-3 py-1.5 text-right font-mono tabular-nums">
                      ₹{formatIntegerGrouping(row.amount_inr)}
                    </td>
                    <td className="px-3 py-1.5 text-right font-mono text-stone-500">
                      p.{row.page_number}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {peerRows.length > 0 && (
        <section className="rounded-xl bg-white border border-[#E3DACB] p-4 shadow-xs space-y-2.5">
          <h3 className="font-serif-display text-sm font-bold text-[#180B29]">
            RHP Listed Peer Comparison ({peerRows.length} Peers)
          </h3>
          <div className="auric-table-wrapper auric-scroll border border-[#EFE9DD] rounded-lg">
            <table className="auric-table text-left text-xs">
              <thead className="bg-[#FAF7F2] text-[10px] uppercase text-stone-600">
                <tr>
                  <th className="px-3 py-2 border-b border-[#E3DACB]">Listed Peer</th>
                  <th className="px-3 py-2 text-right border-b border-[#E3DACB]">FV (₹)</th>
                  <th className="px-3 py-2 text-right border-b border-[#E3DACB]">Diluted EPS</th>
                  <th className="px-3 py-2 text-right border-b border-[#E3DACB]">P/E (x)</th>
                  <th className="px-3 py-2 text-right border-b border-[#E3DACB]">RoNW (%)</th>
                  <th className="px-3 py-2 text-right border-b border-[#E3DACB]">NAV / sh</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFE9DD]">
                {peerRows.map((p, idx) => (
                  <tr key={`${p.company_name}-${idx}`}>
                    <td className="px-3 py-1.5 font-semibold text-[#1D1528]">{p.company_name}</td>
                    <td className="px-3 py-1.5 text-right font-mono tabular-nums">{p.face_value ?? "—"}</td>
                    <td className="px-3 py-1.5 text-right font-mono tabular-nums">{p.eps_diluted ?? "—"}</td>
                    <td className="px-3 py-1.5 text-right font-mono tabular-nums">{p.pe_ratio ?? "—"}</td>
                    <td className="px-3 py-1.5 text-right font-mono tabular-nums">{p.ronw_pct ?? "—"}</td>
                    <td className="px-3 py-1.5 text-right font-mono tabular-nums">{p.nav_per_share ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Human-Only IC Decision Sign-Off Panel (NEVER auto-selected) */}
      <section
        aria-labelledby="ic-signoff-heading"
        className="rounded-xl bg-[#180B29] text-white border-2 border-[#E5621B]/70 p-5 shadow-md space-y-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <UserCheck className="w-5 h-5 text-[#E5621B]" aria-hidden="true" />
            <div>
              <h3 id="ic-signoff-heading" className="font-serif-display text-base font-bold">
                Human-Only Investment Committee Decision Sign-Off
              </h3>
              <p className="text-[11px] text-white/70">
                AURIC never recommends, selects, or executes investment decisions. All checkboxes remain blank for physical/committee human determination.
              </p>
            </div>
          </div>
          <span className="rounded-full bg-[#E5621B]/20 border border-[#E5621B] px-3 py-1 text-[10px] font-bold tracking-wider uppercase text-[#FDBA8C]">
            HUMAN-OWNED DECISION
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs pt-1">
          <div className="rounded-lg bg-white/8 border border-white/15 p-3">
            <div className="text-[10px] uppercase tracking-wider text-white/60 font-bold mb-1.5">
              Committee Resolution (Manual Only)
            </div>
            <div className="space-y-1.5 text-white/85 font-mono text-[11px]">
              <div>[ &nbsp; ] Subscribe at Cut-Off / Upper Band</div>
              <div>[ &nbsp; ] Subscribe with Reduced Bid Size</div>
              <div>[ &nbsp; ] Decline / Do Not Participate</div>
              <div>[ &nbsp; ] Defer Pending Further Clarification</div>
            </div>
          </div>

          <div className="md:col-span-2 rounded-lg bg-white/8 border border-white/15 p-3 grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label htmlFor="ic-signoff-chair" className="block text-[10.5px] font-semibold text-white/80 mb-1">
                IC Approving Authority / DCM VP Name
              </label>
              <input
                id="ic-signoff-chair"
                type="text"
                value={humanSignoffName}
                onChange={(e) => setHumanSignoffName(e.target.value)}
                placeholder="Enter name for meeting minutes printout"
                className="w-full rounded bg-[#120720] border border-white/25 px-2.5 py-1.5 text-xs text-white placeholder:text-white/40"
              />
            </div>
            <div>
              <label htmlFor="ic-signoff-remarks" className="block text-[10.5px] font-semibold text-white/80 mb-1">
                Committee Conditions / Risk Covenants
              </label>
              <input
                id="ic-signoff-remarks"
                type="text"
                value={humanSignoffRemarks}
                onChange={(e) => setHumanSignoffRemarks(e.target.value)}
                placeholder="e.g., Subject to final anchor book & 5% stop-loss mandate"
                className="w-full rounded bg-[#120720] border border-white/25 px-2.5 py-1.5 text-xs text-white placeholder:text-white/40"
              />
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
