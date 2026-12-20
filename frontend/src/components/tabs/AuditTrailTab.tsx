"use client";

import { useMemo, useState } from "react";
import {
  ArrowRight,
  Download,
  History,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import {
  AuricApiError,
  downloadExportFile,
  type ExportArtifactType,
} from "@/lib/api";
import { formatIsoTimestamp } from "@/lib/format";
import type { AuditAction, AuditEvent, UserRole } from "@/lib/types";

interface AuditTrailTabProps {
  dealId: string;
  dealSlug?: string;
  activeRevision?: number;
  events: AuditEvent[];
  role: UserRole;
}

export default function AuditTrailTab({
  dealId,
  dealSlug,
  activeRevision,
  events,
  role,
}: AuditTrailTabProps) {
  const [query, setQuery] = useState("");
  const [actionFilter, setActionFilter] = useState<"ALL" | AuditAction>("ALL");
  const [downloading, setDownloading] = useState<ExportArtifactType | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  async function handleExport(artifact: "audit.csv" | "audit.json") {
    if (downloading) return;
    setDownloading(artifact);
    setExportError(null);
    try {
      await downloadExportFile(dealId, artifact, role, activeRevision, dealSlug);
    } catch (err) {
      setExportError(
        err instanceof AuricApiError
          ? `Export failed (HTTP ${err.status}): ${err.detail}`
          : err instanceof Error
          ? err.message
          : "Audit export failed."
      );
    } finally {
      setDownloading(null);
    }
  }

  const distinctActions = useMemo(() => {
    const set = new Set<AuditAction>();
    for (const e of events) set.add(e.action);
    return Array.from(set);
  }, [events]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return [...events].reverse().filter((ev) => {
      if (actionFilter !== "ALL" && ev.action !== actionFilter) return false;
      if (!q) return true;
      return (
        ev.action.toLowerCase().includes(q) ||
        ev.actor.toLowerCase().includes(q) ||
        ev.target_key.toLowerCase().includes(q) ||
        ev.reason.toLowerCase().includes(q) ||
        (ev.source_file || "").toLowerCase().includes(q)
      );
    });
  }, [events, query, actionFilter]);

  return (
    <div className="space-y-3">
      {/* Header & 1-Click Exports */}
      <div className="auric-wb-card p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div>
            <div className="flex items-center gap-2">
              <History className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
              <h2 className="font-serif-display tracking-tight text-lg font-semibold text-[#15121C]">
                Append-Only Governance Audit Ledger ({events.length} Events)
              </h2>
            </div>
            <p className="text-[11px] text-[#5A5566] mt-0.5 flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-[#0D6E4F]" aria-hidden="true" />
              Protected by SQLite BEFORE UPDATE / BEFORE DELETE ABORT triggers; immutable chronological record.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={downloading !== null}
              onClick={() => void handleExport("audit.csv")}
              className="auric-press inline-flex items-center gap-1.5 rounded-full bg-[#3B185F] hover:bg-[#2a1045] disabled:opacity-55 text-white px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer"
            >
              {downloading === "audit.csv" ? (
                <RefreshCw className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Download className="w-3.5 h-3.5" aria-hidden="true" />
              )}
              Export CSV
            </button>
            <button
              type="button"
              disabled={downloading !== null}
              onClick={() => void handleExport("audit.json")}
              className="auric-press inline-flex items-center gap-1.5 rounded-full border border-[#3B185F]/25 bg-white hover:bg-[#F3EFFA] disabled:opacity-55 text-[#3B185F] px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer"
            >
              {downloading === "audit.json" ? (
                <RefreshCw className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Download className="w-3.5 h-3.5" aria-hidden="true" />
              )}
              Export JSON
            </button>
          </div>
        </div>

        {exportError && (
          <div
            role="alert"
            className="rounded-xl bg-rose-50 border border-rose-200/80 px-3 py-1.5 text-xs text-[#9E1F3A] flex items-center gap-2"
          >
            <ShieldAlert className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
            <span>{exportError}</span>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2">
          <search className="relative flex-1 min-w-[200px]">
            <label htmlFor="audit-search" className="sr-only">
              Search audit trail
            </label>
            <Search
              className="w-4 h-4 text-[#787185] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            />
            <input
              id="audit-search"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter by actor, target key, action, source file, or rationale..."
              className="w-full rounded-full border border-[#E2DCD1] bg-[#F6F4EE] pl-9 pr-3 py-1.5 text-xs text-[#15121C] focus:bg-white transition-colors"
            />
          </search>

          <select
            aria-label="Filter by audit action"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value as "ALL" | AuditAction)}
            className="rounded-md border border-[#D6D1C7] bg-[#F7F6F2] px-2.5 py-1.5 text-xs font-semibold text-[#15121C]"
          >
            <option value="ALL">All Actions ({events.length})</option>
            {distinctActions.map((act) => (
              <option key={act} value={act}>
                {act}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Audit Table */}
      <div
        tabIndex={0}
        role="region"
        aria-label="Append-Only Audit Trail Table"
        className="auric-table-wrapper auric-scroll rounded-lg bg-white border border-[#E4E0D8] shadow-xs max-h-[calc(100vh-305px)]"
      >
        <table className="auric-table text-left text-xs">
          <thead className="bg-[#F7F6F2] text-[10.5px] uppercase tracking-wider text-stone-600">
            <tr>
              <th scope="col" className="px-3 py-2.5 font-semibold border-b border-[#E4E0D8]">
                Ver / Time
              </th>
              <th scope="col" className="px-3 py-2.5 font-semibold border-b border-[#E4E0D8]">
                Actor &amp; Role
              </th>
              <th scope="col" className="px-3 py-2.5 font-semibold border-b border-[#E4E0D8]">
                Action &amp; Target
              </th>
              <th scope="col" className="px-3 py-2.5 font-semibold border-b border-[#E4E0D8]">
                Before → After
              </th>
              <th scope="col" className="px-3 py-2.5 font-semibold border-b border-[#E4E0D8]">
                Source &amp; Mandatory Rationale
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E4E0D8]">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-stone-500">
                  No audit events match your filter.
                </td>
              </tr>
            ) : (
              filtered.map((ev) => (
                <tr key={ev.event_id} className="hover:bg-[#F7F6F2]">
                  <td className="px-3 py-2.5 align-top whitespace-nowrap">
                    <span className="inline-block rounded bg-[#F1EFE9] text-[#5A5566] font-mono text-[10px] font-semibold px-1.5 py-0.5">
                      v{ev.version}
                    </span>
                    <div className="font-mono text-[10.5px] text-stone-500 mt-1">
                      {formatIsoTimestamp(ev.timestamp)}
                    </div>
                  </td>

                  <td className="px-3 py-2.5 align-top whitespace-nowrap">
                    <div className="font-semibold text-[#15121C]">{ev.actor}</div>
                    <span className="inline-block mt-0.5 rounded bg-[#F3EFFA] text-[#3B185F] font-mono text-[9.5px] font-semibold px-1.5 py-0.5">
                      {ev.actor_role}
                    </span>
                  </td>

                  <td className="px-3 py-2.5 align-top">
                    <span className="inline-block rounded bg-indigo-50 border border-indigo-200 text-[#3A3EA3] font-mono text-[10px] font-semibold px-1.5 py-0.5">
                      {ev.action}
                    </span>
                    <div className="font-mono text-[11px] font-semibold text-[#15121C] mt-1">
                      {ev.target_type}: {ev.target_key}
                    </div>
                  </td>

                  <td className="px-3 py-2.5 align-top font-mono text-[11px] tabular-nums">
                    {ev.before_value || ev.after_value ? (
                      <div className="inline-flex items-center gap-1.5 flex-wrap">
                        <span className="rounded bg-stone-100 px-1.5 py-0.5 text-stone-600">
                          {ev.before_value ?? "NULL"}
                        </span>
                        <ArrowRight className="w-3 h-3 text-[#C2531A]" aria-hidden="true" />
                        <span className="rounded bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 font-semibold text-[#0D6E4F]">
                          {ev.after_value ?? "NULL"}
                        </span>
                      </div>
                    ) : (
                      <span className="text-stone-400">-</span>
                    )}
                  </td>

                  <td className="px-3 py-2.5 align-top max-w-[300px]">
                    <div className="text-xs text-[#15121C] leading-snug">{ev.reason}</div>
                    {(ev.source_file || ev.page_or_section) && (
                      <div className="font-mono text-[10px] text-stone-500 mt-1 break-all">
                        {ev.source_file || ""}
                        {ev.page_or_section ? ` · ${ev.page_or_section}` : ""}
                      </div>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
