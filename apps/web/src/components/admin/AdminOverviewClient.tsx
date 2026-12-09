"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  getAdminAgentTrace,
  getAdminDashboardOverview,
  listAdminApprovals,
  type AdminAgentTraceEvent,
  type AdminApproval,
  type AdminDashboardOverview,
} from "@/lib/api/admin";
import {
  AdminBarList,
  AdminKeyValueList,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";
import { AgentTracePanel } from "./AgentTracePanel";
import { ApprovalsTable } from "./ApprovalsTable";

function formatReplyTime(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return "—";
  if (ms >= 1000) return `${(ms / 1000).toFixed(1)} s`;
  return `${ms} ms`;
}

export function AdminOverviewClient() {
  const hasToken = useAdminAuthRedirect("/admin");

  const [overview, setOverview] = useState<AdminDashboardOverview | null>(null);
  const [overviewStatus, setOverviewStatus] = useState<AdminLoadStatus>("loading");
  const [overviewError, setOverviewError] = useState("");

  const [approvals, setApprovals] = useState<AdminApproval[]>([]);
  const [approvalsStatus, setApprovalsStatus] = useState<AdminLoadStatus>("loading");
  const [approvalsError, setApprovalsError] = useState("");

  const [traceEvents, setTraceEvents] = useState<AdminAgentTraceEvent[]>([]);
  const [traceStatus, setTraceStatus] = useState<AdminLoadStatus>("loading");
  const [traceError, setTraceError] = useState("");

  const fetchAll = useCallback(async () => {
    const [ovRes, apRes, trRes] = await Promise.allSettled([
      getAdminDashboardOverview(),
      listAdminApprovals({ limit: 10 }),
      getAdminAgentTrace(),
    ]);

    if (ovRes.status === "fulfilled") {
      setOverview(ovRes.value);
      setOverviewStatus("ready");
    } else {
      const classified = classifyAdminError(ovRes.reason, "Could not load dashboard.");
      setOverviewStatus(classified.status);
      setOverviewError(classified.message);
    }

    if (apRes.status === "fulfilled") {
      setApprovals(apRes.value.items);
      setApprovalsStatus("ready");
    } else {
      const classified = classifyAdminError(apRes.reason, "Could not load approvals log.");
      setApprovalsStatus(classified.status);
      setApprovalsError(classified.message);
    }

    if (trRes.status === "fulfilled") {
      setTraceEvents(trRes.value.events);
      setTraceStatus("ready");
    } else {
      const classified = classifyAdminError(trRes.reason, "Could not load agent trace.");
      setTraceStatus(classified.status);
      setTraceError(classified.message);
    }
  }, []);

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

  const metricCards = overview
    ? [
        {
          value: `${overview.proposals_approved_before_execution} / ${overview.proposals_total}`,
          label: "Approved before execution",
        },
        {
          value: String(overview.executions_without_matching_haan),
          label: "Actions without a matching haan",
        },
        {
          value: String(overview.below_floor_blocked),
          label: "Below-floor quotes blocked",
        },
        {
          value:
            overview.truth_lock_held !== undefined ? String(overview.truth_lock_held) : "—",
          label: "Listings held by Truth-Lock",
        },
        {
          value: formatReplyTime(overview.median_reply_ms),
          label: "Median time to reply",
        },
      ]
    : [];

  return (
    <AdminStateGate
      hasToken={hasToken}
      nextPath="/admin"
      status={overviewStatus}
      errorMessage={overviewError}
      unavailableMessage="Admin overview is not available yet."
      loadingMessage="Loading dashboard…"
      forbiddenTitle="Admin access required"
      forbiddenDetail="This account is not in the admin phone allowlist."
      onRetry={() => {
        setOverviewStatus("loading");
        void fetchAll();
      }}
    >
      <div className="space-y-8">
        <section aria-label="Guardrail and reply metrics">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {metricCards.map((metric) => (
              <div
                key={metric.label}
                className="border border-neutral-line rounded bg-neutral-canvas p-5 space-y-1.5"
              >
                <div className="text-2xl font-semibold text-neutral-ink tabular-nums leading-tight">
                  {metric.value}
                </div>
                <div className="text-[13px] text-neutral-muted leading-snug">{metric.label}</div>
              </div>
            ))}
          </div>
        </section>

        <div className="grid grid-cols-1 xl:grid-cols-2 gap-8 items-start">
          <div className="space-y-8 min-w-0">
            <section aria-labelledby="pieces-by-stage-heading" className="space-y-3">
              <h2 id="pieces-by-stage-heading" className="text-base font-semibold text-neutral-ink">
                Pieces by stage
              </h2>
              {overview?.stages && overview.stages.length > 0 ? (
                <AdminBarList
                  items={overview.stages.map((s) => ({
                    label: s.label || s.stage,
                    value: s.count,
                    valueLabel: String(s.count),
                  }))}
                />
              ) : (
                <p className="text-sm text-neutral-muted">Stage counts are not available yet.</p>
              )}
            </section>

            <section aria-labelledby="waiting-answers-heading" className="space-y-3">
              <div className="flex items-center justify-between gap-3">
                <h2
                  id="waiting-answers-heading"
                  className="text-base font-semibold text-neutral-ink"
                >
                  Waiting for a maker&apos;s answer
                </h2>
                <Link
                  href="/admin/approvals"
                  className="text-sm font-medium text-thread-indigo-ink hover:underline"
                >
                  Approvals log
                </Link>
              </div>

              {overview?.waiting_answers && overview.waiting_answers.length > 0 ? (
                <div className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto">
                  <table className="w-full text-left border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-neutral-line text-[13px] text-neutral-muted">
                        <th scope="col" className="py-2.5 px-4 font-medium">
                          Maker
                        </th>
                        <th scope="col" className="py-2.5 px-4 font-medium">
                          What was read out
                        </th>
                        <th scope="col" className="py-2.5 px-4 font-medium text-right">
                          Waiting
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-line">
                      {overview.waiting_answers.map((row, idx) => (
                        <tr key={row.id ?? idx} className="hover:bg-neutral-surface">
                          <th scope="row" className="py-2.5 px-4 font-medium text-neutral-ink">
                            {row.artisan_name || row.artisan_id || "—"}
                          </th>
                          <td className="py-2.5 px-4 text-neutral-body">{row.summary}</td>
                          <td className="py-2.5 px-4 text-right text-neutral-muted tabular-nums">
                            {row.waiting_label || "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : approvalsStatus === "loading" ? (
                <p className="text-sm text-neutral-muted" role="status">
                  Loading approvals…
                </p>
              ) : approvalsStatus === "unavailable" ? (
                <p className="text-sm text-neutral-muted">Approvals log is not available yet.</p>
              ) : approvalsStatus === "error" ? (
                <p className="text-sm text-status-na">{approvalsError}</p>
              ) : (
                <ApprovalsTable rows={approvals} captionId="waiting-answers-heading" />
              )}
            </section>
          </div>

          <div className="space-y-8 min-w-0">
            <section aria-labelledby="needs-attention-heading" className="space-y-3">
              <h2 id="needs-attention-heading" className="text-base font-semibold text-neutral-ink">
                Needs attention
              </h2>
              {overview?.needs_attention && overview.needs_attention.length > 0 ? (
                <AdminKeyValueList
                  rows={overview.needs_attention.map((item) => ({
                    label: item.label,
                    value: item.href ? (
                      <Link href={item.href} className="text-thread-indigo-ink hover:underline">
                        {item.detail}
                      </Link>
                    ) : (
                      item.detail
                    ),
                  }))}
                />
              ) : (
                <p className="text-sm text-neutral-muted">No items flagged right now.</p>
              )}
            </section>

            {overview?.step_times_ms && overview.step_times_ms.length > 0 ? (
              <section aria-labelledby="step-times-heading" className="space-y-3">
                <h2 id="step-times-heading" className="text-base font-semibold text-neutral-ink">
                  Reply time by step (median)
                </h2>
                <AdminBarList
                  items={overview.step_times_ms.map((s) => ({
                    label: s.step,
                    value: s.median_ms,
                    valueLabel: `${s.median_ms} ms`,
                  }))}
                />
              </section>
            ) : (
              <AgentTracePanel
                events={traceEvents}
                status={traceStatus === "forbidden" ? "error" : traceStatus}
                errorMessage={traceError}
              />
            )}

            <section aria-labelledby="commerce-summary-heading" className="space-y-3">
              <h2 id="commerce-summary-heading" className="text-base font-semibold text-neutral-ink">
                Commerce (test mode)
              </h2>
              <AdminKeyValueList
                rows={[
                  {
                    label: "Orders pending",
                    value:
                      overview?.commerce?.orders_pending !== undefined
                        ? String(overview.commerce.orders_pending)
                        : "—",
                  },
                  {
                    label: "Dispatched",
                    value:
                      overview?.commerce?.dispatched !== undefined
                        ? String(overview.commerce.dispatched)
                        : "—",
                  },
                  {
                    label: "Story card scans, 7 days",
                    value:
                      overview?.commerce?.story_card_scans_7d !== undefined
                        ? String(overview.commerce.story_card_scans_7d)
                        : "—",
                  },
                ]}
              />
            </section>
          </div>
        </div>
      </div>
    </AdminStateGate>
  );
}
