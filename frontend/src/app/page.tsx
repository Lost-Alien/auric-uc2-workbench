import type { Metadata } from "next";
import ProductHomeClient from "@/components/home/ProductHomeClient";

export const metadata: Metadata = {
  title: "AURIC · Auditable IPO Committee Review Workbench",
  description:
    "Institutional IPO document ingestion, cited evidence inspection, deterministic Python Decimal policy checks, and versioned IC note automation for AU Small Finance Bank DCM.",
};

export default function HomePage() {
  return <ProductHomeClient />;
}
