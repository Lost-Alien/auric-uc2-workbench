"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Scale,
  SlidersHorizontal,
} from "lucide-react";
import { AuricApiError, getBankBaselines, simulateBid } from "@/lib/api";
import type { BidSimulationPayload } from "@/lib/api";
import { isBidBlocked, POLICY_RISK_ORDER } from "@/lib/committee";
import {
  complianceBadgeStyle,
  formatCrDisplay,
  formatInrDisplay,
  formatIntegerGrouping,
  formatPctDisplay,
  formatPolicyRuleValue,
  formatPolicyThresholdDisplay,
} from "@/lib/format";
import type {
  BidSimulationResult,
  ComplianceStatus,
  ComplianceTestRecord,
  DealSummary,
  ExceptionRecord,
  ExtractedFieldRecord,
  UserRole,
} from "@/lib/types";

interface PolicyBidTabProps {
  deal: DealSummary;
  complianceTests: ComplianceTestRecord[];
  fields: ExtractedFieldRecord[];
  role: UserRole;
  activeRevision: number;
  sizingConflict?: ExceptionRecord;
  onResolveDispute: () => void;
  onSimulationComplete?: (result: BidSimulationResult) => void;
}

const QIB_PRESETS = ["1", "10", "25", "50", "75", "100"];
const MASKED_BASELINE = "[MASKED; RESTRICTED]";
const BID_NUMBER = /^(?:\d+(?:\.\d*)?|\.\d+)$/;
const ZERO = /^0*(?:\.0*)?$/;

function bidInputError(value: string, minimum: "positive" | "nonnegative" | "shares") {
  const text = value.trim();
  if (minimum === "shares") {
    return /^\d+$/.test(text) && Number.isSafeInteger(Number(text))
      ? null : "Enter a non-negative whole share count within the supported range.";
  }
  if (BID_NUMBER.test(text) && (minimum !== "positive" || !ZERO.test(text))) return null;
  return minimum === "positive" ? "Enter a number greater than zero." : "Enter a number of zero or more.";
}

function InputError({ id, message }: { id: string; message?: string | null }) {
  return message ? <p id={id} className="mt-1 text-[11px] font-medium text-rose-800">{message}</p> : null;
}

function BidValue({ label, value, detail, accent }: { label: string; value: string; detail?: string; accent?: "default" | "blocked" | "pass" }) {
  return (
    <div className="rounded-xl border border-white/12 bg-white/[0.06] backdrop-blur-md px-3.5 py-3">
      <dt className="text-[10.5px] font-medium text-white/60">{label}</dt>
      <dd
        className={`mt-1 font-mono text-lg font-bold tabular-nums [overflow-wrap:anywhere] ${
          accent === "blocked" ? "text-rose-300" : accent === "pass" ? "text-emerald-300" : "text-white"
        }`}
      >
        {value}
      </dd>
      {detail && <dd className="mt-0.5 text-[10px] text-white/55">{detail}</dd>}
    </div>
  );
}

function PolicyValueCell({ value, ruleKey }: { value: string | null; ruleKey: string }) {
  return (
    <td className="px-3 py-3 align-top text-right font-mono text-[11px] tabular-nums"
      title={value ?? "Unavailable or not applicable"}>
      {value === null ? "-" : formatPolicyRuleValue(value, ruleKey)}
    </td>
  );
}

interface DefaultBidInputs {
  proposedAppCr: string;
  qibOversubX: string;
  existingAuShares: string;
  existingGroupCr: string;
}

function getDefaultBidInputs(
  deal: DealSummary,
  fields: ExtractedFieldRecord[]
): DefaultBidInputs {
  const findActiveVal = (key: string): string | null => {
    const match = fields.find(
      (f) => f.field_key === key && f.is_active && f.value !== null && f.value.trim() !== ""
    );
    return match?.value?.trim() ?? null;
  };

  const groupField =
    findActiveVal("existing_industry_group_allotment_cr") ??
    findActiveVal("group_exposure_existing");
  const proposed = findActiveVal("proposed_application_cr");
  const oversub = findActiveVal("expected_qib_oversubscription_x");
  const shares = findActiveVal("existing_au_shares") ?? "0";
  const isSmeDeal = deal.segment === "SME";
  const sym = (deal.symbol || "").toUpperCase();
  const issuerLow = (deal.issuer_name || "").toLowerCase();

  if (isSmeDeal) {
    return {
      proposedAppCr: proposed ?? "5.00",
      qibOversubX: oversub ?? "1",
      existingAuShares: shares,
      existingGroupCr: "0",
    };
  }

  if (sym === "TONBO" || issuerLow.includes("tonbo")) {
    return {
      proposedAppCr: proposed ?? "595.00",
      qibOversubX: oversub ?? "25",
      existingAuShares: shares,
      existingGroupCr: groupField || "0",
    };
  }

  if (sym === "BHARATOPT" || issuerLow.includes("bharatoptics")) {
    return {
      proposedAppCr: proposed ?? "15.00",
      qibOversubX: oversub ?? "1",
      existingAuShares: shares,
      existingGroupCr: groupField || "17",
    };
  }

  return {
    proposedAppCr: proposed ?? "100.00",
    qibOversubX: oversub ?? "25",
    existingAuShares: shares,
    existingGroupCr: groupField || "0",
  };
}

export default function PolicyBidTab(props: PolicyBidTabProps) {
  return <PolicyBidForm key={`${props.deal.deal_id}:${props.role}:${props.activeRevision}`} {...props} />;
}

function PolicyBidForm({
  deal,
  complianceTests,
  fields,
  role,
  activeRevision,
  sizingConflict,
  onResolveDispute,
  onSimulationComplete,
}: PolicyBidTabProps) {
  const isSme = deal.segment === "SME";
  const isAuditor = role === "AUDITOR";
  const [initialDefaults] = useState(() => getDefaultBidInputs(deal, fields));

  const [proposedAppCr, setProposedAppCr] = useState(initialDefaults.proposedAppCr);
  const [qibOversubX, setQibOversubX] = useState(initialDefaults.qibOversubX);
  const [offerPriceOverride, setOfferPriceOverride] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(false);

  const [existingAuShares, setExistingAuShares] = useState(initialDefaults.existingAuShares);
  const [existingGroupCr, setExistingGroupCr] = useState(initialDefaults.existingGroupCr);
  const [existingMainboardCr, setExistingMainboardCr] = useState<string | null>(null);
  const [existingEquityCr, setExistingEquityCr] = useState<string | null>(null);
  const [existingSmeCr, setExistingSmeCr] = useState<string | null>(null);
  const [baselines, setBaselines] = useState<Record<string, string>>({});

  const [simResult, setSimResult] = useState<BidSimulationResult | null>(null);
  const [simLoading, setSimLoading] = useState(false);
  const [simError, setSimError] = useState<string | null>(null);

  const [statusFilter, setStatusFilter] = useState<"ALL" | ComplianceStatus>("ALL");
  const errors = {
    app: bidInputError(proposedAppCr, "positive"),
    qib: bidInputError(qibOversubX, "positive"),
    price: offerPriceOverride.trim() ? bidInputError(offerPriceOverride, "positive") : null,
    shares: bidInputError(existingAuShares, "shares"),
    group: bidInputError(existingGroupCr, "nonnegative"),
    mainboard: existingMainboardCr === null ? null : bidInputError(existingMainboardCr, "nonnegative"),
    equity: existingEquityCr === null ? null : bidInputError(existingEquityCr, "nonnegative"),
    sme: existingSmeCr === null ? null : bidInputError(existingSmeCr, "nonnegative"),
  };
  const invalid = Object.values(errors).some(Boolean);
  const disputeInBundle = Boolean(sizingConflict);
  const blocked = disputeInBundle || isBidBlocked(simResult);

  const simulationId = useRef(0);
  const onSimCompleteRef = useRef(onSimulationComplete);
  onSimCompleteRef.current = onSimulationComplete;

  useEffect(() => {
    let active = true;
    void getBankBaselines(role)
      .then((data) => { if (active) setBaselines(data); })
      .catch(() => { /* Illustrative values remain available while offline. */ });
    return () => { active = false; };
  }, [role]);

  const runSimulation = useCallback(async () => {
    if (invalid || disputeInBundle) return;
    const requestId = ++simulationId.current;
    setSimLoading(true);
    setSimError(null);
    const payload: BidSimulationPayload = {
      proposed_application_cr: proposedAppCr.trim(),
      expected_qib_oversubscription_x: qibOversubX.trim(),
      existing_au_shares: Number(existingAuShares.trim()),
      existing_industry_group_allotment_cr: existingGroupCr.trim(),
      existing_mainboard_pipeline_cr: existingMainboardCr?.trim() || undefined,
      existing_equity_portfolio_cr: existingEquityCr?.trim() || undefined,
      existing_sme_pipeline_cr: existingSmeCr?.trim() || undefined,
      offer_price_override: offerPriceOverride.trim() ? offerPriceOverride.trim() : null,
    };
    try {
      const res = await simulateBid(deal.deal_id, payload, role, activeRevision);
      if (requestId !== simulationId.current) return;
      setSimResult(res);
      onSimCompleteRef.current?.(res);
    } catch (err) {
      if (requestId !== simulationId.current) return;
      if (err instanceof AuricApiError) {
        setSimError(`HTTP ${err.status}: ${err.detail}`);
      } else {
        setSimError(err instanceof Error ? err.message : "Bid simulation failed.");
      }
    } finally {
      if (requestId === simulationId.current) setSimLoading(false);
    }
  }, [
    deal.deal_id,
    invalid,
    disputeInBundle,
    role,
    activeRevision,
    proposedAppCr,
    qibOversubX,
    existingAuShares,
    existingGroupCr,
    existingMainboardCr,
    existingEquityCr,
    existingSmeCr,
    offerPriceOverride,
  ]);

  // Live debounced recalculation whenever inputs or revision change
  useEffect(() => {
    setSimResult(null);
    setSimError(null);
    setSimLoading(false);
    if (invalid || disputeInBundle) return;
    const timer = setTimeout(() => {
      void runSimulation();
    }, 240);
    return () => {
      clearTimeout(timer);
      simulationId.current += 1;
    };
  }, [runSimulation, invalid, disputeInBundle]);

  const ruleSummary = useMemo(() => {
    const counts: Record<ComplianceStatus, number> = {
      PASS: 0,
      FAIL: 0,
      CONDITIONAL: 0,
      MANUAL_REVIEW: 0,
      NOT_APPLICABLE: 0,
    };
    for (const r of complianceTests) {
      counts[r.status] += 1;
    }
    return counts;
  }, [complianceTests]);

  const filteredRules = useMemo(
    () =>
      complianceTests
        .filter((rule) => statusFilter === "ALL" || rule.status === statusFilter)
        .sort((left, right) => POLICY_RISK_ORDER.indexOf(left.status) - POLICY_RISK_ORDER.indexOf(right.status)),
    [complianceTests, statusFilter]
  );

  const sliderMax = isSme ? 50 : 650;
  const numericSliderVal = Math.min(
    sliderMax,
    Math.max(1, Number.parseFloat(proposedAppCr) || 1)
  );

  return (
    <div className="space-y-4">
      {/* Compliance Rules Table */}
      <section aria-labelledby="policy-rules-heading" className="space-y-2.5">
        <div className="auric-wb-card p-3.5 flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <Scale className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
            <h3 id="policy-rules-heading" className="font-serif-display tracking-tight text-base font-semibold text-[#15121C]">
              Policy Compliance Verdicts
            </h3>
            <span className="rounded-full bg-[#F6F4EE] border border-[#E2DCD1] px-2 py-0.5 font-mono text-[10px] text-[#5A5566]">
              {deal.policy_version}
            </span>
            <button type="button" onClick={() => {
              document.getElementById("bid-sim-heading")?.focus();
              document.getElementById("bid-sim-heading")?.scrollIntoView({ block: "start" });
            }} className="text-[11px] font-semibold text-[#3B185F] underline underline-offset-2 cursor-pointer">
              Bid sizing ↓
            </button>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {(["ALL", ...POLICY_RISK_ORDER] as const).map((st) => {
              const count = st === "ALL" ? complianceTests.length : ruleSummary[st];
              const active = statusFilter === st;
              return (
                <button
                  key={st}
                  type="button"
                  onClick={() => setStatusFilter(st)}
                  className={`auric-press rounded-full px-2.5 py-1 text-[10.5px] font-semibold transition-colors cursor-pointer ${
                    active
                      ? "bg-[#3B185F] text-white"
                      : "bg-[#F6F4EE] text-[#474152] hover:bg-[#ECE7DD] border border-[#E4DFD4]"
                  }`}
                >
                  {st.replaceAll("_", " ")} ({count})
                </button>
              );
            })}
          </div>
        </div>

        {disputeInBundle && (
          <p className="px-1 text-[11px] text-amber-900">Revision verdicts reflect the inputs on file. Resolve the disputed sizing input before relying on them for a bid.</p>
        )}
        <div
          tabIndex={0}
          role="region"
          aria-label="Policy compliance verdicts"
          className="auric-table-wrapper auric-scroll auric-wb-card overflow-hidden"
        >
          <table className="auric-table auric-policy-table text-left text-xs">
            <thead className="bg-[#F6F4EE] text-[10px] uppercase tracking-wider text-[#5A5566]">
              <tr>
                <th scope="col" className="px-3 py-3 font-semibold border-b border-[#E6E1D8]">
                  Policy Rule &amp; Clause
                </th>
                <th scope="col" className="px-3 py-3 font-semibold border-b border-[#E6E1D8]">
                  Threshold
                </th>
                <th scope="col" className="px-3 py-3 font-semibold text-right border-b border-[#E6E1D8]">
                  Actual
                </th>
                <th scope="col" className="px-3 py-3 font-semibold text-right border-b border-[#E6E1D8]">
                  Pre-Bid Headroom
                </th>
                <th scope="col" className="px-3 py-3 font-semibold text-right border-b border-[#E6E1D8]">
                  Post-Bid Headroom
                </th>
                <th scope="col" className="px-3 py-3 font-semibold border-b border-[#E6E1D8]">
                  Verdict
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE5]">
              {filteredRules.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-[#5A5566]">
                    No policy rules in this filter category.
                  </td>
                </tr>
              ) : (
                filteredRules.map((rule) => {
                  const badge = complianceBadgeStyle(rule.status);
                  const isUnverified =
                    rule.policy_clause.toUpperCase().includes("UNVERIFIED") ||
                    Boolean(rule.auto_blocked_reason);
                  const accentBorder =
                    rule.status === "FAIL"
                      ? "border-l-[3px] border-l-rose-600"
                      : rule.status === "CONDITIONAL"
                        ? "border-l-[3px] border-l-amber-500"
                        : rule.status === "MANUAL_REVIEW"
                          ? "border-l-[3px] border-l-[#3B185F]"
                          : "border-l-[3px] border-l-transparent";

                  return (
                    <tr
                      key={rule.test_id}
                      id={`policy-${rule.rule_key}`}
                      tabIndex={-1}
                      className={
                        rule.status === "FAIL"
                          ? "bg-rose-50/40"
                          : rule.status === "MANUAL_REVIEW"
                          ? "bg-[#F5F1FA]/50"
                          : "hover:bg-[#FAF8F4]"
                      }
                    >
                      <th scope="row" className={`px-3 py-3 font-normal align-top ${accentBorder}`}>
                        <div className="font-semibold text-[#15121C] leading-snug">{rule.rule_name}</div>
                        <div className="flex flex-wrap items-center gap-1.5 mt-1">
                          <span className="font-mono text-[10px] text-[#6B6577]">
                            {rule.rule_key}
                          </span>
                          <span className="rounded-full bg-[#F6F4EE] border border-[#E6E1D8] px-2 py-0.5 font-mono text-[9.5px] font-medium text-[#3B185F]">
                            {rule.policy_clause}
                          </span>
                        </div>
                        {rule.auto_blocked_reason && (
                          <div className="mt-1.5 rounded-lg bg-amber-50/80 border border-amber-200/80 px-2.5 py-1 text-[10.5px] font-medium text-[#9A3412]">
                            Auto-Blocked: {rule.auto_blocked_reason}
                          </div>
                        )}
                        {rule.reviewer_note && (
                          <div className="mt-1 text-[10.5px] text-[#5A5566]">
                            Note: {rule.reviewer_note}
                          </div>
                        )}
                      </th>

                      <td
                        className="px-2 py-3 align-top text-[11.5px] text-[#3A3545] leading-snug"
                        title={`Raw rule: ${rule.operator} ${rule.threshold}`}
                      >
                        {formatPolicyThresholdDisplay(rule.operator, rule.threshold)}
                      </td>

                      <PolicyValueCell value={rule.actual_value} ruleKey={rule.rule_key} />
                      <PolicyValueCell
                        value={rule.pre_bid_headroom ?? (rule.current_utilisation === "0" ? rule.limit_amount : null)}
                        ruleKey={rule.rule_key}
                      />
                      <PolicyValueCell value={rule.post_bid_utilisation ? rule.headroom : null} ruleKey={rule.rule_key} />

                      <td className="px-3 py-3 align-top whitespace-nowrap">
                        <span
                          className={`inline-flex items-center gap-1 px-2.5 py-0.5 text-[10px] font-semibold ${badge.classes}`}
                        >
                          {rule.status === "PASS" && (
                            <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                          )}
                          {badge.label}
                        </span>
                        {isUnverified && (
                          <div className="text-[9.5px] font-mono text-[#3B185F] mt-1">
                            Policy Gate Active
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
        <p className="px-1 text-[10px] text-[#5A5566]">
          A hyphen (-) indicates headroom is unavailable or does not apply to that rule.
        </p>
      </section>

      {/* Bid sizing uses server-computed results and exact Decimal displays. */}
      <section
        aria-labelledby="bid-sim-heading"
        className="auric-wb-card overflow-hidden"
      >
        {/* Obsidian Telemetry Summary Banner */}
        <div className="auric-wb-dark-panel relative px-5 py-4 text-white overflow-hidden">
          <div
            aria-hidden="true"
            className="auric-obsidian-ambient pointer-events-none absolute inset-0 opacity-70"
          />
          <div className="relative z-10 flex flex-wrap items-center justify-between gap-2.5">
            <div>
              <h2 id="bid-sim-heading" tabIndex={-1} className="font-serif-display tracking-tight text-lg font-semibold text-white flex items-center gap-2">
                <SlidersHorizontal className="w-4 h-4 text-[#F2B58F] shrink-0" aria-hidden="true" />
                Live Bid Sizing &amp; CME Headroom Simulator
              </h2>
              <p className="text-[10.5px] text-white/60 mt-0.5">
                {deal.segment} · Lot sizing, holding limits, and portfolio headroom · <span className="font-mono text-white/75">[CALCULATED]</span>
              </p>
            </div>

            <div className="flex items-center gap-2">
              {simResult && !blocked && (
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[10.5px] font-semibold ${
                    simResult.is_deal_eligible
                      ? "bg-emerald-500/15 border-emerald-400/30 text-emerald-300"
                      : "bg-rose-500/15 border-rose-400/30 text-rose-300"
                  }`}
                >
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${simResult.is_deal_eligible ? "bg-emerald-400" : "bg-rose-400"}`}
                    aria-hidden="true"
                  />
                  {simResult.is_deal_eligible ? "Eligibility checks pass" : "Blocked · Max bid ₹0"}
                </span>
              )}
              <button
                type="button"
                onClick={() => void runSimulation()}
                disabled={simLoading || invalid || disputeInBundle}
                className="auric-press inline-flex items-center gap-1.5 rounded-full border border-white/16 bg-white/[0.08] hover:bg-white/[0.15] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
              >
                <RefreshCw
                  className={`w-3.5 h-3.5 ${simLoading ? "animate-spin" : ""}`}
                  aria-hidden="true"
                />
                Simulate
              </button>
            </div>
          </div>

          <dl className="relative z-10 mt-4 grid gap-2.5 sm:grid-cols-3">
            <BidValue
              label="Proposed Application"
              value={errors.app ? "-" : formatCrDisplay(proposedAppCr.trim())}
            />
            <BidValue
              label="Estimated Allotment"
              value={blocked ? "Blocked" : simResult ? formatCrDisplay(simResult.expected_allotment_cr) : "-"}
              accent={blocked ? "blocked" : "default"}
              detail={simResult && !blocked ? `Lot-floored: ${formatCrDisplay(simResult.lot_floored_allotment_cr)} · ${formatIntegerGrouping(String(simResult.lot_floored_allotment_shares))} shares` : undefined}
            />
            <BidValue
              label="Policy Ceiling"
              value={blocked ? "Blocked" : simResult ? formatCrDisplay(simResult.max_valid_allotment_cr) : "-"}
              accent={blocked ? "blocked" : simResult?.is_deal_eligible ? "pass" : "default"}
              detail="Maximum valid allotment"
            />
          </dl>

          {blocked && (
            <div role="status" className="relative z-10 mt-3 flex w-full flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-400/35 bg-rose-500/15 px-3.5 py-2 text-xs text-rose-100">
              <p><strong>BLOCKED PENDING REVIEW</strong>{sizingConflict && ` · ${sizingConflict.target_key}`}</p>
              <button type="button" onClick={onResolveDispute} className="font-semibold text-[#F2B58F] underline underline-offset-2 cursor-pointer">
                Resolve Disputed Input →
              </button>
            </div>
          )}
        </div>

        <div className="p-4 space-y-4">
          {/* Controls Grid */}
          <div className="auric-bid-inputs bg-[#F7F6F2] rounded-lg p-3">
            {/* Application Size Slider + Exact Input */}
            <div className="rounded-lg bg-white border border-[#E4E0D8] p-3 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label htmlFor="bid-app-cr" className="text-[11px] font-semibold text-[#5A5566]">
                  Proposed Application Size (₹ Cr)
                </label>
                <input
                  id="bid-app-cr"
                  aria-invalid={Boolean(errors.app)}
                  aria-describedby={errors.app ? "bid-app-cr-error" : undefined}
                  type="text"
                  inputMode="decimal"
                  value={proposedAppCr}
                  onChange={(e) => setProposedAppCr(e.target.value)}
                  className="w-24 rounded bg-white border border-[#E4E0D8] px-2 py-1 text-right font-mono text-xs font-semibold text-[#3B185F] tabular-nums"
                />
              </div>
              <InputError id="bid-app-cr-error" message={errors.app} />
              <input
                aria-label="Proposed application size slider in rupees crores"
                type="range"
                min={1}
                max={sliderMax}
                step={isSme ? 0.5 : 5}
                value={numericSliderVal}
                onChange={(e) => setProposedAppCr(e.target.value)}
                className="w-full auric-slider cursor-pointer"
              />
              <div className="flex justify-between font-mono text-[10px] text-[#5A5566] tabular-nums">
                <span>₹1 Cr</span>
                <span>₹{Math.round(sliderMax / 2)} Cr</span>
                <span>₹{sliderMax} Cr</span>
              </div>
            </div>

            {/* Expected QIB Oversubscription */}
            <div className="rounded-lg bg-white border border-[#E4E0D8] p-3 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label htmlFor="bid-qib-x" className="text-[11px] font-semibold text-[#5A5566]">
                  Expected QIB Oversubscription
                </label>
                <div className="flex items-center gap-1">
                  <input
                    id="bid-qib-x"
                    aria-invalid={Boolean(errors.qib)}
                    aria-describedby={errors.qib ? "bid-qib-x-error" : undefined}
                    type="text"
                    inputMode="decimal"
                    value={qibOversubX}
                    onChange={(e) => setQibOversubX(e.target.value)}
                    className="w-16 rounded bg-white border border-[#E4E0D8] px-2 py-1 text-right font-mono text-xs font-semibold text-[#15121C] tabular-nums"
                  />
                  <span className="font-mono text-xs text-[#5A5566]">x</span>
                </div>
              </div>
              <InputError id="bid-qib-x-error" message={errors.qib} />
              <div className="grid grid-cols-3 gap-1">
                {QIB_PRESETS.map((preset) => {
                  const active = qibOversubX === preset;
                  return (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => setQibOversubX(preset)}
                      className={`flex-1 rounded px-1.5 py-1 font-mono text-[10px] font-semibold text-center transition-colors cursor-pointer whitespace-nowrap ${
                        active
                          ? "bg-[#3B185F] text-white"
                          : "bg-white hover:bg-[#F1EFE9] text-[#5A5566] border border-[#E4E0D8]"
                      }`}
                    >
                      {preset}x
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Optional Offer Price Override + Advanced Toggle */}
            <div className="rounded-lg bg-white border border-[#E4E0D8] p-3 space-y-2">
              <label htmlFor="bid-price-override" className="block text-[11px] font-semibold text-[#5A5566]">
                Offer Price Override (₹ / share, optional)
              </label>
              <input
                id="bid-price-override"
                aria-invalid={Boolean(errors.price)}
                aria-describedby={errors.price ? "bid-price-override-error" : undefined}
                type="text"
                inputMode="decimal"
                value={offerPriceOverride}
                onChange={(e) => setOfferPriceOverride(e.target.value)}
                placeholder={
                  simResult ? `Active: ${formatInrDisplay(simResult.offer_price_used)}` : "Auto (upper band)"
                }
                className="w-full rounded bg-white border border-[#E4E0D8] px-2.5 py-1.5 font-mono text-xs text-[#15121C] placeholder:text-[#5A5566] tabular-nums"
              />
              <InputError id="bid-price-override-error" message={errors.price} />
              <button
                type="button"
                aria-expanded={showAdvanced}
                onClick={() => setShowAdvanced((v) => !v)}
                className="inline-flex items-center gap-1 text-[11px] text-[#3B185F] hover:underline cursor-pointer"
              >
                {showAdvanced ? (
                  <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
                ) : (
                  <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                )}
                Portfolio exposure inputs
              </button>
            </div>
          </div>

          {/* Collapsible Portfolio Exposure Inputs */}
          {showAdvanced && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 rounded-lg bg-white border border-[#E4E0D8] p-3 text-[11px]">
              <div>
                <label htmlFor="adv-mb" className="block text-[#5A5566] mb-1">
                  Mainboard Pipeline (₹ Cr)
                </label>
                <input
                  id="adv-mb"
                  aria-invalid={Boolean(errors.mainboard)}
                  aria-describedby={errors.mainboard ? "adv-mb-error" : undefined}
                  type="text"
                  value={isAuditor ? MASKED_BASELINE : existingMainboardCr ?? baselines.existing_mainboard_pipeline_cr ?? "2300.00"}
                  readOnly={isAuditor}
                  onChange={(e) => setExistingMainboardCr(e.target.value)}
                  className="w-full rounded bg-white border border-[#E4E0D8] px-2 py-1 font-mono text-xs text-[#15121C] tabular-nums"
                />
                <InputError id="adv-mb-error" message={errors.mainboard} />
              </div>
              <div>
                <label htmlFor="adv-eq" className="block text-[#5A5566] mb-1">
                  Equity Portfolio (₹ Cr)
                </label>
                <input
                  id="adv-eq"
                  aria-invalid={Boolean(errors.equity)}
                  aria-describedby={errors.equity ? "adv-eq-error" : undefined}
                  type="text"
                  value={isAuditor ? MASKED_BASELINE : existingEquityCr ?? baselines.existing_direct_equity_cme_cr ?? "15.00"}
                  readOnly={isAuditor}
                  onChange={(e) => setExistingEquityCr(e.target.value)}
                  className="w-full rounded bg-white border border-[#E4E0D8] px-2 py-1 font-mono text-xs text-[#15121C] tabular-nums"
                />
                <InputError id="adv-eq-error" message={errors.equity} />
              </div>
              <div>
                <label htmlFor="adv-grp" className="block text-[#5A5566] mb-1">
                  Industry/Group Used (₹ Cr)
                </label>
                <input
                  id="adv-grp"
                  aria-invalid={Boolean(errors.group)}
                  aria-describedby={errors.group ? "adv-grp-error" : undefined}
                  type="text"
                  value={existingGroupCr}
                  onChange={(e) => setExistingGroupCr(e.target.value)}
                  className="w-full rounded bg-white border border-[#E4E0D8] px-2 py-1 font-mono text-xs text-[#15121C] tabular-nums"
                />
                <InputError id="adv-grp-error" message={errors.group} />
              </div>
              <div>
                <label htmlFor="adv-sme" className="block text-[#5A5566] mb-1">
                  SME Pipeline (₹ Cr)
                </label>
                <input
                  id="adv-sme"
                  aria-invalid={Boolean(errors.sme)}
                  aria-describedby={errors.sme ? "adv-sme-error" : undefined}
                  type="text"
                  value={isAuditor ? MASKED_BASELINE : existingSmeCr ?? baselines.existing_sme_pipeline_cr ?? "0"}
                  readOnly={isAuditor}
                  onChange={(e) => setExistingSmeCr(e.target.value)}
                  className="w-full rounded bg-white border border-[#E4E0D8] px-2 py-1 font-mono text-xs text-[#15121C] tabular-nums"
                />
                <InputError id="adv-sme-error" message={errors.sme} />
              </div>
              <div>
                <label htmlFor="adv-sh" className="block text-[#5A5566] mb-1">
                  Existing AU Shares
                </label>
                <input
                  id="adv-sh"
                  aria-invalid={Boolean(errors.shares)}
                  aria-describedby={errors.shares ? "adv-sh-error" : undefined}
                  type="text"
                  inputMode="numeric"
                  value={existingAuShares}
                  onChange={(e) => setExistingAuShares(e.target.value)}
                  className="w-full rounded bg-white border border-[#E4E0D8] px-2 py-1 font-mono text-xs text-[#15121C] tabular-nums"
                />
                <InputError id="adv-sh-error" message={errors.shares} />
              </div>
            </div>
          )}

          {!showAdvanced && Object.entries(errors).some(([key, error]) =>
            ["shares", "group", "mainboard", "equity", "sme"].includes(key) && error
          ) && <p className="text-[11px] font-medium text-rose-800">Review invalid portfolio exposure inputs.</p>}

          {simError && (
            <div role="alert" className="rounded-lg bg-rose-50/70 border border-rose-400/60 px-3 py-2 text-xs text-rose-800">
              {simError}
            </div>
          )}

          {/* Hard Eligibility Blocking Alert */}
          {simResult && !blocked && !simResult.is_deal_eligible && simResult.blocking_reasons.length > 0 && (
            <div
              role="alert"
              className="rounded-lg bg-rose-50/70 border border-rose-400 px-3.5 py-2.5 text-xs space-y-1"
            >
              <div className="font-semibold text-rose-800 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-rose-800" aria-hidden="true" />
                Eligibility gate failed. Maximum allotment and application are ₹0
              </div>
              <ul className="list-disc pl-5 text-rose-800 space-y-0.5 text-[11px]">
                {simResult.blocking_reasons.map((reason, i) => (
                  <li key={i}>{reason}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Manual-Review Exposure / Input Warnings when otherwise eligible */}
          {simResult && !blocked && simResult.is_deal_eligible && simResult.blocking_reasons.length > 0 && (
            <div
              role="status"
              className="rounded-lg bg-amber-50/70 border border-amber-400/70 px-3.5 py-2.5 text-xs space-y-1"
            >
              <div className="font-semibold text-amber-900 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-amber-700" aria-hidden="true" />
                Manual review warnings ({simResult.blocking_reasons.length})
              </div>
              <ul className="list-disc pl-5 text-amber-900 space-y-0.5 text-[11px]">
                {simResult.blocking_reasons.map((reason, i) => (
                  <li key={i}>{reason}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Simulation Result Metrics Grid */}
          {simResult && !blocked && (
            <div className="auric-bid-kpis grid grid-cols-2 lg:grid-cols-4 gap-3">
              <div
                className={`rounded-lg border p-2.5 min-w-0 ${
                  simResult.bank_holding_pass
                    ? "bg-white border-[#E7E4DC]"
                    : "bg-rose-50/40 border-rose-200/80"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-1 text-[10px] uppercase tracking-wider text-[#5A5566]">
                  <span className="break-words">Bank Holding</span>
                  <span className="font-mono font-semibold shrink-0">
                    {simResult.bank_holding_pass ? "PASS" : "BREACH"}
                  </span>
                </div>
                <div
                  title={`Exact Decimal: ${simResult.post_allotment_bank_holding_pct}%`}
                  className="font-mono text-base font-semibold text-[#15121C] mt-0.5 tabular-nums break-words"
                >
                  {formatPctDisplay(simResult.post_allotment_bank_holding_pct)}
                </div>
                <div
                  title={`Exact Decimal Cap: < ${simResult.bank_holding_cap_pct}%`}
                  className="font-mono text-[10px] text-[#5A5566] tabular-nums break-words"
                >
                  Strict cap: &lt; {formatPctDisplay(simResult.bank_holding_cap_pct, 2)} (
                  {deal.segment})
                </div>
              </div>

              <div
                className={`rounded-lg border p-2.5 min-w-0 ${
                  isSme
                    ? "bg-white border-[#E4E0D8]"
                    : simResult.industry_group_pass
                    ? "bg-white border-[#E7E4DC]"
                    : "bg-rose-50/40 border-rose-200/80"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-1 text-[10px] uppercase tracking-wider text-[#5A5566]">
                  <span className="break-words">Industry / group</span>
                  <span className="font-mono font-semibold shrink-0">
                    {isSme ? "N/A" : simResult.industry_group_pass ? "PASS" : "BREACH"}
                  </span>
                </div>
                <div
                  title={`Exact Decimal: ${simResult.industry_group_post_allotment_cr} Cr`}
                  className={`font-mono text-base font-semibold mt-0.5 tabular-nums break-words ${
                    isSme ? "text-[#5A5566]" : "text-[#15121C]"
                  }`}
                >
                  {isSme ? "N/A" : formatCrDisplay(simResult.industry_group_post_allotment_cr)}
                </div>
                <div className="font-mono text-[10px] text-[#5A5566] break-words">
                  {isSme ? "N/A (Mainboard Sec. vi)" : "Policy limit: ≤ ₹50.00 Cr"}
                </div>
              </div>

              <div className="rounded-lg bg-white border border-[#E4E0D8] p-2.5 min-w-0">
                <div className="text-[10px] uppercase tracking-wider text-[#5A5566] break-words">
                  {deal.segment} Headroom
                </div>
                <div
                  title={`Exact Decimal: Before ${simResult.mainboard_or_sme_headroom_before_cr} Cr -> After ${simResult.mainboard_or_sme_headroom_after_cr} Cr`}
                  className="font-mono text-sm font-semibold text-[#15121C] mt-0.5 tabular-nums break-words"
                >
                  {formatCrDisplay(simResult.mainboard_or_sme_headroom_before_cr)} →{" "}
                  {formatCrDisplay(simResult.mainboard_or_sme_headroom_after_cr)}
                </div>
                <div
                  title={`Exact Decimal: ${simResult.mainboard_or_sme_limit_cr} Cr`}
                  className="font-mono text-[10px] text-[#5A5566] tabular-nums break-words"
                >
                  Limit: {formatCrDisplay(simResult.mainboard_or_sme_limit_cr)}
                </div>
              </div>

              <div className="rounded-lg bg-white border border-[#E4E0D8] p-2.5 min-w-0">
                <div className="text-[10px] uppercase tracking-wider text-[#5A5566] break-words">
                  Max Valid Application
                </div>
                <div
                  title={`Exact Decimal: ${simResult.max_valid_application_cr} Cr`}
                  className="font-mono text-base font-semibold text-[#3B185F] mt-0.5 tabular-nums break-words"
                >
                  {formatCrDisplay(simResult.max_valid_application_cr)}
                </div>
                <div className="font-mono text-[10px] text-[#5A5566] break-words">
                  Bounded by CME &amp; sub-limit
                </div>
              </div>

              <div className="rounded-lg bg-white border border-[#E7E4DC] p-2.5 min-w-0">
                <div className="text-[10px] uppercase tracking-wider text-[#3B185F] break-words">
                  Stop-loss trigger (5%)
                </div>
                <div
                  title={`Exact Decimal: ${simResult.stop_loss_trigger_price}`}
                  className="font-mono text-base font-semibold text-[#15121C] mt-0.5 tabular-nums break-words"
                >
                  {formatInrDisplay(simResult.stop_loss_trigger_price)}
                </div>
                <div
                  title={`Exact Decimal Offer Price: ${simResult.offer_price_used}`}
                  className="font-mono text-[10px] text-[#5A5566] tabular-nums break-words"
                >
                  0.95 × {formatInrDisplay(simResult.offer_price_used)} offer price
                </div>
              </div>
            </div>
          )}
        </div>
      </section>


    </div>
  );
}
