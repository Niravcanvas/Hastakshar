"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { getAdminAgentTrace, type AdminAgentTraceEvent } from "@/lib/api/admin";
import { formatTimeShort } from "@/lib/format";
import { cn } from "@/lib/utils";
import {
  AdminBarList,
  AdminEmptyState,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

interface TurnSummary {
  turnKey: string;
  time: string;
  maker: string;
  intent: string;
  totalMs: number;
  events: AdminAgentTraceEvent[];
}

export function AdminAgentTraceClient() {
  const hasToken = useAdminAuthRedirect("/admin/agent-trace");
  const [events, setEvents] = useState<AdminAgentTraceEvent[]>([]);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");
  const [selectedTurnKey, setSelectedTurnKey] = useState<string | null>(null);

  const fetchTrace = useCallback(async () => {
    try {
      const res = await getAdminAgentTrace({ limit: 100 });
      setEvents(res.events);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load agent trace.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, []);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchTrace();
    });
    return () => {
      active = false;
    };
  }, [fetchTrace, hasToken]);

  const turns = useMemo<TurnSummary[]>(() => {
    const groups = new Map<string, AdminAgentTraceEvent[]>();
    for (const ev of events) {
      const key = ev.turn_id ?? ev.session_id ?? ev.created_at ?? "latest";
      const list = groups.get(key) ?? [];
      list.push(ev);
      groups.set(key, list);
    }
    return Array.from(groups.entries()).map(([turnKey, list]) => {
      const first = list[0];
      const totalMs = list.reduce((sum, item) => sum + (item.latency_ms ?? 0), 0);
      const intentStep = list.find((item) => item.step)?.step ?? first?.agent_name ?? "turn";
      return {
        turnKey,
        time: first?.created_at ? formatTimeShort(first.created_at) : "—",
        maker: first?.artisan_id ? `${first.artisan_id.slice(0, 8)}…` : "—",
        intent: intentStep,
        totalMs,
        events: list,
      };
    });
  }, [events]);

  const selectedTurn =
    turns.find((t) => t.turnKey === selectedTurnKey) ?? turns[0] ?? null;

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Agent trace</h1>
        <p className="text-sm text-neutral-muted">
          One turn, step by step. No transcripts or phone numbers.
        </p>
      </header>

      <AdminStateGate
        hasToken={hasToken}
        nextPath="/admin/agent-trace"
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Agent trace is not available yet."
        loadingMessage="Loading agent trace…"
        onRetry={() => {
          setStatus("loading");
          void fetchTrace();
        }}
      >
        {turns.length === 0 ? (
          <AdminEmptyState message="No agent trace events yet." />
        ) : (
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-8 items-start">
            <section aria-labelledby="recent-turns-heading" className="space-y-3">
              <h2 id="recent-turns-heading" className="text-base font-semibold text-neutral-ink">
                Recent turns
              </h2>
              <div
                tabIndex={0}
                role="region"
                aria-labelledby="recent-turns-heading"
                className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
              >
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
                      <th scope="col" className="py-3 px-4 font-medium">
                        Time
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium">
                        Maker
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium">
                        Intent
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium text-right">
                        Total
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-line">
                    {turns.map((turn) => {
                      const active = selectedTurn?.turnKey === turn.turnKey;
                      return (
                        <tr
                          key={turn.turnKey}
                          onClick={() => setSelectedTurnKey(turn.turnKey)}
                          className={cn(
                            "cursor-pointer transition-colors",
                            active ? "bg-neutral-sunken" : "hover:bg-neutral-surface"
                          )}
                        >
                          <td className="py-3 px-4 text-neutral-muted tabular-nums whitespace-nowrap">
                            <button
                              type="button"
                              onClick={() => setSelectedTurnKey(turn.turnKey)}
                              className="text-left hover:underline focus-visible:outline-none"
                            >
                              {turn.time}
                            </button>
                          </td>
                          <td className="py-3 px-4 text-neutral-ink">{turn.maker}</td>
                          <td className="py-3 px-4 text-neutral-body">{turn.intent}</td>
                          <td className="py-3 px-4 text-right text-neutral-ink tabular-nums whitespace-nowrap">
                            {turn.totalMs >= 1000
                              ? `${(turn.totalMs / 1000).toFixed(1)} s`
                              : `${turn.totalMs} ms`}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>

            {selectedTurn ? (
              <div className="space-y-8">
                <section aria-labelledby="turn-steps-heading" className="space-y-3">
                  <h2 id="turn-steps-heading" className="text-base font-semibold text-neutral-ink">
                    Turn at {selectedTurn.time}
                  </h2>
                  <div className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto">
                    <table className="w-full text-left border-collapse text-sm">
                      <thead>
                        <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
                          <th scope="col" className="py-2.5 px-4 font-medium">
                            Step
                          </th>
                          <th scope="col" className="py-2.5 px-4 font-medium">
                            Provider
                          </th>
                          <th scope="col" className="py-2.5 px-4 font-medium text-right">
                            Time
                          </th>
                          <th scope="col" className="py-2.5 px-4 font-medium text-right">
                            Tokens
                          </th>
                          <th scope="col" className="py-2.5 px-4 font-medium">
                            Result
                          </th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-neutral-line">
                        {selectedTurn.events.map((ev, idx) => (
                          <tr key={ev.id ?? `${ev.agent_name}-${idx}`}>
                            <th scope="row" className="py-2.5 px-4 font-medium text-neutral-ink">
                              {ev.agent_name}
                            </th>
                            <td className="py-2.5 px-4 text-neutral-body">{ev.provider || "—"}</td>
                            <td className="py-2.5 px-4 text-right text-neutral-ink tabular-nums whitespace-nowrap">
                              {ev.latency_ms !== null ? `${ev.latency_ms} ms` : "—"}
                            </td>
                            <td className="py-2.5 px-4 text-right text-neutral-body tabular-nums">
                              {ev.tokens ?? "—"}
                            </td>
                            <td className="py-2.5 px-4 text-neutral-body">
                              {ev.step || (ev.ok === true ? "ok" : ev.ok === false ? "error" : "—")}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>

                <section aria-labelledby="time-spent-heading" className="space-y-3">
                  <h2 id="time-spent-heading" className="text-base font-semibold text-neutral-ink">
                    Time spent
                  </h2>
                  <AdminBarList
                    items={selectedTurn.events.map((ev) => ({
                      label: ev.agent_name,
                      value: ev.latency_ms ?? 0,
                      valueLabel: ev.latency_ms !== null ? `${ev.latency_ms} ms` : "—",
                    }))}
                  />
                </section>
              </div>
            ) : null}
          </div>
        )}
      </AdminStateGate>
    </div>
  );
}
