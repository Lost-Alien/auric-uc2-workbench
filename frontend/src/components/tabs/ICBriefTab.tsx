"use client";

import type { ReactNode } from "react";
import { ArrowRight, CalendarDays, FileText, ShieldAlert, TrendingUp } from "lucide-react";
import {
  fieldEvidenceLabel,
  findSizingConflict,
  getReviewReadiness,
  isBidBlocked,
} from "@/lib/committee";
import { formatCrDisplay, formatExactFieldValue, formatShortDate } from "@/lib/format";
import type {
  BidSimulationResult,
  CalculatedMetricRecord,
  DealBundle,
  ExtractedFieldRecord,
  Severity,
  TraceabilityReport,
} from "@/lib/types";

interface ICBriefTabProps {
  bundle: DealBundle;
  readiness: ReturnType<typeof getReviewReadiness>;
  traceability: TraceabilityReport | null | undefined;
  revision: number;
  asOf: string;
  bidResult: BidSimulationResult | null;
  onInspectField: (field: ExtractedFieldRecord) => void;
  onInspectMetric: (metric: CalculatedMetricRecord) => void;
  onOpenExceptions: (id?: string) => void;
  onOpenPolicy: (ruleKey?: string) => void;
  onOpenSizing: () => void;
  onOpenNote: () => void;
}

const linkStyle =
  "rounded-md px-1 -mx-1 text-[#3B185F] font-semibold underline decoration-[#CBBED8] underline-offset-2 hover:bg-[#F3EFFA] hover:decoration-[#3B185F] transition-colors cursor-pointer";
const severityOrder: Record<Severity, number> = { CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3 };
const financialRows = [
  ["Revenue", "revenue"], ["PAT", "pat"], ["EBITDA", "ebitda"],
  ["Net Worth", "net_worth"], ["Debt", "total_debt"],
];
const offerLabels = {
  FRESH_ISSUE: "Fresh issue",
  OFS_ONLY: "Offer for sale",
  MIXED_FRESH_AND_OFS: "Fresh issue + offer for sale",
};

function BriefCard({
  title,
  icon,
  children,
}: {
  title: string;
  icon?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="auric-wb-card min-w-0 p-4">
      <div className="mb-2.5 flex items-center gap-2 border-b border-[#EFECE5] pb-2">
        {icon && (
          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-[#F6F4EE] text-[#3B185F]">
            {icon}
          </span>
        )}
        <h3 className="text-[12.5px] font-semibold text-[#15121C]">{title}</h3>
      </div>
      {children}
    </section>
  );
}

function BriefRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-1.5 border-b border-dashed border-[#EFECE5] last:border-b-0">
      <dt className="text-[11.5px] text-[#5A5566]">{label}</dt>
      <dd className="min-w-0 text-right font-mono text-[11.5px] font-medium text-[#15121C] tabular-nums [overflow-wrap:anywhere]">
        {children}
      </dd>
    </div>
  );
}

export default function ICBriefTab({
  bundle, readiness, traceability, revision, asOf, bidResult,
  onInspectField, onInspectMetric, onOpenExceptions, onOpenPolicy, onOpenSizing, onOpenNote,
}: ICBriefTabProps) {
  const fields = bundle.fields.filter((field) => field.is_active);
  const disputedKeys = new Set(readiness.exceptionBlockers
    .filter((exception) => exception.category === "CONFLICTING_VALUE")
    .map((exception) => exception.target_key));
  const field = (key: string) => fields.find((item) => item.field_key === key);
  const metric = (key: string) => bundle.metrics.find((item) => item.metric_key === key);
  const latestYear = fields.flatMap((item) => {
    const match = /_(fy\d{2})$/i.exec(item.field_key);
    return match && item.value?.trim() && financialRows.some(([, key]) =>
      item.field_key === `${key}_${match[1].toLowerCase()}`
    ) ? [match[1].toLowerCase()] : [];
  }).sort().at(-1);
  const upper = field("offer_price_upper");
  const lower = field("offer_price_lower");
  const sizingConflict = findSizingConflict(bundle.exceptions);
  const priceConflict = readiness.exceptionBlockers.find((exception) =>
    exception.category === "CONFLICTING_VALUE" && /^offer_price_(upper|lower)$/.test(exception.target_key)
  );
  const blocked = Boolean(sizingConflict) || isBidBlocked(bidResult);
  const attentionRules = bundle.compliance_tests.filter((rule) =>
    rule.status === "CONDITIONAL" || rule.status === "MANUAL_REVIEW"
  );
  const summary = bundle.ic_sections.find((section) => section.section_key === "exec_summary");
  const exceptionIssues = bundle.exceptions.filter((exception) => exception.status === "OPEN")
    .map((exception) => ({
      key: exception.exception_id,
      label: exception.target_key.replaceAll("_", " "),
      severity: exception.severity,
      category: exception.category,
      owner: exception.category.startsWith("POLICY_") ? "Market Risk" : "Reviewer (DCM VP)",
      priority: exception.exception_id === sizingConflict?.exception_id ? -1 : severityOrder[exception.severity],
      open: () => onOpenExceptions(exception.exception_id),
    }));
  const escalation = [
    ...readiness.failedRules.map((rule) => ({
      key: rule.test_id,
      label: rule.rule_name,
      severity: "HIGH",
      category: "POLICY FAIL",
      owner: "Market Risk",
      priority: severityOrder.HIGH,
      open: () => onOpenPolicy(rule.rule_key),
    })),
    ...exceptionIssues,
  ].sort((left, right) => left.priority - right.priority).slice(0, 4);

  function fieldLink(record: ExtractedFieldRecord | undefined, display?: string) {
    if (record && disputedKeys.has(record.field_key)) return "Disputed";
    if (!record?.value?.trim()) return display ?? "Unavailable";
    return (
      <button type="button" onClick={() => onInspectField(record)} className={linkStyle}
        title={`[${fieldEvidenceLabel(record)}] Inspect ${record.field_name}`}>
        {display ?? formatExactFieldValue(record.value, record.unit)}
      </button>
    );
  }

  function metricLink(record: CalculatedMetricRecord | undefined) {
    if (!record) return "Unavailable";
    return (
      <button type="button" onClick={() => onInspectMetric(record)} className={linkStyle}
        title={`[CALCULATED] Inspect ${record.metric_name}`}>
        {record.upstream_keys.some((key) => disputedKeys.has(key)) ? "Pending source review" :
          record.result === null ? "Unavailable" : record.display_value}
      </button>
    );
  }

  return (
    <div className="mx-auto max-w-6xl space-y-3.5 text-xs">
      {/* Top Executive Readiness Hero Card */}
      <section aria-labelledby="ic-brief-heading" className="auric-wb-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 id="ic-brief-heading" className="font-serif-display text-xl font-semibold tracking-tight text-[#15121C]">
              Investment Committee Readout
            </h2>
            <p className="mt-0.5 text-[11.5px] text-[#5A5566]">
              One-page committee brief with click-to-cite source figures and open review gates.
            </p>
          </div>
          <span className="inline-flex items-center rounded-full border border-[#3B185F]/20 bg-[#F3EFFA] px-3 py-1 text-[11px] font-semibold text-[#3B185F]">
            Decision Requested: Human IC Sign-Off
          </span>
        </div>

        <dl className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-[#EAE5DC] bg-[#FBF9F5] px-3.5 py-3">
            <dt className="flex items-center gap-1.5 text-[10.5px] font-medium text-[#5A5566]">
              <span
                aria-hidden="true"
                className={`size-2 rounded-full ${
                  readiness.failedRules.length ? "bg-rose-600" : readiness.blockerCount ? "bg-amber-500" : "bg-emerald-600"
                }`}
              />
              Open Blockers
            </dt>
            <dd className="mt-1 font-serif-display text-2xl font-semibold tabular-nums leading-none text-[#15121C]">
              {readiness.blockerCount}
            </dd>
            <dd className="mt-1.5 text-[10.5px] text-[#5A5566]">
              <button type="button" onClick={() => onOpenExceptions()} className={linkStyle}>
                {readiness.exceptionBlockers.length} exceptions
              </button>
              {" · "}
              <button type="button" onClick={() => onOpenPolicy(readiness.failedRules[0]?.rule_key)} className={linkStyle}>
                {readiness.failedRules.length} policy fails
              </button>
            </dd>
          </div>

          <div className="rounded-xl border border-[#EAE5DC] bg-[#FBF9F5] px-3.5 py-3">
            <dt className="text-[10.5px] font-medium text-[#5A5566]">Mandatory Fields Present</dt>
            <dd className="mt-1 font-serif-display text-2xl font-semibold tabular-nums leading-none text-[#15121C]">
              {readiness.mandatoryPresent}
              <span className="text-base font-normal text-[#787185]">/{readiness.mandatoryTotal}</span>
            </dd>
            <dd className="mt-1.5 text-[10.5px] text-[#5A5566]">
              {readiness.mandatoryPresent === readiness.mandatoryTotal ? "All mandatory slots populated" : "Missing slots flagged in Exceptions"}
            </dd>
          </div>

          <div className="rounded-xl border border-[#EAE5DC] bg-[#FBF9F5] px-3.5 py-3">
            <dt className="text-[10.5px] font-medium text-[#5A5566]">Citations Checked</dt>
            <dd className="mt-1 font-serif-display text-2xl font-semibold tabular-nums leading-none text-[#15121C]">
              {traceability ? (
                <>
                  {traceability.passed_count}
                  <span className="text-base font-normal text-[#787185]">/{traceability.total_material_fields}</span>
                </>
              ) : traceability === null ? (
                "Unavailable"
              ) : (
                "..."
              )}
            </dd>
            <dd className="mt-1.5 text-[10.5px] text-[#5A5566]">
              Document, page, section, and crop trace
            </dd>
          </div>
        </dl>
      </section>

      <div className="auric-brief-grid grid gap-3.5">
        <BriefCard title="Offer Terms & Dates" icon={<CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />}>
          <dl>
            <BriefRow label="Offer structure">{fieldLink(field("offer_structure"), offerLabels[bundle.deal.offer_structure])}</BriefRow>
            <BriefRow label="Price band">
              {priceConflict ? (
                <button type="button" className={linkStyle} onClick={() => onOpenExceptions(priceConflict.exception_id)}>Disputed price band</button>
              ) : upper?.validation_status === "OVERRIDDEN" && upper.caveat?.includes("Reviewer-supplied source:") ? (
                <>{fieldLink(upper)} cap · verify band</>
              ) : lower?.value?.trim() && upper?.value?.trim() ? (
                <>{fieldLink(lower)}{" – "}{fieldLink(upper)}</>
              ) : "Pending price-band notice"}
            </BriefRow>
            <BriefRow label="Issue size (upper band)">{metricLink(metric("gross_issue_size_upper_cr"))}</BriefRow>
            <BriefRow label="Face value">{fieldLink(field("face_value"))}</BriefRow>
            <BriefRow label="Bid opens">{fieldLink(field("issue_open_date"))}</BriefRow>
            <BriefRow label="Bid closes">{fieldLink(field("issue_close_date"))}</BriefRow>
            <BriefRow label="Revision · as of">v{revision} · {formatShortDate(asOf)}</BriefRow>
          </dl>
        </BriefCard>

        <BriefCard title={`Valuation & Financials${latestYear ? ` · ${latestYear.toUpperCase()}` : ""}`} icon={<TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />}>
          <dl>
            {financialRows.map(([label, key]) => (
              <BriefRow key={key} label={label}>{fieldLink(latestYear ? field(`${key}_${latestYear}`) : undefined)}</BriefRow>
            ))}
            <BriefRow label="P/E (upper band)">{metricLink(metric("pe_upper_unrounded"))}</BriefRow>
            <BriefRow label="EV/EBITDA (upper band)">{metricLink(metric("ev_ebitda_upper"))}</BriefRow>
          </dl>
        </BriefCard>

        <BriefCard title="Key Policy Limits & Bid Status" icon={<ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />}>
          {blocked && (
            <button type="button" onClick={() => onOpenExceptions(sizingConflict?.exception_id)}
              className="mb-2 inline-flex items-center rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-[10.5px] font-semibold text-rose-800 hover:bg-rose-100 cursor-pointer">
              BLOCKED PENDING REVIEW
            </button>
          )}
          <dl>
            <BriefRow label="Proposed Application">
              {!blocked && bidResult ? formatCrDisplay(bidResult.proposed_application_cr) : fieldLink(field("proposed_application_cr"))}
            </BriefRow>
            <BriefRow label="Estimated Allotment">
              {blocked ? "Blocked" : bidResult ? formatCrDisplay(bidResult.expected_allotment_cr) : "Run bid sizing"}
            </BriefRow>
            <BriefRow label="Policy Ceiling">
              {blocked ? "Blocked" : bidResult ? formatCrDisplay(bidResult.max_valid_allotment_cr) : "Run bid sizing"}
            </BriefRow>
          </dl>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#EFECE5] pt-2.5 text-[11px] text-[#5A5566]">
            <span>
              {readiness.failedRules.length} failed · {attentionRules.filter((rule) => rule.status === "CONDITIONAL").length} conditional · {attentionRules.filter((rule) => rule.status === "MANUAL_REVIEW").length} manual review
            </span>
            <button type="button" className={`${linkStyle} inline-flex items-center gap-1`} onClick={onOpenSizing}>
              Open bid sizing <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </button>
          </div>
          {bidResult && !blocked && <p className="mt-1 text-[10px] text-[#6B6577]">Last simulated scenario · [CALCULATED]</p>}
        </BriefCard>

        <BriefCard
          title={readiness.blockerCount > 0 ? "Open Blockers & Escalation Owners" : "Open Review Items & Owners"}
          icon={<ShieldAlert className="h-3.5 w-3.5 text-[#C2531A]" aria-hidden="true" />}
        >
          {escalation.length === 0 ? (
            <p className="rounded-xl bg-emerald-50/70 border border-emerald-200/70 px-3 py-2.5 text-xs text-emerald-800">
              No open exceptions or failed policy rules.
            </p>
          ) : (
            <ul className="divide-y divide-[#EFECE5]">
              {escalation.map((issue) => (
                <li key={issue.key} className="flex items-center justify-between gap-3 py-2 first:pt-0.5 last:pb-0.5">
                  <div className="min-w-0">
                    <p className="text-[12px] font-medium capitalize text-[#15121C] truncate">{issue.label}</p>
                    <p className="mt-0.5 text-[10.5px] text-[#5A5566]">
                      <span className="font-semibold text-rose-800">{issue.severity}</span>
                      {" · "}{issue.category.replaceAll("_", " ")}{" · "}{issue.owner}
                    </p>
                  </div>
                  <button
                    type="button"
                    aria-label={`Inspect / Resolve ${issue.label}`}
                    className="auric-press shrink-0 rounded-full border border-[#E2DCD1] bg-[#F6F4EE] hover:bg-[#F3EFFA] hover:border-[#3B185F]/30 px-2.5 py-1 text-[10.5px] font-semibold text-[#3B185F] transition-colors cursor-pointer"
                    onClick={issue.open}
                  >
                    Resolve
                  </button>
                </li>
              ))}
            </ul>
          )}
        </BriefCard>
      </div>

      <BriefCard title="Executive Summary" icon={<FileText className="h-3.5 w-3.5" aria-hidden="true" />}>
        {summary?.narrative ? (
          <>
            <div className="mb-2.5 flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-[#F3EFFA] px-2.5 py-0.5 font-mono text-[10px] font-semibold text-[#3B185F]">
                [AI NARRATIVE]
              </span>
              <span className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold ${summary.prose_numeric_verified ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-amber-200 bg-amber-50 text-amber-800"}`}>
                {summary.prose_numeric_verified ? "Prose numbers verified" : summary.prose_override_acknowledged ? "Prose override acknowledged" : "Prose verification pending"}
              </span>
            </div>
            <p className="max-w-[78ch] whitespace-pre-line text-[13px] leading-relaxed text-[#2D2838]">
              {summary.narrative}
            </p>
          </>
        ) : (
          <p className="text-xs text-[#5A5566]">Executive summary unavailable.</p>
        )}
        <button type="button" className={`${linkStyle} mt-3 inline-flex items-center gap-1 text-xs`} onClick={onOpenNote}>
          Open Full 10-Section IC Note <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </BriefCard>
    </div>
  );
}
