"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowLeft, ChevronDown, Download, FileSpreadsheet, FileText, History, Plus, RefreshCw } from "lucide-react";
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
  const [workspaceOpen, setWorkspaceOpen] = useState(false);
  const workspaceRef = useRef<HTMLDivElement>(null);
  const [downloadingArtifact, setDownloadingArtifact] =
    useState<ExportArtifactType | null>(null);
  const exportRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!exportOpen && !workspaceOpen) return;
    function onDocClick(e: MouseEvent) {
      if (!exportRef.current?.contains(e.target as Node)) setExportOpen(false);
      if (!workspaceRef.current?.contains(e.target as Node)) setWorkspaceOpen(false);
    }
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        if (exportOpen) exportRef.current?.querySelector("button")?.focus();
        if (workspaceOpen) workspaceRef.current?.querySelector("button")?.focus();
        setExportOpen(false);
        setWorkspaceOpen(false);
      }
    }
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [exportOpen, workspaceOpen]);

  useEffect(() => {
    const container = workspaceOpen ? workspaceRef.current : exportOpen ? exportRef.current : null;
    container?.querySelector<HTMLButtonElement>('[role="menuitem"]:not(:disabled)')?.focus();
  }, [workspaceOpen, exportOpen]);

  function handleMenuKeys(e: React.KeyboardEvent<HTMLDivElement>) {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) return;
    const items = Array.from(e.currentTarget.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not(:disabled)'));
    if (!items.length) return;
    e.preventDefault();
    const index = items.indexOf(document.activeElement as HTMLButtonElement);
    const next = e.key === "Home" ? 0 : e.key === "End" ? items.length - 1
      : e.key === "ArrowDown" ? (index + 1) % items.length
      : (index - 1 + items.length) % items.length;
    items[next]?.focus();
  }

  function selectWorkspace(action: () => void) {
    setWorkspaceOpen(false);
    workspaceRef.current?.querySelector("button")?.focus();
    action();
  }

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
      exportRef.current?.querySelector("button")?.focus();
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
      exportRef.current?.querySelector("button")?.focus();
    } finally {
      setDownloadingArtifact(null);
    }
  }

  return (
    <header className="auric-wb-header h-14 shrink-0 text-white flex items-center justify-between gap-3 px-4 z-30">
      <div className="flex items-center gap-2.5 min-w-0">
        <Link
          href="/"
          title="AURIC Product Overview"
          className="auric-press flex items-center gap-2 shrink-0 hover:opacity-90 transition-opacity"
        >
          <span
            aria-hidden="true"
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-amber-300/35 bg-gradient-to-br from-[#3B185F] to-[#C2531A] font-serif-display text-sm font-bold text-white shadow-[0_2px_10px_rgba(194,83,26,0.28)]"
          >
            A
          </span>
          <span translate="no" className="font-serif-display tracking-[0.06em] font-semibold text-[15px] text-white">
            AURIC
          </span>
        </Link>
        <Link
          href="/"
          className="auric-press hidden xl:inline-flex items-center gap-1 rounded-full border border-white/12 bg-white/[0.05] px-2.5 py-1 text-[11px] font-medium text-white/75 hover:border-white/25 hover:bg-white/[0.1] hover:text-white transition-colors shrink-0"
        >
          <ArrowLeft className="w-3 h-3" aria-hidden="true" />
          Overview
        </Link>
        <span className="h-5 w-px bg-white/12 shrink-0" aria-hidden="true" />
        <div className="relative min-w-0" ref={workspaceRef} onKeyDown={handleMenuKeys}>
          <button
            type="button"
            aria-haspopup="menu"
            aria-expanded={workspaceOpen}
            aria-controls="workspace-menu"
            onClick={() => { setWorkspaceOpen(!workspaceOpen); setExportOpen(false); }}
            onKeyDown={(e) => { if (e.key === "ArrowDown") { e.preventDefault(); setWorkspaceOpen(true); } }}
            className="auric-press flex items-center gap-2 rounded-full border border-white/12 bg-white/[0.06] px-3 py-1.5 hover:border-white/25 hover:bg-white/[0.1] text-xs min-w-0 max-w-[360px] transition-colors cursor-pointer"
          >
            <span className="truncate font-medium text-white/95">{bundle?.deal.issuer_name || "Select deal workspace"}</span>
            {bundle && (
              <span className="rounded-full bg-white/[0.1] px-2 py-0.5 font-mono text-[9.5px] font-medium text-[#F2B58F] shrink-0">
                {bundle.deal.segment}
              </span>
            )}
            <ChevronDown className="w-3.5 h-3.5 shrink-0 text-white/60" aria-hidden="true" />
          </button>
          {workspaceOpen && (
            <div
              id="workspace-menu"
              role="menu"
              aria-label="Workspace and reference packs"
              className="absolute left-0 top-full mt-2 w-[min(360px,90vw)] max-h-[75vh] overflow-y-auto auric-scroll rounded-2xl bg-white/95 backdrop-blur-xl text-[#15121C] border border-[#E4E0D8] shadow-[0_24px_60px_rgba(13,8,22,0.28)] py-2 z-50"
            >
              <div className="px-3.5 py-1.5 text-[10px] uppercase tracking-wider text-[#6B6577] font-semibold">Workspace deals</div>
              {deals.length === 0 && <p className="px-3.5 py-2 text-xs text-stone-500">No deals loaded</p>}
              {deals.map((d) => (
                <button
                  key={d.deal_id}
                  type="button"
                  role="menuitem"
                  onClick={() => selectWorkspace(() => onSelectDeal(d.deal_id))}
                  className={`w-full px-3.5 py-2.5 text-left text-xs transition-colors cursor-pointer ${
                    dealId === d.deal_id
                      ? "bg-[#F3EFFA] text-[#3B185F]"
                      : "hover:bg-[#F6F4EE]"
                  }`}
                >
                  <span className="flex items-center justify-between gap-2 font-medium">
                    <span className="truncate">{d.issuer_name}</span>
                    {dealId === d.deal_id && (
                      <span className="h-1.5 w-1.5 rounded-full bg-[#3B185F] shrink-0" aria-hidden="true" />
                    )}
                  </span>
                  <span className="block mt-0.5 text-[10px] text-[#5A5566] font-mono tabular-nums">
                    {d.segment} · v{d.active_revision}{d.is_synthetic ? " · SYNTHETIC DEMO DATA" : ""}
                  </span>
                </button>
              ))}
              <div className="px-3.5 pt-3 pb-1.5 mt-1.5 border-t border-[#ECE7DD] text-[10px] uppercase tracking-wider text-[#6B6577] font-semibold">Load reference pack</div>
              {[
                { key: "tonbo", label: "Tonbo Official Pack", action: onLoadTonbo },
                { key: "synthetic", label: "Synthetic Cascade (₹102 → ₹99)", action: onLoadSynthetic },
                { key: "sme", label: "SME Demo (Sec. vii)", action: onLoadSme },
              ].map((item) => (
                <button
                  key={item.key}
                  type="button"
                  role="menuitem"
                  disabled={busyAction !== null || isAuditor}
                  title={isAuditor ? "AUDITOR role is read-only" : undefined}
                  onClick={() => selectWorkspace(item.action)}
                  className="w-full px-3.5 py-2 text-left text-xs hover:bg-[#F6F4EE] disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
                >
                  {busyAction === item.key ? "Loading..." : item.label}
                </button>
              ))}
              <button
                type="button"
                role="menuitem"
                disabled={busyAction !== null || isAuditor}
                onClick={() => selectWorkspace(onOpenNewDeal)}
                className="w-full flex items-center gap-1.5 text-left px-3.5 py-2.5 mt-1 border-t border-[#ECE7DD] text-xs font-semibold text-[#3B185F] hover:bg-[#F3EFFA]/70 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" aria-hidden="true" /> New Unseen IPO Deal
              </button>
            </div>
          )}
        </div>
      </div>
      <div className="flex items-center gap-2 shrink-0">
        {revisions.length > 0 && (
          <select
            aria-label="Revision"
            value={effectiveRevision}
            onChange={(e) => onSelectRevision(Number(e.target.value))}
            title={isViewingHistorical ? "Historical revision: exports use this revision" : "Active revision"}
            className="rounded-full bg-[#1C1230] border border-white/14 hover:border-white/25 px-3 py-1.5 text-[11px] font-mono tabular-nums text-white transition-colors cursor-pointer"
          >
            {revisions.map((r) => <option key={r.revision_id} value={r.revision_id} className="bg-[#160F24] text-white">v{r.revision_id}</option>)}
          </select>
        )}
        <select
          aria-label="Workspace role"
          id="rbac-role-select"
          value={role}
          onChange={(e) => onChangeRole(e.target.value as UserRole)}
          title={isAuditor ? "AUDITOR: read-only, restricted inputs masked" : "Workspace role"}
          className={`rounded-full px-3 py-1.5 text-[10.5px] font-semibold tracking-wide transition-colors cursor-pointer border ${
            role === "REVIEWER"
              ? "bg-[#25153B] border-[#F2B58F]/35 text-[#F8D6BF]"
              : role === "AUDITOR"
                ? "bg-[#2E1420] border-rose-400/40 text-rose-200"
                : "bg-[#1C1230] border-white/16 text-white/90"
          }`}
        >
          <option value="ANALYST" className="bg-[#160F24] text-white">ANALYST</option>
          <option value="REVIEWER" className="bg-[#160F24] text-white">REVIEWER</option>
          <option value="AUDITOR" className="bg-[#160F24] text-white">AUDITOR</option>
        </select>
        <button
          type="button"
          onClick={onRefreshHealth}
          aria-label="Refresh system status"
          title={`${healthError || llmInfo.label} · LibreOffice ${health?.libreoffice_available ? "Ready" : "Unavailable"}. Click to refresh.`}
          className="auric-press hidden sm:flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.05] hover:bg-white/[0.1] px-2.5 py-1.5 text-[10.5px] text-white/80 transition-colors cursor-pointer"
        >
          <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${health && health.libreoffice_available ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.75)]" : "bg-amber-400"} ${healthLoading ? "animate-pulse" : ""}`} aria-hidden="true" />
          <span className="hidden md:inline">{!health ? (healthLoading ? "Connecting" : "Offline") : llmInfo.tone === "cloud" ? "Cloud" : "Local"} · LibreOffice</span>
        </button>
        <div className="relative" ref={exportRef} onKeyDown={handleMenuKeys}>
          <button
            type="button"
            disabled={!dealId}
            aria-haspopup="menu"
            aria-expanded={exportOpen}
            aria-controls="export-menu"
            onClick={() => { setExportOpen(!exportOpen); setWorkspaceOpen(false); }}
            onKeyDown={(e) => { if (e.key === "ArrowDown" && dealId) { e.preventDefault(); setExportOpen(true); } }}
            className="auric-press inline-flex items-center gap-1.5 rounded-full bg-gradient-to-b from-[#CF5E22] to-[#B64A13] hover:from-[#DA6A2D] hover:to-[#C2531A] disabled:opacity-45 disabled:cursor-not-allowed text-white text-xs font-semibold px-3.5 py-1.5 shadow-[0_6px_18px_rgba(194,83,26,0.35),inset_0_1px_0_rgba(255,255,255,0.22)] transition-colors cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" aria-hidden="true" /> Export Pack <ChevronDown className="w-3 h-3" aria-hidden="true" />
          </button>
          {exportOpen && dealId && (
            <div
              id="export-menu"
              role="menu"
              aria-label="Export IC Pack Artifacts"
              className="absolute right-0 mt-2 w-[min(312px,90vw)] rounded-2xl bg-white/95 backdrop-blur-xl text-[#15121C] border border-[#E4E0D8] shadow-[0_24px_60px_rgba(13,8,22,0.28)] py-1.5 z-50"
            >
              <div className="px-3.5 py-2 border-b border-[#ECE7DD] text-[10px] text-[#5A5566] font-mono tabular-nums">Auditable exports · v{effectiveRevision} · {role}</div>
              {EXPORT_ITEMS.map((item) => {
                const Icon = item.icon === "xlsx" ? FileSpreadsheet : item.icon === "doc" ? FileText : History;
                return (
                  <button
                    key={item.artifact}
                    type="button"
                    role="menuitem"
                    disabled={downloadingArtifact !== null}
                    onClick={() => void handleExportDownload(item.artifact)}
                    className="w-full text-left flex items-start gap-2.5 px-3.5 py-2.5 hover:bg-[#F6F4EE] disabled:opacity-60 transition-colors cursor-pointer"
                  >
                    {downloadingArtifact === item.artifact ? <RefreshCw className="w-4 h-4 text-[#3B185F] mt-0.5 animate-spin" aria-hidden="true" /> : <Icon className="w-4 h-4 text-[#5A5566] mt-0.5 shrink-0" aria-hidden="true" />}
                    <span>
                      <span className="block text-xs font-medium">{downloadingArtifact === item.artifact ? "Generating..." : item.label}</span>
                      <span className="block text-[10.5px] text-[#5A5566] mt-0.5">{item.sublabel}</span>
                    </span>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
