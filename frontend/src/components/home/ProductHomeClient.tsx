"use client";

import { MotionConfig } from "motion/react";
import FloatingPillNav from "@/components/home/FloatingPillNav";
import ObsidianHeroStage from "@/components/home/ObsidianHeroStage";
import InteractiveCascadeStudio from "@/components/home/InteractiveCascadeStudio";
import AsymmetricBentoShowcase from "@/components/home/AsymmetricBentoShowcase";
import FramedWorkbenchGallery from "@/components/home/FramedWorkbenchGallery";
import SculpturalProofBand from "@/components/home/SculpturalProofBand";
import EditorialClosingFooter from "@/components/home/EditorialClosingFooter";

export default function ProductHomeClient() {
  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen overflow-x-clip bg-[#0D0816] text-[#15121C]">
        <FloatingPillNav />
        <main>
          <ObsidianHeroStage />
          <InteractiveCascadeStudio />
          <AsymmetricBentoShowcase />
          <FramedWorkbenchGallery />
          <SculpturalProofBand />
        </main>
        <EditorialClosingFooter />
      </div>
    </MotionConfig>
  );
}
