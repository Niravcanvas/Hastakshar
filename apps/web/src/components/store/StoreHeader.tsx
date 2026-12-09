"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { LinkButton } from "@/components/Button";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/shop", label: "Shop", matchPrefix: "/shop" },
  { href: "/#how", label: "How it works", matchPrefix: null },
  { href: "/verify", label: "How it is verified", matchPrefix: "/verify" },
] as const;

export function StoreHeader() {
  const pathname = usePathname();
  const [openForPath, setOpenForPath] = useState<string | null>(null);
  const mobileMenuOpen = openForPath === pathname;

  useEffect(() => {
    if (!mobileMenuOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpenForPath(null);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileMenuOpen]);

  return (
    <header className="sticky top-0 z-30 bg-neutral-canvas border-b border-neutral-line pt-safe">
      <div className="max-w-[1200px] mx-auto px-5 lg:px-8 min-h-[64px] flex items-center justify-between gap-4">
        <div className="flex items-center gap-8 min-w-0">
          <Link
            href="/"
            className="inline-flex items-center gap-2 min-h-[48px] text-neutral-ink font-semibold text-lg tracking-tight shrink-0"
          >
            <BrandMark size={22} />
            <span>hastakshar</span>
          </Link>

          <nav aria-label="Primary" className="hidden md:flex items-center gap-6">
            {NAV_ITEMS.map((item) => {
              const active =
                item.matchPrefix !== null &&
                (pathname === item.matchPrefix || pathname.startsWith(`${item.matchPrefix}/`));
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "inline-flex items-center min-h-[44px] text-sm font-medium transition-colors whitespace-nowrap",
                    active
                      ? "text-neutral-ink underline underline-offset-4 decoration-neutral-ink"
                      : "text-neutral-body hover:text-neutral-ink"
                  )}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="hidden md:flex items-center">
          <LinkButton
            href="/signin"
            variant="secondary"
            className="min-h-[44px] px-4 py-2 text-sm"
          >
            Sign in to sell
          </LinkButton>
        </div>

        <button
          type="button"
          onClick={() => setOpenForPath((prev) => (prev === pathname ? null : pathname))}
          aria-expanded={mobileMenuOpen}
          aria-controls="mobile-site-menu"
          aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
          className="md:hidden inline-flex items-center justify-center min-h-[48px] min-w-[48px] rounded text-neutral-ink hover:bg-neutral-surface"
        >
          {mobileMenuOpen ? (
            <X size={22} strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <Menu size={22} strokeWidth={1.75} aria-hidden="true" />
          )}
        </button>
      </div>

      {mobileMenuOpen && (
        <nav
          id="mobile-site-menu"
          aria-label="Mobile navigation"
          className="md:hidden border-t border-neutral-line bg-neutral-canvas px-5 py-4 space-y-2"
        >
          {NAV_ITEMS.map((item) => {
            const active =
              item.matchPrefix !== null &&
              (pathname === item.matchPrefix || pathname.startsWith(`${item.matchPrefix}/`));
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setOpenForPath(null)}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center min-h-[48px] px-2 text-base font-medium rounded",
                  active
                    ? "text-neutral-ink underline underline-offset-4"
                    : "text-neutral-body hover:text-neutral-ink hover:bg-neutral-surface"
                )}
              >
                {item.label}
              </Link>
            );
          })}
          <div className="pt-2">
            <LinkButton
              href="/signin"
              variant="secondary"
              fullWidth
              onClick={() => setOpenForPath(null)}
            >
              Sign in to sell
            </LinkButton>
          </div>
        </nav>
      )}
    </header>
  );
}
