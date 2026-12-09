"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

const LEGAL_LINKS = [
  { href: "/privacy", label: "Privacy policy" },
  { href: "/security", label: "Security" },
  { href: "/terms", label: "Terms of service" },
  { href: "/cookies", label: "Cookie settings" },
] as const;

export function LegalLayout({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  return (
    <div className="max-w-[1200px] mx-auto px-5 lg:px-8 py-12 lg:py-20">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-start">
        <aside className="lg:col-span-3 lg:sticky lg:top-24">
          <nav aria-label="Legal pages" className="flex flex-wrap lg:flex-col gap-x-6 gap-y-1">
            {LEGAL_LINKS.map((item) => {
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "inline-flex items-center min-h-[44px] text-sm transition-colors",
                    active
                      ? "font-medium text-neutral-ink underline underline-offset-4 decoration-neutral-ink"
                      : "text-neutral-muted hover:text-neutral-ink"
                  )}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </aside>

        <div className="lg:col-span-9 max-w-[680px] space-y-8">{children}</div>
      </div>
    </div>
  );
}
