"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Box,
  CheckCircle2,
  GitBranch,
  Handshake,
  IndianRupee,
  LayoutDashboard,
  QrCode,
  Scale,
  ScrollText,
  Settings,
  ShieldCheck,
  Truck,
  Users,
  type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  match: "exact" | "prefix";
}

interface NavGroup {
  heading?: string;
  items: NavItem[];
}

const ADMIN_NAV_GROUPS: NavGroup[] = [
  {
    items: [{ href: "/admin", label: "Dashboard", icon: LayoutDashboard, match: "exact" }],
  },
  {
    heading: "Makers",
    items: [{ href: "/admin/artisans", label: "Artisans", icon: Users, match: "prefix" }],
  },
  {
    heading: "Catalogue",
    items: [
      { href: "/admin/pieces", label: "Pieces", icon: Box, match: "prefix" },
      { href: "/admin/truth-lock", label: "Truth-Lock", icon: ShieldCheck, match: "prefix" },
      { href: "/admin/provenance", label: "Provenance", icon: QrCode, match: "prefix" },
    ],
  },
  {
    heading: "Commerce",
    items: [
      { href: "/admin/orders", label: "Orders", icon: Truck, match: "prefix" },
      { href: "/admin/inquiries", label: "Bulk requests", icon: Handshake, match: "prefix" },
    ],
  },
  {
    heading: "Pricing",
    items: [
      { href: "/admin/comparables", label: "Comparables", icon: Scale, match: "prefix" },
      { href: "/admin/wages", label: "Wage table", icon: IndianRupee, match: "prefix" },
    ],
  },
  {
    heading: "Audit",
    items: [
      { href: "/admin/approvals", label: "Approvals log", icon: ScrollText, match: "prefix" },
      { href: "/admin/agent-trace", label: "Agent trace", icon: GitBranch, match: "prefix" },
    ],
  },
  {
    heading: "System",
    items: [
      { href: "/admin/health", label: "Health", icon: CheckCircle2, match: "prefix" },
      { href: "/admin/settings", label: "Settings", icon: Settings, match: "prefix" },
    ],
  },
];

export function AdminNav({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();

  return (
    <nav aria-label="Admin" className="flex flex-col gap-3">
      {ADMIN_NAV_GROUPS.map((group, idx) => (
        <div key={group.heading ?? `group-${idx}`} className="flex flex-col gap-0.5">
          {group.heading ? (
            <div className="px-3 pt-2 pb-1 text-[12px] font-medium text-neutral-muted">
              {group.heading}
            </div>
          ) : null}
          {group.items.map((item) => {
            const active =
              item.match === "exact"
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
                  "flex items-center gap-2.5 px-3 py-2 min-h-[40px] lg:min-h-[38px] rounded text-sm transition-colors",
                  active
                    ? "bg-neutral-sunken text-neutral-ink font-medium"
                    : "text-neutral-body font-normal hover:text-neutral-ink hover:bg-neutral-canvas"
                )}
              >
                <Icon size={17} strokeWidth={1.75} aria-hidden="true" className="shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );
}
