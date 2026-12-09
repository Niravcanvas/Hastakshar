"use client";

import { useState } from "react";
import type { ApprovalStatus } from "@/components/StatusPill";
import { cn } from "@/lib/utils";
import { ApprovalsTable } from "./ApprovalsTable";
import { ADMIN_APPROVALS } from "./demoAdminData";

type FilterOption = "all" | ApprovalStatus;

const FILTERS: { id: FilterOption; label: string }[] = [
  { id: "all", label: "All" },
  { id: "haan", label: "Haan" },
  { id: "na", label: "Na" },
  { id: "waiting", label: "Waiting" },
];

export function ApprovalsLogClient() {
  const [filter, setFilter] = useState<FilterOption>("all");

  const rows =
    filter === "all"
      ? ADMIN_APPROVALS
      : ADMIN_APPROVALS.filter((row) => row.decision === filter);

  return (
    <div className="space-y-4">
      <div role="group" aria-label="Filter approvals by decision" className="flex flex-wrap gap-2">
        {FILTERS.map((opt) => {
          const active = filter === opt.id;
          return (
            <button
              key={opt.id}
              type="button"
              aria-pressed={active}
              onClick={() => setFilter(opt.id)}
              className={cn(
                "inline-flex items-center min-h-[44px] px-3.5 py-1.5 rounded border text-sm font-medium transition-colors",
                active
                  ? "border-neutral-ink bg-neutral-sunken text-neutral-ink"
                  : "border-neutral-line-strong bg-neutral-canvas text-neutral-body hover:border-neutral-ink hover:text-neutral-ink"
              )}
            >
              {opt.label}
            </button>
          );
        })}
      </div>

      <ApprovalsTable rows={rows} showExtraDetails />
    </div>
  );
}
