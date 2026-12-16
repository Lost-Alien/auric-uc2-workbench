"use client";

import { useMemo, useState } from "react";
import {
  Edit3,
  Eye,
  Lock,
  Search,
} from "lucide-react";
import { EvidenceQualityBadge, evidenceQualityDescription } from "@/components/EvidenceRail";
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

  const isAuditor = role === "AUDITOR";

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
      {/* Filter Controls */}
      <div className="rounded-lg bg-white border border-[#E3DACB] p-3 space-y-2.5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <search className="relative flex-1 min-w-[220px]">
            <label htmlFor="facts-search-input" className="sr-only">
              Search extracted facts
            </label>
            <Search
              className="w-4 h-4 text-stone-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            />
            <input
              id="facts-search-input"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search field name, key, exact value, period, or source file..."
              className="w-full rounded-md border border-[#D4C9B8] bg-[#FAF7F2] pl-9 pr-3 py-1.5 text-xs text-[#1D1528] focus:bg-white"
            />
          </search>

          <label className="inline-flex items-center gap-2 text-xs text-stone-700 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={showInactive}
              onChange={(e) => setShowInactive(e.target.checked)}
              className="accent-[#3B185F]"
            />
            Show superseded raw extractions ({fields.filter((f) => !f.is_active).length})
          </label>
        </div>

        {/* Category Filter Pills */}
        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((cat) => {
            const count = categoryCounts[cat] || 0;
            if (cat !== "all" && count === 0) return null;
            const active = category === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`rounded-full px-2.5 py-1 text-[11px] font-semibold capitalize transition-colors cursor-pointer ${
                  active
                    ? "bg-[#3B185F] text-white"
                    : "bg-[#F6F2EB] text-stone-700 hover:bg-[#ECE4D7] border border-[#E3DACB]"
                }`}
              >
                {cat}{" "}
                <span className={`font-mono text-[10px] ${active ? "text-white/80" : "text-stone-500"}`}>
                  ({count})
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Extracted Facts Data Table */}
      <div
        tabIndex={0}
        role="region"
        aria-label="Extracted Facts Registry"
        className="auric-table-wrapper auric-scroll rounded-lg bg-white border border-[#E3DACB] shadow-xs max-h-[calc(100vh-295px)]"
      >
        <table className="auric-table text-left text-xs">
          <thead className="bg-[#FAF7F2] text-[10.5px] uppercase tracking-wider text-stone-600 border-b border-[#E3DACB]">
            <tr>
              <th scope="col" className="px-3 py-2.5 font-bold border-b border-[#E3DACB]">
                Field &amp; Key
              </th>
              <th scope="col" className="px-3 py-2.5 font-bold text-right border-b border-[#E3DACB]">
                Exact Value (Decimal)
              </th>
              <th scope="col" className="px-3 py-2.5 font-bold border-b border-[#E3DACB]">
                Unit / Period
              </th>
              <th scope="col" className="px-3 py-2.5 font-bold border-b border-[#E3DACB]">
                Source Citation
              </th>
              <th scope="col" title={evidenceQualityDescription} className="px-3 py-2.5 font-bold text-center border-b border-[#E3DACB]">
                Evidence Quality
              </th>
              <th scope="col" className="px-3 py-2.5 font-bold border-b border-[#E3DACB]">
                Status
              </th>
              <th scope="col" className="px-3 py-2.5 font-bold text-right border-b border-[#E3DACB]">
                Action
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EFE9DD]">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-stone-500">
                  No extracted fields match your current search or category filter.
                </td>
              </tr>
            ) : (
              filtered.map((field) => {
                const badge = validationBadgeStyle(field.validation_status);
                const isSelected = selectedFieldId === field.field_id;
                const isMissing = field.value === null || field.value === "";

                return (
                  <tr
                    key={field.field_id}
                    onClick={() => onInspectField(field)}
                    className={`transition-colors cursor-pointer ${
                      isSelected
                        ? "bg-[#F3EFFA]"
                        : !field.is_active && field.validation_status !== "CONFLICT"
                        ? "bg-stone-50/70 text-stone-500"
                        : "hover:bg-[#FAF7F2]"
                    }`}
                  >
                    <th scope="row" className="px-3 py-2.5 font-normal align-top">
                      <div className="flex items-start gap-1.5">
                        <span className="font-semibold text-[#1D1528] leading-snug">
                          {field.field_name}
                        </span>
                        {!field.is_active && field.validation_status !== "CONFLICT" && (
                          <span className="rounded bg-stone-200 px-1 py-0.5 text-[9px] font-bold text-stone-600 uppercase">
                            Superseded
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-1.5 mt-0.5">
                        <span className="font-mono text-[10.5px] text-stone-500">
                          {field.field_key}
                        </span>
                        {!isMissing && (
                          <span className="rounded bg-indigo-50 text-[#3A3EA3] px-1 py-0.2 text-[9px] font-bold">
                            {field.validation_status === "OVERRIDDEN" ? "[HUMAN REVIEW]" : "[EXTRACTED]"}
                          </span>
                        )}
                      </div>
                    </th>

                    <td className="px-3 py-2.5 text-right align-top">
                      <div
                        className={`font-mono text-xs font-bold tabular-nums ${
                          isMissing
                            ? "text-[#9E1F3A] italic font-medium"
                            : field.validation_status === "OVERRIDDEN"
                            ? "text-[#3B185F]"
                            : "text-[#180B29]"
                        }`}
                        title={field.raw_value ? `Raw extracted: ${field.raw_value}` : undefined}
                      >
                        {formatExactFieldValue(field.value, field.unit)}
                      </div>
                      {field.raw_value && field.raw_value !== field.value && (
                        <div className="font-mono text-[10px] text-stone-400 truncate max-w-[160px] ml-auto">
                          raw: {field.raw_value}
                        </div>
                      )}
                    </td>

                    <td className="px-3 py-2.5 align-top whitespace-nowrap">
                      <div className="font-mono text-[11px] font-semibold text-stone-700">
                        {UNIT_LABELS[field.unit] || field.unit}
                      </div>
                      <div className="text-[10.5px] text-stone-500">
                        {field.period}
                        {field.period_months ? ` (${field.period_months}M)` : ""}
                      </div>
                    </td>

                    <td className="px-3 py-2.5 align-top">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onInspectField(field);
                        }}
                        className="inline-flex items-center gap-1 rounded bg-[#FAF7F2] hover:bg-[#ECE4D7] border border-[#DFD6C7] px-2 py-1 text-[11px] text-[#180B29] max-w-[200px] cursor-pointer"
                      >
                        <Eye className="w-3 h-3 text-[#3B185F] shrink-0" aria-hidden="true" />
                        {field.citation.doc_id && (
                          <span className="font-mono font-bold text-[#3B185F] shrink-0">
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
                    </td>

                    <td className="px-3 py-2.5 text-center align-top" title={evidenceQualityDescription}>
                      {field.validation_status === "OVERRIDDEN" ? (
                        <span className="text-[10.5px] font-medium text-stone-600">Reviewer override</span>
                      ) : (
                        <EvidenceQualityBadge score={field.confidence} />
                      )}
                      {field.caveat && (
                        <div className="mx-auto mt-1 max-w-[10rem] truncate text-[10.5px] text-stone-600" title={field.caveat}>
                          {field.caveat}
                        </div>
                      )}
                    </td>

                    <td className="px-3 py-2.5 align-top whitespace-nowrap">
                      <span
                        className={`inline-flex rounded px-2 py-0.5 text-[10px] font-bold tracking-wide ${badge.classes}`}
                      >
                        {badge.label}
                      </span>
                    </td>

                    <td className="px-3 py-2.5 text-right align-top whitespace-nowrap">
                      <button
                        type="button"
                        disabled={isAuditor || isHistoricalView}
                        title={
                          isAuditor
                            ? "AUDITOR role is strictly read-only"
                            : isHistoricalView
                            ? "Switch to latest revision to apply overrides"
                            : `Override ${field.field_key} with mandatory written rationale`
                        }
                        onClick={(e) => {
                          e.stopPropagation();
                          onOpenOverride(field);
                        }}
                        className="inline-flex items-center gap-1 rounded-md border border-[#3B185F]/30 bg-white hover:bg-[#3B185F] hover:text-white disabled:opacity-45 disabled:cursor-not-allowed disabled:hover:bg-white disabled:hover:text-stone-500 text-[#3B185F] px-2.5 py-1 text-[11px] font-semibold transition-colors cursor-pointer"
                      >
                        {isAuditor ? (
                          <Lock className="w-3 h-3" aria-hidden="true" />
                        ) : (
                          <Edit3 className="w-3 h-3" aria-hidden="true" />
                        )}
                        Override
                      </button>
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
