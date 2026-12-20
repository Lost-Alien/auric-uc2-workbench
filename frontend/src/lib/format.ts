/**
 * Institutional formatting helpers for AURIC.
 * Preserves exact Decimal strings without lossy binary floating-point conversion.
 *
 * Copyright (c) Dev Kumar Sharma (Team The Orchestrators).
 */

import type {
  CalcExceptionStatus,
  ComplianceStatus,
  ConfidentialityTier,
  DocType,
  ExceptionCategory,
  FieldUnit,
  SectionReviewStatus,
  Severity,
  SourceTier,
  ValidationStatus,
} from "./types";

export const TIER_LABELS: Record<SourceTier, string> = {
  1: "T1 · RHP",
  2: "T2 · Exchange / Ad",
  3: "T3 · Anchor",
  4: "T4 · Policy / CME",
  5: "T5 · Public Snapshot",
  6: "T6 · Prev Note",
};

export const DOC_TYPE_LABELS: Record<DocType, string> = {
  RHP: "Red Herring Prospectus (RHP)",
  EXCHANGE_FILING: "Exchange Filing (NSE/BSE)",
  PRICE_BAND_AD: "Statutory Price-Band Ad",
  ANCHOR_FILING: "Anchor Allocation Filing",
  RATING_RATIONALE: "Credit Rating Rationale",
  INVESTMENT_POLICY: "AU Investment Policy",
  CME_EXPOSURE: "CME & Portfolio Exposure",
  PUBLIC_SNAPSHOT: "Public Market Snapshot",
  PREVIOUS_NOTE: "Previous IC Note (Format Only)",
  TEMPLATE: "IC Note / Working Template",
};

export const DOC_TYPE_SHORT_BADGES: Record<
  DocType,
  { label: string; dot: string; chip: string }
> = {
  RHP: {
    label: "RHP",
    dot: "bg-[#3B185F]",
    chip: "bg-[#F3EFFA] text-[#3B185F] border-[#3B185F]/15",
  },
  EXCHANGE_FILING: {
    label: "Exchange",
    dot: "bg-[#3A3EA3]",
    chip: "bg-indigo-50/80 text-[#3A3EA3] border-indigo-200/70",
  },
  PRICE_BAND_AD: {
    label: "Price Ad",
    dot: "bg-[#C2531A]",
    chip: "bg-orange-50/80 text-[#9A3412] border-orange-200/70",
  },
  ANCHOR_FILING: {
    label: "Anchor",
    dot: "bg-[#0D6E4F]",
    chip: "bg-emerald-50/80 text-[#0D6E4F] border-emerald-200/70",
  },
  RATING_RATIONALE: {
    label: "Rating",
    dot: "bg-[#0D6E4F]",
    chip: "bg-teal-50/80 text-teal-800 border-teal-200/70",
  },
  INVESTMENT_POLICY: {
    label: "Policy",
    dot: "bg-[#9E1F3A]",
    chip: "bg-rose-50/80 text-[#9E1F3A] border-rose-200/70",
  },
  CME_EXPOSURE: {
    label: "CME",
    dot: "bg-[#9E1F3A]",
    chip: "bg-rose-50/80 text-[#9E1F3A] border-rose-200/70",
  },
  PUBLIC_SNAPSHOT: {
    label: "Snapshot",
    dot: "bg-[#6B6577]",
    chip: "bg-stone-100 text-[#474152] border-stone-200",
  },
  PREVIOUS_NOTE: {
    label: "Prev Note",
    dot: "bg-[#6B6577]",
    chip: "bg-stone-100 text-[#474152] border-stone-200",
  },
  TEMPLATE: {
    label: "Template",
    dot: "bg-[#6B6577]",
    chip: "bg-stone-100 text-[#474152] border-stone-200",
  },
};

/**
 * Humanize raw policy operator and threshold strings for committee tables.
 * Keep the raw engine expression in the element's title attribute.
 */
export function formatPolicyThresholdDisplay(
  operator: string | null | undefined,
  threshold: string | null | undefined
): string {
  const op = (operator || "").trim();
  const raw = (threshold || "").trim();
  const opUpper = op.toUpperCase();

  if (opUpper === "COVENANT_MONITOR") {
    const cleanNum = raw.replace(/\.0+$/, "");
    return cleanNum ? `${cleanNum}% post-allotment stop-loss` : "Post-allotment stop-loss";
  }
  if (opUpper === "QUALITATIVE_GATE") {
    const cleaned = raw
      .replace(/^>=\s*/, ">= ")
      .replace(/^≥\s*/, ">= ")
      .replace(/\boperating years\b/i, "yrs track record")
      .replace(/\s*&\s*clean qualitative checks/i, " & clean check")
      .trim();
    return cleaned || "Human qualitative verification";
  }
  if (opUpper === "RATING_GTE") {
    return raw ? `Rating >= ${raw}` : "Minimum credit rating";
  }
  if (opUpper === "ALL_GT_ZERO") {
    const span = raw.replace(/\s*>\s*0/i, "").trim();
    return span ? `Positive PAT (${span})` : "Positive PAT";
  }
  if (opUpper === "LTE") return `<= ${raw}`;
  if (opUpper === "GTE") return `>= ${raw}`;
  if (opUpper === "LT") return `< ${raw}`;
  if (opUpper === "GT") return `> ${raw}`;

  if (raw) {
    return `${op} ${raw}`.trim();
  }
  return op || "-";
}

export const UNIT_LABELS: Record<FieldUnit, string> = {
  INR: "₹",
  INR_CR: "₹ Cr",
  INR_LAKH: "₹ Lakh",
  INR_MILLION: "₹ Mn",
  SHARES: "Shares",
  PCT: "%",
  X: "x",
  TEXT: "Text",
  DATE: "Date",
  RATING: "Rating",
  DAYS: "Days",
  COUNT: "Count",
};

/**
 * Format an exact Decimal string cleanly with unit suffix while never passing
 * through lossy float arithmetic.
 */
export function formatExactFieldValue(
  value: string | null | undefined,
  unit: FieldUnit | string
): string {
  if (value === null || value === undefined || value.trim() === "") {
    return "NULL (Not Disclosed)";
  }
  const clean = value.trim();
  if (clean.toUpperCase().includes("REDACTED")) {
    return clean;
  }
  switch (unit) {
    case "INR_CR":
      return `₹${clean} Cr`;
    case "INR_LAKH":
      return `₹${clean} Lakh`;
    case "INR_MILLION":
      return `₹${clean} Mn`;
    case "INR":
      return `₹${clean}`;
    case "PCT":
      return clean.endsWith("%") ? clean : `${clean}%`;
    case "X":
      return clean.endsWith("x") ? clean : `${clean}x`;
    case "SHARES":
      return `${formatIntegerGrouping(clean)} sh`;
    default:
      return clean;
  }
}

/**
 * Group integer digits cleanly using pure string slicing (no parseFloat).
 */
export function formatIntegerGrouping(numericStr: string): string {
  const cleaned = numericStr.replace(/,/g, "").trim();
  if (!/^-?\d+(\.\d+)?$/.test(cleaned)) {
    return numericStr;
  }
  const negative = cleaned.startsWith("-");
  const body = negative ? cleaned.slice(1) : cleaned;
  const [intPart, decPart] = body.split(".");
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const prefix = negative ? "-" : "";
  return decPart !== undefined ? `${prefix}${grouped}.${decPart}` : `${prefix}${grouped}`;
}

/**
 * Pure-string / BigInt Decimal display rounder (zero binary float precision loss).
 * Supports ROUND_HALF_UP (financial standard) and ROUND_FLOOR (for strict < 1% caps).
 */
export function roundDecimalString(
  raw: string,
  decimals = 2,
  mode: "half_up" | "floor" = "half_up"
): string {
  const cleaned = raw.trim().replace(/,/g, "");
  const match = cleaned.match(/^(-?)(\d+)(?:\.(\d+))?$/);
  if (!match) return raw.trim();

  const neg = match[1] === "-";
  const intRaw = match[2].replace(/^0+(?=\d)/, "") || "0";
  const fracRaw = match[3] || "";

  if (decimals <= 0) {
    let scaled = BigInt(intRaw);
    if (mode === "half_up" && fracRaw.length > 0 && fracRaw[0] >= "5") {
      scaled += BigInt(1);
    }
    if (scaled === BigInt(0)) return "0";
    return neg ? `-${scaled.toString()}` : scaled.toString();
  }

  const paddedFrac = fracRaw.padEnd(decimals, "0");
  const keptFrac = paddedFrac.slice(0, decimals);
  const nextDigit = fracRaw.length > decimals ? fracRaw[decimals] : "0";

  let scaled = BigInt(intRaw + keptFrac);
  if (mode === "half_up" && nextDigit >= "5") {
    scaled += BigInt(1);
  }
  if (scaled === BigInt(0)) {
    return `0.${"0".repeat(decimals)}`;
  }

  const digits = scaled.toString().padStart(decimals + 1, "0");
  const outInt = digits.slice(0, digits.length - decimals);
  const outFrac = digits.slice(digits.length - decimals);
  return neg ? `-${outInt}.${outFrac}` : `${outInt}.${outFrac}`;
}

/**
 * Format an exact Decimal percentage string for UI display.
 * Uses 4 decimals automatically when 0 < |val| < 1% (e.g. 0.5936%) and 2 decimals otherwise.
 * Strict < 1% values never visually round up to 1.0000%.
 */
export function formatPctDisplay(
  value: string | null | undefined,
  decimals?: number
): string {
  if (value === null || value === undefined || value.trim() === "") {
    return "NULL";
  }
  const clean = value.trim().replace(/%$/, "").replace(/,/g, "").trim();
  const match = clean.match(/^(-?)(\d+)(?:\.(\d+))?$/);
  if (!match) {
    return value.trim();
  }
  const intClean = match[2].replace(/^0+(?=\d)/, "") || "0";
  const fracRaw = match[3] || "";
  const isNonZeroSubOne = intClean === "0" && /[1-9]/.test(fracRaw);
  const places = decimals !== undefined ? decimals : isNonZeroSubOne ? 4 : 2;
  let rounded = roundDecimalString(clean, places, "half_up");
  if (isNonZeroSubOne && !rounded.startsWith("0.") && !rounded.startsWith("-0.")) {
    rounded = roundDecimalString(clean, places, "floor");
  }
  return `${formatIntegerGrouping(rounded)}%`;
}

/**
 * Format an exact Decimal INR Crore value cleanly (e.g. ₹23.80 Cr / -₹40.10 Cr).
 */
export function formatCrDisplay(
  value: string | null | undefined,
  decimals = 2
): string {
  if (value === null || value === undefined || value.trim() === "") {
    return "NULL";
  }
  const clean = value
    .trim()
    .replace(/^₹/, "")
    .replace(/\s*Cr$/i, "")
    .replace(/,/g, "")
    .trim();
  if (!/^-?\d+(\.\d+)?$/.test(clean)) {
    return value.trim();
  }
  const rounded = roundDecimalString(clean, decimals, "half_up");
  if (rounded.startsWith("-")) {
    return `-₹${formatIntegerGrouping(rounded.slice(1))} Cr`;
  }
  return `₹${formatIntegerGrouping(rounded)} Cr`;
}

/**
 * Format an exact Decimal INR per-share price cleanly (e.g. ₹94.05).
 */
export function formatInrDisplay(
  value: string | null | undefined,
  decimals = 2
): string {
  if (value === null || value === undefined || value.trim() === "") {
    return "NULL";
  }
  const clean = value.trim().replace(/^₹/, "").replace(/,/g, "").trim();
  if (!/^-?\d+(\.\d+)?$/.test(clean)) {
    return value.trim();
  }
  const rounded = roundDecimalString(clean, decimals, "half_up");
  if (rounded.startsWith("-")) {
    return `-₹${formatIntegerGrouping(rounded.slice(1))}`;
  }
  return `₹${formatIntegerGrouping(rounded)}`;
}

const PCT_POLICY_RULES = new Set([
  "RULE_FREE_FLOAT_10PCT",
  "RULE_SME_FREE_FLOAT_20PCT",
  "RULE_BANK_HOLDING_LT_1PCT",
  "RULE_SME_BANK_HOLDING_LT_5PCT",
  "RULE_BR_ACT_SEC19_2_30PCT",
]);

const CR_POLICY_RULES = new Set([
  "RULE_MIN_MCAP_2000CR",
  "RULE_INDUSTRY_GROUP_50CR",
  "RULE_INTERNAL_SINGLE_IPO_10PCT_NW",
  "RULE_INTERNAL_TOTAL_MAINBOARD_15PCT_NW",
  "RULE_SME_INTERNAL_LIMIT_1_5PCT_NW",
  "RULE_REG_DIRECT_EQUITY_CME_20PCT",
  "RULE_REG_TOTAL_CME_40PCT",
  "RULE_SINGLE_BORROWER_10PCT_CAPFUNDS",
]);

/**
 * Format policy rule actual/limit/post-bid/headroom strings cleanly for display
 * without exposing raw 28-digit Decimals. Always pair with title={`Exact Decimal: ${raw}`}.
 */
export function formatPolicyRuleValue(
  value: string | null | undefined,
  ruleKey: string
): string {
  if (value === null || value === undefined || value.trim() === "") {
    return "NULL";
  }
  const raw = value.trim();
  if (raw.toUpperCase().includes("REDACTED")) {
    return raw;
  }

  if (PCT_POLICY_RULES.has(ruleKey)) {
    return formatPctDisplay(raw);
  }

  if (ruleKey === "RULE_STOP_LOSS_5PCT") {
    return formatInrDisplay(raw);
  }

  if (CR_POLICY_RULES.has(ruleKey)) {
    if (raw.includes(" - ")) {
      const [lo, hi] = raw.split(" - ").map((s) => s.trim());
      if (lo && hi && /^-?\d+(\.\d+)?$/.test(lo) && /^-?\d+(\.\d+)?$/.test(hi)) {
        return `${formatInrDisplay(lo)} – ${formatCrDisplay(hi)}`;
      }
    }
    return formatCrDisplay(raw);
  }

  if (
    ruleKey === "RULE_PROFITABILITY_3YR" ||
    ruleKey === "RULE_SME_PROFITABILITY_2YR"
  ) {
    return raw.replace(
      /pat_fy(\d+)=([-]?\d+(?:\.\d+)?)/gi,
      (_match, yr: string, num: string) => `FY${yr} ${formatCrDisplay(num)}`
    );
  }

  // Generic numeric fallback: cap excessive decimal precision cleanly
  const numMatch = raw.match(/^(-?)(\d+)(?:\.(\d+))?$/);
  if (numMatch) {
    const intClean = numMatch[2].replace(/^0+(?=\d)/, "") || "0";
    const fracRaw = numMatch[3] || "";
    const places = intClean === "0" && /[1-9]/.test(fracRaw) ? 4 : 2;
    return formatIntegerGrouping(roundDecimalString(raw, places, "half_up"));
  }

  return raw;
}

export function formatIsoTimestamp(iso: string | null | undefined): string {
  if (!iso) return "-";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(d);
}

export function formatShortDate(iso: string | null | undefined): string {
  if (!iso) return "-";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(d);
}

export function validationBadgeStyle(status: ValidationStatus): {
  label: string;
  classes: string;
} {
  switch (status) {
    case "VERIFIED":
      return {
        label: "VERIFIED",
        classes: "rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200/80",
      };
    case "OVERRIDDEN":
      return {
        label: "OVERRIDDEN",
        classes: "rounded-full bg-[#F3EFFA] text-[#3B185F] border border-[#3B185F]/20",
      };
    case "CONFLICT":
      return {
        label: "CONFLICT",
        classes: "rounded-full bg-rose-50 text-rose-800 border border-rose-200/80 font-medium",
      };
    case "MISSING_CRITICAL":
      return {
        label: "MISSING CRIT",
        classes: "rounded-full bg-rose-50 text-rose-800 border border-rose-200/80 font-medium",
      };
    case "MISSING_NON_CRITICAL":
      return {
        label: "MISSING",
        classes: "rounded-full bg-amber-50 text-[#B45309] border border-amber-200/80",
      };
    case "NEEDS_REVIEW":
      return {
        label: "NEEDS REVIEW",
        classes: "rounded-full bg-amber-50 text-amber-800 border border-amber-200/80",
      };
    case "NOT_APPLICABLE":
      return {
        label: "N/A",
        classes: "rounded-full bg-stone-100 text-stone-600 border border-stone-200",
      };
    default:
      return {
        label: "EXTRACTED",
        classes: "rounded-full bg-[#F1EFE9] text-[#5A5566] border border-[#E4E0D8]",
      };
  }
}

export function complianceBadgeStyle(status: ComplianceStatus): {
  label: string;
  classes: string;
} {
  switch (status) {
    case "NOT_APPLICABLE":
      return {
        label: "NOT APPLICABLE",
        classes: "rounded-full bg-stone-100 text-stone-700 border border-stone-200",
      };
    case "PASS":
      return {
        label: "PASS",
        classes: "rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200/80",
      };
    case "FAIL":
      return {
        label: "FAIL",
        classes: "rounded-full bg-rose-50 text-rose-800 border border-rose-200/80",
      };
    case "CONDITIONAL":
      return {
        label: "CONDITIONAL",
        classes: "rounded-full bg-amber-50 text-amber-800 border border-amber-200/80",
      };
    case "MANUAL_REVIEW":
      return {
        label: "MANUAL REVIEW",
        classes: "rounded-full bg-[#F3EFFA] text-[#3B185F] border border-[#3B185F]/25",
      };
  }
}

export function calcExceptionBadgeStyle(status: CalcExceptionStatus): {
  label: string;
  classes: string;
} {
  switch (status) {
    case "OK":
      return {
        label: "OK",
        classes: "rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200/80",
      };
    case "DIV_BY_ZERO":
      return {
        label: "DIV_BY_ZERO",
        classes: "rounded-full bg-rose-50 text-rose-800 border border-rose-200/80",
      };
    case "NEG_DENOM":
      return {
        label: "NEG_DENOM",
        classes: "rounded-full bg-rose-50 text-rose-800 border border-rose-200/80",
      };
    case "PERIOD_MISMATCH":
      return {
        label: "PERIOD_MISMATCH",
        classes: "rounded-full bg-[#F1EFE9] text-[#5A5566] border border-[#E4E0D8]",
      };
    case "MISSING_INPUT":
      return {
        label: "MISSING_INPUT",
        classes: "rounded-full bg-amber-50 text-amber-800 border border-amber-200/80",
      };
  }
}

export function severityBadgeStyle(severity: Severity): string {
  switch (severity) {
    case "CRITICAL":
      return "rounded-full bg-rose-50 text-rose-800 border border-rose-200/80";
    case "HIGH":
      return "rounded-full bg-rose-50 text-rose-800 border border-rose-200/80";
    case "MEDIUM":
      return "rounded-full bg-amber-50 text-amber-800 border border-amber-200/80";
    case "LOW":
      return "rounded-full bg-stone-100 text-stone-700 border border-stone-200";
  }
}

export function sectionStatusBadgeStyle(status: SectionReviewStatus): {
  label: string;
  classes: string;
} {
  switch (status) {
    case "APPROVED":
      return {
        label: "APPROVED",
        classes: "rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200/80",
      };
    case "NEEDS_RE_REVIEW":
      return {
        label: "NEEDS RE-REVIEW",
        classes: "rounded-full bg-amber-50 text-amber-800 border border-amber-200/80",
      };
    case "REJECTED":
      return {
        label: "FLAGGED / REJECTED",
        classes: "rounded-full bg-rose-50 text-rose-800 border border-rose-200/80",
      };
    default:
      return {
        label: "DRAFT",
        classes: "rounded-full bg-stone-100 text-stone-700 border border-stone-200",
      };
  }
}

export function confidentialityBadgeStyle(tier: ConfidentialityTier): {
  label: string;
  classes: string;
} {
  switch (tier) {
    case "RESTRICTED":
      return {
        label: "RESTRICTED",
        classes: "rounded-full bg-rose-50 text-[#9E1F3A] border border-rose-200/80",
      };
    case "INTERNAL_REDACTED":
      return {
        label: "INTERNAL",
        classes: "rounded-full bg-[#F3EFFA] text-[#3B185F] border border-[#3B185F]/20",
      };
    default:
      return {
        label: "PUBLIC",
        classes: "rounded-full bg-stone-100 text-stone-700 border border-stone-200",
      };
  }
}

export const EXCEPTION_CATEGORY_LABELS: Record<ExceptionCategory, string> = {
  MISSING_CRITICAL: "Missing Critical",
  CONFLICTING_VALUE: "Conflicting Values",
  MISSING_FIELD: "Missing Mandatory",
  STALE_MARKET_DATA: "Stale Snapshot",
  UNSUPPORTED_CALCULATION: "Unsupported Calc",
  LOW_CONFIDENCE: "Low Confidence",
  POLICY_BREACH: "Policy Breach",
  POLICY_UNCERTAIN: "Policy Uncertain",
  RECONCILIATION_DIFF: "Reconciliation Diff",
};

export function hasGmpNotice(text: string | null | undefined): boolean {
  if (!text) return false;
  return /\bgmp\b|grey\s*market/i.test(text);
}

/**
 * Normalize flexible diff payloads returned by /api/deals/{id}/diff
 */
export function readDiffProp(
  item: Record<string, unknown>,
  keys: string[],
  fallback = "-"
): string {
  for (const k of keys) {
    const val = item[k];
    if (val !== undefined && val !== null && String(val).trim() !== "") {
      return String(val);
    }
  }
  return fallback;
}
