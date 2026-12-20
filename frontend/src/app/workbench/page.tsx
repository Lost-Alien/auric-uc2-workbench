import type { Metadata } from "next";
import HomeMotionProvider from "@/components/home/HomeMotionProvider";
import WorkbenchClient from "@/components/WorkbenchClient";

export const metadata: Metadata = {
  title: "Live Workbench · AURIC",
  description:
    "Interactive IPO Committee Review Workbench for AU Small Finance Bank DCM (AUreka 2026 Track UC2).",
};

export default function WorkbenchPage() {
  return (
    <HomeMotionProvider>
      <WorkbenchClient />
    </HomeMotionProvider>
  );
}
