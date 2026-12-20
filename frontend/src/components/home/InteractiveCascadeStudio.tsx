"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  Lock,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

type CascadeStateKey = "fe102" | "ja99" | "dispute";
type RoleKey = "REVIEWER" | "ANALYST";

interface CascadeStateConfig {
  id: CascadeStateKey;
  mcapDisplay: string;
  mcapDelta: string;
  verdictLabel: string;
  verdictTone: "pass" | "fail" | "blocked";
  bidCeiling: string;
  bidNote: string;
  revisionLabel: string;
  winningCitation: string;
  winningPage: string;
  icSummary: string;
  rationale: string;
  barScale: number;
  sections: ("clean" | "review" | "locked")[];
}

const STATES: Record<CascadeStateKey, CascadeStateConfig> = {
  fe102: {
    id: "fe102",
    mcapDisplay: "₹2,040.00 Cr",
    mcapDelta: "+₹40.00 Cr above floor",
    verdictLabel: "PASS",
    verdictTone: "pass",
    bidCeiling: "₹12.00 Cr",
    bidNote: "Lot-floored cap",
    revisionLabel: "v1 active",
    winningCitation: "FinancialExpress_Ad_EN.pdf",
    winningPage: "p. 1 · Tier 2",
    icSummary: "10/10 clean",
    rationale: "Initial Tier 2 English statutory price-band notice verified.",
    barScale: 0.7,
    sections: ["clean", "clean", "clean", "clean", "clean", "clean", "clean", "clean", "clean", "clean"],
  },
  ja99: {
    id: "ja99",
    mcapDisplay: "₹1,980.00 Cr",
    mcapDelta: "-₹20.00 Cr below floor",
    verdictLabel: "PASS → FAIL",
    verdictTone: "fail",
    bidCeiling: "₹0 (Blocked)",
    bidNote: "Breaches ₹2,000 Cr floor",
    revisionLabel: "v1 preserved · v2 minted · 8.9 ms",
    winningCitation: "Jansatta_Ad_HI.pdf",
    winningPage: "p. 1 · Tier 2",
    icSummary: "7 NEEDS_RE_REVIEW · 2 preserved · 1 locked",
    rationale: "Verified against dated Hindi statutory price-band addendum.",
    barScale: 0.4,
    sections: [
      "review",
      "review",
      "clean",
      "review",
      "review",
      "review",
      "clean",
      "review",
      "review",
      "locked",
    ],
  },
  dispute: {
    id: "dispute",
    mcapDisplay: "Blocked",
    mcapDelta: "₹102 vs ₹99 disputed",
    verdictLabel: "BLOCKED",
    verdictTone: "blocked",
    bidCeiling: "₹0 (Blocked)",
    bidNote: "Pending human source choice",
    revisionLabel: "v1 immutable · Open conflict",
    winningCitation: "No winner selected",
    winningPage: "2 conflicting Tier 2 ads",
    icSummary: "Sizing locked · review required",
    rationale: "Material source conflict halts sizing until REVIEWER binds one record.",
    barScale: 0.5,
    sections: [
      "locked",
      "locked",
      "clean",
      "locked",
      "locked",
      "locked",
      "clean",
      "locked",
      "locked",
      "locked",
    ],
  },
};

export default function InteractiveCascadeStudio() {
  const [mode, setMode] = useState<CascadeStateKey>("fe102");
  const [role, setRole] = useState<RoleKey>("REVIEWER");
  const [rbacAlert, setRbacAlert] = useState<string | null>(null);
  const current = STATES[mode];

  const handleSelectSource = (target: CascadeStateKey) => {
    if (role === "ANALYST") {
      setRbacAlert(
        "HTTP 403 Forbidden: ANALYST can inspect and draft notes, not resolve conflicts or mint revision v2. Switch to REVIEWER to apply this source."
      );
      return;
    }
    setRbacAlert(null);
    setMode(target);
  };

  const handleRoleChange = (nextRole: RoleKey) => {
    setRole(nextRole);
    if (nextRole === "REVIEWER") {
      setRbacAlert(null);
    }
  };

  return (
    <section
      id="cascade"
      aria-labelledby="cascade-heading"
      className="relative scroll-mt-24 overflow-x-clip border-b border-[#E4E0D8] bg-[#F7F6F2] py-20 text-[#15121C] lg:py-24"
    >
      <div
        aria-hidden="true"
        className="auric-ivory-ambient pointer-events-none absolute inset-0"
      />
      <div className="relative mx-auto max-w-6xl px-5 sm:px-8">
        <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
          <div className="max-w-2xl">
            <h2
              id="cascade-heading"
              className="font-serif-display text-balance text-3xl font-semibold tracking-[-0.03em] text-[#15121C] sm:text-4xl lg:text-5xl"
            >
              One disputed rupee flips the bid ceiling.
            </h2>
            <p className="mt-3 max-w-[60ch] text-base leading-relaxed text-[#5A5566]">
              Select the Hindi notice to watch market cap drop below ₹2,000 Cr, flip the policy
              gate, lock bid sizing, and mint revision v2.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <span className="auric-glass-light inline-flex items-center rounded-full px-3 py-1.5 text-xs font-medium text-[#474152]">
              Synthetic demo data · BharatOptics
            </span>

            {/* Live RBAC Role Toggle */}
            <div
              role="group"
              aria-label="Simulated workbench role"
              className="auric-glass-light inline-flex items-center rounded-full p-1"
            >
              {(["ANALYST", "REVIEWER"] as RoleKey[]).map((key) => {
                const active = role === key;
                return (
                  <button
                    key={key}
                    type="button"
                    aria-pressed={active}
                    onClick={() => handleRoleChange(key)}
                    className={`auric-press relative min-h-8 rounded-full px-3 font-mono text-[11px] font-semibold transition-colors ${
                      active ? "text-white" : "text-[#5A5566] hover:text-[#15121C]"
                    }`}
                  >
                    {active ? (
                      <motion.span
                        layoutId="cascadeRolePill"
                        transition={{ type: "spring", stiffness: 380, damping: 32 }}
                        className={`absolute inset-0 rounded-full ${
                          key === "REVIEWER" ? "bg-[#3B185F]" : "bg-[#5A5566]"
                        }`}
                      />
                    ) : null}
                    <span className="relative z-10 inline-flex items-center gap-1">
                      {key === "REVIEWER" ? (
                        <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                      ) : (
                        <Lock className="h-3 w-3" aria-hidden="true" />
                      )}
                      {key}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        <AnimatePresence>
          {rbacAlert ? (
            <motion.div
              role="alert"
              aria-live="polite"
              initial={{ opacity: 0, y: -6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
              className="mt-5 flex flex-col justify-between gap-3 rounded-2xl border border-[#B42318]/30 bg-[#FEF3F2] px-4 py-3 text-sm text-[#7A271A] sm:flex-row sm:items-center"
            >
              <p className="flex items-center gap-2 font-medium">
                <ShieldAlert className="h-4 w-4 shrink-0 text-[#B42318]" aria-hidden="true" />
                <span>{rbacAlert}</span>
              </p>
              <button
                type="button"
                onClick={() => handleRoleChange("REVIEWER")}
                className="auric-press shrink-0 rounded-full bg-[#3B185F] px-3.5 py-1.5 font-mono text-[11px] font-semibold text-white hover:bg-[#4F237D]"
              >
                Switch to REVIEWER
              </button>
            </motion.div>
          ) : null}
        </AnimatePresence>

        <div className="mt-8 grid grid-cols-1 items-stretch gap-6 lg:grid-cols-12 lg:gap-7">
          {/* Left pane: Frosted ceramic competing sources */}
          <div className="auric-glass-light flex flex-col justify-between rounded-3xl p-6 lg:col-span-5">
            <div>
              <div className="flex items-center justify-between border-b border-[#EFECE5] pb-4">
                <div>
                  <p className="text-xs text-[#5A5566]">Source conflict</p>
                  <p className="mt-0.5 font-mono text-sm font-semibold text-[#15121C]">
                    offer_price_upper
                  </p>
                </div>
                <span className="rounded-full bg-[#F3EFFA] px-2.5 py-1 font-mono text-[10px] font-semibold text-[#3B185F]">
                  {role === "ANALYST" ? "Read-only gate" : "Tier 2 ads"}
                </span>
              </div>

              <div className="mt-5 space-y-3.5" role="group" aria-label="Competing price band sources">
                {/* Financial Express EN */}
                <button
                  type="button"
                  onClick={() => handleSelectSource("fe102")}
                  aria-pressed={mode === "fe102"}
                  aria-disabled={role === "ANALYST"}
                  className={`auric-press relative w-full rounded-2xl border border-white/85 bg-white/60 p-4 text-left shadow-[inset_0_1px_0_rgba(255,255,255,0.9)] backdrop-blur-md ${
                    role === "ANALYST"
                      ? "cursor-not-allowed opacity-80"
                      : "hover:border-[#3B185F]/45"
                  }`}
                >
                  {mode === "fe102" ? (
                    <motion.span
                      layoutId="cascadeSourceRing"
                      transition={{ type: "spring", stiffness: 360, damping: 32 }}
                      className="pointer-events-none absolute inset-0 rounded-2xl border-2 border-[#0D6E4F] bg-emerald-50/45"
                    />
                  ) : null}
                  <div className="relative z-10">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-[#15121C]">
                          Financial Express (EN)
                        </p>
                        <p className="mt-0.5 truncate font-mono text-[11px] text-[#5A5566]">
                          FinancialExpress_Ad_EN.pdf · p. 1
                        </p>
                      </div>
                      <span className="shrink-0 font-mono text-2xl font-bold tabular-nums text-[#15121C]">
                        ₹102
                      </span>
                    </div>
                    <p className="mt-3 rounded-lg bg-white/90 px-2.5 py-1.5 font-mono text-[11px] text-[#474152]">
                      &ldquo;Upper Band: Rs. 102 per equity share&rdquo;
                    </p>
                    <div className="mt-3 flex items-center justify-between gap-2">
                      <span className="font-mono text-[10px] text-[#5A5566]">Native PDF</span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-semibold ${
                          mode === "fe102"
                            ? "bg-[#0D6E4F] text-white"
                            : "bg-[#EFECE5] text-[#474152]"
                        }`}
                      >
                        {role === "ANALYST"
                          ? "Locked (403)"
                          : mode === "fe102"
                            ? "Active selection"
                            : "Select source"}
                      </span>
                    </div>
                  </div>
                </button>

                {/* Jansatta HI */}
                <button
                  type="button"
                  onClick={() => handleSelectSource("ja99")}
                  aria-pressed={mode === "ja99"}
                  aria-disabled={role === "ANALYST"}
                  className={`auric-press relative w-full rounded-2xl border border-white/85 bg-white/60 p-4 text-left shadow-[inset_0_1px_0_rgba(255,255,255,0.9)] backdrop-blur-md ${
                    role === "ANALYST"
                      ? "cursor-not-allowed opacity-80"
                      : "hover:border-[#C2531A]/55"
                  }`}
                >
                  {mode === "ja99" ? (
                    <motion.span
                      layoutId="cascadeSourceRing"
                      transition={{ type: "spring", stiffness: 360, damping: 32 }}
                      className="pointer-events-none absolute inset-0 rounded-2xl border-2 border-[#C2531A] bg-orange-50/55"
                    />
                  ) : null}
                  <div className="relative z-10">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-[#15121C]">
                          Jansatta (HI · Devanagari OCR)
                        </p>
                        <p className="mt-0.5 truncate font-mono text-[11px] text-[#5A5566]">
                          Jansatta_Ad_HI.pdf · p. 1
                        </p>
                      </div>
                      <span className="shrink-0 font-mono text-2xl font-bold tabular-nums text-[#C2531A]">
                        ₹99
                      </span>
                    </div>
                    <p className="mt-3 rounded-lg bg-white/90 px-2.5 py-1.5 font-mono text-[11px] text-[#474152]">
                      &ldquo;अधिकतम मूल्य: ₹99 प्रति इक्विटी शेयर&rdquo;
                    </p>
                    <div className="mt-3 flex items-center justify-between gap-2">
                      <span className="font-mono text-[10px] text-[#5A5566]">
                        RapidOCR · Bilingual
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] font-semibold ${
                          mode === "ja99"
                            ? "bg-[#C2531A] text-white"
                            : "bg-[#FFF1EA] text-[#C2531A]"
                        }`}
                      >
                        {role === "ANALYST"
                          ? "Locked (403)"
                          : mode === "ja99"
                            ? "Selected · v2"
                            : "Select source"}
                      </span>
                    </div>
                  </div>
                </button>
              </div>

              <div className="mt-4 rounded-xl border border-[#EFECE5] bg-[#FAF9F6] px-3.5 py-2.5">
                <p className="text-[10px] font-medium text-[#5A5566]">Audit rationale recorded</p>
                <p className="mt-0.5 text-xs text-[#15121C]">{current.rationale}</p>
              </div>
            </div>

            <button
              type="button"
              onClick={() => handleSelectSource(mode === "dispute" ? "fe102" : "dispute")}
              className={`auric-press mt-4 flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border px-4 py-2 font-mono text-[11px] font-semibold ${
                mode === "dispute"
                  ? "border-amber-500/60 bg-amber-50 text-amber-900"
                  : "border-[#E4E0D8] bg-[#F7F6F2] text-[#474152] hover:border-[#3B185F]/40 hover:text-[#15121C]"
              }`}
            >
              {mode === "dispute" ? (
                <>
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  Restore resolved preview (₹102)
                </>
              ) : (
                <>
                  <AlertTriangle className="h-3.5 w-3.5 text-[#C2531A]" aria-hidden="true" />
                  Preview open dispute (unresolved v1)
                </>
              )}
            </button>
          </div>

          {/* Right pane: Frosted dark obsidian telemetry dashboard */}
          <div
            aria-live="polite"
            className="relative flex flex-col justify-between overflow-hidden rounded-3xl bg-[#0D0816] p-6 text-white shadow-[0_28px_80px_rgba(13,8,22,0.28)] lg:col-span-7 lg:p-7"
          >
            <div
              aria-hidden="true"
              className="auric-obsidian-ambient pointer-events-none absolute inset-0"
            />
            <div className="auric-glass-dark pointer-events-none absolute inset-0 rounded-3xl" />
            <div className="relative z-10">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-4">
                <div>
                  <p className="font-mono text-[11px] text-white/60">
                    BharatOptics · 20 Cr post-issue shares
                  </p>
                  <p className="mt-1 font-mono text-xs font-medium text-amber-300">
                    {current.revisionLabel}
                  </p>
                </div>

                <AnimatePresence mode="wait">
                  <motion.span
                    key={current.verdictLabel}
                    initial={{ opacity: 0, filter: "blur(2px)", scale: 0.96 }}
                    animate={{ opacity: 1, filter: "blur(0px)", scale: 1 }}
                    exit={{ opacity: 0, filter: "blur(2px)", scale: 0.96 }}
                    transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
                    className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1 font-mono text-xs font-semibold ${
                      current.verdictTone === "pass"
                        ? "border-emerald-400/35 bg-emerald-500/15 text-emerald-300"
                        : current.verdictTone === "fail"
                          ? "border-rose-400/40 bg-rose-500/15 text-rose-300"
                          : "border-amber-400/40 bg-amber-500/15 text-amber-300"
                    }`}
                  >
                    {current.verdictTone === "pass" ? (
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    {current.verdictLabel}
                  </motion.span>
                </AnimatePresence>
              </div>

              {/* 3 frosted glass inset KPI cards */}
              <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="auric-glass-inset min-w-0 rounded-2xl p-4">
                  <p className="truncate text-[11px] text-white/55">Market cap</p>
                  <AnimatePresence mode="wait">
                    <motion.p
                      key={current.mcapDisplay}
                      initial={{ opacity: 0, y: 6, filter: "blur(2px)" }}
                      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                      exit={{ opacity: 0, y: -6, filter: "blur(2px)" }}
                      transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
                      className="mt-1.5 whitespace-nowrap font-mono text-lg font-bold tabular-nums text-white xl:text-[1.16rem]"
                    >
                      {current.mcapDisplay}
                    </motion.p>
                  </AnimatePresence>
                  <p
                    className={`mt-1.5 font-mono text-[10px] leading-snug ${
                      current.verdictTone === "pass"
                        ? "text-emerald-300"
                        : current.verdictTone === "fail"
                          ? "text-rose-300"
                          : "text-amber-300"
                    }`}
                  >
                    {current.mcapDelta}
                  </p>
                </div>

                <div className="auric-glass-inset min-w-0 rounded-2xl p-4">
                  <p className="truncate font-mono text-[10px] text-white/55">
                    RULE_MIN_MCAP_2000CR
                  </p>
                  <AnimatePresence mode="wait">
                    <motion.p
                      key={`rule-${current.verdictLabel}`}
                      initial={{ opacity: 0, y: 6, filter: "blur(2px)" }}
                      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                      exit={{ opacity: 0, y: -6, filter: "blur(2px)" }}
                      transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
                      className={`mt-1.5 whitespace-nowrap font-mono text-lg font-bold xl:text-[1.16rem] ${
                        current.verdictTone === "pass"
                          ? "text-emerald-300"
                          : current.verdictTone === "fail"
                            ? "text-rose-300"
                            : "text-amber-300"
                      }`}
                    >
                      {current.verdictLabel}
                    </motion.p>
                  </AnimatePresence>
                  <p className="mt-1.5 font-mono text-[10px] leading-snug text-white/55">
                    Floor: ₹2,000.00 Cr
                  </p>
                </div>

                <div className="auric-glass-inset min-w-0 rounded-2xl p-4">
                  <p className="truncate text-[11px] text-white/55">Bid ceiling</p>
                  <AnimatePresence mode="wait">
                    <motion.p
                      key={`bid-${current.bidCeiling}`}
                      initial={{ opacity: 0, y: 6, filter: "blur(2px)" }}
                      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                      exit={{ opacity: 0, y: -6, filter: "blur(2px)" }}
                      transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
                      className="mt-1.5 whitespace-nowrap font-mono text-lg font-bold tabular-nums text-white xl:text-[1.16rem]"
                    >
                      {current.bidCeiling}
                    </motion.p>
                  </AnimatePresence>
                  <p className="mt-1.5 font-mono text-[10px] leading-snug text-white/55">
                    {current.bidNote}
                  </p>
                </div>
              </div>

              {/* 100% GPU-Composited Threshold Gauge (scaleX + translateX) */}
              <div className="auric-glass-inset mt-5 rounded-2xl p-5">
                <div className="flex items-center justify-between font-mono text-[10px] text-white/60">
                  <span>₹1,900 Cr</span>
                  <span className="text-amber-300">₹2,000 Cr hard floor</span>
                  <span>₹2,100 Cr</span>
                </div>

                <div className="relative mt-3.5 h-5 w-full rounded-full bg-white/[0.07] p-0.5">
                  <div
                    aria-hidden="true"
                    className="absolute -bottom-2 -top-2 left-1/2 z-20 w-0.5 -translate-x-1/2 bg-amber-300"
                  />

                  <div className="h-full w-full overflow-hidden rounded-full">
                    <motion.div
                      className={`h-full w-full origin-left rounded-full ${
                        current.verdictTone === "pass"
                          ? "bg-gradient-to-r from-[#0D6E4F] to-[#34D399]"
                          : current.verdictTone === "fail"
                            ? "bg-gradient-to-r from-[#B42318] to-[#FB7185]"
                            : "auric-dispute-stripes"
                      }`}
                      initial={false}
                      animate={{ scaleX: current.barScale }}
                      transition={{ type: "spring", stiffness: 220, damping: 28 }}
                    />
                  </div>

                  {/* Marker dot moves via transform translateX (never layout left) */}
                  <motion.div
                    aria-hidden="true"
                    initial={false}
                    animate={{ x: `${current.barScale * 100}%` }}
                    transition={{ type: "spring", stiffness: 220, damping: 28 }}
                    className="pointer-events-none absolute inset-0 z-30 flex items-center"
                  >
                    <span
                      className={`h-5 w-5 -translate-x-1/2 rounded-full border-2 border-[#0B0712] shadow-lg ${
                        current.verdictTone === "pass"
                          ? "bg-emerald-300"
                          : current.verdictTone === "fail"
                            ? "bg-rose-400"
                            : "bg-amber-400"
                      }`}
                    />
                  </motion.div>
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-xs text-white/62">
                  <span className="font-mono text-[11px]">
                    <code className="text-white/90">price * 200,000,000 / 10^7</code>
                  </span>
                  <span className="rounded-full bg-white/[0.06] px-2.5 py-0.5 font-mono text-[10px] text-white/80">
                    [CALCULATED · Decimal]
                  </span>
                </div>
              </div>

              {/* Animated 10-Section IC Note DAG Ripple Strip */}
              <div className="auric-glass-inset mt-4 rounded-2xl px-4 py-3.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-medium text-white/75">
                    10-section IC note DAG ripple
                  </span>
                  <span className="font-mono text-[10px] text-amber-300">{current.icSummary}</span>
                </div>
                <div className="mt-2.5 grid grid-cols-5 gap-1.5 sm:grid-cols-10">
                  {current.sections.map((status, idx) => (
                    <motion.div
                      key={idx}
                      initial={false}
                      animate={{
                        backgroundColor:
                          status === "clean"
                            ? "rgba(13, 110, 79, 0.32)"
                            : status === "review"
                              ? "rgba(180, 35, 24, 0.34)"
                              : "rgba(194, 83, 26, 0.28)",
                        borderColor:
                          status === "clean"
                            ? "rgba(52, 211, 153, 0.5)"
                            : status === "review"
                              ? "rgba(251, 113, 133, 0.6)"
                              : "rgba(245, 158, 11, 0.5)",
                      }}
                      transition={{ duration: 0.22, delay: idx * 0.015 }}
                      className="rounded-md border py-1 text-center font-mono text-[10px] font-semibold text-white/90"
                      title={`Section S${idx + 1}: ${
                        status === "clean"
                          ? "Preserved"
                          : status === "review"
                            ? "NEEDS_RE_REVIEW"
                            : "Blocked / Locked"
                      }`}
                    >
                      S{idx + 1}
                    </motion.div>
                  ))}
                </div>
              </div>
            </div>

            {/* Bottom bound provenance */}
            <div className="relative z-10 mt-5 flex flex-col justify-between gap-3 border-t border-white/12 pt-4 sm:flex-row sm:items-center">
              <div className="flex min-w-0 items-start gap-2.5">
                <FileText className="mt-0.5 h-4 w-4 shrink-0 text-[#F2B58F]" aria-hidden="true" />
                <div className="min-w-0">
                  <p className="text-[10px] text-white/55">Bound winning citation</p>
                  <p className="mt-0.5 truncate font-mono text-xs font-semibold text-white">
                    {current.winningCitation}{" "}
                    <span className="font-normal text-white/55">({current.winningPage})</span>
                  </p>
                </div>
              </div>

              <span className="inline-flex w-fit shrink-0 items-center rounded-full border border-white/14 bg-white/[0.06] px-3 py-1 font-mono text-[10px] text-white/85">
                v1 immutable
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
