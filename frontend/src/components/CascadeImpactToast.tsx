"use client";

import React from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  GitCompare,
  Layers,
  X,
} from "lucide-react";
import type { CascadeImpactSummary } from "@/lib/types";

interface CascadeImpactToastProps {
  impact: CascadeImpactSummary | null;
  onDismiss: () => void;
  onInspectDiff: (fromRev: number, toRev: number) => void;
}

export default function CascadeImpactToast({
  impact,
  onDismiss,
  onInspectDiff,
}: CascadeImpactToastProps) {
  if (!impact) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 w-[min(94vw,460px)] rounded-xl bg-[#180B29] text-white border border-[#E5621B]/60 shadow-2xl overflow-hidden"
    >
      <div className="px-4 py-2.5 bg-[#2A1348] border-b border-white/10 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Layers className="w-4 h-4 text-[#E5621B]" aria-hidden="true" />
          <span className="text-xs font-bold tracking-wide uppercase">
            Live DAG Cascade · v{impact.from_revision} → v{impact.to_revision}
          </span>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss cascade impact toast"
          className="rounded p-1 hover:bg-white/15 text-white/80 cursor-pointer"
        >
          <X className="w-4 h-4" aria-hidden="true" />
        </button>
      </div>

      <div className="p-4 space-y-3 text-xs">
        <div className="flex items-center justify-between gap-2">
          <span className="text-white/70">Trigger Field:</span>
          <span className="font-mono font-semibold text-[#FDBA8C]">
            {impact.trigger_key}
          </span>
        </div>

        {/* Metrics Recomputed */}
        <div>
          <div className="text-[10px] font-bold uppercase tracking-wider text-white/60 mb-1">
            Recomputed Deterministic Metrics ({impact.recomputed_metrics.length})
          </div>
          {impact.recomputed_metrics.length === 0 ? (
            <span className="text-white/50 text-[11px]">No downstream metrics changed.</span>
          ) : (
            <div className="flex flex-wrap gap-1">
              {impact.recomputed_metrics.slice(0, 8).map((mk) => (
                <span
                  key={mk}
                  className="rounded bg-white/10 border border-white/15 px-1.5 py-0.5 font-mono text-[10px] text-emerald-200"
                >
                  {mk}
                </span>
              ))}
              {impact.recomputed_metrics.length > 8 && (
                <span className="text-[10px] text-white/60 px-1 py-0.5">
                  +{impact.recomputed_metrics.length - 8} more
                </span>
              )}
            </div>
          )}
        </div>

        {/* Flipped Policy Rules */}
        {impact.flipped_rules.length > 0 && (
          <div className="rounded-lg bg-rose-950/60 border border-rose-400/40 p-2.5 space-y-1.5">
            <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-rose-200">
              <AlertTriangle className="w-3.5 h-3.5 text-rose-300" aria-hidden="true" />
              Policy Verdicts Flipped ({impact.flipped_rules.length})
            </div>
            {impact.flipped_rules.map((r, i) => (
              <div
                key={`${r.rule_key || i}`}
                className="flex items-center justify-between gap-2 text-[11px]"
              >
                <span className="font-medium text-white truncate">
                  {r.rule_name || r.rule_key}
                </span>
                <span className="inline-flex items-center gap-1 font-mono font-bold shrink-0">
                  <span className="text-emerald-300">{r.from_status}</span>
                  <ArrowRight className="w-3 h-3 text-white/70" aria-hidden="true" />
                  <span className="text-rose-300">{r.to_status}</span>
                </span>
              </div>
            ))}
          </div>
        )}

        {/* Flagged vs Preserved IC Sections */}
        <div className="grid grid-cols-2 gap-2">
          <div className="rounded-lg bg-amber-950/40 border border-amber-400/35 p-2">
            <div className="text-[10px] font-bold uppercase text-amber-200 mb-1">
              Flagged Re-Review ({impact.flagged_ic_sections.length})
            </div>
            <div className="flex flex-wrap gap-1">
              {impact.flagged_ic_sections.length === 0 ? (
                <span className="text-[10px] text-white/50">None</span>
              ) : (
                impact.flagged_ic_sections.map((s) => (
                  <span
                    key={s}
                    className="rounded bg-amber-400/20 px-1.5 py-0.5 font-mono text-[10px] text-amber-100"
                  >
                    {s}
                  </span>
                ))
              )}
            </div>
          </div>

          <div className="rounded-lg bg-emerald-950/40 border border-emerald-400/35 p-2">
            <div className="text-[10px] font-bold uppercase text-emerald-200 mb-1 inline-flex items-center gap-1">
              <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
              Preserved ({impact.preserved_approved_sections.length})
            </div>
            <div className="flex flex-wrap gap-1">
              {impact.preserved_approved_sections.length === 0 ? (
                <span className="text-[10px] text-white/50">No prior approved</span>
              ) : (
                impact.preserved_approved_sections.map((s) => (
                  <span
                    key={s}
                    className="rounded bg-emerald-400/20 px-1.5 py-0.5 font-mono text-[10px] text-emerald-100"
                  >
                    {s}
                  </span>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Action */}
        <div className="flex items-center justify-between pt-1">
          <span className="text-[10.5px] text-white/60">
            v{impact.from_revision} preserved immutably in SQLite.
          </span>
          <button
            type="button"
            onClick={() => onInspectDiff(impact.from_revision, impact.to_revision)}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#E5621B] hover:bg-[#cf5413] px-3 py-1.5 text-xs font-semibold text-white transition-colors cursor-pointer"
          >
            <GitCompare className="w-3.5 h-3.5" aria-hidden="true" />
            Compare v{impact.from_revision} vs v{impact.to_revision}
          </button>
        </div>
      </div>
    </div>
  );
}
