"use client";

import React, { useEffect, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  FileText,
  PanelLeftClose,
  PanelLeftOpen,
  FolderLock,
  Lock,
  Upload,
} from "lucide-react";
import type { UploadDocumentParams } from "@/lib/api";
import {
  DOC_TYPE_LABELS,
  DOC_TYPE_SHORT_BADGES,
  TIER_LABELS,
} from "@/lib/format";
import type {
  ConfidentialityTier,
  DocType,
  DocumentLanguage,
  DocumentRecord,
  SourceTier,
  UserRole,
} from "@/lib/types";

interface DocumentVaultRailProps {
  collapsed?: boolean;
  onToggleCollapsed?: () => void;
  uploadRequest?: number;
  uploadDocType?: DocType;
  dealId: string | null;
  documents: DocumentRecord[];
  selectedDocId: string | null;
  role: UserRole;
  isUploading: boolean;
  uploadError: string | null;
  onInspectDocument: (doc: DocumentRecord) => void;
  onUploadDocument: (params: UploadDocumentParams) => Promise<void>;
}

const DEFAULT_TIER_FOR_DOCTYPE: Record<DocType, SourceTier> = {
  RHP: 1,
  EXCHANGE_FILING: 2,
  PRICE_BAND_AD: 2,
  RATING_RATIONALE: 2,
  ANCHOR_FILING: 3,
  INVESTMENT_POLICY: 4,
  CME_EXPOSURE: 4,
  PUBLIC_SNAPSHOT: 5,
  PREVIOUS_NOTE: 6,
  TEMPLATE: 6,
};

export default function DocumentVaultRail({
  collapsed = false,
  onToggleCollapsed,
  uploadRequest = 0,
  uploadDocType = "RHP",
  dealId,
  documents,
  selectedDocId,
  role,
  isUploading,
  uploadError,
  onInspectDocument,
  onUploadDocument,
}: DocumentVaultRailProps) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [docType, setDocType] = useState<DocType>("RHP");
  const [sourceTier, setSourceTier] = useState<SourceTier>(1);
  const [confidentiality, setConfidentiality] = useState<ConfidentialityTier>("PUBLIC");
  const [language, setLanguage] = useState<DocumentLanguage>("en");
  const [versionOrDate, setVersionOrDate] = useState("2026-07-01");
  const [sourceOwner, setSourceOwner] = useState("DCM Reviewer Upload");
  const [retrievedAt, setRetrievedAt] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  const isReadOnly = role === "AUDITOR";
  useEffect(() => {
    if (uploadRequest > 0 && !isReadOnly) {
      handleDocTypeChange(uploadDocType);
      setDrawerOpen(true);
    }
  }, [uploadRequest, isReadOnly, uploadDocType]);

  function handleDocTypeChange(nextType: DocType) {
    setDocType(nextType);
    setSourceTier(DEFAULT_TIER_FOR_DOCTYPE[nextType]);
    if (nextType === "INVESTMENT_POLICY" || nextType === "CME_EXPOSURE") {
      setConfidentiality("INTERNAL_REDACTED");
    } else if (nextType === "PREVIOUS_NOTE") {
      setConfidentiality("RESTRICTED");
    } else {
      setConfidentiality("PUBLIC");
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLocalError(null);
    if (!dealId) {
      setLocalError("Load or create an IPO workspace before uploading documents.");
      return;
    }
    if (!file) {
      setLocalError("Choose a PDF, PPTX, DOCX, HTML, JSON, or TXT document first.");
      return;
    }
    await onUploadDocument({
      file,
      doc_type: docType,
      source_tier: sourceTier,
      confidentiality,
      language,
      version_or_date: versionOrDate.trim() || "UPLOADED",
      source_owner: sourceOwner.trim() || "DCM Analyst",
      retrieved_at: retrievedAt.trim() || undefined,
    });
    setFile(null);
    setDrawerOpen(false);
  }

  if (collapsed) return (
    <aside aria-label="Document vault collapsed" className="auric-wb-rail w-12 shrink-0 border-r border-[#E4DFD4] flex flex-col items-center py-3 gap-3">
      <button type="button" onClick={onToggleCollapsed} aria-label="Expand document vault" aria-expanded={false} title="Expand document vault" className="auric-press p-1.5 rounded-lg hover:bg-white text-[#5A5566] cursor-pointer"><PanelLeftOpen className="w-4 h-4" aria-hidden="true" /></button>
      <span className="rounded-full bg-[#F3EFFA] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#3B185F] tabular-nums" title={`${documents.length} documents`}>{documents.length}</span>
    </aside>
  );

  return (
    <aside
      aria-label="Document Vault and Ingestion"
      className="auric-wb-rail w-full lg:w-[244px] shrink-0 border-r border-[#E4DFD4] flex flex-col min-h-0 overflow-y-auto auric-scroll"
    >
      {/* Vault Header */}
      <div className="px-3.5 py-3.5 border-b border-[#E6E1D8]">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <FolderLock className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
            <h2 className="font-sans text-[11px] font-semibold tracking-wide text-[#3A3545]">
              Document Vault
            </h2>
          </div>
          <button type="button" onClick={onToggleCollapsed} aria-label="Collapse document vault" aria-expanded={true} title="Collapse document vault" className="auric-press p-1 rounded-lg hover:bg-white text-[#5A5566] cursor-pointer"><PanelLeftClose className="w-4 h-4" aria-hidden="true" /></button>
        </div>
        <p className="text-[11px] text-[#6B6577] mt-1 tabular-nums">
          {documents.length} files · Append-only evidence
        </p>

        {/* Upload Drawer Toggle */}
        <button
          type="button"
          disabled={!dealId || isReadOnly}
          aria-expanded={drawerOpen}
          onClick={() => setDrawerOpen((prev) => !prev)}
          title={
            isReadOnly
              ? "AUDITOR role cannot ingest documents"
              : "Ingest any unseen IPO PDF, PPTX, Excel, or snapshot"
          }
          className="auric-press mt-2.5 w-full inline-flex items-center justify-between rounded-xl bg-white border border-[#DED8CC] shadow-[0_1px_2px_rgba(21,18,28,0.03)] hover:border-[#3B185F]/35 hover:bg-[#F3EFFA]/60 disabled:opacity-40 disabled:cursor-not-allowed text-[#3B185F] px-3 py-2 text-xs font-semibold transition-colors cursor-pointer"
        >
          <span className="inline-flex items-center gap-1.5">
            <Upload className="w-3.5 h-3.5" aria-hidden="true" />
            Upload Document
          </span>
          {drawerOpen ? (
            <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
          ) : (
            <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
          )}
        </button>
      </div>

      {/* Collapsible Upload Drawer */}
      {drawerOpen && !isReadOnly && (
        <form
          onSubmit={handleSubmit}
          aria-label="Upload New Document Form"
          className="p-3 bg-[#F7F6F2] border-b border-[#E4E0D8] space-y-2.5 text-xs"
        >
          <div>
            <label htmlFor="vault-file-input" className="block font-semibold text-[#180B29] mb-1">
              Source File (PDF / PPTX / DOCX / HTML / JSON / TXT) <span aria-hidden="true">*</span>
            </label>
            <input
              id="vault-file-input"
              name="file"
              type="file"
              accept=".pdf,.pptx,.docx,.html,.json,.txt"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="block w-full text-[11px] bg-white border border-[#D6D1C7] rounded px-2 py-1.5 file:mr-2 file:py-0.5 file:px-2 file:rounded file:border-0 file:bg-[#3B185F] file:text-white file:text-[11px] file:font-semibold"
            />
          </div>

          <div className="grid grid-cols-1 gap-2">
            <div>
              <label htmlFor="vault-doc-type" className="block font-semibold text-[#180B29] mb-0.5">
                Document Type
              </label>
              <select
                id="vault-doc-type"
                name="doc_type"
                value={docType}
                onChange={(e) => handleDocTypeChange(e.target.value as DocType)}
                className="w-full bg-white border border-[#D6D1C7] rounded px-2 py-1.5 text-xs"
              >
                {(Object.keys(DOC_TYPE_LABELS) as DocType[]).map((key) => (
                  <option key={key} value={key}>
                    {DOC_TYPE_LABELS[key]}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="vault-tier" className="block font-semibold text-[#180B29] mb-0.5">
                  Source Tier
                </label>
                <select
                  id="vault-tier"
                  name="source_tier"
                  value={sourceTier}
                  onChange={(e) => setSourceTier(Number(e.target.value) as SourceTier)}
                  className="w-full bg-white border border-[#D6D1C7] rounded px-1.5 py-1.5 text-xs"
                >
                  {([1, 2, 3, 4, 5, 6] as SourceTier[]).map((t) => (
                    <option key={t} value={t}>
                      {TIER_LABELS[t]}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="vault-lang" className="block font-semibold text-[#180B29] mb-0.5">
                  Language
                </label>
                <select
                  id="vault-lang"
                  name="language"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as DocumentLanguage)}
                  className="w-full bg-white border border-[#D6D1C7] rounded px-1.5 py-1.5 text-xs"
                >
                  <option value="en">EN (English)</option>
                  <option value="hi">HI (Hindi / Devanagari)</option>
                  <option value="mixed">MIXED (EN + HI)</option>
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="vault-conf" className="block font-semibold text-[#180B29] mb-0.5">
                Confidentiality Tier
              </label>
              <select
                id="vault-conf"
                name="confidentiality"
                value={confidentiality}
                onChange={(e) => setConfidentiality(e.target.value as ConfidentialityTier)}
                className="w-full bg-white border border-[#D6D1C7] rounded px-2 py-1.5 text-xs"
              >
                <option value="PUBLIC">PUBLIC</option>
                <option value="INTERNAL_REDACTED">INTERNAL_REDACTED (Local GPU)</option>
                <option value="RESTRICTED">RESTRICTED (Local GPU)</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="vault-version" className="block font-semibold text-[#180B29] mb-0.5">
                  Date / Version
                </label>
                <input
                  id="vault-version"
                  name="version_or_date"
                  type="text"
                  value={versionOrDate}
                  onChange={(e) => setVersionOrDate(e.target.value)}
                  className="w-full bg-white border border-[#D6D1C7] rounded px-2 py-1 text-xs"
                />
              </div>
              <div>
                <label htmlFor="vault-owner" className="block font-semibold text-[#180B29] mb-0.5">
                  Source Owner
                </label>
                <input
                  id="vault-owner"
                  name="source_owner"
                  type="text"
                  value={sourceOwner}
                  onChange={(e) => setSourceOwner(e.target.value)}
                  className="w-full bg-white border border-[#D6D1C7] rounded px-2 py-1 text-xs"
                />
              </div>
            </div>

            {docType === "PUBLIC_SNAPSHOT" && (
              <div>
                <label htmlFor="vault-retrieved" className="block font-semibold text-[#180B29] mb-0.5">
                  Retrieved Timestamp (ISO, checks 24h staleness)
                </label>
                <input
                  id="vault-retrieved"
                  name="retrieved_at"
                  type="datetime-local"
                  value={retrievedAt}
                  onChange={(e) => setRetrievedAt(e.target.value)}
                  className="w-full bg-white border border-[#D6D1C7] rounded px-2 py-1 text-xs"
                />
              </div>
            )}
          </div>

          {(localError || uploadError) && (
            <div
              role="alert"
              className="rounded bg-rose-50 border border-rose-300 text-[#9E1F3A] px-2 py-1.5 text-[11px]"
            >
              {localError || uploadError}
            </div>
          )}

          <button
            type="submit"
            disabled={isUploading}
            className="w-full rounded-md bg-[#C2531A] hover:bg-[#A94615] disabled:opacity-50 text-white py-1.5 text-xs font-semibold transition-colors cursor-pointer"
          >
            {isUploading ? "Ingesting & Extracting..." : "Ingest & Run Pipeline"}
          </button>
        </form>
      )}

      {/* Ingested Document List */}
      <div className="flex-1 overflow-y-auto auric-scroll p-2.5 space-y-1.5 min-h-[80px]">
        {documents.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[#D6D1C7] bg-white/60 p-4 text-center text-xs text-[#6B6577] leading-relaxed">
            No documents ingested yet. Load a reference pack or upload a filing above.
          </div>
        ) : (
          documents.map((doc) => {
            const isSelected = selectedDocId === doc.doc_id;
            const langLabel = doc.language === "mixed" ? "EN/HI" : doc.language.toUpperCase();
            const badge = DOC_TYPE_SHORT_BADGES[doc.doc_type] ?? {
              label: doc.doc_type,
              dot: "bg-stone-400",
              chip: "bg-stone-100 text-stone-700 border-stone-200",
            };
            return (
              <button
                key={doc.doc_id}
                type="button"
                onClick={() => onInspectDocument(doc)}
                aria-pressed={isSelected}
                title={`${doc.file_name} · ${doc.confidentiality} · SHA-256: ${doc.sha256}${doc.is_scanned ? " · OCR" : ""}${doc.is_stale ? " · Stale market snapshot" : ""}`}
                className={`auric-press w-full text-left rounded-xl px-2.5 py-2.5 transition-colors cursor-pointer ${
                  isSelected
                    ? "bg-white ring-1 ring-[#3B185F]/28 shadow-[0_2px_10px_rgba(59,24,95,0.08)]"
                    : "bg-transparent hover:bg-white/75"
                }`}
              >
                <div className="flex items-center gap-1.5 min-w-0">
                  <FileText className={`w-3.5 h-3.5 shrink-0 ${isSelected ? "text-[#3B185F]" : "text-[#6B6577]"}`} aria-hidden="true" />
                  <span className={`truncate text-[11.5px] font-medium ${isSelected ? "text-[#15121C]" : "text-[#2D2838]"}`} title={doc.file_name}>
                    {doc.file_name}
                  </span>
                  {doc.confidentiality !== "PUBLIC" && (
                    <Lock className="w-3 h-3 shrink-0 text-[#9E1F3A]/80" aria-label={doc.confidentiality} />
                  )}
                </div>
                <div className="mt-1.5 flex items-center justify-between gap-1.5">
                  <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[9.5px] font-semibold ${badge.chip}`}>
                    <span className={`h-1.5 w-1.5 rounded-full ${badge.dot}`} aria-hidden="true" />
                    {badge.label}
                  </span>
                  <span className="font-mono text-[9.5px] tabular-nums text-[#6B6577]">
                    {doc.page_count}p · {langLabel} · T{doc.source_tier}
                  </span>
                </div>
                {(doc.is_stale || doc.is_scanned) && (
                  <div className="text-[9.5px] text-[#7A6B52] mt-1 font-medium">
                    {doc.is_scanned ? "OCR processed" : ""}
                    {doc.is_scanned && doc.is_stale ? " · " : ""}
                    {doc.is_stale ? "Stale snapshot" : ""}
                  </div>
                )}
              </button>
            );
          })
        )}
      </div>
      <div className="mt-auto border-t border-[#E6E1D8] px-3.5 py-2.5 flex items-center gap-1.5 text-[10.5px] text-[#5A5566]">
        <Lock className="w-3 h-3 shrink-0 text-[#3B185F]" aria-hidden="true" />
        <span>Local-only storage for restricted files</span>
      </div>
    </aside>
  );
}
