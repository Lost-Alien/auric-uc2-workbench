"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Scale,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
} from "lucide-react";
import { AuricApiError, getBankBaselines, simulateBid } from "@/lib/api";
import type { BidSimulationPayload } from "@/lib/api";
import {
  complianceBadgeStyle,
  formatCrDisplay,
  formatInrDisplay,
  formatIntegerGrouping,
  formatPctDisplay,
  formatPolicyRuleValue,
} from "@/lib/format";
import type {
  BidSimulationResult,
  ComplianceStatus,
  ComplianceTestRecord,
  DealSummary,
  ExtractedFieldRecord,
  UserRole,
} from "@/lib/types";

interface PolicyBidTabProps {
  deal: DealSummary;
  complianceTests: ComplianceTestRecord[];
  fields: ExtractedFieldRecord[];
  role: UserRole;
  activeRevision: number;
  onSimulationComplete?: () => void;
}

const QIB_PRESETS = ["1", "10", "25", "50", "75", "100"];
const MASKED_BASELINE = "[MASKED — RESTRICTED]";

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

  const groupField = findActiveVal("group_exposure_existing");
  const isSmeDeal = deal.segment === "SME";
  const sym = (deal.symbol || "").toUpperCase();
  const issuerLow = (deal.issuer_name || "").toLowerCase();

  if (isSmeDeal) {
    return {
      proposedAppCr: "5.00",
      qibOversubX: "1",
      existingAuShares: "0",
      existingGroupCr: "0",
    };
  }

  if (sym === "TONBO" || issuerLow.includes("tonbo")) {
    return {
      proposedAppCr: "595.00",
      qibOversubX: "25",
      existingAuShares: "0",
      existingGroupCr: groupField || "0",
    };
  }

  if (sym === "BHARATOPT" || issuerLow.includes("bharatoptics")) {
    return {
      proposedAppCr: "15.00",
      qibOversubX: "1",
      existingAuShares: "0",
      existingGroupCr: groupField || "17",
    };
  }

  return {
    proposedAppCr: "100.00",
    qibOversubX: "25",
    existingAuShares: "0",
    existingGroupCr: groupField || "0",
  };
}

export default function PolicyBidTab(props: PolicyBidTabProps) {
  return <PolicyBidForm key={`${props.deal.deal_id}:${props.role}`} {...props} />;
}

function PolicyBidForm({
  deal,
  complianceTests,
  fields,
  role,
  activeRevision,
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
    const requestId = ++simulationId.current;
    setSimLoading(true);
    setSimError(null);
    const payload: BidSimulationPayload = {
      proposed_application_cr: proposedAppCr.trim() || "0",
      expected_qib_oversubscription_x: qibOversubX.trim() || "1",
      existing_au_shares: Math.max(0, Number.parseInt(existingAuShares || "0", 10) || 0),
      existing_industry_group_allotment_cr: existingGroupCr.trim() || "0",
      existing_mainboard_pipeline_cr: existingMainboardCr?.trim() || undefined,
      existing_equity_portfolio_cr: existingEquityCr?.trim() || undefined,
      existing_sme_pipeline_cr: existingSmeCr?.trim() || undefined,
      offer_price_override: offerPriceOverride.trim() ? offerPriceOverride.trim() : null,
    };
    try {
      const res = await simulateBid(deal.deal_id, payload, role, activeRevision);
      if (requestId !== simulationId.current) return;
      setSimResult(res);
      if (role !== "AUDITOR") {
        onSimCompleteRef.current?.();
      }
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
    const timer = setTimeout(() => {
      void runSimulation();
    }, 240);
    return () => {
      clearTimeout(timer);
      simulationId.current += 1;
    };
  }, [runSimulation, activeRevision]);

  const ruleSummary = useMemo(() => {
    const counts: Record<ComplianceStatus, number> = {
      PASS: 0,
      FAIL: 0,
      CONDITIONAL: 0,
      MANUAL_REVIEW: 0,
    };
    for (const r of complianceTests) {
      counts[r.status] += 1;
    }
    return counts;
  }, [complianceTests]);

  const filteredRules = useMemo(
    () =>
      statusFilter === "ALL"
        ? complianceTests
        : complianceTests.filter((r) => r.status === statusFilter),
    [complianceTests, statusFilter]
  );

  const sliderMax = isSme ? 50 : 650;
  const numericSliderVal = Math.min(
    sliderMax,
    Math.max(1, Number.parseFloat(proposedAppCr) || 1)
  );

  return (
    <div className="space-y-4">
      {/* Top Interactive Obsidian Plum Bid Simulator Card (Slide 7 Aesthetic) */}
      <section
        aria-labelledby="bid-sim-heading"
        className="rounded-xl bg-[#180B29] text-white border border-[#3B185F] shadow-lg overflow-hidden"
      >
        <div className="px-4 py-3 bg-[#24103E] border-b border-white/10 flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-[#FDBA8C]">
              <SlidersHorizontal className="w-3.5 h-3.5 text-[#E5621B]" aria-hidden="true" />
              Live Bid Sizing &amp; Policy What-If Simulator · {deal.segment} Track
            </div>
            <h2 id="bid-sim-heading" className="font-serif-display text-base font-bold text-white mt-0.5">
              AU Bank Lot-Floored Allotment, Shareholding Cap &amp; CME Headroom
            </h2>
          </div>

          <div className="flex items-center gap-2">
            {simResult && (
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold tracking-wide ${
                  simResult.is_deal_eligible
                    ? "bg-emerald-500/20 border border-emerald-400/60 text-emerald-200"
                    : "bg-rose-500/25 border border-rose-400 text-rose-100"
                }`}
              >
                {simResult.is_deal_eligible ? (
                  <>
                    <ShieldCheck className="w-4 h-4 text-emerald-300" aria-hidden="true" />
                    ELIGIBLE FOR BIDDING
                  </>
                ) : (
                  <>
                    <ShieldAlert className="w-4 h-4 text-rose-300" aria-hidden="true" />
                    BLOCKED — Max Bid ₹0
                  </>
                )}
              </span>
            )}
            <button
              type="button"
              onClick={() => void runSimulation()}
              disabled={simLoading}
              className="inline-flex items-center gap-1 rounded-md bg-white/10 hover:bg-white/20 px-2.5 py-1.5 text-xs font-semibold text-white cursor-pointer"
            >
              <RefreshCw
                className={`w-3.5 h-3.5 ${simLoading ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
              Simulate
            </button>
          </div>
        </div>

        <div className="p-4 space-y-4">
          {/* Controls Grid */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {/* Application Size Slider + Exact Input */}
            <div className="rounded-lg bg-white/6 border border-white/12 p-3 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <label htmlFor="bid-app-cr" className="text-[11px] font-semibold text-white/85">
                  Proposed Application Size (₹ Cr)
                </label>
                <input
                  id="bid-app-cr"
                  type="text"
                  inputMode="decimal"
                  value={proposedAppCr}
                  onChange={(e) => setProposedAppCr(e.target.value)}
                  className="w-24 rounded bg-[#120720] border border-white/25 px-2 py-1 text-right font-mono text-xs font-bold text-[#FDBA8C] tabular-nums"
                />
              </div>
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
              <div className="flex justify-between font-mono text-[10px] text-white/50 tabular-nums">
                <span>₹1 Cr</span>
                <span>₹{Math.round(sliderMax / 2)} Cr</span>
                <span>₹{sliderMax} Cr</span>
              </div>
            </div>

            {/* Expected QIB Oversubscription */}
            <div className="rounded-lg bg-white/6 border border-white/12 p-3 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <label htmlFor="bid-qib-x" className="text-[11px] font-semibold text-white/85">
                  Expected QIB Oversubscription
                </label>
                <div className="flex items-center gap-1">
                  <input
                    id="bid-qib-x"
                    type="text"
                    inputMode="decimal"
                    value={qibOversubX}
                    onChange={(e) => setQibOversubX(e.target.value)}
                    className="w-16 rounded bg-[#120720] border border-white/25 px-2 py-1 text-right font-mono text-xs font-bold text-white tabular-nums"
                  />
                  <span className="font-mono text-xs text-white/60">x</span>
                </div>
              </div>
              <div className="flex flex-nowrap items-center gap-1">
                {QIB_PRESETS.map((preset) => {
                  const active = qibOversubX === preset;
                  return (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => setQibOversubX(preset)}
                      className={`flex-1 rounded px-1.5 py-1 font-mono text-[10px] font-bold text-center transition-colors cursor-pointer whitespace-nowrap ${
                        active
                          ? "bg-[#E5621B] text-white"
                          : "bg-white/10 hover:bg-white/20 text-white/80"
                      }`}
                    >
                      {preset}x
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Optional Offer Price Override + Advanced Toggle */}
            <div className="rounded-lg bg-white/6 border border-white/12 p-3 space-y-2">
              <label htmlFor="bid-price-override" className="block text-[11px] font-semibold text-white/85">
                Offer Price Override (₹ / share, optional)
              </label>
              <input
                id="bid-price-override"
                type="text"
                inputMode="decimal"
                value={offerPriceOverride}
                onChange={(e) => setOfferPriceOverride(e.target.value)}
                placeholder={
                  simResult ? `Using active price: ₹${simResult.offer_price_used}` : "Auto (upper band)"
                }
                className="w-full rounded bg-[#120720] border border-white/25 px-2.5 py-1.5 font-mono text-xs text-white placeholder:text-white/40 tabular-nums"
              />
              <button
                type="button"
                aria-expanded={showAdvanced}
                onClick={() => setShowAdvanced((v) => !v)}
                className="inline-flex items-center gap-1 text-[11px] text-[#FDBA8C] hover:underline cursor-pointer"
              >
                {showAdvanced ? (
                  <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
                ) : (
                  <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                )}
                Portfolio Exposure &amp; CME Headroom Inputs
              </button>
            </div>
          </div>

          {/* Collapsible Portfolio Exposure Inputs */}
          {showAdvanced && (
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 rounded-lg bg-white/5 border border-white/10 p-3 text-[11px]">
              <div>
                <label htmlFor="adv-mb" className="block text-white/70 mb-1">
                  Mainboard Pipeline (₹ Cr)
                </label>
                <input
                  id="adv-mb"
                  type="text"
                  value={isAuditor ? MASKED_BASELINE : existingMainboardCr ?? baselines.existing_mainboard_pipeline_cr ?? "2300.00"}
                  readOnly={isAuditor}
                  onChange={(e) => setExistingMainboardCr(e.target.value)}
                  className="w-full rounded bg-[#120720] border border-white/20 px-2 py-1 font-mono text-xs text-white tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="adv-eq" className="block text-white/70 mb-1">
                  Equity Portfolio (₹ Cr)
                </label>
                <input
                  id="adv-eq"
                  type="text"
                  value={isAuditor ? MASKED_BASELINE : existingEquityCr ?? baselines.existing_direct_equity_cme_cr ?? "15.00"}
                  readOnly={isAuditor}
                  onChange={(e) => setExistingEquityCr(e.target.value)}
                  className="w-full rounded bg-[#120720] border border-white/20 px-2 py-1 font-mono text-xs text-white tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="adv-grp" className="block text-white/70 mb-1">
                  Industry/Group Used (₹ Cr)
                </label>
                <input
                  id="adv-grp"
                  type="text"
                  value={existingGroupCr}
                  onChange={(e) => setExistingGroupCr(e.target.value)}
                  className="w-full rounded bg-[#120720] border border-white/20 px-2 py-1 font-mono text-xs text-white tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="adv-sme" className="block text-white/70 mb-1">
                  SME Pipeline (₹ Cr)
                </label>
                <input
                  id="adv-sme"
                  type="text"
                  value={isAuditor ? MASKED_BASELINE : existingSmeCr ?? baselines.existing_sme_pipeline_cr ?? "0"}
                  readOnly={isAuditor}
                  onChange={(e) => setExistingSmeCr(e.target.value)}
                  className="w-full rounded bg-[#120720] border border-white/20 px-2 py-1 font-mono text-xs text-white tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="adv-sh" className="block text-white/70 mb-1">
                  Existing AU Shares
                </label>
                <input
                  id="adv-sh"
                  type="text"
                  inputMode="numeric"
                  value={existingAuShares}
                  onChange={(e) => setExistingAuShares(e.target.value)}
                  className="w-full rounded bg-[#120720] border border-white/20 px-2 py-1 font-mono text-xs text-white tabular-nums"
                />
              </div>
            </div>
          )}

          {simError && (
            <div role="alert" className="rounded-lg bg-rose-950/70 border border-rose-400/60 px-3 py-2 text-xs text-rose-100">
              {simError}
            </div>
          )}

          {/* Hard Eligibility Blocking Alert */}
          {simResult && !simResult.is_deal_eligible && simResult.blocking_reasons.length > 0 && (
            <div
              role="alert"
              className="rounded-lg bg-rose-950/80 border border-rose-400 px-3.5 py-2.5 text-xs space-y-1"
            >
              <div className="font-bold text-rose-200 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-rose-300" aria-hidden="true" />
                Hard Eligibility Gate Failed — Max Valid Allotment &amp; Application Forced to ₹0
              </div>
              <ul className="list-disc pl-5 text-rose-100/90 space-y-0.5 text-[11px]">
                {simResult.blocking_reasons.map((reason, i) => (
                  <li key={i}>{reason}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Simulation Result Metrics Grid */}
          {simResult && (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
              <div className="rounded-lg bg-white/7 border border-white/12 p-2.5 min-w-0">
                <div className="text-[10px] uppercase tracking-wider text-white/60 truncate">
                  Expected Allotment
                </div>
                <div
                  title={`Exact Decimal: ${simResult.expected_allotment_cr} Cr`}
                  className="font-mono text-base font-bold text-white mt-0.5 tabular-nums truncate"
                >
                  {formatCrDisplay(simResult.expected_allotment_cr)}
                </div>
                <div
                  title={`Exact Decimal: ${simResult.proposed_application_cr} Cr ÷ ${simResult.expected_oversubscription_x}x`}
                  className="font-mono text-[10px] text-white/55 tabular-nums truncate"
                >
                  {formatCrDisplay(simResult.proposed_application_cr)} ÷{" "}
                  {simResult.expected_oversubscription_x}x
                </div>
              </div>

              <div className="rounded-lg bg-white/7 border border-white/12 p-2.5 min-w-0">
                <div className="text-[10px] uppercase tracking-wider text-white/60 truncate">
                  Lot-Floored Allotment
                </div>
                <div
                  title={`Exact Decimal: ${simResult.lot_floored_allotment_cr} Cr`}
                  className="font-mono text-base font-bold text-[#FDBA8C] mt-0.5 tabular-nums truncate"
                >
                  {formatCrDisplay(simResult.lot_floored_allotment_cr)}
                </div>
                <div className="font-mono text-[10px] text-white/65 tabular-nums truncate">
                  {formatIntegerGrouping(String(simResult.lot_floored_allotment_shares))} sh (lot{" "}
                  {simResult.lot_size})
                </div>
              </div>

              <div
                className={`rounded-lg border p-2.5 min-w-0 ${
                  simResult.bank_holding_pass
                    ? "bg-emerald-950/40 border-emerald-400/35"
                    : "bg-rose-950/60 border-rose-400/60"
                }`}
              >
                <div className="flex items-center justify-between gap-1 text-[10px] uppercase tracking-wider text-white/70">
                  <span className="truncate">Bank Holding</span>
                  <span className="font-mono font-bold shrink-0">
                    {simResult.bank_holding_pass ? "PASS" : "BREACH"}
                  </span>
                </div>
                <div
                  title={`Exact Decimal: ${simResult.post_allotment_bank_holding_pct}%`}
                  className="font-mono text-base font-bold text-white mt-0.5 tabular-nums truncate"
                >
                  {formatPctDisplay(simResult.post_allotment_bank_holding_pct)}
                </div>
                <div
                  title={`Exact Decimal Cap: < ${simResult.bank_holding_cap_pct}%`}
                  className="font-mono text-[10px] text-white/65 tabular-nums truncate"
                >
                  Strict cap: &lt; {formatPctDisplay(simResult.bank_holding_cap_pct, 2)} (
                  {deal.segment})
                </div>
              </div>

              <div
                className={`rounded-lg border p-2.5 min-w-0 ${
                  isSme
                    ? "bg-white/7 border-white/12"
                    : simResult.industry_group_pass
                    ? "bg-emerald-950/40 border-emerald-400/35"
                    : "bg-rose-950/60 border-rose-400/60"
                }`}
              >
                <div className="flex items-center justify-between gap-1 text-[10px] uppercase tracking-wider text-white/70">
                  <span className="truncate">Industry / Group Cap</span>
                  <span className="font-mono font-bold shrink-0">
                    {isSme ? "N/A" : simResult.industry_group_pass ? "PASS" : "BREACH"}
                  </span>
                </div>
                <div
                  title={`Exact Decimal: ${simResult.industry_group_post_allotment_cr} Cr`}
                  className={`font-mono text-base font-bold mt-0.5 tabular-nums truncate ${
                    isSme ? "text-white/80" : "text-white"
                  }`}
                >
                  {isSme ? "N/A" : formatCrDisplay(simResult.industry_group_post_allotment_cr)}
                </div>
                <div className="font-mono text-[10px] text-white/65 truncate">
                  {isSme ? "N/A (Mainboard Sec. vi only)" : "Policy limit: ≤ ₹50.00 Cr"}
                </div>
              </div>

              <div className="rounded-lg bg-white/7 border border-white/12 p-2.5 min-w-0">
                <div className="text-[10px] uppercase tracking-wider text-white/60 truncate">
                  {deal.segment} Headroom
                </div>
                <div
                  title={`Exact Decimal: Before ${simResult.mainboard_or_sme_headroom_before_cr} Cr -> After ${simResult.mainboard_or_sme_headroom_after_cr} Cr`}
                  className="font-mono text-sm font-bold text-white mt-0.5 tabular-nums truncate"
                >
                  {formatCrDisplay(simResult.mainboard_or_sme_headroom_before_cr)} →{" "}
                  {formatCrDisplay(simResult.mainboard_or_sme_headroom_after_cr)}
                </div>
                <div
                  title={`Exact Decimal: ${simResult.mainboard_or_sme_limit_cr} Cr`}
                  className="font-mono text-[10px] text-white/55 tabular-nums truncate"
                >
                  Limit: {formatCrDisplay(simResult.mainboard_or_sme_limit_cr)}
                </div>
              </div>

              <div className="rounded-lg bg-white/7 border border-white/12 p-2.5 min-w-0">
                <div className="text-[10px] uppercase tracking-wider text-white/60 truncate">
                  Max Valid Allotment
                </div>
                <div
                  title={`Exact Decimal: ${simResult.max_valid_allotment_cr} Cr`}
                  className="font-mono text-base font-bold text-emerald-300 mt-0.5 tabular-nums truncate"
                >
                  {formatCrDisplay(simResult.max_valid_allotment_cr)}
                </div>
                <div className="font-mono text-[10px] text-white/55 truncate">
                  Lot-floored ceiling
                </div>
              </div>

              <div className="rounded-lg bg-white/7 border border-white/12 p-2.5 min-w-0">
                <div className="text-[10px] uppercase tracking-wider text-white/60 truncate">
                  Max Valid Application
                </div>
                <div
                  title={`Exact Decimal: ${simResult.max_valid_application_cr} Cr`}
                  className="font-mono text-base font-bold text-[#FDBA8C] mt-0.5 tabular-nums truncate"
                >
                  {formatCrDisplay(simResult.max_valid_application_cr)}
                </div>
                <div className="font-mono text-[10px] text-white/55 truncate">
                  Bounded by CME &amp; sub-limit
                </div>
              </div>

              <div className="rounded-lg bg-[#2B1248] border border-[#E5621B]/45 p-2.5 min-w-0">
                <div className="text-[10px] uppercase tracking-wider text-[#FDBA8C] truncate">
                  5% Stop-Loss Trigger
                </div>
                <div
                  title={`Exact Decimal: ${simResult.stop_loss_trigger_price}`}
                  className="font-mono text-base font-bold text-white mt-0.5 tabular-nums truncate"
                >
                  {formatInrDisplay(simResult.stop_loss_trigger_price)}
                </div>
                <div
                  title={`Exact Decimal Offer Price: ${simResult.offer_price_used}`}
                  className="font-mono text-[10px] text-white/65 tabular-nums truncate"
                >
                  0.95 × {formatInrDisplay(simResult.offer_price_used)} offer price
                </div>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Compliance Rules Table */}
      <section aria-labelledby="policy-rules-heading" className="space-y-2.5">
        <div className="rounded-lg bg-white border border-[#E3DACB] p-3 flex flex-wrap items-center justify-between gap-2 shadow-xs">
          <div className="flex items-center gap-2">
            <Scale className="w-4 h-4 text-[#3B185F]" aria-hidden="true" />
            <h3 id="policy-rules-heading" className="font-serif-display text-sm font-bold text-[#180B29]">
              AU Bank Equity Investment Policy Compliance Tests
            </h3>
            <span className="font-mono text-[10.5px] text-stone-500">
              ({deal.policy_version})
            </span>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {(["ALL", "PASS", "FAIL", "CONDITIONAL", "MANUAL_REVIEW"] as const).map((st) => {
              const count = st === "ALL" ? complianceTests.length : ruleSummary[st];
              const active = statusFilter === st;
              return (
                <button
                  key={st}
                  type="button"
                  onClick={() => setStatusFilter(st)}
                  className={`rounded-full px-2.5 py-1 text-[11px] font-semibold transition-colors cursor-pointer ${
                    active
                      ? "bg-[#3B185F] text-white"
                      : "bg-[#F6F2EB] text-stone-700 hover:bg-[#ECE4D7] border border-[#E3DACB]"
                  }`}
                >
                  {st.replace("_", " ")} ({count})
                </button>
              );
            })}
          </div>
        </div>

        <div
          tabIndex={0}
          role="region"
          aria-label="Policy Compliance Verification Table"
          className="auric-table-wrapper auric-scroll rounded-lg bg-white border border-[#E3DACB] shadow-xs"
        >
          <table className="auric-table text-left text-xs">
            <thead className="bg-[#FAF7F2] text-[10.5px] uppercase tracking-wider text-stone-600">
              <tr>
                <th scope="col" className="px-3 py-2.5 font-bold border-b border-[#E3DACB]">
                  Rule &amp; Policy Clause
                </th>
                <th scope="col" className="px-3 py-2.5 font-bold border-b border-[#E3DACB]">
                  Threshold
                </th>
                <th scope="col" className="px-3 py-2.5 font-bold text-right border-b border-[#E3DACB]">
                  Actual Value
                </th>
                <th scope="col" className="px-3 py-2.5 font-bold text-right border-b border-[#E3DACB]">
                  Limit / Post-Bid / Headroom
                </th>
                <th scope="col" className="px-3 py-2.5 font-bold border-b border-[#E3DACB]">
                  4-State Verdict
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFE9DD]">
              {filteredRules.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-stone-500">
                    No policy rules in this filter category.
                  </td>
                </tr>
              ) : (
                filteredRules.map((rule) => {
                  const badge = complianceBadgeStyle(rule.status);
                  const isUnverified =
                    rule.policy_clause.toUpperCase().includes("UNVERIFIED") ||
                    Boolean(rule.auto_blocked_reason);

                  return (
                    <tr
                      key={rule.test_id}
                      className={
                        rule.status === "FAIL"
                          ? "bg-rose-50/45"
                          : rule.status === "MANUAL_REVIEW"
                          ? "bg-[#F3EFFA]/45"
                          : "hover:bg-[#FAF7F2]"
                      }
                    >
                      <th scope="row" className="px-3 py-2.5 font-normal align-top">
                        <div className="font-semibold text-[#1D1528]">{rule.rule_name}</div>
                        <div className="flex flex-wrap items-center gap-1.5 mt-0.5">
                          <span className="font-mono text-[10px] text-stone-500">
                            {rule.rule_key}
                          </span>
                          <span className="rounded bg-[#FAF7F2] border border-[#E3DACB] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#3B185F]">
                            {rule.policy_clause}
                          </span>
                        </div>
                        {rule.auto_blocked_reason && (
                          <div className="mt-1.5 rounded bg-amber-50 border border-amber-300 px-2 py-1 text-[10.5px] font-medium text-[#9A3412]">
                            Auto-Blocked: {rule.auto_blocked_reason}
                          </div>
                        )}
                        {rule.reviewer_note && (
                          <div className="mt-1 text-[10.5px] text-stone-600">
                            Note: {rule.reviewer_note}
                          </div>
                        )}
                      </th>

                      <td className="px-3 py-2.5 align-top font-mono text-xs text-stone-700 whitespace-nowrap">
                        {rule.operator} {rule.threshold}
                      </td>

                      <td
                        className="px-3 py-2.5 align-top text-right font-mono text-xs font-bold text-[#180B29] tabular-nums max-w-[210px]"
                        title={
                          rule.actual_value
                            ? `Exact Decimal: ${rule.actual_value}`
                            : "Exact Decimal: NULL"
                        }
                      >
                        <div
                          className={
                            rule.rule_key.includes("PROFITABILITY") ||
                            rule.rule_key.includes("TRACK_RECORD")
                              ? "break-words leading-snug"
                              : "truncate"
                          }
                        >
                          {rule.actual_value
                            ? formatPolicyRuleValue(rule.actual_value, rule.rule_key)
                            : "NULL"}
                        </div>
                      </td>

                      <td className="px-3 py-2.5 align-top text-right font-mono text-[11px] text-stone-700 tabular-nums whitespace-nowrap max-w-[190px]">
                        {rule.limit_amount || rule.post_bid_utilisation || rule.headroom ? (
                          <div className="space-y-0.5">
                            {rule.limit_amount && (
                              <div
                                className="truncate"
                                title={`Exact Decimal: ${rule.limit_amount}`}
                              >
                                <span className="text-stone-400">Lim:</span>{" "}
                                {formatPolicyRuleValue(rule.limit_amount, rule.rule_key)}
                              </div>
                            )}
                            {rule.post_bid_utilisation && (
                              <div
                                className="truncate"
                                title={`Exact Decimal: ${rule.post_bid_utilisation}`}
                              >
                                <span className="text-stone-400">Post:</span>{" "}
                                {formatPolicyRuleValue(
                                  rule.post_bid_utilisation,
                                  rule.rule_key
                                )}
                              </div>
                            )}
                            {rule.headroom && (
                              <div
                                className={`font-bold truncate ${
                                  rule.headroom.trim().startsWith("-")
                                    ? "text-[#9E1F3A]"
                                    : "text-[#0D6E4F]"
                                }`}
                                title={`Exact Decimal: ${rule.headroom}`}
                              >
                                <span className="text-stone-400 font-normal">Headroom:</span>{" "}
                                {formatPolicyRuleValue(rule.headroom, rule.rule_key)}
                              </div>
                            )}
                          </div>
                        ) : (
                          <span className="text-stone-400">—</span>
                        )}
                      </td>

                      <td className="px-3 py-2.5 align-top whitespace-nowrap">
                        <span
                          className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10.5px] font-bold tracking-wide ${badge.classes}`}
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
      </section>
    </div>
  );
}
