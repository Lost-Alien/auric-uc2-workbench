"use client";

import type { ReactNode } from "react";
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

const linkStyle = "rounded text-[#3B185F] font-semibold underline decoration-[#CBBED8] underline-offset-2 hover:decoration-current";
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

function BriefCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="min-w-0 rounded-lg border border-[#E4E0D8] bg-white px-3 py-2.5">
      <h3 className="mb-1.5 text-xs font-semibold text-[#15121C]">{title}</h3>
      {children}
    </section>
  );
}

function BriefRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-2 py-0.5">
      <dt className="text-[#5A5566]">{label}</dt>
      <dd className="min-w-0 text-right font-mono tabular-nums [overflow-wrap:anywhere]">{children}</dd>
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
    <div className="mx-auto max-w-6xl space-y-2.5 text-[11px]">
      <section aria-labelledby="ic-brief-heading" className="rounded-lg border border-[#E4E0D8] bg-white px-3 py-2.5">
        <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
          <h2 id="ic-brief-heading" className="text-sm font-semibold text-[#15121C]">Investment Committee Readout</h2>
          <p className="font-semibold text-[#3B185F]">Decision Requested: Human IC Sign-Off Required (Bid / Do Not Bid / Defer)</p>
        </div>
        <dl className="mt-2 flex flex-wrap gap-x-5 gap-y-1 border-t border-[#E4E0D8] pt-2 text-[#5A5566]">
          <div className="flex flex-wrap items-center gap-1.5">
            <span aria-hidden="true" className={`size-1.5 rounded-full ${readiness.failedRules.length ? "bg-rose-700" : readiness.blockerCount ? "bg-amber-600" : "bg-emerald-700"}`} />
            <dt>Blockers</dt>
            <dd className="font-mono font-semibold text-[#15121C]">{readiness.blockerCount}</dd>
            <dd>
              <button type="button" onClick={() => onOpenExceptions()} className={linkStyle}>{readiness.exceptionBlockers.length} exception gates</button>
              {" · "}
              <button type="button" onClick={() => onOpenPolicy(readiness.failedRules[0]?.rule_key)} className={linkStyle}>{readiness.failedRules.length} policy fails</button>
            </dd>
          </div>
          <div className="flex gap-1.5">
            <dt>Mandatory Fields Present</dt>
            <dd className="font-mono font-semibold text-[#15121C]">{readiness.mandatoryPresent}/{readiness.mandatoryTotal}</dd>
          </div>
          <div className="flex gap-1.5">
            <dt>Citations Checked</dt>
            <dd className="font-mono font-semibold text-[#15121C]">
              {traceability ? `${traceability.passed_count}/${traceability.total_material_fields} passed` : traceability === null ? "Unavailable" : "Checking…"}
            </dd>
          </div>
        </dl>
      </section>

      <div className="auric-brief-grid grid gap-2.5">
        <BriefCard title="Offer Terms & Dates">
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

        <BriefCard title={`Valuation & Financials${latestYear ? ` · ${latestYear.toUpperCase()}` : ""}`}>
          <dl>
            {financialRows.map(([label, key]) => (
              <BriefRow key={key} label={label}>{fieldLink(latestYear ? field(`${key}_${latestYear}`) : undefined)}</BriefRow>
            ))}
            <BriefRow label="P/E (upper band)">{metricLink(metric("pe_upper_unrounded"))}</BriefRow>
            <BriefRow label="EV/EBITDA (upper band)">{metricLink(metric("ev_ebitda_upper"))}</BriefRow>
          </dl>
        </BriefCard>

        <BriefCard title="Key Policy Limits & Bid Status">
          {blocked && (
            <button type="button" onClick={() => onOpenExceptions(sizingConflict?.exception_id)}
              className="mb-1 rounded border border-rose-200 bg-rose-50 px-2 py-0.5 font-semibold text-rose-800 hover:underline">
              BLOCKED PENDING REVIEW
            </button>
          )}
          <dl>
            <BriefRow label="Proposed Application">
              {!blocked && bidResult ? formatCrDisplay(bidResult.proposed_application_cr) : fieldLink(field("proposed_application_cr"))}
            </BriefRow>
            <BriefRow label="Estimated Allotment">
              {blocked ? "— Blocked" : bidResult ? formatCrDisplay(bidResult.expected_allotment_cr) : "Run bid sizing"}
            </BriefRow>
            <BriefRow label="Policy Ceiling">
              {blocked ? "— Blocked" : bidResult ? formatCrDisplay(bidResult.max_valid_allotment_cr) : "Run bid sizing"}
            </BriefRow>
          </dl>
          <div className="mt-1.5 flex flex-wrap items-center justify-between gap-1 text-[#5A5566]">
            <span>{readiness.failedRules.length} failed · {attentionRules.filter((rule) => rule.status === "CONDITIONAL").length} conditional · {attentionRules.filter((rule) => rule.status === "MANUAL_REVIEW").length} manual review</span>
            <button type="button" className={linkStyle} onClick={onOpenSizing}>Open bid sizing →</button>
          </div>
          {bidResult && !blocked && <p className="mt-1 text-[10px] text-[#5A5566]">Last simulated scenario · [CALCULATED]</p>}
        </BriefCard>

        <BriefCard title={readiness.blockerCount > 0 ? "Open Blockers & Escalation Owners" : "Open Review Items & Owners"}>
          {escalation.length === 0 ? <p className="text-[#5A5566]">No open exceptions or failed policy rules.</p> : (
            <ul className="divide-y divide-[#E4E0D8]">
              {escalation.map((issue) => (
                <li key={issue.key} className="flex items-center justify-between gap-2 py-0.5">
                  <div className="min-w-0">
                    <p className="font-medium capitalize text-[#15121C]">{issue.label}</p>
                    <p className="text-[10px] text-[#5A5566]">
                      <span className="font-semibold text-rose-800">{issue.severity}</span>
                      {" · "}{issue.category.replaceAll("_", " ")}{" · "}{issue.owner}
                    </p>
                  </div>
                  <button type="button" aria-label={`Inspect / Resolve ${issue.label}`}
                    className={`${linkStyle} shrink-0 text-[10px]`} onClick={issue.open}>
                    Inspect / Resolve
                  </button>
                </li>
              ))}
            </ul>
          )}
        </BriefCard>
      </div>

      <BriefCard title="Executive Summary">
        {summary?.narrative ? (
          <>
            <div className="mb-1 flex flex-wrap items-center gap-2">
              <span className="font-mono font-semibold text-[#3B185F]">[AI NARRATIVE]</span>
              <span className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${summary.prose_numeric_verified ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-amber-200 bg-amber-50 text-amber-800"}`}>
                {summary.prose_numeric_verified ? "Prose numbers verified" : summary.prose_override_acknowledged ? "Prose override acknowledged" : "Prose verification pending"}
              </span>
            </div>
            <p className="whitespace-pre-line leading-relaxed text-[#15121C]">{summary.narrative}</p>
          </>
        ) : <p className="text-[#5A5566]">Executive summary unavailable.</p>}
        <button type="button" className={`${linkStyle} mt-1.5`} onClick={onOpenNote}>Open Full 10-Section IC Note →</button>
      </BriefCard>
    </div>
  );
}
