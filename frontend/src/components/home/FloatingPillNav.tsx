"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "motion/react";
import { ArrowUpRight, Menu, X } from "lucide-react";

const NAV_LINKS = [
  { id: "cascade", label: "Cascade", href: "#cascade" },
  { id: "architecture", label: "Architecture", href: "#architecture" },
  { id: "workbench-preview", label: "Workbench", href: "#workbench-preview" },
  { id: "benchmarks", label: "Benchmarks", href: "#benchmarks" },
];

export default function FloatingPillNav() {
  const [activeSection, setActiveSection] = useState<string>("");
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const sections = NAV_LINKS.map((item) => document.getElementById(item.id)).filter(
      (el): el is HTMLElement => Boolean(el)
    );
    if (sections.length === 0) return;

    const hero = document.querySelector<HTMLElement>('section[aria-labelledby="hero-heading"]');

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
        if (visible[0]?.target === hero) {
          setActiveSection("");
          return;
        }
        if (visible[0]?.target?.id) {
          setActiveSection(visible[0].target.id);
        } else if (window.scrollY < 260) {
          setActiveSection("");
        }
      },
      {
        rootMargin: "-22% 0px -55% 0px",
        threshold: [0.05, 0.2, 0.5],
      }
    );

    if (hero) observer.observe(hero);
    sections.forEach((sec) => observer.observe(sec));
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMenuOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [menuOpen]);

  return (
    <motion.header
      initial={{ y: -16, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ type: "spring", stiffness: 240, damping: 28 }}
      className="fixed inset-x-0 top-3.5 z-50 px-3 sm:px-5"
    >
      <div className="relative mx-auto max-w-4xl">
        <nav
          aria-label="Primary navigation"
          className="auric-glass-pill flex items-center justify-between gap-2 rounded-full px-2.5 py-1.5 sm:gap-4 sm:px-3"
        >
          <Link
            href="/"
            className="auric-press flex shrink-0 items-center gap-2.5 rounded-full py-1 pl-1 pr-2 text-white hover:opacity-90"
          >
            <span
              aria-hidden="true"
              className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-amber-300/35 bg-gradient-to-br from-[#3B185F] to-[#C2531A] font-serif-display text-sm font-bold text-white"
            >
              A
            </span>
            <span
              translate="no"
              className="font-serif-display text-[15px] font-semibold tracking-[0.06em] text-white"
            >
              AURIC
            </span>
          </Link>

          <div className="hidden items-center gap-1 md:flex">
            {NAV_LINKS.map((item) => {
              const isActive = activeSection === item.id;
              return (
                <a
                  key={item.id}
                  href={item.href}
                  aria-current={isActive ? "location" : undefined}
                  className={`relative rounded-full px-3.5 py-1.5 text-xs font-medium transition-colors duration-150 ${
                    isActive ? "text-white" : "text-white/70 hover:text-white"
                  }`}
                >
                  {isActive ? (
                    <motion.span
                      layoutId="navActivePill"
                      transition={{ type: "spring", stiffness: 360, damping: 32 }}
                      className="auric-glass-inset absolute inset-0 rounded-full bg-white/[0.12]"
                    />
                  ) : null}
                  <span className="relative z-10">{item.label}</span>
                </a>
              );
            })}
          </div>

          <div className="flex shrink-0 items-center gap-1.5">
            <Link
              href="/workbench"
              className="auric-press hidden min-h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full bg-[#F7F6F2] px-4 py-1.5 text-xs font-semibold text-[#0B0712] hover:bg-[#F2B58F] md:inline-flex"
            >
              <span>Open Workbench</span>
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>

            <Link
              href="/workbench"
              className="auric-press inline-flex min-h-11 shrink-0 items-center gap-1 whitespace-nowrap rounded-full bg-[#F7F6F2] px-3.5 text-xs font-semibold text-[#0B0712] hover:bg-[#F2B58F] md:hidden"
            >
              <span>Workbench</span>
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>

            <button
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
              aria-expanded={menuOpen}
              aria-controls="mobile-nav-sheet"
              className="auric-press auric-glass-btn-dark inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-white hover:bg-white/[0.14] md:hidden"
            >
              {menuOpen ? (
                <X className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Menu className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>
        </nav>

        <AnimatePresence>
          {menuOpen ? (
            <motion.div
              id="mobile-nav-sheet"
              role="region"
              aria-label="Mobile navigation menu"
              initial={{ opacity: 0, scale: 0.96, y: -6 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.97, y: -4 }}
              transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
              style={{ transformOrigin: "top right", overscrollBehavior: "contain" }}
              className="auric-glass-sheet mt-2 overflow-hidden rounded-2xl p-2 md:hidden"
            >
              <div className="flex flex-col">
                {NAV_LINKS.map((item) => {
                  const isActive = activeSection === item.id;
                  return (
                    <a
                      key={item.id}
                      href={item.href}
                      onClick={() => setMenuOpen(false)}
                      className={`auric-press flex min-h-11 items-center justify-between rounded-xl px-4 text-sm font-medium ${
                        isActive
                          ? "bg-white/[0.1] text-white"
                          : "text-white/78 hover:bg-white/[0.06] hover:text-white"
                      }`}
                    >
                      <span>{item.label}</span>
                      {isActive ? (
                        <span className="h-1.5 w-1.5 rounded-full bg-[#F2B58F]" aria-hidden="true" />
                      ) : null}
                    </a>
                  );
                })}
                <div className="mt-1.5 border-t border-white/10 pt-1.5">
                  <Link
                    href="/workbench"
                    onClick={() => setMenuOpen(false)}
                    className="auric-press flex min-h-11 items-center justify-between rounded-xl bg-[#F7F6F2] px-4 text-sm font-semibold text-[#0B0712] hover:bg-[#F2B58F]"
                  >
                    <span>Open Workbench</span>
                    <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </div>
              </div>
            </motion.div>
          ) : null}
        </AnimatePresence>
      </div>
    </motion.header>
  );
}
