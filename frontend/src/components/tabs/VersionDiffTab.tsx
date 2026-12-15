"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  GitCompare,
  Layers,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import { AuricApiError, getDealDiff } from "@/lib/api";
import { formatPolicyRuleValue, readDiffProp } from "@/lib/format";
import type { DealDiffResponse, RevisionMeta, UserRole } from "@/lib/types";

interface VersionDiffTabProps {
  dealId: string;
  revisions: RevisionMeta[];
  role: UserRole;
  initialFromRev: number | null;
  initialToRev: number | null;
}

export default function VersionDiffTab({
  dealId,
  revisions,
  role,
  initialFromRev,
  initialToRev,
}: VersionDiffTabProps) {
  const revNumbers = revisions.map((r) => r.revision_id).sort((a, b) => a - b);
  const defaultFrom =
    initialFromRev ?? (revNumbers.length >= 2 ? revNumbers[0] : revNumbers[0] ?? 1);
  const defaultTo =
    initialToRev ??
    (revNumbers.length >= 2 ? revNumbers[revNumbers.length - 1] : revNumbers[0] ?? 1);

  const [fromRev, setFromRev] = useState<number>(defaultFrom);
  const [toRev, setToRev] = useState<number>(defaultTo);
  const [diff, setDiff] = useState<DealDiffResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (initialFromRev !== null) setFromRev(initialFromRev);
    if (initialToRev !== null) setToRev(initialToRev);
  }, [initialFromRev, initialToRev]);

  useEffect(() => {
    if (revNumbers.length >= 2) {
      if (!revNumbers.includes(fromRev)) setFromRev(revNumbers[0]);
      if (!revNumbers.includes(toRev) || toRev === fromRev) {
        setToRev(revNumbers[revNumbers.length - 1]);
      }
    }
  }, [revisions.length]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!dealId || revNumbers.length < 2) {
      setDiff(null);
      return;
    }
    let cancelled = false;
    async function fetchDiff() {
      setLoading(true);
      setError(null);
      try {
        const res = await getDealDiff(dealId, fromRev, toRev, role);
        if (!cancelled) setDiff(res);
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof AuricApiError
              ? `HTTP ${err.status}: ${err.detail}`
              : err instanceof Error
              ? err.message
              : "Failed to load revision diff."
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void fetchDiff();
    return () => {
      cancelled = true;
    };
  }, [dealId, fromRev, toRev, role, revNumbers.length]);

  if (revNumbers.length < 2) {
    return (
      <div className="rounded-xl bg-white border border-[#E3DACB] p-8 text-center space-y-2.5 shadow-xs">
        <div className="w-11 h-11 rounded-full bg-[#F3EFFA] border border-[#3B185F]/20 flex items-center justify-center mx-auto">
          <GitCompare className="w-5 h-5 text-[#3B185F]" aria-hidden="true" />
        </div>
        <h2 className="font-serif-display text-base font-bold text-[#180B29]">
          Only Revision v{revNumbers[0] ?? 1} Exists So Far
        </h2>
        <p className="text-xs text-stone-600 max-w-md mx-auto leading-relaxed">
          Override any field in <strong>Tab 1 (Extracted Facts)</strong> or resolve an open
          conflict in <strong>Tab 4 (Exceptions)</strong> to mint <code>v2</code> while keeping{" "}
          <code>v1</code> 100% immutable in SQLite. Try loading{" "}
          <strong>Synthetic Cascade (₹102→₹99)</strong> and overriding{" "}
          <code>offer_price_upper</code> to watch metrics, policy verdicts, and IC sections
          cascade live!
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Selector Bar */}
      <div className="rounded-lg bg-white border border-[#E3DACB] p-3.5 flex flex-wrap items-center justify-between gap-3 shadow-xs">
        <div className="flex items-center gap-2">
          <GitCompare className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
          <div>
            <h2 className="font-serif-display text-sm font-bold text-[#180B29]">
              Immutable Revision Comparison (Zero Overwrite Proof)
            </h2>
            <p className="text-[11px] text-stone-600">
              Comparing immutable snapshot v{fromRev} against v{toRev} from append-only SQLite store.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <label htmlFor="diff-from" className="font-semibold text-stone-600">
            Compare
          </label>
          <select
            id="diff-from"
            value={fromRev}
            onChange={(e) => setFromRev(Number(e.target.value))}
            className="rounded-md border border-[#D4C9B8] bg-[#FAF7F2] px-2.5 py-1.5 font-mono font-bold text-[#180B29]"
          >
            {revNumbers.map((r) => (
              <option key={r} value={r}>
                v{r}
              </option>
            ))}
          </select>

          <ArrowRight className="w-4 h-4 text-[#E5621B]" aria-hidden="true" />

          <select
            id="diff-to"
            aria-label="Target revision"
            value={toRev}
            onChange={(e) => setToRev(Number(e.target.value))}
            className="rounded-md border border-[#D4C9B8] bg-[#FAF7F2] px-2.5 py-1.5 font-mono font-bold text-[#180B29]"
          >
            {revNumbers.map((r) => (
              <option key={r} value={r}>
                v{r}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading && (
        <div className="rounded-lg bg-white border border-[#E3DACB] p-6 text-center text-xs text-stone-600 flex items-center justify-center gap-2">
          <RefreshCw className="w-4 h-4 animate-spin text-[#3B185F]" aria-hidden="true" />
          Computing immutable snapshot diff...
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-lg bg-rose-50 border border-rose-300 p-3 text-xs text-[#9E1F3A] flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 shrink-0" aria-hidden="true" />
          {error}
        </div>
      )}

      {diff && !loading && (() => {
        const policyWithFlipFlag = diff.policy_diffs.map((item) => {
          const beforeStatus = readDiffProp(item, ["from_status", "before_status", "before"]);
          const afterStatus = readDiffProp(item, ["to_status", "after_status", "after"]);
          const flipped = beforeStatus !== afterStatus;
          return { item, beforeStatus, afterStatus, flipped };
        });
        const sortedPolicyDiffs = [
          ...policyWithFlipFlag.filter((p) => p.flipped),
          ...policyWithFlipFlag.filter((p) => !p.flipped),
        ];
        const verdictFlipCount = policyWithFlipFlag.filter((p) => p.flipped).length;
        const valueOnlyPolicyCount = policyWithFlipFlag.length - verdictFlipCount;

        return (
        <div className="space-y-4">
          {/* Summary Strip */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            <div className="rounded-lg bg-white border border-[#E3DACB] p-3 min-w-0">
              <div className="text-[10px] font-bold uppercase text-stone-500 truncate">
                Changed Fields
              </div>
              <div className="font-mono text-xl font-bold text-[#3B185F] mt-0.5 tabular-nums">
                {diff.field_diffs.length}
              </div>
            </div>
            <div className="rounded-lg bg-white border border-[#E3DACB] p-3 min-w-0">
              <div className="text-[10px] font-bold uppercase text-stone-500 truncate">
                Recomputed Metrics
              </div>
              <div className="font-mono text-xl font-bold text-[#0D6E4F] mt-0.5 tabular-nums">
                {diff.metric_diffs.length}
              </div>
            </div>
            <div className="rounded-lg bg-white border border-[#E3DACB] p-3 min-w-0">
              <div className="text-[10px] font-bold uppercase text-stone-500 truncate">
                Verdict Flips
              </div>
              <div
                className={`font-mono text-xl font-bold mt-0.5 tabular-nums ${
                  verdictFlipCount > 0 ? "text-[#9E1F3A]" : "text-stone-700"
                }`}
              >
                {verdictFlipCount}
              </div>
              <div className="text-[10px] font-mono text-stone-500 truncate">
                + {valueOnlyPolicyCount} value/headroom update
                {valueOnlyPolicyCount === 1 ? "" : "s"}
              </div>
            </div>
            <div className="rounded-lg bg-white border border-[#E3DACB] p-3 min-w-0">
              <div className="text-[10px] font-bold uppercase text-stone-500 truncate">
                IC Section Diffs
              </div>
              <div className="font-mono text-xl font-bold text-[#E5621B] mt-0.5 tabular-nums">
                {diff.section_diffs.length}
              </div>
            </div>
          </div>

          {/* 1. Field Diffs */}
          <section className="rounded-xl bg-white border border-[#E3DACB] overflow-hidden shadow-xs">
            <div className="px-4 py-2.5 bg-[#FAF7F2] border-b border-[#E3DACB] font-serif-display text-sm font-bold text-[#180B29]">
              1. Extracted Field Changes (v{diff.from_revision} vs v{diff.to_revision})
            </div>
            {diff.field_diffs.length === 0 ? (
              <div className="p-4 text-xs text-stone-500">No field values changed between v{diff.from_revision} and v{diff.to_revision}.</div>
            ) : (
              <div className="auric-table-wrapper">
                <table className="auric-table table-fixed w-full text-left text-xs">
                  <thead className="bg-[#FAF7F2] text-[10px] uppercase text-stone-600">
                    <tr>
                      <th className="w-[32%] px-3 py-2 border-b border-[#E3DACB]">Field Key</th>
                      <th className="w-[21%] px-3 py-2 border-b border-[#E3DACB]">Before (v{diff.from_revision})</th>
                      <th className="w-[21%] px-3 py-2 border-b border-[#E3DACB]">After (v{diff.to_revision})</th>
                      <th className="w-[26%] px-3 py-2 border-b border-[#E3DACB]">Status Change</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9DD]">
                    {diff.field_diffs.map((item, idx) => (
                      <tr key={idx}>
                        <td className="px-3 py-2 font-mono font-bold text-[#180B29] break-words">
                          {readDiffProp(item, ["field_key", "key", "field_name"])}
                        </td>
                        <td className="px-3 py-2 font-mono text-stone-600 bg-rose-50/35 tabular-nums break-words">
                          {readDiffProp(item, ["from_value", "before", "before_value", "old_value"])}
                        </td>
                        <td className="px-3 py-2 font-mono font-bold text-[#0D6E4F] bg-emerald-50/40 tabular-nums break-words">
                          {readDiffProp(item, ["to_value", "after", "after_value", "new_value"])}
                        </td>
                        <td className="px-3 py-2 font-mono text-[11px] text-[#3B185F] break-words">
                          {readDiffProp(item, ["from_status", "before_status"], "")}
                          {readDiffProp(item, ["to_status", "after_status"], "")
                            ? ` → ${readDiffProp(item, ["to_status", "after_status"], "")}`
                            : "OVERRIDDEN"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* 2. Metric Diffs */}
          <section className="rounded-xl bg-white border border-[#E3DACB] overflow-hidden shadow-xs">
            <div className="px-4 py-2.5 bg-[#FAF7F2] border-b border-[#E3DACB] font-serif-display text-sm font-bold text-[#180B29]">
              2. Recomputed Deterministic Metrics
            </div>
            {diff.metric_diffs.length === 0 ? (
              <div className="p-4 text-xs text-stone-500">No calculated metrics changed.</div>
            ) : (
              <div className="auric-table-wrapper">
                <table className="auric-table table-fixed w-full text-left text-xs">
                  <thead className="bg-[#FAF7F2] text-[10px] uppercase text-stone-600">
                    <tr>
                      <th className="w-[46%] px-3 py-2 border-b border-[#E3DACB]">Metric</th>
                      <th className="w-[27%] px-3 py-2 border-b border-[#E3DACB]">Before (v{diff.from_revision})</th>
                      <th className="w-[27%] px-3 py-2 border-b border-[#E3DACB]">After (v{diff.to_revision})</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9DD]">
                    {diff.metric_diffs.map((item, idx) => (
                      <tr key={idx}>
                        <td className="px-3 py-2 min-w-0">
                          <div className="font-semibold text-[#1D1528] break-words">
                            {readDiffProp(item, ["metric_name", "metric_key", "key"])}
                          </div>
                          <div className="font-mono text-[10px] text-stone-500 truncate">
                            {readDiffProp(item, ["metric_key", "key"], "")}
                          </div>
                        </td>
                        <td className="px-3 py-2 font-mono text-stone-600 bg-rose-50/35 tabular-nums break-words">
                          {readDiffProp(item, ["from_display", "before_display", "from_result", "before", "old_value"])}
                        </td>
                        <td className="px-3 py-2 font-mono font-bold text-[#0D6E4F] bg-emerald-50/40 tabular-nums break-words">
                          {readDiffProp(item, ["to_display", "after_display", "to_result", "after", "new_value"])}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* 3. Policy Diffs */}
          <section className="rounded-xl bg-white border border-[#E3DACB] overflow-hidden shadow-xs">
            <div className="px-4 py-2.5 bg-[#FAF7F2] border-b border-[#E3DACB] flex flex-wrap items-center justify-between gap-2">
              <div className="font-serif-display text-sm font-bold text-[#180B29]">
                3. Flipped &amp; Re-Tested Policy Rules
              </div>
              <div className="flex items-center gap-1.5 text-[10.5px] font-mono">
                <span className="rounded bg-rose-50 border border-rose-300 text-[#9E1F3A] font-bold px-2 py-0.5 tabular-nums">
                  {verdictFlipCount} Verdict Flip{verdictFlipCount === 1 ? "" : "s"}
                </span>
                <span className="rounded bg-stone-100 border border-stone-200 text-stone-700 px-2 py-0.5 tabular-nums">
                  {valueOnlyPolicyCount} Headroom Update{valueOnlyPolicyCount === 1 ? "" : "s"}
                </span>
              </div>
            </div>
            {sortedPolicyDiffs.length === 0 ? (
              <div className="p-4 text-xs text-stone-500">No policy compliance verdicts or headroom values changed.</div>
            ) : (
              <div className="auric-table-wrapper">
                <table className="auric-table table-fixed w-full text-left text-xs">
                  <thead className="bg-[#FAF7F2] text-[10px] uppercase text-stone-600">
                    <tr>
                      <th className="w-[44%] px-3 py-2 border-b border-[#E3DACB]">Policy Rule</th>
                      <th className="w-[28%] px-3 py-2 border-b border-[#E3DACB]">Before (v{diff.from_revision})</th>
                      <th className="w-[28%] px-3 py-2 border-b border-[#E3DACB]">After (v{diff.to_revision})</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9DD]">
                    {sortedPolicyDiffs.map(({ item, beforeStatus, afterStatus, flipped }, idx) => {
                      const ruleKey = readDiffProp(item, ["rule_key", "key"], "");
                      const rawBeforeActual = readDiffProp(item, ["from_actual", "before_actual"], "");
                      const rawAfterActual = readDiffProp(item, ["to_actual", "after_actual"], "");
                      return (
                        <tr key={idx} className={flipped ? "bg-rose-50/45" : ""}>
                          <td className="px-3 py-2 min-w-0">
                            <div className="flex items-center gap-1.5 flex-wrap">
                              <span className="font-semibold text-[#1D1528] break-words">
                                {readDiffProp(item, ["rule_name", "rule_key", "key"])}
                              </span>
                              {flipped ? (
                                <span className="rounded bg-[#9E1F3A] text-white font-mono text-[9px] font-bold px-1.5 py-0.5 uppercase">
                                  Verdict Flip
                                </span>
                              ) : (
                                <span className="rounded bg-stone-100 border border-stone-200 text-stone-600 font-mono text-[9px] font-semibold px-1.5 py-0.5 uppercase">
                                  Headroom
                                </span>
                              )}
                            </div>
                            <div className="font-mono text-[10px] text-stone-500 truncate mt-0.5">
                              {ruleKey}
                            </div>
                          </td>
                          <td className="px-3 py-2 font-mono align-top min-w-0">
                            <div className="font-bold text-stone-700">{beforeStatus}</div>
                            {rawBeforeActual && (
                              <div
                                title={`Exact Decimal: ${rawBeforeActual}`}
                                className="text-[10.5px] text-stone-500 tabular-nums truncate mt-0.5"
                              >
                                {formatPolicyRuleValue(rawBeforeActual, ruleKey)}
                              </div>
                            )}
                          </td>
                          <td className="px-3 py-2 font-mono align-top min-w-0">
                            <div
                              className={`font-bold ${
                                afterStatus === "FAIL"
                                  ? "text-[#9E1F3A]"
                                  : afterStatus === "PASS"
                                  ? "text-[#0D6E4F]"
                                  : "text-[#B45309]"
                              }`}
                            >
                              {afterStatus}
                            </div>
                            {rawAfterActual && (
                              <div
                                title={`Exact Decimal: ${rawAfterActual}`}
                                className="text-[10.5px] text-stone-600 tabular-nums truncate mt-0.5"
                              >
                                {formatPolicyRuleValue(rawAfterActual, ruleKey)}
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* 4. Selective IC Note Section Invalidation */}
          <section className="rounded-xl bg-white border border-[#E3DACB] overflow-hidden shadow-xs">
            <div className="px-4 py-2.5 bg-[#FAF7F2] border-b border-[#E3DACB] flex flex-wrap items-center justify-between gap-2">
              <div className="font-serif-display text-sm font-bold text-[#180B29] flex items-center gap-1.5">
                <Layers className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
                4. Selective IC Section Invalidation vs Preserved Approvals
              </div>
              <span className="inline-flex items-center gap-1 text-[10.5px] font-semibold text-[#0D6E4F]">
                <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                Untouched APPROVED sections stay intact
              </span>
            </div>
            {diff.section_diffs.length === 0 ? (
              <div className="p-4 text-xs text-stone-500">No IC Note section review statuses changed.</div>
            ) : (
              <div className="auric-table-wrapper">
                <table className="auric-table table-fixed w-full text-left text-xs">
                  <thead className="bg-[#FAF7F2] text-[10px] uppercase text-stone-600">
                    <tr>
                      <th className="w-[26%] px-3 py-2 border-b border-[#E3DACB]">Section</th>
                      <th className="w-[18%] px-3 py-2 border-b border-[#E3DACB]">Status v{diff.from_revision}</th>
                      <th className="w-[20%] px-3 py-2 border-b border-[#E3DACB]">Status v{diff.to_revision}</th>
                      <th className="w-[36%] px-3 py-2 border-b border-[#E3DACB]">Stale Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9DD]">
                    {diff.section_diffs.map((item, idx) => {
                      const toSt = readDiffProp(item, ["to_status", "after_status", "after"]);
                      return (
                        <tr
                          key={idx}
                          className={
                            toSt === "NEEDS_RE_REVIEW"
                              ? "bg-amber-50/55"
                              : toSt === "APPROVED"
                              ? "bg-emerald-50/40"
                              : ""
                          }
                        >
                          <td className="px-3 py-2 font-semibold text-[#1D1528] break-words">
                            {readDiffProp(item, ["section_name", "section_key", "key"])}
                          </td>
                          <td className="px-3 py-2 font-mono text-stone-600 break-words">
                            {readDiffProp(item, ["from_status", "before_status", "before"])}
                          </td>
                          <td className="px-3 py-2 font-mono font-bold text-[#B45309] break-words">
                            {toSt}
                          </td>
                          <td className="px-3 py-2 text-[11px] text-stone-700 break-words">
                            {readDiffProp(item, ["stale_reason", "reason"], "—")}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
        );
      })()}
    </div>
  );
}
