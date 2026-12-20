"use client";

import { AnimatePresence, motion } from "motion/react";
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
  return (
    <AnimatePresence>
      {impact && (
        <motion.div
          role="status"
          aria-live="polite"
          initial={{ opacity: 0, y: 18, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 12, scale: 0.98 }}
          transition={{ type: "spring", stiffness: 320, damping: 28 }}
          className="fixed bottom-4 right-4 z-50 w-[min(94vw,460px)] rounded-2xl bg-white/95 backdrop-blur-xl text-[#15121C] border border-[#E2DCD1] shadow-[0_24px_64px_rgba(13,8,22,0.24)] overflow-hidden"
        >
          <div className="auric-wb-dark-panel px-4 py-3 text-white flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Layers className="w-4 h-4 text-[#F2B58F]" aria-hidden="true" />
              <span className="font-mono text-[11px] font-semibold tracking-wide">
                Live DAG Cascade · v{impact.from_revision} → v{impact.to_revision}
              </span>
            </div>
            <button
              type="button"
              onClick={onDismiss}
              aria-label="Dismiss cascade impact toast"
              className="auric-press rounded-full p-1 hover:bg-white/12 text-white/75 hover:text-white cursor-pointer"
            >
              <X className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>

          <div className="p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[#5A5566]">Trigger Field</span>
              <span className="rounded-full bg-[#F3EFFA] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#3B185F]">
                {impact.trigger_key}
              </span>
            </div>

            <div>
              <div className="text-[10px] font-semibold uppercase tracking-wider text-[#5A5566] mb-1.5">
                Recomputed Deterministic Metrics ({impact.recomputed_metrics.length})
              </div>
              {impact.recomputed_metrics.length === 0 ? (
                <span className="text-[#5A5566] text-[11px]">No downstream metrics changed.</span>
              ) : (
                <div className="flex flex-wrap gap-1">
                  {impact.recomputed_metrics.slice(0, 8).map((mk) => (
                    <span
                      key={mk}
                      className="rounded-full bg-[#F6F4EE] border border-[#E6E1D8] px-2 py-0.5 font-mono text-[10px] text-[#0D6E4F]"
                    >
                      {mk}
                    </span>
                  ))}
                  {impact.recomputed_metrics.length > 8 && (
                    <span className="text-[10px] text-[#5A5566] px-1 py-0.5">
                      +{impact.recomputed_metrics.length - 8} more
                    </span>
                  )}
                </div>
              )}
            </div>

            {impact.flipped_rules.length > 0 && (
              <div className="rounded-xl bg-rose-50/75 border border-rose-200/80 p-3 space-y-1.5">
                <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-rose-800">
                  <AlertTriangle className="w-3.5 h-3.5 text-rose-700" aria-hidden="true" />
                  Policy Verdicts Flipped ({impact.flipped_rules.length})
                </div>
                {impact.flipped_rules.map((r, i) => (
                  <div
                    key={`${r.rule_key || i}`}
                    className="flex items-center justify-between gap-2 text-[11px]"
                  >
                    <span className="font-medium text-[#15121C] break-words">
                      {r.rule_name || r.rule_key}
                    </span>
                    <span className="inline-flex items-center gap-1 font-mono font-semibold shrink-0">
                      <span className="text-emerald-800">{r.from_status}</span>
                      <ArrowRight className="w-3 h-3 text-[#5A5566]" aria-hidden="true" />
                      <span className="text-rose-800">{r.to_status}</span>
                    </span>
                  </div>
                ))}
              </div>
            )}

            <div className="grid grid-cols-2 gap-2">
              <div className="rounded-xl bg-amber-50/75 border border-amber-200/80 p-2.5">
                <div className="text-[10px] font-semibold uppercase text-amber-800 mb-1">
                  Flagged ({impact.flagged_ic_sections.length})
                </div>
                <div className="flex flex-wrap gap-1">
                  {impact.flagged_ic_sections.length === 0 ? (
                    <span className="text-[10px] text-[#5A5566]">None</span>
                  ) : (
                    impact.flagged_ic_sections.map((s) => (
                      <span
                        key={s}
                        className="rounded-full bg-amber-400/20 px-2 py-0.5 font-mono text-[9.5px] text-amber-900"
                      >
                        {s}
                      </span>
                    ))
                  )}
                </div>
              </div>

              <div className="rounded-xl bg-emerald-50/75 border border-emerald-200/80 p-2.5">
                <div className="text-[10px] font-semibold uppercase text-emerald-800 mb-1 inline-flex items-center gap-1">
                  <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                  Preserved ({impact.preserved_approved_sections.length})
                </div>
                <div className="flex flex-wrap gap-1">
                  {impact.preserved_approved_sections.length === 0 ? (
                    <span className="text-[10px] text-[#5A5566]">None</span>
                  ) : (
                    impact.preserved_approved_sections.map((s) => (
                      <span
                        key={s}
                        className="rounded-full bg-emerald-400/20 px-2 py-0.5 font-mono text-[9.5px] text-emerald-900"
                      >
                        {s}
                      </span>
                    ))
                  )}
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between pt-1">
              <span className="text-[10.5px] text-[#5A5566]">
                v{impact.from_revision} preserved immutably.
              </span>
              <button
                type="button"
                onClick={() => onInspectDiff(impact.from_revision, impact.to_revision)}
                className="auric-press inline-flex items-center gap-1.5 rounded-full bg-gradient-to-b from-[#CF5E22] to-[#B64A13] hover:from-[#DA6A2D] hover:to-[#C2531A] px-3.5 py-1.5 text-xs font-semibold text-white shadow-[0_6px_16px_rgba(194,83,26,0.28)] cursor-pointer"
              >
                <GitCompare className="w-3.5 h-3.5" aria-hidden="true" />
                Compare v{impact.from_revision} vs v{impact.to_revision}
              </button>
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
