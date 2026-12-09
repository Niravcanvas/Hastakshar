"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { CloudUpload, IndianRupee, Layers, Mic, User } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { cn } from "@/lib/utils";

const ARTISAN_TABS = [
  { href: "/talk", labelHi: "बोलें", labelEn: "Talk", icon: Mic },
  { href: "/pieces", labelHi: "टुकड़े", labelEn: "Pieces", icon: Layers },
  { href: "/sales", labelHi: "बिक्री", labelEn: "Sales", icon: IndianRupee },
  { href: "/profile", labelHi: "मैं", labelEn: "Profile", icon: User },
] as const;

const CHROMELESS_ROUTES = ["/talk/photos", "/talk/proposal"] as const;

function isChromelessRoute(pathname: string): boolean {
  return CHROMELESS_ROUTES.some(
    (route) => pathname === route || pathname.startsWith(`${route}/`)
  );
}

export function ArtisanChrome({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  if (isChromelessRoute(pathname)) {
    return <>{children}</>;
  }

  return (
    <div className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <header className="sticky top-0 z-20 bg-neutral-canvas border-b border-neutral-line pt-safe">
        <div className="w-full max-w-md mx-auto px-4 min-h-[60px] flex items-center justify-between gap-2">
          <Link
            href="/talk"
            className="inline-flex items-center gap-2 min-h-[48px] px-1 -ml-1 text-neutral-ink font-semibold text-lg tracking-tight shrink-0"
          >
            <BrandMark size={22} />
            <span>hastakshar</span>
          </Link>

          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-neutral-line bg-neutral-sunken text-[13px] text-neutral-muted">
            <CloudUpload size={16} strokeWidth={1.75} className="shrink-0" aria-hidden="true" />
            <span>Saved on phone · will send</span>
          </span>
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 w-full max-w-md mx-auto px-4 py-5 pb-28 text-lg outline-none"
      >
        {children}
      </main>

      <nav
        aria-label="Artisan"
        className="fixed inset-x-0 bottom-0 z-20 bg-neutral-canvas border-t border-neutral-line pb-safe"
      >
        <ul className="w-full max-w-md mx-auto grid grid-cols-4">
          {ARTISAN_TABS.map((tab) => {
            const active = pathname === tab.href || pathname.startsWith(`${tab.href}/`);
            const Icon = tab.icon;
            return (
              <li key={tab.href}>
                <Link
                  href={tab.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "flex flex-col items-center justify-center gap-0.5 min-h-[60px] px-2 py-1.5 font-medium transition-colors",
                    active
                      ? "text-neutral-ink border-t-2 border-neutral-ink -mt-px"
                      : "text-neutral-muted hover:text-neutral-ink"
                  )}
                >
                  <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
                  <span lang="hi" className="text-[13px] leading-snug">
                    {tab.labelHi}
                  </span>
                  <span className="text-[11px] font-normal text-neutral-muted leading-none">
                    {tab.labelEn}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </div>
  );
}
