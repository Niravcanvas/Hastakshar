"use client";

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import { Button, LinkButton } from "@/components/Button";
import type { ApprovalStatus } from "@/components/StatusPill";
import { ApiError, listAdminApprovals, type AdminApproval } from "@/lib/api";
import { hasSession, setUnauthorizedRedirectHandler, subscribeSession } from "@/lib/session";
import { cn } from "@/lib/utils";
import { ApprovalsTable, mapApprovalDecision } from "./ApprovalsTable";

type FilterOption = "all" | ApprovalStatus;

const FILTERS: { id: FilterOption; label: string }[] = [
  { id: "all", label: "All" },
  { id: "haan", label: "Haan" },
  { id: "na", label: "Na" },
  { id: "waiting", label: "Unclear / Waiting" },
];

export function ApprovalsLogClient() {
  const router = useRouter();
  const hasToken = useSyncExternalStore(subscribeSession, hasSession, () => false);
  const [filter, setFilter] = useState<FilterOption>("all");
  const [items, setItems] = useState<AdminApproval[]>([]);
  const [status, setStatus] = useState<
    "loading" | "ready" | "forbidden" | "unavailable" | "error"
  >("loading");
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    setUnauthorizedRedirectHandler((path) => {
      router.replace(`${path}?next=/admin/approvals`);
    });
    return () => {
      setUnauthorizedRedirectHandler(null);
    };
  }, [router]);

  const fetchApprovals = useCallback(async () => {
    try {
      const res = await listAdminApprovals({ limit: 100 });
      setItems(res.items);
      setStatus("ready");
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 403) {
          setStatus("forbidden");
        } else if (err.isUnavailable || err.isNetworkError) {
          setStatus("unavailable");
        } else {
          setStatus("error");
          setErrorMsg(err.message);
        }
      } else {
        setStatus("error");
        setErrorMsg("Could not load approvals log.");
      }
    }
  }, []);

  const loadApprovals = useCallback(async () => {
    if (!hasToken) return;
    setStatus("loading");
    await fetchApprovals();
  }, [fetchApprovals, hasToken]);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchApprovals();
    });
    return () => {
      active = false;
    };
  }, [fetchApprovals, hasToken]);

  if (!hasToken) {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-6 space-y-4">
        <p className="text-sm text-neutral-body">
          Sign in with an admin phone number to view approval records.
        </p>
        <LinkButton href="/signin?next=/admin/approvals" variant="primary">
          Sign in
        </LinkButton>
      </div>
    );
  }

  if (status === "forbidden") {
    return (
      <div className="border border-status-na/30 rounded bg-status-na-tint p-6 text-sm text-status-na">
        Admin access required.
      </div>
    );
  }

  if (status === "loading") {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-6 text-sm text-neutral-muted" role="status">
        Loading approvals log…
      </div>
    );
  }

  if (status === "unavailable") {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-6 space-y-3">
        <p className="text-sm font-medium text-neutral-ink">Approvals log is not available yet.</p>
        <Button variant="secondary" onClick={() => void loadApprovals()}>
          Retry
        </Button>
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="border border-status-na/30 rounded bg-status-na-tint p-6 space-y-3 text-status-na">
        <p className="text-sm font-medium">{errorMsg}</p>
        <Button variant="secondary" onClick={() => void loadApprovals()}>
          Retry
        </Button>
      </div>
    );
  }

  const rows =
    filter === "all"
      ? items
      : items.filter((row) => mapApprovalDecision(row.decision) === filter);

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
