"use client";

import { useMemo, useState } from "react";
import {
  Edit3,
  Eye,
  Lock,
  Search,
} from "lucide-react";
import { EvidenceQualityBadge, evidenceQualityDescription } from "@/components/EvidenceRail";
import { fieldEvidenceLabel } from "@/lib/committee";
import {
  formatExactFieldValue,
  UNIT_LABELS,
  validationBadgeStyle,
} from "@/lib/format";
import type {
  ExtractedFieldRecord,
  FieldCategory,
  UserRole,
} from "@/lib/types";

interface ExtractedFactsTabProps {
  fields: ExtractedFieldRecord[];
  selectedFieldId: string | null;
  role: UserRole;
  isHistoricalView: boolean;
  onInspectField: (field: ExtractedFieldRecord) => void;
  onOpenOverride: (field: ExtractedFieldRecord) => void;
}

function rawFactValue(field: ExtractedFieldRecord, fields: ExtractedFieldRecord[]) {
  const raw = field.raw_value;
  if (!field.caveat?.startsWith("[CALCULATED] Sum") || !field.field_key.startsWith("total_debt_") || raw?.includes("+")) {
    return raw;
  }
  const suffix = field.field_key.slice("total_debt".length);
  const component = (key: string) => fields.find((candidate) =>
    candidate.field_key === key + suffix && candidate.is_active &&
    candidate.validation_status !== "CONFLICT" && candidate.raw_value?.trim() &&
    candidate.citation.doc_id === field.citation.doc_id && candidate.period_months === field.period_months
  )?.raw_value;
  for (const [left, right] of [["long_borrowings", "short_borrowings"], ["debt_securities", "other_borrowings"]]) {
    const first = component(left);
    const second = component(right);
    if (first && second && (first === raw || second === raw)) return `${first} + ${second}`;
  }
  return raw;
}

const CATEGORIES: ("all" | FieldCategory)[] = [
  "all",
  "issuer",
  "issue",
  "financial",
  "valuation",
  "market",
  "objects",
  "anchor",
  "exposure",
  "risk",
  "governance",
];

export default function ExtractedFactsTab({
  fields,
  selectedFieldId,
  role,
  isHistoricalView,
  onInspectField,
  onOpenOverride,
}: ExtractedFactsTabProps) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<"all" | FieldCategory>("all");
  const [showInactive, setShowInactive] = useState(false);

  const isAuditor = role !== "REVIEWER";

  const categoryCounts = useMemo(() => {
    const counts: Record<string, number> = { all: 0 };
    for (const f of fields) {
      if (!showInactive && !f.is_active && f.validation_status !== "CONFLICT") continue;
      counts.all += 1;
      counts[f.category] = (counts[f.category] || 0) + 1;
    }
    return counts;
  }, [fields, showInactive]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return fields.filter((f) => {
      if (!showInactive && !f.is_active && f.validation_status !== "CONFLICT") {
        return false;
      }
      if (category !== "all" && f.category !== category) {
        return false;
      }
      if (!q) return true;
      return (
        f.field_name.toLowerCase().includes(q) ||
        f.field_key.toLowerCase().includes(q) ||
        (f.value || "").toLowerCase().includes(q) ||
        f.citation.file_name.toLowerCase().includes(q) ||
        f.period.toLowerCase().includes(q)
      );
    });
  }, [fields, query, category, showInactive]);

  return (
    <div className="space-y-3">
      <div className="auric-wb-card flex flex-wrap items-center gap-2 p-2.5">
        <search className="relative flex-1 min-w-[180px]">
          <label htmlFor="facts-search-input" className="sr-only">Search extracted facts</label>
          <Search className="w-3.5 h-3.5 text-[#787185] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
          <input id="facts-search-input" type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search facts or sources" className="w-full rounded-full border border-[#E2DCD1] bg-[#F6F4EE] focus:bg-white pl-8 pr-3 py-1.5 text-xs transition-colors" />
        </search>
        <select aria-label="Fact category" value={category} onChange={(e) => setCategory(e.target.value as "all" | FieldCategory)} className="min-w-0 max-w-[170px] rounded-full border border-[#E2DCD1] bg-white px-3 py-1.5 text-[11px] font-medium capitalize cursor-pointer">
          {CATEGORIES.map((cat) => <option key={cat} value={cat}>{cat === "all" ? "All Categories" : cat.charAt(0).toUpperCase() + cat.slice(1)} ({categoryCounts[cat] || 0})</option>)}
        </select>
        <label className="inline-flex items-center gap-1.5 rounded-full bg-[#F6F4EE] border border-[#E2DCD1] px-2.5 py-1 text-[10.5px] text-[#5A5566] cursor-pointer whitespace-nowrap">
          <input type="checkbox" checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} className="accent-[#3B185F]" />Superseded <span className="font-mono tabular-nums">({fields.filter((f) => !f.is_active).length})</span>
        </label>
      </div>

      {/* Extracted Facts Data Table */}
      <div
        tabIndex={0}
        role="region"
        aria-label="Extracted IPO facts"
        className="auric-table-wrapper auric-scroll auric-wb-card overflow-hidden max-h-[calc(100vh-280px)]"
      >
        <table className="auric-table auric-facts-table text-left text-xs">
          <colgroup><col style={{ width: "31%" }} /><col style={{ width: "20%" }} /><col style={{ width: "14%" }} /><col style={{ width: "17%" }} /><col style={{ width: "18%" }} /></colgroup>
          <thead className="bg-[#F6F4EE] text-[9.5px] uppercase tracking-wider text-[#5A5566]">
            <tr>
              <th scope="col" className="py-2.5 font-semibold border-b border-[#E6E1D8]">Field / Source</th>
              <th scope="col" className="py-2.5 font-semibold text-right border-b border-[#E6E1D8]">Exact Value</th>
              <th scope="col" className="py-2.5 font-semibold border-b border-[#E6E1D8]">Period / Unit</th>
              <th scope="col" title={evidenceQualityDescription} className="py-2.5 font-semibold border-b border-[#E6E1D8]">Evidence Quality</th>
              <th scope="col" className="py-2.5 font-semibold border-b border-[#E6E1D8]">Status / Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EFECE5]">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-stone-500">
                  No extracted fields match your current search or category filter.
                </td>
              </tr>
            ) : (
              filtered.map((field) => {
                const badge = validationBadgeStyle(field.validation_status);
                const isSelected = selectedFieldId === field.field_id;
                const isMissing = field.value === null || field.value === "";
                const evidence = fieldEvidenceLabel(field);
                const raw = rawFactValue(field, fields);

                return (
                  <tr
                    key={field.field_id}
                    onClick={() => onInspectField(field)}
                    className={`group transition-colors cursor-pointer ${
                      isSelected
                        ? "bg-[#F3EFFA]/60"
                        : !field.is_active && field.validation_status !== "CONFLICT"
                        ? "bg-stone-50/70 text-stone-500"
                        : "hover:bg-[#F7F5F0]"
                    }`}
                  >
                    <th scope="row" className={`px-3 py-2.5 font-normal align-top border-l-[3px] ${isSelected ? "border-[#3B185F]" : "border-transparent"}`}>
                      <div className="flex items-start gap-1.5">
                        <span className="font-semibold text-[#15121C] leading-snug">
                          {field.field_name}
                        </span>
                        {!field.is_active && field.validation_status !== "CONFLICT" && (
                          <span className="rounded bg-stone-200 px-1 py-0.5 text-[9px] font-semibold text-stone-600 uppercase">
                            Superseded
                          </span>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-1 mt-0.5">
                        <span className="font-mono text-[9px] text-stone-500 break-all">
                          {field.field_key}
                        </span>
                        {!isMissing && (
                          <span className="font-mono text-[9px] text-[#6B6577]">
                            [{evidence}]
                          </span>
                        )}
                      </div>
                      <button
                        type="button"
                        title={`${field.citation.file_name || "No source cited"} · ${field.citation.section || "No section"}`}
                        aria-label={`Inspect evidence for ${field.field_name}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          onInspectField(field);
                        }}
                        className="flex items-center gap-1 mt-1 text-[10px] text-[#5A5566] max-w-full min-w-0 hover:text-[#3B185F] cursor-pointer"
                      >
                        <Eye className="w-3 h-3 text-[#3B185F] shrink-0" aria-hidden="true" />
                        {field.citation.doc_id && (
                          <span className="font-mono font-semibold text-[#3B185F] shrink-0">
                            T{field.source_tier}
                          </span>
                        )}
                        <span className="truncate">{field.citation.file_name || "No source cited"}</span>
                        {field.citation.page_number !== null && (
                          <span className="font-mono text-[10px] text-stone-600 shrink-0">
                            p.{field.citation.page_number}
                          </span>
                        )}
                      </button>
                    </th>

                    <td className="px-3 py-2.5 text-right align-top max-w-[14rem]">
                      <div
                        className={`font-mono text-xs font-semibold tabular-nums ${
                          field.unit === "TEXT" ? "line-clamp-2 text-left" : ""
                        } ${
                          isMissing
                            ? "text-[#9E1F3A] italic font-medium"
                            : field.validation_status === "OVERRIDDEN"
                            ? "text-[#3B185F]"
                            : "text-[#15121C]"
                        }`}
                        title={
                          field.value
                            ? `${formatExactFieldValue(field.value, field.unit)}${raw ? ` (raw: ${raw})` : ""}`
                            : undefined
                        }
                      >
                        {formatExactFieldValue(field.value, field.unit)}
                      </div>
                      {raw && (evidence === "CALCULATED" ||
                        (field.unit !== "TEXT" && raw.trim().toLowerCase() !== (field.value || "").trim().toLowerCase())) && (
                          <div className="font-mono text-[10px] text-stone-500" title={raw}>
                            raw: {raw}
                          </div>
                        )}
                    </td>

                    <td className="px-3 py-2.5 align-top">
                      <div className="font-mono text-[11px] font-semibold text-stone-700">
                        {UNIT_LABELS[field.unit] || field.unit}
                      </div>
                      <div className="font-mono tabular-nums text-[10.5px] text-stone-500">
                        {field.period}
                        {field.period_months ? ` (${field.period_months}M)` : ""}
                      </div>
                    </td>


                    <td className="px-3 py-2.5 text-center align-top" title={evidenceQualityDescription}>
                      {field.validation_status === "OVERRIDDEN" ? (
                        <span className="rounded-full bg-[#F3EFFA] px-2 py-0.5 text-[10px] font-semibold text-[#3B185F]">Override</span>
                      ) : (
                        <EvidenceQualityBadge score={field.confidence} />
                      )}
                      {field.caveat && (
                        <div
                          className="mx-auto mt-1 max-w-[9.5rem] truncate text-[9.5px] text-[#8E8799]"
                          title={field.caveat}
                        >
                          {field.caveat.replace(/^Evidence quality\s+\d+(?:\.\d+)?%\s*\|\s*/i, "")}
                        </div>
                      )}
                    </td>

                    <td className="px-3 py-2.5 align-top">
                      <span className="inline-flex items-center gap-1.5 text-[9.5px] font-semibold text-[#5A5566]">
                        <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${field.validation_status === "CONFLICT" || field.validation_status === "MISSING_CRITICAL" ? "bg-rose-600" : field.validation_status === "VERIFIED" ? "bg-emerald-600" : "bg-[#9A93A5]"}`} aria-hidden="true" />
                        {badge.label}
                      </span>
                      <div className="mt-1.5">
                        <button
                          type="button"
                          disabled={role !== "REVIEWER" || isHistoricalView}
                          title={
                            role !== "REVIEWER"
                              ? "Field overrides require REVIEWER role"
                              : isHistoricalView
                              ? "Switch to latest revision to apply overrides"
                              : `Override ${field.field_key} with mandatory written rationale`
                          }
                          onClick={(e) => {
                            e.stopPropagation();
                            onOpenOverride(field);
                          }}
                          className="auric-press inline-flex items-center gap-1 rounded-full border border-[#3B185F]/20 bg-white px-2.5 py-0.5 text-[10px] font-semibold text-[#3B185F] hover:bg-[#F3EFFA] disabled:opacity-40 disabled:cursor-not-allowed opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 focus-visible:opacity-100 [@media(hover:none)]:opacity-100 transition-opacity cursor-pointer"
                        >
                          {isAuditor ? (
                            <Lock className="w-3 h-3" aria-hidden="true" />
                          ) : (
                            <Edit3 className="w-3 h-3" aria-hidden="true" />
                          )}
                          Override
                        </button>
                      </div>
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
