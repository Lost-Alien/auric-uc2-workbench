"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  FileText,
  FolderLock,
  Lock,
  ScanLine,
  Upload,
} from "lucide-react";
import type { UploadDocumentParams } from "@/lib/api";
import {
  confidentialityBadgeStyle,
  DOC_TYPE_LABELS,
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

  return (
    <aside
      aria-label="Document Vault and Ingestion"
      className="w-full lg:w-[232px] shrink-0 bg-[#FFFFFF] border-r border-[#E3DACB] flex flex-col min-h-0"
    >
      {/* Vault Header */}
      <div className="px-3.5 py-3 border-b border-[#E3DACB] bg-[#FAF7F2]">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <FolderLock className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
            <h2 className="font-serif-display text-sm font-bold text-[#180B29]">
              Document Vault
            </h2>
          </div>
          <span className="rounded-full bg-[#3B185F]/10 text-[#3B185F] font-mono text-[11px] font-semibold px-2 py-0.5 tabular-nums">
            {documents.length}
          </span>
        </div>
        <p className="text-[11px] text-stone-600 mt-1">
          Append-only SHA-256 evidence store. Click any filing to inspect.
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
          className="mt-2.5 w-full inline-flex items-center justify-between rounded-md bg-[#3B185F] hover:bg-[#2c1148] disabled:bg-stone-300 disabled:text-stone-600 disabled:cursor-not-allowed text-white px-2.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer"
        >
          <span className="inline-flex items-center gap-1.5">
            <Upload className="w-3.5 h-3.5" aria-hidden="true" />
            Upload New Document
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
          className="p-3 bg-[#F6F2EB] border-b border-[#E3DACB] space-y-2.5 text-xs"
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
              className="block w-full text-[11px] bg-white border border-[#D4C9B8] rounded px-2 py-1.5 file:mr-2 file:py-0.5 file:px-2 file:rounded file:border-0 file:bg-[#3B185F] file:text-white file:text-[11px] file:font-semibold"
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
                className="w-full bg-white border border-[#D4C9B8] rounded px-2 py-1.5 text-xs"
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
                  className="w-full bg-white border border-[#D4C9B8] rounded px-1.5 py-1.5 text-xs"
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
                  className="w-full bg-white border border-[#D4C9B8] rounded px-1.5 py-1.5 text-xs"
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
                className="w-full bg-white border border-[#D4C9B8] rounded px-2 py-1.5 text-xs"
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
                  className="w-full bg-white border border-[#D4C9B8] rounded px-2 py-1 text-xs"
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
                  className="w-full bg-white border border-[#D4C9B8] rounded px-2 py-1 text-xs"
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
                  className="w-full bg-white border border-[#D4C9B8] rounded px-2 py-1 text-xs"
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
            className="w-full rounded-md bg-[#E5621B] hover:bg-[#cf5413] disabled:opacity-50 text-white py-1.5 text-xs font-semibold transition-colors cursor-pointer"
          >
            {isUploading ? "Ingesting & Extracting..." : "Ingest & Run Pipeline"}
          </button>
        </form>
      )}

      {/* Data Residency & Air-Gap Guarantee (positioned high, clear of bottom-left corner) */}
      <div className="px-3 py-2 bg-[#180B29] text-white border-b border-white/10">
        <div className="flex items-start gap-2">
          <Lock className="w-3.5 h-3.5 text-[#E5621B] mt-0.5 shrink-0" aria-hidden="true" />
          <div className="text-[10.5px] leading-snug min-w-0">
            <div className="font-semibold text-[#F6F2EB]">
              Redacted Policy &amp; CME pinned local
            </div>
            <div className="text-[9.5px] text-white/65 mt-0.5">
              Zero outbound transfer for INTERNAL_REDACTED &amp; RESTRICTED files.
            </div>
          </div>
        </div>
      </div>

      {/* Ingested Document List */}
      <div className="flex-1 overflow-y-auto auric-scroll p-2 pb-14 space-y-2">
        {documents.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[#D4C9B8] p-4 text-center text-xs text-stone-500">
            No documents ingested yet. Load Tonbo Official Pack, Synthetic Cascade, SME Demo, or upload a filing above.
          </div>
        ) : (
          documents.map((doc) => {
            const isSelected = selectedDocId === doc.doc_id;
            const conf = confidentialityBadgeStyle(doc.confidentiality);
            const langLabel = doc.language === "mixed" ? "EN/HI" : doc.language.toUpperCase();
            return (
              <button
                key={doc.doc_id}
                type="button"
                onClick={() => onInspectDocument(doc)}
                className={`w-full text-left rounded-lg p-2.5 border transition-all cursor-pointer ${
                  isSelected
                    ? "bg-[#F3EFFA] border-[#3B185F] shadow-xs"
                    : "bg-white hover:bg-[#FAF7F2] border-[#E8E0D2]"
                }`}
              >
                <div className="flex items-center justify-between gap-1.5 min-w-0">
                  <div className="flex items-center gap-1.5 min-w-0 flex-1">
                    <FileText
                      className={`w-3.5 h-3.5 shrink-0 ${
                        isSelected ? "text-[#3B185F]" : "text-stone-500"
                      }`}
                      aria-hidden="true"
                    />
                    <span
                      className="block min-w-0 flex-1 truncate text-xs font-semibold text-[#1D1528] leading-snug"
                      title={doc.file_name}
                    >
                      {doc.file_name}
                    </span>
                  </div>
                  <span className="shrink-0 rounded bg-[#180B29] text-white font-mono text-[10px] font-bold px-1.5 py-0.5">
                    T{doc.source_tier}
                  </span>
                </div>

                {/* Badges Row */}
                <div className="mt-2 flex flex-wrap items-center gap-1">
                  <span
                    className={`rounded px-1.5 py-0.5 text-[9.5px] font-semibold tracking-wide ${conf.classes}`}
                  >
                    {conf.label}
                  </span>
                  <span className="rounded bg-stone-100 border border-stone-200 px-1.5 py-0.5 font-mono text-[9.5px] font-semibold text-stone-700">
                    {langLabel}
                  </span>
                  <span className="rounded bg-stone-100 border border-stone-200 px-1.5 py-0.5 font-mono text-[9.5px] text-stone-700 tabular-nums">
                    {doc.page_count}p
                  </span>
                  {doc.is_scanned && (
                    <span
                      title="Scanned document processed with OCR"
                      className="inline-flex items-center gap-0.5 rounded bg-indigo-50 border border-indigo-200 px-1.5 py-0.5 text-[9.5px] font-semibold text-[#3A3EA3]"
                    >
                      <ScanLine className="w-2.5 h-2.5" aria-hidden="true" />
                      OCR
                    </span>
                  )}
                  {doc.is_stale && (
                    <span className="inline-flex items-center gap-0.5 rounded bg-amber-100 border border-amber-400 px-1.5 py-0.5 text-[9.5px] font-bold text-[#B45309]">
                      <AlertTriangle className="w-2.5 h-2.5" aria-hidden="true" />
                      STALE ⚠
                    </span>
                  )}
                </div>

                {/* SHA-256 & Doc Type */}
                <div className="mt-1.5 flex items-center justify-between gap-1.5 text-[10px] text-stone-500">
                  <span className="truncate min-w-0 flex-1" title={doc.doc_type}>
                    {doc.doc_type}
                  </span>
                  <span
                    title={`SHA-256: ${doc.sha256}`}
                    className="font-mono text-[10px] text-stone-600 shrink-0"
                  >
                    #{doc.sha256.slice(0, 8)}
                  </span>
                </div>
              </button>
            );
          })
        )}
      </div>
    </aside>
  );
}
