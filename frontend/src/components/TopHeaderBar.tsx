"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  Cpu,
  Download,
  FileSpreadsheet,
  FileText,
  History,
  Lock,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  WifiOff,
} from "lucide-react";
import {
  AuricApiError,
  downloadExportFile,
  type ExportArtifactType,
} from "@/lib/api";
import type {
  DealBundle,
  DealSummary,
  HealthStatus,
  RevisionMeta,
  UserRole,
} from "@/lib/types";

interface TopHeaderBarProps {
  health: HealthStatus | null;
  healthLoading: boolean;
  healthError: string | null;
  deals: DealSummary[];
  bundle: DealBundle | null;
  revisions: RevisionMeta[];
  activeRevision: number | null;
  role: UserRole;
  busyAction: string | null;
  onSelectDeal: (dealId: string) => void;
  onSelectRevision: (rev: number) => void;
  onChangeRole: (role: UserRole) => void;
  onLoadTonbo: () => void;
  onLoadSynthetic: () => void;
  onLoadSme: () => void;
  onOpenNewDeal: () => void;
  onRefreshHealth: () => void;
  onExportError?: (message: string) => void;
  onExportComplete?: (artifact: ExportArtifactType) => void;
}

const EXPORT_ITEMS: {
  artifact: ExportArtifactType;
  label: string;
  sublabel: string;
  icon: "xlsx" | "doc" | "audit";
}[] = [
  {
    artifact: "xlsx",
    label: "Excel IPO Working (.xlsx)",
    sublabel: "Live Excel = formulas · LibreOffice verified",
    icon: "xlsx",
  },
  {
    artifact: "docx",
    label: "Draft IC Note (.docx)",
    sublabel: "10-section committee note · tagged evidence",
    icon: "doc",
  },
  {
    artifact: "pdf",
    label: "Draft IC Note (.pdf)",
    sublabel: "Committee-ready formatted PDF printout",
    icon: "doc",
  },
  {
    artifact: "exceptions.csv",
    label: "Exceptions Register (.csv)",
    sublabel: "Open & resolved conflicts, missing & breaches",
    icon: "audit",
  },
  {
    artifact: "audit.csv",
    label: "Audit Trail Ledger (.csv)",
    sublabel: "Append-only governance log (spreadsheet)",
    icon: "audit",
  },
  {
    artifact: "audit.json",
    label: "Audit Trail Ledger (.json)",
    sublabel: "Machine-readable immutable event chain",
    icon: "audit",
  },
];

function formatLlmBadge(
  health: HealthStatus | null,
  healthLoading: boolean
): {
  label: string;
  tone: "connecting" | "local" | "cloud" | "mock" | "offline";
} {
  if (!health) {
    if (healthLoading) {
      return { label: "Connecting...", tone: "connecting" };
    }
    return { label: "API Offline", tone: "offline" };
  }
  const provider = (health.llm_provider || "").trim().toLowerCase();
  if (provider === "local_llamacpp") {
    return { label: "Local RTX GPU Air-Gapped", tone: "local" };
  }
  if (provider === "offline_mock") {
    return { label: "Deterministic Local Mode", tone: "mock" };
  }
  if (provider.includes("ollama")) {
    return { label: "Local Ollama Air-Gapped", tone: "local" };
  }
  if (provider.includes("openai")) {
    return { label: "OpenAI API", tone: "cloud" };
  }
  if (provider.includes("bedrock")) {
    return { label: "AWS Bedrock", tone: "cloud" };
  }
  return {
    label: health.llm_provider ? health.llm_provider : "Deterministic Local Mode",
    tone: "mock",
  };
}

export default function TopHeaderBar({
  health,
  healthLoading,
  healthError,
  deals,
  bundle,
  revisions,
  activeRevision,
  role,
  busyAction,
  onSelectDeal,
  onSelectRevision,
  onChangeRole,
  onLoadTonbo,
  onLoadSynthetic,
  onLoadSme,
  onOpenNewDeal,
  onRefreshHealth,
  onExportError,
  onExportComplete,
}: TopHeaderBarProps) {
  const [exportOpen, setExportOpen] = useState(false);
  const [downloadingArtifact, setDownloadingArtifact] =
    useState<ExportArtifactType | null>(null);
  const exportRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!exportOpen) return;
    function onDocClick(e: MouseEvent) {
      if (exportRef.current && !exportRef.current.contains(e.target as Node)) {
        setExportOpen(false);
      }
    }
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setExportOpen(false);
      }
    }
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [exportOpen]);

  const llmInfo = formatLlmBadge(health, healthLoading);
  const dealId = bundle?.deal.deal_id ?? "";
  const dealSlug = bundle?.deal.symbol || dealId;
  const latestRevision = bundle?.deal.active_revision ?? 1;
  const effectiveRevision = activeRevision ?? latestRevision;
  const isAuditor = role === "AUDITOR";
  const isViewingHistorical =
    bundle !== null &&
    activeRevision !== null &&
    revisions.length > 0 &&
    activeRevision < Math.max(...revisions.map((r) => r.revision_id), latestRevision);

  async function handleExportDownload(artifact: ExportArtifactType) {
    if (!dealId || downloadingArtifact) return;
    setDownloadingArtifact(artifact);
    try {
      await downloadExportFile(dealId, artifact, role, effectiveRevision, dealSlug);
      setExportOpen(false);
      onExportComplete?.(artifact);
    } catch (err) {
      const msg =
        err instanceof AuricApiError
          ? `Export failed (HTTP ${err.status}): ${err.detail}`
          : err instanceof Error
          ? err.message
          : "Export download failed.";
      onExportError?.(msg);
      setExportOpen(false);
    } finally {
      setDownloadingArtifact(null);
    }
  }

  return (
    <header className="bg-[#180B29] text-white border-b border-white/10 shadow-md z-30">
      {/* Row 1: Institutional Brand + Governance Pill + System Readiness */}
      <div className="px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 border-b border-white/10">
        <div className="flex items-center gap-3 min-w-0">
          <img
            src="/auric-icon.png"
            alt="AURIC Medallion"
            width={34}
            height={34}
            className="h-8.5 w-8.5 rounded-md border border-[#E5621B]/50 bg-[#261142] object-contain shrink-0"
          />
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-serif-display text-lg font-bold tracking-wide text-white leading-none">
                AURIC
              </span>
              <span className="text-white/40 select-none">·</span>
              <span className="text-sm font-medium text-[#F6F2EB] truncate">
                IPO Committee Review Workbench
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E5621B]/20 border border-[#E5621B]/60 px-2.5 py-0.5 text-[10px] font-semibold tracking-wider text-[#FDBA8C] uppercase">
                <ShieldCheck className="w-3 h-3 text-[#E5621B]" aria-hidden="true" />
                DECISION-SUPPORT ONLY · HUMAN APPROVAL REQUIRED
              </span>
            </div>
            <p className="text-[11px] text-white/60 mt-0.5 truncate">
              AU Small Finance Bank · DCM Equity IPO Appraisal · Deterministic Decimal Engine + Page-Level Citations
            </p>
          </div>
        </div>

        {/* Right: Backend Runtime Readiness + RBAC Switcher + Export Menu */}
        <div className="flex items-center gap-2.5 flex-wrap">
          {/* LLM & LibreOffice Status */}
          <button
            type="button"
            onClick={onRefreshHealth}
            title={healthError || "Refresh backend runtime status"}
            className="inline-flex items-center gap-2 rounded-md bg-white/8 hover:bg-white/12 border border-white/15 px-2.5 py-1.5 text-[11px] transition-colors cursor-pointer"
          >
            {llmInfo.tone === "connecting" ? (
              <RefreshCw
                className="w-3.5 h-3.5 text-amber-300 animate-spin"
                aria-hidden="true"
              />
            ) : llmInfo.tone === "offline" ? (
              <WifiOff className="w-3.5 h-3.5 text-rose-400" aria-hidden="true" />
            ) : (
              <Cpu
                className={`w-3.5 h-3.5 ${
                  llmInfo.tone === "local"
                    ? "text-emerald-400"
                    : llmInfo.tone === "cloud"
                    ? "text-sky-300"
                    : "text-amber-300"
                }`}
                aria-hidden="true"
              />
            )}
            <span className="font-medium text-white/90">{llmInfo.label}</span>
            {health && (
              <>
                <span className="text-white/30">|</span>
                <span
                  className={`inline-flex items-center gap-1 font-mono text-[10px] ${
                    health.libreoffice_available ? "text-emerald-300" : "text-amber-300"
                  }`}
                >
                  {health.libreoffice_available ? (
                    <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                  ) : (
                    <ShieldAlert className="w-3 h-3" aria-hidden="true" />
                  )}
                  LibreOffice {health.libreoffice_available ? "Ready" : "Off"}
                </span>
              </>
            )}
          </button>

          {/* RBAC Role Switcher */}
          <div className="inline-flex items-center gap-1.5 rounded-md bg-[#2A1547] border border-white/15 px-2 py-1">
            <label htmlFor="rbac-role-select" className="text-[10px] uppercase tracking-wider text-white/65 font-semibold pl-1">
              Role
            </label>
            <select
              id="rbac-role-select"
              value={role}
              onChange={(e) => onChangeRole(e.target.value as UserRole)}
              className="bg-[#180B29] text-xs font-semibold text-white rounded px-2 py-1 border border-white/15 cursor-pointer"
            >
              <option value="REVIEWER">REVIEWER (DCM VP)</option>
              <option value="ANALYST">ANALYST</option>
              <option value="AUDITOR">AUDITOR (Read-Only)</option>
            </select>
            {role === "AUDITOR" && (
              <span className="inline-flex items-center gap-1 rounded bg-rose-500/25 border border-rose-400/50 px-1.5 py-0.5 text-[10px] font-semibold text-rose-200">
                <Lock className="w-3 h-3" aria-hidden="true" />
                MASKED &amp; LOCKED
              </span>
            )}
          </div>

          {/* Export Dropdown */}
          <div className="relative" ref={exportRef}>
            <button
              type="button"
              disabled={!dealId}
              aria-haspopup="menu"
              aria-expanded={exportOpen}
              onClick={() => setExportOpen((prev) => !prev)}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#E5621B] hover:bg-[#cf5413] disabled:opacity-45 disabled:cursor-not-allowed text-white px-3 py-1.5 text-xs font-semibold shadow-sm transition-colors cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" aria-hidden="true" />
              Export Pack
              <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
            </button>

            {exportOpen && dealId && (
              <div
                role="menu"
                aria-label="Export IC Pack Artifacts"
                className="absolute right-0 mt-2 w-76 rounded-lg bg-white text-[#1D1528] border border-[#E3DACB] shadow-xl py-1.5 z-50"
              >
                <div className="px-3 py-1.5 border-b border-[#EFE9DD] flex items-center justify-between">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-[#3B185F]">
                    Auditable Exports · v{effectiveRevision}
                  </span>
                  <span className="text-[10px] font-mono text-stone-500">role={role}</span>
                </div>
                {EXPORT_ITEMS.map((item) => {
                  const isDownloading = downloadingArtifact === item.artifact;
                  return (
                    <button
                      key={item.artifact}
                      type="button"
                      role="menuitem"
                      disabled={downloadingArtifact !== null}
                      onClick={() => void handleExportDownload(item.artifact)}
                      className="w-full text-left flex items-start gap-2.5 px-3 py-2 hover:bg-[#F6F2EB] disabled:opacity-60 transition-colors cursor-pointer"
                    >
                      {isDownloading ? (
                        <RefreshCw
                          className="w-4 h-4 text-[#E5621B] mt-0.5 shrink-0 animate-spin"
                          aria-hidden="true"
                        />
                      ) : item.icon === "xlsx" ? (
                        <FileSpreadsheet className="w-4 h-4 text-[#0D6E4F] mt-0.5 shrink-0" aria-hidden="true" />
                      ) : item.icon === "doc" ? (
                        <FileText className="w-4 h-4 text-[#3B185F] mt-0.5 shrink-0" aria-hidden="true" />
                      ) : (
                        <History className="w-4 h-4 text-[#3A3EA3] mt-0.5 shrink-0" aria-hidden="true" />
                      )}
                      <div className="min-w-0">
                        <div className="text-xs font-semibold text-[#1D1528]">
                          {isDownloading ? `Generating ${item.label}...` : item.label}
                        </div>
                        <div className="text-[11px] text-stone-600">{item.sublabel}</div>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Row 2: Deal Switcher + Demo Loaders + Revision Pill Switcher */}
      <div className="px-4 py-2 flex flex-wrap items-center justify-between gap-2 bg-[#210F38]">
        <div className="flex items-center gap-2 flex-wrap">
          {/* Deal Selector */}
          <div className="flex items-center gap-1.5">
            <label htmlFor="deal-switcher" className="text-[10px] uppercase tracking-wider text-white/60 font-semibold">
              Workspace
            </label>
            <select
              id="deal-switcher"
              value={dealId}
              onChange={(e) => {
                if (e.target.value) onSelectDeal(e.target.value);
              }}
              className="bg-[#180B29] text-xs font-medium text-white rounded-md px-2.5 py-1.5 border border-white/20 min-w-[230px] max-w-[320px] cursor-pointer"
            >
              {deals.length === 0 ? (
                <option value="">No deals loaded — pick a workspace</option>
              ) : (
                deals.map((d) => (
                  <option key={d.deal_id} value={d.deal_id}>
                    {d.issuer_name} ({d.segment} · v{d.active_revision}
                    {d.is_synthetic ? " · SYNTHETIC" : ""})
                  </option>
                ))
              )}
            </select>
          </div>

          <span className="h-4 w-px bg-white/15 hidden sm:inline-block" aria-hidden="true" />

          {/* 3 One-Click Demo Workspace Loaders + New Unseen IPO */}
          <button
            type="button"
            disabled={busyAction !== null || isAuditor}
            onClick={onLoadTonbo}
            title={
              isAuditor
                ? "AUDITOR role is read-only"
                : "Load official Tonbo Imaging India Ltd. IPO pack"
            }
            className="inline-flex items-center gap-1.5 rounded-md bg-white/10 hover:bg-white/18 disabled:opacity-45 disabled:cursor-not-allowed border border-white/20 px-2.5 py-1.5 text-xs font-medium text-white transition-colors cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5 text-[#FDBA8C]" aria-hidden="true" />
            {busyAction === "tonbo" ? "Loading Tonbo..." : "Load Tonbo Official Pack"}
          </button>

          <button
            type="button"
            disabled={busyAction !== null || isAuditor}
            onClick={onLoadSynthetic}
            title={
              isAuditor
                ? "AUDITOR role is read-only"
                : "Load synthetic BharatOptics ₹102→₹99 cascade demo"
            }
            className="inline-flex items-center gap-1.5 rounded-md bg-white/10 hover:bg-white/18 disabled:opacity-45 disabled:cursor-not-allowed border border-white/20 px-2.5 py-1.5 text-xs font-medium text-white transition-colors cursor-pointer"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 text-amber-300 ${busyAction === "synthetic" ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            {busyAction === "synthetic"
              ? "Loading Cascade..."
              : "Load Synthetic Cascade (₹102→₹99)"}
          </button>

          <button
            type="button"
            disabled={busyAction !== null || isAuditor}
            onClick={onLoadSme}
            title={
              isAuditor
                ? "AUDITOR role is read-only"
                : "Load synthetic NSE Emerge SME IPO demo"
            }
            className="inline-flex items-center gap-1.5 rounded-md bg-white/10 hover:bg-white/18 disabled:opacity-45 disabled:cursor-not-allowed border border-white/20 px-2.5 py-1.5 text-xs font-medium text-white transition-colors cursor-pointer"
          >
            {busyAction === "sme" ? "Loading SME..." : "Load SME Demo"}
          </button>

          <button
            type="button"
            disabled={busyAction !== null || isAuditor}
            onClick={onOpenNewDeal}
            title={
              isAuditor
                ? "AUDITOR role is read-only"
                : "Create a brand-new unseen IPO deal workspace"
            }
            className="inline-flex items-center gap-1 rounded-md bg-[#3B185F] hover:bg-[#4e217d] disabled:opacity-45 disabled:cursor-not-allowed border border-[#B08CE0]/40 px-2.5 py-1.5 text-xs font-semibold text-white transition-colors cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" aria-hidden="true" />
            New Unseen IPO
          </button>
        </div>

        {/* Revision Pill Switcher */}
        <div className="flex items-center gap-2">
          {bundle?.deal.is_synthetic && (
            <span className="rounded bg-amber-400/20 border border-amber-300/50 px-2 py-0.5 text-[10px] font-bold tracking-wider text-amber-200 uppercase">
              SYNTHETIC DEMO DATA
            </span>
          )}
          {revisions.length > 0 && (
            <div className="flex items-center gap-1 bg-[#180B29] rounded-md p-1 border border-white/15">
              <span className="text-[10px] uppercase tracking-wider text-white/55 px-1.5 font-semibold">
                Rev
              </span>
              {revisions.map((r) => {
                const isSelected = (activeRevision ?? latestRevision) === r.revision_id;
                return (
                  <button
                    key={r.revision_id}
                    type="button"
                    onClick={() => onSelectRevision(r.revision_id)}
                    className={`px-2 py-0.5 rounded text-xs font-mono font-semibold transition-colors cursor-pointer ${
                      isSelected
                        ? "bg-[#E5621B] text-white shadow-xs"
                        : "text-white/75 hover:bg-white/10"
                    }`}
                  >
                    v{r.revision_id}
                  </button>
                );
              })}
            </div>
          )}
          {isViewingHistorical && (
            <span className="rounded bg-indigo-500/30 border border-indigo-300/50 px-2 py-0.5 text-[10px] font-semibold text-indigo-100">
              Immutable Snapshot
            </span>
          )}
        </div>
      </div>
    </header>
  );
}
