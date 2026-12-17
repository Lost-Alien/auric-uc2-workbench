import type {
  BidSimulationResult,
  ComplianceStatus,
  DealBundle,
  ExceptionRecord,
  ExtractedFieldRecord,
} from "./types";

export const POLICY_RISK_ORDER: readonly ComplianceStatus[] = [
  "FAIL", "CONDITIONAL", "MANUAL_REVIEW", "PASS", "NOT_APPLICABLE",
];

export function getReviewReadiness(bundle: DealBundle) {
  const mandatory = bundle.fields.filter((field) => field.is_active && field.is_mandatory);
  const missingKeys = new Set(mandatory
    .filter((field) => field.validation_status === "MISSING_CRITICAL")
    .map((field) => field.field_key));
  const exceptionBlockers = bundle.exceptions.filter((exception) =>
    exception.status === "OPEN" && (
      exception.category === "CONFLICTING_VALUE" ||
      exception.category === "MISSING_CRITICAL" ||
      (exception.category === "MISSING_FIELD" &&
        (exception.severity === "CRITICAL" || missingKeys.has(exception.target_key)))
    )
  );
  const failedRules = bundle.compliance_tests.filter((rule) => rule.status === "FAIL");
  return {
    mandatoryTotal: mandatory.length,
    mandatoryPresent: mandatory.filter((field) => field.value?.trim()).length,
    exceptionBlockers,
    failedRules,
    blockerCount: exceptionBlockers.length + failedRules.length,
  };
}

const SIZING_KEYS = new Set([
  "offer_price_upper", "offer_price_lower", "post_issue_shares", "min_bid_lot_shares",
  "lot_size", "proposed_application_cr", "expected_qib_oversubscription_x", "existing_au_shares",
  "existing_industry_group_allotment_cr", "group_exposure_existing", "existing_issuer_exposure_cr",
  "existing_mainboard_pipeline_cr", "existing_equity_portfolio_cr", "existing_sme_pipeline_cr",
  "bank_net_worth_cr", "bank_paid_up_capital_and_reserves_cr", "bank_capital_funds_tier1_tier2_cr",
  "bank_existing_cme_total_cr", "cme_existing_exposure_cr", "existing_cme_total_cr",
]);

export function findSizingConflict(exceptions: ExceptionRecord[]) {
  return exceptions.find((exception) =>
    exception.status === "OPEN" && exception.category === "CONFLICTING_VALUE" &&
    SIZING_KEYS.has(exception.target_key)
  );
}

export function isBidBlocked(result: BidSimulationResult | null) {
  return [...(result?.blockers ?? []), ...(result?.blocking_reasons ?? [])]
    .some((reason) => reason.toUpperCase().includes("BLOCKED PENDING REVIEW"));
}

export function fieldEvidenceLabel(field: ExtractedFieldRecord) {
  if (field.validation_status === "OVERRIDDEN") return "HUMAN REVIEW";
  if (field.evidence === "CALCULATED" || field.caveat?.startsWith("[CALCULATED]")) return "CALCULATED";
  return "EXTRACTED";
}
