"use client";

import React, { useEffect, useRef, useState } from "react";
import { AlertCircle, Edit3, Lock, ShieldAlert, X } from "lucide-react";
import { AuricApiError } from "@/lib/api";
import { formatExactFieldValue } from "@/lib/format";
import type {
  DocumentRecord,
  ExtractedFieldRecord,
  UserRole,
} from "@/lib/types";

export type OverrideTarget = Pick<ExtractedFieldRecord, "field_key" | "field_name" | "value" | "unit" | "period"> & {
  citation?: ExtractedFieldRecord["citation"];
};

interface OverrideDrawerModalProps {
  field: OverrideTarget | null;
  documents: DocumentRecord[];
  activeRevision: number;
  role: UserRole;
  onClose: () => void;
  onSubmitOverride: (payload: {
    field_key: string;
    new_value: string;
    new_source_file: string;
    reason: string;
    actor: string;
  }) => Promise<void>;
}

export default function OverrideDrawerModal({
  field,
  documents,
  activeRevision,
  role,
  onClose,
  onSubmitOverride,
}: OverrideDrawerModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const reasonRef = useRef<HTMLTextAreaElement>(null);

  const [newValue, setNewValue] = useState("");
  const [sourceFile, setSourceFile] = useState("");
  const [actor, setActor] = useState(
    role === "ANALYST" ? "DCM Analyst" : "DCM VP Reviewer"
  );
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorBanner, setErrorBanner] = useState<{
    status: number | null;
    message: string;
  } | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (field) {
      setNewValue(field.value ?? "");
      setSourceFile(
        field.citation?.file_name || (field.field_key === "offer_price_upper" ? documents.find((doc) => doc.doc_type === "PRICE_BAND_AD")?.file_name : undefined) || ""
      );
      setActor(role === "ANALYST" ? "DCM Analyst" : "DCM VP Reviewer");
      setReason("");
      setErrorBanner(null);
      if (!dialog.open) {
        dialog.showModal();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [field, documents, role]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    function handleClose() {
      if (dialog) dialog.returnValue = "";
      onClose();
    }
    dialog.addEventListener("close", handleClose);
    return () => dialog.removeEventListener("close", handleClose);
  }, [onClose]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!field) return;
    setErrorBanner(null);
    setSubmitting(true);
    try {
      await onSubmitOverride({
        field_key: field.field_key,
        new_value: newValue.trim(),
        new_source_file: sourceFile.trim() || field.citation?.file_name || "Manual Reviewer Source",
        reason: reason,
        actor: actor.trim() || "DCM VP Reviewer",
      });
      dialogRef.current?.close();
    } catch (err) {
      if (err instanceof AuricApiError) {
        setErrorBanner({
          status: err.status,
          message: err.detail,
        });
      } else {
        setErrorBanner({
          status: null,
          message: err instanceof Error ? err.message : "Override failed.",
        });
      }
      if (!reason.trim()) {
        reasonRef.current?.focus();
      }
    } finally {
      setSubmitting(false);
    }
  }

  const isAuditor = role !== "REVIEWER";

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="override-dialog-title"
      className="w-[min(95vw,560px)] rounded-xl shadow-2xl"
    >
      {field && (
        <div className="bg-white/98 text-[#15121C] rounded-2xl border border-[#E2DCD1] shadow-[0_28px_80px_rgba(13,8,22,0.28)] overflow-hidden flex flex-col max-h-[90vh]">
          {/* Header */}
          <div className="auric-wb-dark-panel px-5 py-4 text-white flex items-start justify-between gap-3">
            <div>
              <div className="inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold tracking-wider text-[#F2B58F]">
                <Edit3 className="w-3.5 h-3.5" aria-hidden="true" />
                Governed Human Override · Mints v{activeRevision + 1}
              </div>
              <h1
                id="override-dialog-title"
                className="font-serif-display tracking-tight text-xl font-semibold mt-0.5 leading-snug text-white"
              >
                {field.field_name}
              </h1>
              <div className="text-[11px] font-mono text-white/60 mt-0.5">
                key: {field.field_key} · unit: {field.unit} · period: {field.period}
              </div>
            </div>
            <button
              type="button"
              onClick={() => dialogRef.current?.close()}
              aria-label="Close override drawer"
              className="auric-press rounded-full p-1.5 hover:bg-white/12 text-white/75 hover:text-white cursor-pointer"
            >
              <X className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>

          {/* Body */}
          <form
            onSubmit={handleSubmit}
            noValidate
            className="p-5 space-y-4 overflow-y-auto auric-scroll text-xs"
          >
            {/* Immutability Notice */}
            <div className="rounded-lg bg-[#F7F6F2] border border-[#E4E0D8] p-3 flex items-start justify-between gap-3">
              <div>
                <div className="text-[10px] font-semibold uppercase tracking-wider text-stone-500">
                  Current Active Value (v{activeRevision})
                </div>
                <div className="font-mono text-sm font-semibold text-[#180B29] mt-0.5 tabular-nums">
                  {formatExactFieldValue(field.value, field.unit)}
                </div>
                <div className="text-[11px] text-stone-600 mt-0.5">
                  Source: {field.citation?.file_name || "No source cited. Supply supporting evidence below."}
                  {field.citation?.page_number ? ` (p.${field.citation?.page_number})` : ""}
                </div>
              </div>
              <span className="shrink-0 rounded bg-[#F3EFFA] border border-[#3B185F]/20 px-2 py-1 text-[10px] font-semibold text-[#3B185F]">
                Zero Overwrite · v{activeRevision} Preserved
              </span>
            </div>

            {isAuditor && (
              <div
                role="alert"
                className="rounded-lg bg-rose-50 border border-rose-300 p-3 flex items-start gap-2 text-[#9E1F3A]"
              >
                <Lock className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                <div>
                  <div className="font-semibold">AUDITOR Role is Strictly Read-Only</div>
                  <p className="text-[11px] mt-0.5">
                    Switch RBAC role to REVIEWER in the top bar to execute governed overrides.
                  </p>
                </div>
              </div>
            )}

            {/* Server / HTTP 422 Error Banner */}
            {errorBanner && (
              <div
                role="alert"
                id="override-error-banner"
                className="rounded-lg bg-rose-50 border border-rose-200/80 p-3 flex items-start gap-2.5 text-[#9E1F3A]"
              >
                <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                <div>
                  <div className="font-semibold flex items-center gap-1.5">
                    {errorBanner.status ? (
                      <span className="rounded bg-rose-50 text-rose-800 border border-rose-200/80 font-mono text-[10px] px-1.5 py-0.5">
                        HTTP {errorBanner.status}
                      </span>
                    ) : null}
                    Governance Gate Rejected Override
                  </div>
                  <p className="text-[11.5px] mt-1 font-medium">{errorBanner.message}</p>
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label
                  htmlFor="override-new-value"
                  className="block font-semibold text-[#180B29] mb-1"
                >
                  New Exact Value ({field.unit}) <span aria-hidden="true">*</span>
                </label>
                <input
                  id="override-new-value"
                  name="new_value"
                  type="text"
                  autoFocus
                  autoCorrect="off"
                  autoCapitalize="none"
                  spellCheck={false}
                  disabled={isAuditor}
                  value={newValue}
                  onChange={(e) => setNewValue(e.target.value)}
                  placeholder="Exact Decimal string (e.g. 99)"
                  className="w-full rounded-md border border-[#C8BBA7] bg-white px-3 py-2 font-mono text-sm font-semibold text-[#180B29] tabular-nums disabled:bg-stone-100"
                />
                <span className="block text-[10.5px] text-stone-500 mt-1">
                  Stored as exact Decimal string (never binary float).
                </span>
              </div>

              <div>
                <label
                  htmlFor="override-actor"
                  className="block font-semibold text-[#180B29] mb-1"
                >
                  Reviewer / Actor Name <span aria-hidden="true">*</span>
                </label>
                <input
                  id="override-actor"
                  name="actor"
                  type="text"
                  disabled={isAuditor}
                  value={actor}
                  onChange={(e) => setActor(e.target.value)}
                  className="w-full rounded-md border border-[#C8BBA7] bg-white px-3 py-2 text-xs font-medium text-[#180B29] disabled:bg-stone-100"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="override-source-file"
                className="block font-semibold text-[#180B29] mb-1"
              >
                Supporting Evidence Source File
              </label>
              <input
                id="override-source-file"
                name="new_source_file"
                list="auric-vault-files"
                type="text"
                disabled={isAuditor}
                value={sourceFile}
                onChange={(e) => setSourceFile(e.target.value)}
                className="w-full rounded-md border border-[#C8BBA7] bg-white px-3 py-2 text-xs text-[#180B29] disabled:bg-stone-100"
              />
              <datalist id="auric-vault-files">
                {documents.map((d) => (
                  <option key={d.doc_id} value={d.file_name} />
                ))}
              </datalist>
            </div>

            <div>
              <label
                htmlFor="override-reason"
                className="block font-semibold text-[#180B29] mb-1"
              >
                Mandatory Written Rationale (Audit Trail) <span aria-hidden="true">*</span>
              </label>
              <textarea
                ref={reasonRef}
                id="override-reason"
                name="reason"
                rows={3}
                disabled={isAuditor}
                aria-invalid={errorBanner?.status === 422 && !reason.trim() ? "true" : undefined}
                aria-describedby="override-reason-hint"
                value={reason}
                onChange={(e) => {
                  setReason(e.target.value);
                  if (errorBanner?.status === 422 && e.target.value.trim()) {
                    setErrorBanner(null);
                  }
                }}
                placeholder="e.g., Price band revised via post-RHP exchange addendum from ₹102 to ₹99; triggers Market Cap and Policy re-test."
                className="w-full rounded-md border border-[#C8BBA7] bg-white px-3 py-2 text-xs text-[#180B29] resize-y disabled:bg-stone-100"
              />
              <p id="override-reason-hint" className="text-[10.5px] text-stone-600 mt-1 flex items-center gap-1">
                <AlertCircle className="w-3 h-3 text-[#C2531A] shrink-0" aria-hidden="true" />
                Leaving rationale blank is blocked at the server governance gate (HTTP 422).
              </p>
            </div>

            <div className="pt-2 border-t border-[#E4E0D8] flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => dialogRef.current?.close()}
                className="auric-press rounded-full border border-[#D6D1C7] bg-white hover:bg-[#F6F4EE] px-4 py-2 text-xs font-semibold text-[#15121C] cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting || role !== "REVIEWER"}
                className="auric-press rounded-full bg-gradient-to-b from-[#CF5E22] to-[#B64A13] hover:from-[#DA6A2D] hover:to-[#C2531A] disabled:opacity-45 disabled:cursor-not-allowed text-white px-4 py-2 text-xs font-semibold shadow-[0_6px_16px_rgba(194,83,26,0.28)] transition-colors cursor-pointer"
              >
                {submitting
                  ? "Cascading DAG & Minting..."
                  : `Commit Override & Save v${activeRevision + 1}`}
              </button>
            </div>
          </form>
        </div>
      )}
    </dialog>
  );
}
