"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BarChart3, Mic, ShieldCheck, Store } from "lucide-react";
import { cn } from "@/lib/utils";

const ADMIN_ITEMS = [
  { href: "/admin", label: "Impact overview", icon: BarChart3, exact: true },
  { href: "/admin/approvals", label: "Approvals log", icon: ShieldCheck, exact: false },
] as const;

const SWITCH_ITEMS = [
  { href: "/talk", label: "Artisan voice app", icon: Mic },
  { href: "/shop", label: "Buyer storefront", icon: Store },
] as const;

export function AdminSidebar({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();

  return (
    <nav aria-label="Admin" className="flex flex-col gap-1">
      {ADMIN_ITEMS.map((item) => {
        const active = item.exact
          ? pathname === item.href
          : pathname === item.href || pathname.startsWith(`${item.href}/`);
        const Icon = item.icon;
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex items-center gap-2.5 px-3 py-2.5 min-h-[48px] rounded text-sm font-medium transition-colors",
              active
                ? "bg-neutral-ink text-neutral-canvas"
                : "text-neutral-body hover:text-neutral-ink hover:bg-neutral-surface"
            )}
          >
            <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
            <span>{item.label}</span>
          </Link>
        );
      })}

      <div className="my-3 border-t border-neutral-line" role="separator" />

      {SWITCH_ITEMS.map((item) => {
        const Icon = item.icon;
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            className="flex items-center gap-2.5 px-3 py-2.5 min-h-[48px] rounded text-sm font-medium text-neutral-muted hover:text-neutral-ink hover:bg-neutral-surface transition-colors"
          >
            <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
            <span>{item.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}
