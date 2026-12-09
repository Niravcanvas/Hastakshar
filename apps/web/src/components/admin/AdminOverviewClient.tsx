"use client";

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button, LinkButton } from "@/components/Button";
import {
  ApiError,
  getAdminAgentTrace,
  getAdminOverview,
  listAdminApprovals,
  type AdminAgentTraceEvent,
  type AdminApproval,
  type AdminOverview,
} from "@/lib/api";
import { hasSession, setUnauthorizedRedirectHandler, subscribeSession } from "@/lib/session";
import { AgentTracePanel } from "./AgentTracePanel";
import { ApprovalsTable } from "./ApprovalsTable";

export function AdminOverviewClient() {
  const router = useRouter();
  const hasToken = useSyncExternalStore(subscribeSession, hasSession, () => false);
  const [hideFixtures, setHideFixtures] = useState(false);

  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [overviewStatus, setOverviewStatus] = useState<
    "loading" | "ready" | "forbidden" | "unavailable" | "error"
  >("loading");
  const [overviewError, setOverviewError] = useState("");

  const [approvals, setApprovals] = useState<AdminApproval[]>([]);
  const [approvalsStatus, setApprovalsStatus] = useState<
    "loading" | "ready" | "unavailable" | "error"
  >("loading");
  const [approvalsError, setApprovalsError] = useState("");

  const [traceEvents, setTraceEvents] = useState<AdminAgentTraceEvent[]>([]);
  const [traceStatus, setTraceStatus] = useState<
    "loading" | "ready" | "unavailable" | "error"
  >("loading");
  const [traceError, setTraceError] = useState("");

  useEffect(() => {
    setUnauthorizedRedirectHandler((path) => {
      router.replace(`${path}?next=/admin`);
    });
    return () => {
      setUnauthorizedRedirectHandler(null);
    };
  }, [router]);

  const fetchAll = useCallback(async () => {
    const [ovRes, apRes, trRes] = await Promise.allSettled([
      getAdminOverview({ hide_fixtures: hideFixtures }),
      listAdminApprovals({ limit: 10 }),
      getAdminAgentTrace(),
    ]);

    if (ovRes.status === "fulfilled") {
      setOverview(ovRes.value);
      setOverviewStatus("ready");
    } else if (ovRes.reason instanceof ApiError) {
      if (ovRes.reason.status === 403) {
        setOverviewStatus("forbidden");
      } else if (ovRes.reason.isUnavailable || ovRes.reason.isNetworkError) {
        setOverviewStatus("unavailable");
      } else {
        setOverviewStatus("error");
        setOverviewError(ovRes.reason.message);
      }
    } else {
      setOverviewStatus("error");
      setOverviewError("Could not load admin overview.");
    }

    if (apRes.status === "fulfilled") {
      setApprovals(apRes.value.items);
      setApprovalsStatus("ready");
    } else if (apRes.reason instanceof ApiError) {
      if (apRes.reason.isUnavailable || apRes.reason.isNetworkError) {
        setApprovalsStatus("unavailable");
      } else {
        setApprovalsStatus("error");
        setApprovalsError(apRes.reason.message);
      }
    } else {
      setApprovalsStatus("error");
      setApprovalsError("Could not load approvals log.");
    }

    if (trRes.status === "fulfilled") {
      setTraceEvents(trRes.value.events);
      setTraceStatus("ready");
    } else if (trRes.reason instanceof ApiError) {
      if (trRes.reason.isUnavailable || trRes.reason.isNetworkError) {
        setTraceStatus("unavailable");
      } else {
        setTraceStatus("error");
        setTraceError(trRes.reason.message);
      }
    } else {
      setTraceStatus("error");
      setTraceError("Could not load agent trace.");
    }
  }, [hideFixtures]);

  const loadAll = useCallback(async () => {
    if (!hasToken) return;
    setOverviewStatus("loading");
    setApprovalsStatus("loading");
    setTraceStatus("loading");
    await fetchAll();
  }, [fetchAll, hasToken]);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchAll();
    });
    return () => {
      active = false;
    };
  }, [fetchAll, hasToken]);

  if (!hasToken) {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-6 space-y-4">
        <h2 className="text-lg font-semibold text-neutral-ink">Admin sign-in required</h2>
        <p className="text-sm text-neutral-body">
          Sign in with an allowlisted admin phone number to view overview metrics and approval logs.
        </p>
        <LinkButton href="/signin?next=/admin" variant="primary">
          Sign in
        </LinkButton>
      </div>
    );
  }

  if (overviewStatus === "forbidden") {
    return (
      <div className="border border-status-na/30 rounded bg-status-na-tint p-6 space-y-3 text-status-na">
        <h2 className="text-lg font-semibold">Admin access required</h2>
        <p className="text-sm">
          This account is not in the admin phone allowlist.
        </p>
        <LinkButton href="/signin?next=/admin" variant="secondary">
          Switch account
        </LinkButton>
      </div>
    );
  }

  const metricCards = overview
    ? [
        {
          value: `${overview.proposals_approved_before_execution} / ${overview.proposals_total}`,
          label: "Proposals approved before execution",
        },
        {
          value: String(overview.executions_without_matching_haan),
          label: "Actions executed without a matching haan",
        },
        {
          value: String(overview.below_floor_blocked),
          label: "Below-floor quotes blocked",
        },
        {
          value:
            overview.median_reply_ms !== null && overview.median_reply_ms !== undefined
              ? `${overview.median_reply_ms} ms`
              : "—",
          label: "Median time to reply",
        },
      ]
    : [];

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <label className="inline-flex items-center gap-2 text-sm text-neutral-body cursor-pointer">
          <input
            type="checkbox"
            checked={hideFixtures}
            onChange={(e) => setHideFixtures(e.target.checked)}
            className="w-4 h-4 rounded border-neutral-line-strong accent-neutral-ink"
          />
          <span>Hide development fixtures</span>
        </label>

        <Button variant="secondary" onClick={() => void loadAll()}>
          Refresh
        </Button>
      </div>

      <section aria-label="Guardrail and reply metrics">
        {overviewStatus === "loading" ? (
          <div className="border border-neutral-line rounded bg-neutral-surface p-6 text-sm text-neutral-muted" role="status">
            Loading overview metrics…
          </div>
        ) : overviewStatus === "unavailable" ? (
          <div className="border border-neutral-line rounded bg-neutral-surface p-6 text-sm text-neutral-muted">
            Admin overview is not available yet.
          </div>
        ) : overviewStatus === "error" ? (
          <div className="border border-status-na/30 rounded bg-status-na-tint p-6 text-sm text-status-na">
            {overviewError}
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-px bg-neutral-line border border-neutral-line rounded overflow-hidden">
            {metricCards.map((metric) => (
              <div key={metric.label} className="bg-neutral-canvas p-5 space-y-1.5">
                <div className="text-2xl sm:text-[28px] font-semibold text-neutral-ink tabular-nums leading-tight">
                  {metric.value}
                </div>
                <div className="text-[13px] text-neutral-muted leading-snug">{metric.label}</div>
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_400px] gap-6 items-start">
        <section aria-labelledby="approvals-section-heading" className="min-w-0 space-y-3">
          <div className="flex items-center justify-between gap-3">
            <h2 id="approvals-section-heading" className="text-base font-semibold text-neutral-ink">
              Approvals log
            </h2>
            <Link
              href="/admin/approvals"
              className="inline-flex items-center min-h-[44px] text-sm font-medium text-thread-indigo-ink hover:underline"
            >
              View full log
            </Link>
          </div>

          {approvalsStatus === "loading" ? (
            <div className="border border-neutral-line rounded bg-neutral-surface p-6 text-sm text-neutral-muted" role="status">
              Loading approvals…
            </div>
          ) : approvalsStatus === "unavailable" ? (
            <div className="border border-neutral-line rounded bg-neutral-surface p-6 text-sm text-neutral-muted">
              Approvals log is not available yet.
            </div>
          ) : approvalsStatus === "error" ? (
            <div className="border border-status-na/30 rounded bg-status-na-tint p-6 text-sm text-status-na">
              {approvalsError}
            </div>
          ) : (
            <ApprovalsTable rows={approvals} captionId="approvals-section-heading" />
          )}
        </section>

        <AgentTracePanel events={traceEvents} status={traceStatus} errorMessage={traceError} />
      </div>
    </div>
  );
}
