"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Mic,
  Route,
  ScrollText,
  Settings,
  Store,
  Users,
} from "lucide-react";
import { cn } from "@/lib/utils";

const ADMIN_NAV_ITEMS = [
  { href: "/admin", label: "Overview", icon: LayoutDashboard, match: "exact" },
  { href: "/admin/approvals", label: "Approvals log", icon: ScrollText, match: "prefix" },
  { href: "/admin#agent-trace", label: "Agent trace", icon: Route, match: "never" },
  { href: "/admin/artisans", label: "Artisans", icon: Users, match: "prefix" },
  { href: "/admin/settings", label: "Settings", icon: Settings, match: "prefix" },
] as const;

const WORKSPACE_LINKS = [
  { href: "/talk", label: "Artisan voice app", icon: Mic },
  { href: "/shop", label: "Buyer storefront", icon: Store },
] as const;

export function AdminNav({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();

  return (
    <div className="flex flex-col gap-4">
      <nav aria-label="Admin" className="flex flex-col gap-1">
        {ADMIN_NAV_ITEMS.map((item) => {
          const active =
            item.match === "exact"
              ? pathname === item.href
              : item.match === "prefix"
                ? pathname === item.href || pathname.startsWith(`${item.href}/`)
                : false;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex items-center gap-2.5 px-3 py-2.5 min-h-[44px] rounded text-sm transition-colors",
                active
                  ? "bg-neutral-sunken text-neutral-ink font-medium"
                  : "text-neutral-body font-medium hover:text-neutral-ink hover:bg-neutral-surface"
              )}
            >
              <Icon size={18} strokeWidth={1.75} aria-hidden="true" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-neutral-line pt-3 flex flex-col gap-1">
        <div className="px-3 pb-1 text-[12px] font-medium text-neutral-muted">Switch view</div>
        {WORKSPACE_LINKS.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className="flex items-center gap-2.5 px-3 py-2 min-h-[44px] rounded text-sm font-medium text-neutral-muted hover:text-neutral-ink hover:bg-neutral-surface transition-colors"
            >
              <Icon size={18} strokeWidth={1.75} aria-hidden="true" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </div>
    </div>
  );
}
