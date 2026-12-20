"use client";

import React, { useEffect, useRef, useState } from "react";
import { Building2, Plus, X } from "lucide-react";
import { AuricApiError } from "@/lib/api";
import type { CreateDealPayload, IpoSegment, OfferStructure } from "@/lib/types";

interface NewDealModalProps {
  open: boolean;
  onClose: () => void;
  onCreateDeal: (payload: CreateDealPayload) => Promise<void>;
}

export default function NewDealModal({
  open,
  onClose,
  onCreateDeal,
}: NewDealModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [issuerName, setIssuerName] = useState("");
  const [symbol, setSymbol] = useState("");
  const [segment, setSegment] = useState<IpoSegment>("MAINBOARD");
  const [offerStructure, setOfferStructure] = useState<OfferStructure>("MIXED_FRESH_AND_OFS");
  const [isTechLed, setIsTechLed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open) {
      setIssuerName("");
      setSymbol("");
      setSegment("MAINBOARD");
      setOfferStructure("MIXED_FRESH_AND_OFS");
      setIsTechLed(false);
      setErrorMsg(null);
      if (!dialog.open) {
        dialog.showModal();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [open]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    function handleClose() {
      if (dialog) dialog.returnValue = "";
      onClose();
    }
    dialog.addEventListener("close", handleClose);
    return () => dialog.removeEventListener("close", handleClose);
  }, [onClose]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    if (!issuerName.trim()) {
      setErrorMsg("Issuer Legal Name is required.");
      return;
    }
    setSubmitting(true);
    try {
      await onCreateDeal({
        issuer_name: issuerName.trim(),
        symbol: symbol.trim().toUpperCase(),
        segment,
        offer_structure: offerStructure,
        is_tech_led: isTechLed,
      });
      dialogRef.current?.close();
    } catch (err) {
      if (err instanceof AuricApiError) {
        setErrorMsg(`HTTP ${err.status}: ${err.detail}`);
      } else {
        setErrorMsg(err instanceof Error ? err.message : "Failed to create deal.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="new-deal-title"
      className="w-[min(95vw,520px)] rounded-xl shadow-2xl"
    >
      <div className="bg-white/98 text-[#15121C] rounded-2xl border border-[#E2DCD1] shadow-[0_28px_80px_rgba(13,8,22,0.28)] overflow-hidden">
        <div className="auric-wb-dark-panel px-5 py-4 text-white flex items-start justify-between gap-3">
          <div>
            <div className="inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold tracking-wider text-[#F2B58F]">
              <Building2 className="w-3.5 h-3.5" aria-hidden="true" />
              Unseen IPO Workspace
            </div>
            <h1 id="new-deal-title" className="font-serif-display tracking-tight text-xl font-semibold mt-0.5 text-white">
              Create New IPO Appraisal Workspace
            </h1>
          </div>
          <button
            type="button"
            onClick={() => dialogRef.current?.close()}
            aria-label="Close new IPO modal"
            className="auric-press rounded-full p-1.5 hover:bg-white/12 text-white/75 hover:text-white cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 text-xs">
          {errorMsg && (
            <div role="alert" className="rounded-lg bg-rose-50 border border-rose-300 text-[#9E1F3A] px-3 py-2 font-medium">
              {errorMsg}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="sm:col-span-2">
              <label htmlFor="new-issuer-name" className="block font-semibold text-[#180B29] mb-1">
                Issuer Legal Name <span aria-hidden="true">*</span>
              </label>
              <input
                id="new-issuer-name"
                name="issuer_name"
                type="text"
                autoFocus
                required
                value={issuerName}
                onChange={(e) => setIssuerName(e.target.value)}
                placeholder="e.g., Apex Precision Systems Limited"
                className="w-full rounded-md border border-[#C8BBA7] bg-white px-3 py-2 text-xs text-[#180B29]"
              />
            </div>

            <div>
              <label htmlFor="new-symbol" className="block font-semibold text-[#180B29] mb-1">
                NSE / BSE Symbol
              </label>
              <input
                id="new-symbol"
                name="symbol"
                type="text"
                autoCorrect="off"
                autoCapitalize="characters"
                spellCheck={false}
                value={symbol}
                onChange={(e) => setSymbol(e.target.value)}
                placeholder="APEXSYS"
                className="w-full rounded-md border border-[#C8BBA7] bg-white px-3 py-2 font-mono text-xs uppercase text-[#180B29]"
              />
            </div>
          </div>

          <fieldset className="space-y-1.5">
            <legend className="font-semibold text-[#180B29] mb-1">
              IPO Segment (Policy Track)
            </legend>
            <div className="grid grid-cols-2 gap-2">
              {(
                [
                  {
                    value: "MAINBOARD",
                    label: "Mainboard IPO",
                    desc: "Sec. vi · ≥₹2,000 Cr MCap · <1% holding",
                  },
                  {
                    value: "SME",
                    label: "SME IPO (NSE Emerge / BSE SME)",
                    desc: "Sec. vii · 2-yr PAT · <5% holding",
                  },
                ] as const
              ).map((opt) => (
                <label
                  key={opt.value}
                  className={`flex items-start gap-2 rounded-lg border p-2.5 cursor-pointer transition-colors ${
                    segment === opt.value
                      ? "bg-[#F3EFFA] border-[#3B185F]"
                      : "bg-[#F7F6F2] border-[#E4E0D8] hover:border-[#3B185F]/40"
                  }`}
                >
                  <input
                    type="radio"
                    name="segment"
                    value={opt.value}
                    checked={segment === opt.value}
                    onChange={() => setSegment(opt.value)}
                    className="mt-0.5 accent-[#3B185F]"
                  />
                  <div>
                    <div className="font-semibold text-[#180B29]">{opt.label}</div>
                    <div className="text-[10.5px] text-stone-600">{opt.desc}</div>
                  </div>
                </label>
              ))}
            </div>
          </fieldset>

          <fieldset className="space-y-1.5">
            <legend className="font-semibold text-[#180B29] mb-1">
              Offer Structure
            </legend>
            <div className="grid grid-cols-3 gap-2">
              {(
                [
                  { value: "MIXED_FRESH_AND_OFS", label: "Fresh + OFS" },
                  { value: "OFS_ONLY", label: "100% OFS" },
                  { value: "FRESH_ISSUE", label: "100% Fresh" },
                ] as const
              ).map((opt) => (
                <label
                  key={opt.value}
                  className={`flex items-center gap-2 rounded-lg border px-2.5 py-2 cursor-pointer ${
                    offerStructure === opt.value
                      ? "bg-[#F3EFFA] border-[#3B185F] font-semibold text-[#3B185F]"
                      : "bg-[#F7F6F2] border-[#E4E0D8] text-stone-700"
                  }`}
                >
                  <input
                    type="radio"
                    name="offer_structure"
                    value={opt.value}
                    checked={offerStructure === opt.value}
                    onChange={() => setOfferStructure(opt.value)}
                    className="accent-[#3B185F]"
                  />
                  <span>{opt.label}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <div className="flex items-start gap-2 rounded-lg bg-[#F7F6F2] border border-[#E4E0D8] p-2.5">
            <input
              id="new-tech-led"
              name="is_tech_led"
              type="checkbox"
              checked={isTechLed}
              onChange={(e) => setIsTechLed(e.target.checked)}
              className="mt-0.5 accent-[#3B185F]"
            />
            <label htmlFor="new-tech-led" className="cursor-pointer">
              <span className="font-semibold text-[#180B29] block">
                New-Age / Tech-Led Issuer Profile
              </span>
              <span className="text-[10.5px] text-stone-600">
                Routes to conditional profitability review under AU Bank policy where applicable.
              </span>
            </label>
          </div>

          <div className="pt-2 border-t border-[#E4E0D8] flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => dialogRef.current?.close()}
              className="auric-press rounded-full border border-[#D6D1C7] bg-white hover:bg-[#F6F4EE] px-4 py-2 text-xs font-semibold text-[#15121C] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="auric-press inline-flex items-center gap-1.5 rounded-full bg-[#3B185F] hover:bg-[#2a1045] disabled:opacity-50 text-white px-4 py-2 text-xs font-semibold cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" aria-hidden="true" />
              {submitting ? "Creating Workspace..." : "Create IPO Workspace"}
            </button>
          </div>
        </form>
      </div>
    </dialog>
  );
}
