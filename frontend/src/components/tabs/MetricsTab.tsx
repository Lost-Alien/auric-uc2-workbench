"use client";

import { useMemo, useState } from "react";
import {
  AlertOctagon,
  Calculator,
  FileSpreadsheet,
  Search,
} from "lucide-react";
import { calcExceptionBadgeStyle } from "@/lib/format";
import type {
  CalculatedMetricRecord,
  ExtractedFieldRecord,
} from "@/lib/types";

interface MetricsTabProps {
  metrics: CalculatedMetricRecord[];
  fields: ExtractedFieldRecord[];
  onInspectInputField: (field: ExtractedFieldRecord) => void;
  onInspectMetric: (metric: CalculatedMetricRecord) => void;
}

const SPOTLIGHT_KPI_KEYS = [
  "post_issue_mcap_upper_cr",
  "net_issue_size_upper_cr",
  "pe_upper_unrounded",
  "ev_ebitda_upper",
  "free_float_offer_pct",
  "stop_loss_trigger_price",
] as const;

export default function MetricsTab({
  metrics,
  fields,
  onInspectInputField,
  onInspectMetric,
}: MetricsTabProps) {
  const [query, setQuery] = useState("");
  const [onlyExceptions, setOnlyExceptions] = useState(false);

  const fieldsById = useMemo(() => {
    const map = new Map<string, ExtractedFieldRecord>();
    for (const f of fields) {
      map.set(f.field_id, f);
    }
    return map;
  }, [fields]);

  const activeFieldsByKey = useMemo(() => {
    const map = new Map<string, ExtractedFieldRecord>();
    for (const f of fields) {
      if (f.is_active || !map.has(f.field_key)) {
        map.set(f.field_key, f);
      }
    }
    return map;
  }, [fields]);

  const exceptionCount = useMemo(
    () => metrics.filter((m) => m.exception_status !== "OK").length,
    [metrics]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return metrics.filter((m) => {
      if (onlyExceptions && m.exception_status === "OK") return false;
      if (!q) return true;
      return (
        m.metric_name.toLowerCase().includes(q) ||
        m.metric_key.toLowerCase().includes(q) ||
        m.formula.toLowerCase().includes(q) ||
        m.display_value.toLowerCase().includes(q) ||
        m.exception_status.toLowerCase().includes(q)
      );
    });
  }, [metrics, query, onlyExceptions]);

  // Spotlight institutional KPI metrics matching exact backend calculator.py keys
  const spotlightMetrics = useMemo(() => {
    const picked: CalculatedMetricRecord[] = [];
    const seen = new Set<string>();
    // Prefer OK spotlight KPIs first, then remaining spotlight KPIs (even if guarded)
    for (const key of SPOTLIGHT_KPI_KEYS) {
      const hit = metrics.find(
        (m) => m.metric_key === key && m.exception_status === "OK"
      );
      if (hit && !seen.has(hit.metric_key)) {
        picked.push(hit);
        seen.add(hit.metric_key);
      }
    }
    if (picked.length < 4) {
      for (const key of SPOTLIGHT_KPI_KEYS) {
        const hit = metrics.find((m) => m.metric_key === key);
        if (hit && !seen.has(hit.metric_key)) {
          picked.push(hit);
          seen.add(hit.metric_key);
        }
        if (picked.length >= 4) break;
      }
    }
    if (picked.length < 4) {
      for (const m of metrics) {
        if (!seen.has(m.metric_key) && m.exception_status === "OK") {
          picked.push(m);
          seen.add(m.metric_key);
        }
        if (picked.length >= 4) break;
      }
    }
    return picked.slice(0, 4);
  }, [metrics]);

  return (
    <div className="space-y-3">
      {/* Deterministic Engine Guarantee Banner + KPI Spotlight */}
      <div className="auric-bid-kpis grid grid-cols-2 lg:grid-cols-4 gap-3">
        {spotlightMetrics.map((m) => (
          <button
            key={m.metric_id}
            type="button"
            onClick={() => onInspectMetric(m)}
            className="auric-wb-card-interactive auric-press text-left p-3.5 border-t-2 border-t-[#3B185F]/75 cursor-pointer"
          >
            <div className="flex flex-wrap items-center justify-between gap-1">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-[#5A5566] break-words">
                {m.metric_name}
              </span>
              <span className="rounded-full bg-[#F3EFFA] px-1.5 py-0.5 font-mono text-[8.5px] font-semibold text-[#3B185F]">
                CALC
              </span>
            </div>
            <div className="font-serif-display text-xl font-semibold text-[#15121C] mt-1.5 tabular-nums break-words">
              {m.display_value}
            </div>
            <div className="font-mono text-[10px] text-[#6B6577] mt-1 break-words truncate" title={m.formula}>
              {m.formula}
            </div>
          </button>
        ))}
      </div>

      {/* Filter Bar */}
      <div className="auric-wb-card p-3 flex flex-wrap items-center justify-between gap-2.5">
        <search className="relative flex-1 min-w-[220px]">
          <label htmlFor="metrics-search" className="sr-only">
            Search calculated metrics
          </label>
          <Search
            className="w-4 h-4 text-[#787185] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
          <input
            id="metrics-search"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter metric name, formula, Excel cell, or exception status..."
            className="w-full rounded-full border border-[#E2DCD1] bg-[#F6F4EE] pl-9 pr-3 py-1.5 text-xs text-[#15121C] focus:bg-white transition-colors"
          />
        </search>

        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-1 text-[10.5px] font-semibold text-[#0D6E4F]">
            <Calculator className="w-3.5 h-3.5" aria-hidden="true" />
            Pure Python Decimal · Zero LLM Math
          </span>
          <button
            type="button"
            onClick={() => setOnlyExceptions((prev) => !prev)}
            className={`auric-press inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-semibold border transition-colors cursor-pointer ${
              onlyExceptions
                ? "bg-[#9E1F3A] text-white border-[#9E1F3A]"
                : "bg-white text-[#9E1F3A] border-rose-200/80 hover:bg-rose-50"
            }`}
          >
            <AlertOctagon className="w-3.5 h-3.5" aria-hidden="true" />
            Calc Exceptions ({exceptionCount})
          </button>
        </div>
      </div>

      {/* Metrics Table */}
      <div
        tabIndex={0}
        role="region"
        aria-label="Deterministic Calculated Metrics"
        className="auric-table-wrapper auric-scroll auric-wb-card overflow-hidden max-h-[calc(100vh-370px)]"
      >
        <table className="auric-table text-left text-xs">
          <thead className="bg-[#F6F4EE] text-[10px] uppercase tracking-wider text-[#5A5566]">
            <tr>
              <th scope="col" className="px-3 py-3 font-semibold border-b border-[#E6E1D8]">
                Metric &amp; Formula
              </th>
              <th scope="col" className="px-3 py-3 font-semibold text-right border-b border-[#E6E1D8]">
                Display / Exact Unrounded
              </th>
              <th scope="col" className="px-3 py-3 font-semibold border-b border-[#E6E1D8]">
                Excel Target(s)
              </th>
              <th scope="col" className="px-3 py-3 font-semibold border-b border-[#E6E1D8]">
                Inputs Lineage (Click to Cite)
              </th>
              <th scope="col" className="px-3 py-3 font-semibold border-b border-[#E6E1D8]">
                Guard Status
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E4E0D8]">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-stone-500">
                  No calculated metrics match your filter.
                </td>
              </tr>
            ) : (
              filtered.map((m) => {
                const statusBadge = calcExceptionBadgeStyle(m.exception_status);
                const inputEntries = Object.entries(m.inputs || {});
                const isException = m.exception_status !== "OK";

                return (
                  <tr
                    key={m.metric_id}
                    onClick={() => onInspectMetric(m)}
                    className={`transition-colors cursor-pointer ${
                      isException ? "bg-rose-50/40 hover:bg-rose-50/70" : "hover:bg-[#F7F6F2]"
                    }`}
                  >
                    <th scope="row" className="px-3 py-2.5 font-normal align-top max-w-[300px]">
                      <div className="font-semibold text-[#15121C]">{m.metric_name}</div>
                      <div className="flex items-center gap-1.5 mt-0.5 flex-wrap">
                        <span className="font-mono text-[10px] text-stone-500">
                          {m.metric_key}
                        </span>
                        <span className="rounded bg-stone-100 px-1.5 py-0.2 text-[9.5px] font-medium text-stone-600">
                          {m.period}
                        </span>
                      </div>
                      <div className="mt-1 rounded bg-[#F7F6F2] border border-[#E4E0D8] px-2 py-1 font-mono text-[10.5px] text-[#3B185F] break-words">
                        {m.formula}
                      </div>
                      {m.exception_detail && (
                        <div className="mt-1.5 rounded bg-rose-100/80 border border-rose-200/80 px-2 py-1 text-[10.5px] font-medium text-[#9E1F3A]">
                          {m.exception_detail}
                        </div>
                      )}
                    </th>

                    <td className="px-3 py-2.5 text-right align-top whitespace-nowrap">
                      <div
                        className={`font-mono text-sm font-semibold tabular-nums ${
                          isException ? "text-[#9E1F3A]" : "text-[#0D6E4F]"
                        }`}
                      >
                        {m.display_value}
                      </div>
                      <div
                        className="font-mono text-[10px] text-stone-500 mt-0.5 tabular-nums max-w-[155px] break-words ml-auto"
                        title={
                          m.result !== null
                            ? `Exact Decimal: ${m.result}`
                            : "Exact Decimal: NULL"
                        }
                      >
                        exact: {m.result ?? "NULL"}
                      </div>
                      <div className="text-[10px] text-stone-400">{m.unit}</div>
                    </td>

                    <td className="px-3 py-2.5 align-top">
                      {m.excel_targets.length === 0 ? (
                        <span className="text-stone-400">-</span>
                      ) : (
                        <div className="flex flex-col gap-1">
                          {m.excel_targets.map((cell) => (
                            <span
                              key={cell}
                              className="inline-flex items-center gap-1 rounded bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#0D6E4F] w-fit"
                            >
                              <FileSpreadsheet className="w-3 h-3 shrink-0" aria-hidden="true" />
                              {cell}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>

                    <td className="px-3 py-2.5 align-top">
                      <div className="flex flex-wrap gap-1 max-w-[260px]">
                        {inputEntries.length === 0 ? (
                          <span className="text-stone-400 text-[11px]">No linked inputs</span>
                        ) : (
                          inputEntries.map(([inpKey, meta]) => {
                            const linkedField =
                              (meta?.field_id ? fieldsById.get(meta.field_id) : undefined) ||
                              activeFieldsByKey.get(inpKey);
                            const valText =
                              meta?.value !== undefined && meta?.value !== null
                                ? String(meta.value)
                                : "NULL";
                            return (
                              <button
                                key={inpKey}
                                type="button"
                                disabled={!linkedField}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  if (linkedField) onInspectInputField(linkedField);
                                }}
                                title={
                                  linkedField
                                    ? `Inspect source crop for ${linkedField.field_name}`
                                    : `${inpKey} = ${valText}`
                                }
                                className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 font-mono text-[10px] border transition-colors ${
                                  linkedField
                                    ? "bg-indigo-50/70 hover:bg-indigo-100 border-indigo-200 text-[#3A3EA3] cursor-pointer"
                                    : "bg-stone-100 border-stone-200 text-stone-600 cursor-default"
                                }`}
                              >
                                <span>{inpKey}:</span>
                                <span className="font-semibold tabular-nums">{valText}</span>
                              </button>
                            );
                          })
                        )}
                      </div>
                    </td>

                    <td className="px-3 py-2.5 align-top whitespace-nowrap">
                      <span
                        className={`inline-flex rounded px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wide ${statusBadge.classes}`}
                      >
                        {statusBadge.label}
                      </span>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
