"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Box, CloudUpload, IndianRupee, Mic, User, WifiOff } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { formatNewOrderNotice } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const CHROMELESS_ROUTES = ["/talk/photos", "/talk/proposal"] as const;

const SUBPAGE_PREFIXES = [
  "/talk/queue",
  "/profile/work",
  "/profile/language",
  "/profile/privacy",
  "/profile/help",
  "/profile/cards",
  "/sales/orders/",
  "/sales/requests/",
] as const;

function isChromelessRoute(pathname: string): boolean {
  return CHROMELESS_ROUTES.some(
    (route) => pathname === route || pathname.startsWith(`${route}/`)
  );
}

function isCustomHeaderSubpage(pathname: string): boolean {
  if (SUBPAGE_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(prefix))) {
    return true;
  }
  return /^\/pieces\/[^/]+\/(story|photos)(\/|$)/.test(pathname);
}

export function ArtisanChrome({ children }: { children: ReactNode }) {
  const pathname = usePathname() ?? "";
  const { strings, htmlLang, queueCount, pendingOrdersCount, online } = useArtisanSession();

  const tabs = [
    { href: "/talk", label: strings.tabTalk, icon: Mic, badge: 0 },
    { href: "/pieces", label: strings.tabPieces, icon: Box, badge: 0 },
    { href: "/sales", label: strings.tabSales, icon: IndianRupee, badge: pendingOrdersCount },
    { href: "/profile", label: strings.tabProfile, icon: User, badge: 0 },
  ] as const;

  if (isChromelessRoute(pathname)) {
    return <div lang={htmlLang}>{children}</div>;
  }

  const hideTopBrandHeader = isCustomHeaderSubpage(pathname);

  return (
    <div lang={htmlLang} className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        {strings.skipToContent}
      </a>

      {!hideTopBrandHeader ? (
        <header className="sticky top-0 z-20 bg-neutral-canvas border-b border-neutral-line pt-safe">
          <div className="w-full max-w-md sm:max-w-lg mx-auto px-4 min-h-[56px] flex items-center justify-between gap-2">
            <Link
              href="/talk"
              className="inline-flex items-center gap-2 min-h-[48px] px-1 -ml-1 text-neutral-ink font-semibold text-lg tracking-tight shrink-0"
            >
              <BrandMark size={22} />
              <span>hastakshar</span>
            </Link>

            {queueCount > 0 ? (
              <Link
                href="/talk/queue"
                className="inline-flex items-center gap-1.5 min-h-[36px] px-2.5 py-1 rounded border border-neutral-line-strong bg-neutral-canvas text-[13px] font-medium text-neutral-ink tabular-nums hover:border-neutral-ink"
              >
                <CloudUpload size={16} strokeWidth={1.75} className="shrink-0" aria-hidden="true" />
                <span>
                  {strings.savedOnPhone} ({queueCount})
                </span>
              </Link>
            ) : !online ? (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-neutral-line bg-neutral-sunken text-[13px] text-neutral-muted">
                <WifiOff size={16} strokeWidth={1.75} className="shrink-0" aria-hidden="true" />
                <span>{strings.offlineMode}</span>
              </span>
            ) : null}
          </div>
        </header>
      ) : null}

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 w-full max-w-md sm:max-w-lg mx-auto px-4 py-5 pb-28 text-lg outline-none"
      >
        {children}
      </main>

      <nav
        aria-label="Artisan"
        className="fixed inset-x-0 bottom-0 z-20 bg-neutral-canvas border-t border-neutral-line pb-safe"
      >
        <ul className="w-full max-w-md sm:max-w-lg mx-auto grid grid-cols-4">
          {tabs.map((tab) => {
            const active = pathname === tab.href || pathname.startsWith(`${tab.href}/`);
            const Icon = tab.icon;
            return (
              <li key={tab.href}>
                <Link
                  href={tab.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "flex flex-col items-center justify-center gap-1 min-h-[60px] px-2 py-2 font-medium transition-colors",
                    active
                      ? "text-neutral-ink border-t-2 border-neutral-ink -mt-px"
                      : "text-neutral-muted hover:text-neutral-ink"
                  )}
                >
                  <span className="relative inline-flex">
                    <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
                    {tab.badge > 0 ? (
                      <span
                        aria-hidden="true"
                        className="absolute -top-1.5 -right-2.5 min-w-[18px] h-[18px] px-1 rounded-full bg-neutral-ink text-neutral-canvas text-[11px] font-semibold leading-[18px] text-center tabular-nums"
                      >
                        {tab.badge > 99 ? "99+" : tab.badge}
                      </span>
                    ) : null}
                  </span>
                  <span className="text-[13px] leading-snug">{tab.label}</span>
                  {tab.badge > 0 ? (
                    <span className="visually-hidden">
                      {" "}
                      ({formatNewOrderNotice(strings, tab.badge)})
                    </span>
                  ) : null}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </div>
  );
}
