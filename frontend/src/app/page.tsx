import type { Metadata } from "next";
import HomeMotionProvider from "@/components/home/HomeMotionProvider";
import FloatingPillNav from "@/components/home/FloatingPillNav";
import ObsidianHeroStage from "@/components/home/ObsidianHeroStage";
import InteractiveCascadeStudio from "@/components/home/InteractiveCascadeStudio";
import AsymmetricBentoShowcase from "@/components/home/AsymmetricBentoShowcase";
import FramedWorkbenchGallery from "@/components/home/FramedWorkbenchGallery";
import SculpturalProofBand from "@/components/home/SculpturalProofBand";
import EditorialClosingFooter from "@/components/home/EditorialClosingFooter";

export const metadata: Metadata = {
  title: "AURIC · Auditable IPO Committee Review Workbench",
  description:
    "Institutional IPO document ingestion, cited evidence inspection, deterministic Python Decimal policy checks, and versioned IC note automation for AU Small Finance Bank DCM.",
};

export default function HomePage() {
  return (
    <HomeMotionProvider>
      <div className="min-h-screen overflow-x-clip bg-[#0B0712] text-[#15121C]">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[100] focus:rounded-full focus:bg-[#F7F6F2] focus:px-4 focus:py-2 focus:text-xs focus:font-semibold focus:text-[#0B0712] focus:shadow-lg"
        >
          Skip to main content
        </a>
        <FloatingPillNav />
        <main id="main-content">
          <ObsidianHeroStage />
          <InteractiveCascadeStudio />
          <AsymmetricBentoShowcase />
          <FramedWorkbenchGallery />
          <SculpturalProofBand />
        </main>
        <EditorialClosingFooter />
      </div>
    </HomeMotionProvider>
  );
}
