"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { HardDrive, IndianRupee, Layers, Mic, User } from "lucide-react";
import { cn } from "@/lib/utils";
import { BrandMark } from "./BrandMark";

const ARTISAN_NAV = [
  { href: "/talk", label: "Talk", icon: Mic },
  { href: "/pieces", label: "Pieces", icon: Layers },
  { href: "/sales", label: "Sales", icon: IndianRupee },
  { href: "/profile", label: "Profile", icon: User },
] as const;

export function ArtisanShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  return (
    <div className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <header className="sticky top-0 z-20 bg-neutral-canvas border-b border-neutral-line pt-safe">
        <div className="max-w-md mx-auto px-4 min-h-[60px] flex items-center justify-between gap-3">
          <Link
            href="/talk"
            className="inline-flex items-center gap-2.5 min-h-[48px] px-1 -ml-1 text-neutral-ink font-semibold text-lg tracking-tight"
          >
            <BrandMark size={22} />
            <span>hastakshar</span>
          </Link>

          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
            <HardDrive size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Saved on phone · will send</span>
          </span>
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 w-full max-w-md mx-auto px-4 py-6 pb-28 text-lg outline-none"
      >
        {children}
      </main>

      <nav
        aria-label="Artisan"
        className="fixed inset-x-0 bottom-0 z-20 bg-neutral-canvas border-t border-neutral-line pb-safe"
      >
        <ul className="max-w-md mx-auto grid grid-cols-4">
          {ARTISAN_NAV.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            const Icon = item.icon;
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "flex flex-col items-center justify-center gap-1 min-h-[56px] px-2 py-2 text-[13px] font-medium transition-colors",
                    active
                      ? "text-neutral-ink border-t-2 border-neutral-ink -mt-px"
                      : "text-neutral-muted hover:text-neutral-ink"
                  )}
                >
                  <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
                  <span>{item.label}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </div>
  );
}
