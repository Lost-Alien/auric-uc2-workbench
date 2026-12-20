"use client";

import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Edit3,
  Eye,
  GitMerge,
  Lock,
  ShieldAlert,
} from "lucide-react";
import { AuricApiError } from "@/lib/api";
import {
  EXCEPTION_CATEGORY_LABELS,
  formatExactFieldValue,
  formatIsoTimestamp,
  severityBadgeStyle,
} from "@/lib/format";
import type {
  ExceptionCandidate,
  ExceptionCategory,
  ExceptionRecord,
  ExtractedFieldRecord,
  ResolveExceptionPayload,
  UserRole,
} from "@/lib/types";

interface ExceptionsTabProps {
  exceptions: ExceptionRecord[];
  fields: ExtractedFieldRecord[];
  activeRevision: number;
  role: UserRole;
  isHistoricalView: boolean;
  onInspectCandidate: (
    candidate: ExceptionCandidate,
    exception: ExceptionRecord,
    matchedField?: ExtractedFieldRecord
  ) => void;
  onResolveException: (
    exceptionId: string,
    payload: ResolveExceptionPayload
  ) => Promise<void>;
}

const ALL_CATEGORIES: ExceptionCategory[] = [
  "CONFLICTING_VALUE",
  "MISSING_FIELD",
  "MISSING_CRITICAL",
  "STALE_MARKET_DATA",
  "UNSUPPORTED_CALCULATION",
  "LOW_CONFIDENCE",
  "POLICY_BREACH",
  "POLICY_UNCERTAIN",
  "RECONCILIATION_DIFF",
];

interface ConflictResolverCardProps {
  exc: ExceptionRecord;
  fieldsById: Map<string, ExtractedFieldRecord>;
  activeRevision: number;
  role: UserRole;
  isHistoricalView: boolean;
  onInspectCandidate: (
    candidate: ExceptionCandidate,
    exception: ExceptionRecord,
    matchedField?: ExtractedFieldRecord
  ) => void;
  onResolveException: ExceptionsTabProps["onResolveException"];
}

function ConflictResolverCard({
  exc,
  fieldsById,
  activeRevision,
  role,
  isHistoricalView,
  onInspectCandidate,
  onResolveException,
}: ConflictResolverCardProps) {
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);
  const [rationale, setRationale] = useState("");
  const [actor, setActor] = useState("DCM VP Reviewer");
  const [submitting, setSubmitting] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const canResolve = role === "REVIEWER" && !isHistoricalView;
  const chosenCandidate =
    selectedIdx !== null ? exc.candidates[selectedIdx] ?? null : null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!canResolve || submitting || !rationale.trim()) return;
    setErrorBanner(null);
    if (!chosenCandidate?.value || !chosenCandidate.file_name) {
      setErrorBanner("Select one candidate source above before committing resolution.");
      return;
    }
    setSubmitting(true);
    try {
      await onResolveException(exc.exception_id, {
        selected_value: String(chosenCandidate.value),
        selected_source: chosenCandidate.file_name,
        selected_field_id: chosenCandidate.field_id && fieldsById.has(chosenCandidate.field_id)
          ? chosenCandidate.field_id : undefined,
        rationale,
        actor: actor.trim() || "DCM VP Reviewer",
      });
    } catch (err) {
      if (err instanceof AuricApiError) {
        setErrorBanner(`HTTP ${err.status}: ${err.detail}`);
      } else {
        setErrorBanner(err instanceof Error ? err.message : "Resolution failed.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className="mt-3 rounded-2xl bg-[#F6F4EE] border border-[#E2DCD1] p-4 space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#3B185F]">
          <GitMerge className="w-4 h-4 text-[#C2531A]" aria-hidden="true" />
          Compare competing sources
        </div>
        <span className="font-mono text-[10.5px] text-stone-600">
          Target: {exc.target_key}
        </span>
      </div>

      {/* Side-by-side Tier Candidates */}
      <fieldset className="space-y-2">
        <legend className="text-[11px] font-semibold text-[#15121C] mb-1">
Select the authoritative source
        </legend>
        <div className="grid grid-cols-2 gap-2.5">
          {exc.candidates.map((cand, idx) => {
            const isSuggested =
              Boolean(exc.suggested_tier1_id) &&
              cand.field_id === exc.suggested_tier1_id;
            const isChecked = selectedIdx === idx;
            const matchedField = cand.field_id
              ? fieldsById.get(String(cand.field_id))
              : undefined;
            const excerpt = matchedField?.citation.excerpt ??
              (typeof cand.excerpt === "string" ? cand.excerpt : "");
            const confPct =
              typeof cand.confidence === "number"
                ? `${Math.round(cand.confidence * 100)}%`
                : null;

            return (
              <div
                key={`${cand.field_id || idx}`}
                className={`rounded-2xl border p-3.5 transition-colors ${
                  isChecked
                    ? "bg-[#F5F1FA] border-[#3B185F] ring-1 ring-[#3B185F] shadow-xs"
                    : "bg-white border-[#E4DFD4] hover:border-[#3B185F]/40"
                }`}
              >
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded bg-[#F1EFE9] text-[#5A5566] font-mono text-[10px] font-semibold px-1.5 py-0.5">
                        Tier {cand.source_tier ?? "?"}
                      </span>
                      {isSuggested && (
                        <span className="rounded bg-amber-50/70 border border-amber-200/80 text-[#9A3412] text-[10px] font-semibold px-1.5 py-0.5">
                          Precedence Hint (Not Auto-Applied)
                        </span>
                      )}
                      {confPct && (
                        <span className="font-mono text-[10px] text-stone-500 ml-auto">
                          conf {confPct}
                        </span>
                      )}
                    </div>

                    <div className="font-mono text-base font-semibold text-[#15121C] mt-1.5 tabular-nums">
                      {formatExactFieldValue(
                        cand.value !== undefined && cand.value !== null
                          ? String(cand.value)
                          : null,
                        String(cand.unit || "TEXT")
                      )}
                    </div>

                    <div className="text-[11px] text-stone-700 mt-1 break-all">
                      {cand.file_name || "Unknown source"}
                      {cand.page_number !== undefined && cand.page_number !== null
                        ? ` · p.${cand.page_number}`
                        : ""}
                    </div>
                    {cand.section && (
                      <div className="text-[10.5px] text-stone-500 break-words">
                        Section: {cand.section}
                      </div>
                    )}
                  </div>
                {excerpt && (
                  <blockquote className="mt-2 whitespace-pre-wrap border-l-2 border-[#CBBED8] pl-2 text-[11px] leading-relaxed text-[#15121C] [overflow-wrap:anywhere]">
                    {excerpt}
                  </blockquote>
                )}
                {!excerpt && <p className="mt-2 text-[11px] text-stone-600">Source excerpt unavailable.</p>}

                <div className="mt-2 flex flex-wrap justify-between gap-2 border-t border-[#E4E0D8] pt-2">
                  <button
                    type="button"
                    aria-pressed={isChecked}
                    disabled={!canResolve || !cand.value || !cand.file_name || submitting}
                    onClick={() => {
                      setSelectedIdx(idx);
                      setErrorBanner(null);
                      onInspectCandidate(cand, exc, matchedField);
                    }}
                    className="text-[11px] font-semibold text-[#3B185F] hover:underline disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {isChecked ? "Source Selected" : "Select This Source"}
                  </button>
                  <button
                    type="button"
                    onClick={() => onInspectCandidate(cand, exc, matchedField)}
                    className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#3B185F] hover:underline cursor-pointer"
                  >
                    <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                    Inspect evidence
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </fieldset>

      {role !== "REVIEWER" && <p className="text-[11px] text-[#5A5566]">Resolution requires REVIEWER role</p>}
      {chosenCandidate && (
        <p aria-live="polite" className="text-[11px] text-[#3B185F]">
          Selected value {formatExactFieldValue(chosenCandidate.value, chosenCandidate.unit ?? "TEXT")} · {chosenCandidate.file_name}
        </p>
      )}
      {errorBanner && (
        <div
          role="alert"
          className="rounded-md bg-rose-50 border border-[#9E1F3A] px-3 py-2 text-xs text-[#9E1F3A] font-medium flex items-start gap-2"
        >
          <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{errorBanner}</span>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        <div className="sm:col-span-2">
          <label
            htmlFor={`rationale-${exc.exception_id}`}
            className="block text-[11px] font-semibold text-[#15121C] mb-1"
          >
            Mandatory Human Resolution Rationale <span aria-hidden="true">*</span>
          </label>
          <textarea
            id={`rationale-${exc.exception_id}`}
            rows={2}
            disabled={!canResolve}
            value={rationale}
            onChange={(e) => setRationale(e.target.value)}
            placeholder="Document why this source takes precedence (e.g., Tier 1 RHP audited restated table supersedes public portal snapshot)."
            className="w-full rounded-md border border-[#C8BBA7] bg-white px-2.5 py-1.5 text-xs text-[#15121C] disabled:bg-stone-100"
          />
        </div>

        <div className="flex flex-col justify-between gap-2">
          <div>
            <label
              htmlFor={`actor-${exc.exception_id}`}
              className="block text-[11px] font-semibold text-[#15121C] mb-1"
            >
              Approving Reviewer
            </label>
            <input
              id={`actor-${exc.exception_id}`}
              type="text"
              disabled={!canResolve}
              value={actor}
              onChange={(e) => setActor(e.target.value)}
              className="w-full rounded-md border border-[#C8BBA7] bg-white px-2.5 py-1.5 text-xs text-[#15121C] disabled:bg-stone-100"
            />
          </div>

          <button
            type="submit"
            disabled={submitting || !canResolve || !chosenCandidate || !rationale.trim()}
            className="w-full inline-flex items-center justify-center gap-1.5 rounded-md bg-[#C2531A] hover:bg-[#A94615] disabled:opacity-45 disabled:cursor-not-allowed text-white px-3 py-2 text-xs font-semibold shadow-xs transition-colors cursor-pointer"
          >
            {!canResolve && <Lock className="w-3.5 h-3.5" aria-hidden="true" />}
            {submitting
              ? "Resolving & Cascading..."
              : `Resolve & Save v${activeRevision + 1}`}
          </button>
        </div>
      </div>
    </form>
  );
}

interface ManualExceptionResolverCardProps {
  exc: ExceptionRecord;
  activeRevision: number;
  role: UserRole;
  isHistoricalView: boolean;
  onResolveException: ExceptionsTabProps["onResolveException"];
}

function ManualExceptionResolverCard({
  exc,
  activeRevision,
  role,
  isHistoricalView,
  onResolveException,
}: ManualExceptionResolverCardProps) {
  const firstCandidate = exc.candidates[0];
  const initialValue =
    exc.category === "LOW_CONFIDENCE" &&
    firstCandidate?.value !== undefined &&
    firstCandidate?.value !== null
      ? String(firstCandidate.value)
      : "";
  const initialSource =
    firstCandidate?.file_name || "Human Reviewer Verification";

  const [inputValue, setInputValue] = useState(initialValue);
  const [sourceRef, setSourceRef] = useState(initialSource);
  const [rationale, setRationale] = useState("");
  const [actor, setActor] = useState("DCM VP Reviewer");
  const [submitting, setSubmitting] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const canResolve = role === "REVIEWER" && !isHistoricalView;
  const isMissing = exc.category === "MISSING_FIELD" || exc.category === "MISSING_CRITICAL";

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!canResolve || submitting || !rationale.trim()) return;
    setErrorBanner(null);
    if (!inputValue.trim()) {
      setErrorBanner(
        isMissing
          ? "Enter the verified field value from an authoritative source before saving."
          : "Confirm or enter the corrected OCR value before saving."
      );
      return;
    }
    setSubmitting(true);
    try {
      await onResolveException(exc.exception_id, {
        selected_value: inputValue.trim(),
        selected_source: sourceRef.trim() || "Human Reviewer Verification",
        rationale,
        actor: actor.trim() || "DCM VP Reviewer",
      });
    } catch (err) {
      if (err instanceof AuricApiError) {
        setErrorBanner(`HTTP ${err.status}: ${err.detail}`);
      } else {
        setErrorBanner(err instanceof Error ? err.message : "Resolution failed.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className="mt-3 rounded-2xl bg-[#F6F4EE] border border-[#E2DCD1] p-4 space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#3B185F]">
          <Edit3 className="w-4 h-4 text-[#C2531A]" aria-hidden="true" />
          {isMissing
            ? "Inline Human Resolution; Supply Verified Missing Field"
            : "Inline Human Resolution; Verify or Correct Low-Confidence OCR Value"}
        </div>
        <span className="font-mono text-[10.5px] text-stone-600">
          Target: {exc.target_key}
        </span>
      </div>

      {role !== "REVIEWER" && <p className="text-[11px] text-[#5A5566]">Resolution requires REVIEWER role</p>}
      {errorBanner && (
        <div
          role="alert"
          className="rounded-md bg-rose-50 border border-[#9E1F3A] px-3 py-2 text-xs text-[#9E1F3A] font-medium flex items-start gap-2"
        >
          <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{errorBanner}</span>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        <div>
          <label
            htmlFor={`manual-val-${exc.exception_id}`}
            className="block text-[11px] font-semibold text-[#15121C] mb-1"
          >
            {isMissing ? "Verified Value" : "Confirmed / Corrected Value"}{" "}
            <span aria-hidden="true">*</span>
          </label>
          <input
            id={`manual-val-${exc.exception_id}`}
            type="text"
            disabled={!canResolve}
            value={inputValue}
            onChange={(e) => {
              setInputValue(e.target.value);
              setErrorBanner(null);
            }}
            placeholder={
              isMissing
                ? `Enter verified value for ${exc.target_key} (never guessed)`
                : "Confirm or correct OCR extraction"
            }
            className="w-full rounded-md border border-[#C8BBA7] bg-white px-2.5 py-1.5 font-mono text-xs text-[#15121C] disabled:bg-stone-100"
          />
        </div>

        <div>
          <label
            htmlFor={`manual-src-${exc.exception_id}`}
            className="block text-[11px] font-semibold text-[#15121C] mb-1"
          >
            Authoritative Source Reference
          </label>
          <input
            id={`manual-src-${exc.exception_id}`}
            type="text"
            disabled={!canResolve}
            value={sourceRef}
            onChange={(e) => setSourceRef(e.target.value)}
            placeholder="e.g., RHP p. 142 / CARE Rating Letter / NSE Filing"
            className="w-full rounded-md border border-[#C8BBA7] bg-white px-2.5 py-1.5 text-xs text-[#15121C] disabled:bg-stone-100"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        <div className="sm:col-span-2">
          <label
            htmlFor={`manual-rationale-${exc.exception_id}`}
            className="block text-[11px] font-semibold text-[#15121C] mb-1"
          >
            Mandatory Human Resolution Rationale <span aria-hidden="true">*</span>
          </label>
          <textarea
            id={`manual-rationale-${exc.exception_id}`}
            rows={2}
            disabled={!canResolve}
            value={rationale}
            onChange={(e) => setRationale(e.target.value)}
            placeholder={
              isMissing
                ? "Document where this value was confirmed (e.g., verified against BRLM confirmation email & RHP addendum)."
                : "Confirm visual check of 300-DPI OCR crop in Right Rail and state why value is accepted or amended."
            }
            className="w-full rounded-md border border-[#C8BBA7] bg-white px-2.5 py-1.5 text-xs text-[#15121C] disabled:bg-stone-100"
          />
        </div>

        <div className="flex flex-col justify-between gap-2">
          <div>
            <label
              htmlFor={`manual-actor-${exc.exception_id}`}
              className="block text-[11px] font-semibold text-[#15121C] mb-1"
            >
              Approving Reviewer
            </label>
            <input
              id={`manual-actor-${exc.exception_id}`}
              type="text"
              disabled={!canResolve}
              value={actor}
              onChange={(e) => setActor(e.target.value)}
              className="w-full rounded-md border border-[#C8BBA7] bg-white px-2.5 py-1.5 text-xs text-[#15121C] disabled:bg-stone-100"
            />
          </div>

          <button
            type="submit"
            disabled={submitting || !canResolve || !rationale.trim()}
            title={
              role !== "REVIEWER"
                ? "Resolution requires REVIEWER role"
                : isHistoricalView
                ? "Switch to latest revision to resolve exceptions"
                : undefined
            }
            className="w-full inline-flex items-center justify-center gap-1.5 rounded-md bg-[#C2531A] hover:bg-[#A94615] disabled:opacity-45 disabled:cursor-not-allowed text-white px-3 py-2 text-xs font-semibold shadow-xs transition-colors cursor-pointer"
          >
            {!canResolve && <Lock className="w-3.5 h-3.5" aria-hidden="true" />}
            {submitting
              ? "Resolving & Cascading..."
              : `Resolve & Save v${activeRevision + 1}`}
          </button>
        </div>
      </div>
    </form>
  );
}

export default function ExceptionsTab({
  exceptions,
  fields,
  activeRevision,
  role,
  isHistoricalView,
  onInspectCandidate,
  onResolveException,
}: ExceptionsTabProps) {
  const [catFilter, setCatFilter] = useState<"ALL" | ExceptionCategory>("ALL");
  const [statusFilter, setStatusFilter] = useState<"ALL" | "OPEN" | "RESOLVED">("ALL");

  const fieldsById = useMemo(() => {
    const map = new Map<string, ExtractedFieldRecord>();
    for (const f of fields) {
      map.set(f.field_id, f);
    }
    return map;
  }, [fields]);

  const counts = useMemo(() => {
    const byCat: Record<string, number> = {};
    let open = 0;
    let resolved = 0;
    for (const e of exceptions) {
      byCat[e.category] = (byCat[e.category] || 0) + 1;
      if (e.status === "OPEN") open += 1;
      else resolved += 1;
    }
    return { byCat, open, resolved };
  }, [exceptions]);

  const filtered = useMemo(() => {
    return exceptions.filter((e) => {
      if (catFilter !== "ALL" && e.category !== catFilter) return false;
      if (statusFilter === "OPEN" && e.status !== "OPEN") return false;
      if (statusFilter === "RESOLVED" && e.status === "OPEN") return false;
      return true;
    });
  }, [exceptions, catFilter, statusFilter]);

  return (
    <div className="space-y-3">
      {/* Filters */}
      <div className="rounded-lg bg-white border border-[#E4E0D8] p-3 space-y-2.5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-[#C2531A]" aria-hidden="true" />
            <h2 className="font-sans tracking-tight text-sm font-semibold text-[#15121C]">
              Exceptions &amp; Conflict Resolution Gate
            </h2>
          </div>

          <div className="flex items-center gap-1.5">
            {(
              [
                { id: "ALL", label: `All (${exceptions.length})` },
                { id: "OPEN", label: `Open (${counts.open})` },
                { id: "RESOLVED", label: `Resolved (${counts.resolved})` },
              ] as const
            ).map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => setStatusFilter(s.id)}
                className={`rounded-md px-2.5 py-1 text-xs font-semibold cursor-pointer ${
                  statusFilter === s.id
                    ? "bg-[#F1EFE9] text-[#5A5566]"
                    : "bg-[#F7F6F2] text-stone-700 hover:bg-[#F1EFE9] border border-[#E4E0D8]"
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setCatFilter("ALL")}
            className={`rounded-md px-2.5 py-1 text-[11px] font-semibold cursor-pointer ${
              catFilter === "ALL"
                ? "bg-[#F3EFFA] text-[#3B185F]"
                : "bg-[#F7F6F2] text-stone-700 hover:bg-[#F1EFE9] border border-[#E4E0D8]"
            }`}
          >
            All Categories ({exceptions.length})
          </button>
          {ALL_CATEGORIES.map((cat) => {
            const count = counts.byCat[cat] || 0;
            const active = catFilter === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCatFilter(cat)}
                className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition-colors cursor-pointer ${
                  active
                    ? "bg-[#F3EFFA] text-[#3B185F]"
                    : count > 0
                    ? "bg-[#F7F6F2] text-[#15121C] hover:bg-[#F1EFE9] border border-[#E4E0D8]"
                    : "bg-stone-50 text-stone-400 border border-stone-200"
                }`}
              >
                {EXCEPTION_CATEGORY_LABELS[cat]} ({count})
              </button>
            );
          })}
        </div>
      </div>

      {/* Exception Cards */}
      <div className="space-y-3">
        {filtered.length === 0 ? (
          <div className="rounded-lg bg-white border border-[#E4E0D8] p-8 text-center text-xs text-stone-500">
            No exceptions match your active filter.
          </div>
        ) : (
          filtered.map((exc) => {
            const isOpenConflict =
              exc.status === "OPEN" && exc.category === "CONFLICTING_VALUE";
            const isOpenManualResolvable =
              exc.status === "OPEN" &&
              (exc.category === "MISSING_FIELD" || exc.category === "MISSING_CRITICAL" || exc.category === "LOW_CONFIDENCE");

            return (
              <article
                key={exc.exception_id}
                id={`exception-${exc.exception_id}`}
                tabIndex={-1}
                className={`rounded-xl bg-white border p-4 shadow-xs ${
                  exc.status === "OPEN"
                    ? exc.severity === "CRITICAL" || exc.severity === "HIGH"
                      ? "border-rose-200/80"
                      : "border-amber-200/80"
                    : "border-emerald-200"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${severityBadgeStyle(
                        exc.severity
                      )}`}
                    >
                      {exc.severity}
                    </span>
                    <span className="rounded bg-[#F3EFFA] border border-[#3B185F]/20 px-2 py-0.5 font-mono text-[10.5px] font-semibold text-[#3B185F]">
                      {exc.category}
                    </span>
                    <span className="font-mono text-xs font-semibold text-[#15121C]">
                      {exc.target_key}
                    </span>
                  </div>

                  <span
                    className={`inline-flex items-center gap-1 rounded-md px-2.5 py-0.5 text-[10.5px] font-semibold ${
                      exc.status === "OPEN"
                        ? "bg-amber-50/70 text-[#B45309] border border-amber-200/80"
                        : "bg-emerald-50 text-[#0D6E4F] border border-emerald-200"
                    }`}
                  >
                    {exc.status !== "OPEN" && (
                      <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                    )}
                    {exc.status}
                  </span>
                </div>

                <p className="mt-2 text-xs text-[#15121C] leading-relaxed">
                  {exc.summary}
                </p>

                {/* Non-conflict candidate evidence inspect chips */}
                {!isOpenConflict && exc.candidates.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {exc.candidates.map((cand, idx) => {
                      const matched = cand.field_id
                        ? fieldsById.get(String(cand.field_id))
                        : undefined;
                      return (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => onInspectCandidate(cand, exc, matched)}
                          className="inline-flex items-center gap-1.5 rounded bg-[#F7F6F2] hover:bg-[#F3EFFA] border border-[#E4E0D8] px-2 py-1 text-[11px] text-[#15121C] cursor-pointer"
                        >
                          <Eye className="w-3 h-3 text-[#3B185F]" aria-hidden="true" />
                          <span>{cand.file_name || cand.doc_id || "Source"}</span>
                          {cand.value !== undefined && cand.value !== null && (
                            <span className="font-mono font-semibold text-[#3B185F]">
                              = {String(cand.value)}
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                )}

                {/* Inline Conflict Resolution Drawer for OPEN CONFLICTING_VALUE */}
                {isOpenConflict && (
                  <ConflictResolverCard
                    exc={exc}
                    fieldsById={fieldsById}
                    activeRevision={activeRevision}
                    role={role}
                    isHistoricalView={isHistoricalView}
                    onInspectCandidate={onInspectCandidate}
                    onResolveException={onResolveException}
                  />
                )}

                {/* Inline Human Resolution Drawer for OPEN MISSING_FIELD / LOW_CONFIDENCE */}
                {isOpenManualResolvable && (
                  <ManualExceptionResolverCard
                    exc={exc}
                    activeRevision={activeRevision}
                    role={role}
                    isHistoricalView={isHistoricalView}
                    onResolveException={onResolveException}
                  />
                )}

                {/* Resolved Human Audit Summary */}
                {exc.status !== "OPEN" && (
                  <div className="mt-3 rounded-lg bg-emerald-50/70 border border-emerald-200 p-3 text-xs text-[#0D6E4F] space-y-1">
                    <div className="font-semibold flex flex-wrap items-center gap-2">
                      <span>Resolved Value: {exc.selected_value ?? "Unavailable"}</span>
                      <span className="font-normal text-stone-600">·</span>
                      <span className="font-mono text-[11px]">
                        Source: {exc.selected_source ?? "Unavailable"}
                      </span>
                    </div>
                    <div className="text-[11px] text-[#15121C]">
                      Rationale: {exc.resolution_rationale || "Unavailable"}
                    </div>
                    <div className="text-[10.5px] text-stone-600">
                      Approved by <span className="font-semibold">{exc.resolved_by || "Reviewer"}</span>{" "}
                      at {formatIsoTimestamp(exc.resolved_at)}
                    </div>
                  </div>
                )}
              </article>
            );
          })
        )}
      </div>
    </div>
  );
}
