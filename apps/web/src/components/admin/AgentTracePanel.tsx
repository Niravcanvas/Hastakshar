import { Aperture, AudioLines, Route, Scale, Volume2 } from "lucide-react";
import type { AdminAgentTraceEvent } from "@/lib/api";

function iconForAgent(agentName: string) {
  const lower = agentName.toLowerCase();
  if (lower.includes("stt") || lower.includes("speech")) return AudioLines;
  if (lower.includes("mol") || lower.includes("price")) return Scale;
  if (lower.includes("darpan") || lower.includes("truth")) return Aperture;
  if (lower.includes("tts")) return Volume2;
  return Route;
}

export interface AgentTracePanelProps {
  events: AdminAgentTraceEvent[];
  status: "loading" | "ready" | "unavailable" | "error";
  errorMessage?: string;
}

export function AgentTracePanel({ events, status, errorMessage }: AgentTracePanelProps) {
  const maxMs = Math.max(...events.map((step) => step.latency_ms ?? 0), 1);

  return (
    <section
      id="agent-trace"
      aria-labelledby="agent-trace-heading"
      className="border border-neutral-line rounded bg-neutral-canvas p-5 space-y-4"
    >
      <div className="flex items-center justify-between gap-3 border-b border-neutral-line pb-3">
        <h2 id="agent-trace-heading" className="text-base font-semibold text-neutral-ink">
          Agent trace · last turn
        </h2>
        <span className="text-[13px] text-neutral-muted tabular-nums">ms</span>
      </div>

      {status === "loading" ? (
        <p className="text-sm text-neutral-muted" role="status">
          Loading trace…
        </p>
      ) : status === "unavailable" ? (
        <p className="text-sm text-neutral-muted">Agent trace is not available yet.</p>
      ) : status === "error" ? (
        <p className="text-sm text-status-na">{errorMessage || "Could not load agent trace."}</p>
      ) : events.length === 0 ? (
        <p className="text-sm text-neutral-muted">No agent trace events yet.</p>
      ) : (
        <ul className="space-y-4">
          {events.map((step, index) => {
            const Icon = iconForAgent(step.agent_name);
            const ms = step.latency_ms ?? 0;
            const widthPct = Math.max(4, Math.round((ms / maxMs) * 100));

            return (
              <li key={step.id ?? `${step.agent_name}-${index}`} className="space-y-1.5">
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <Icon
                      size={16}
                      strokeWidth={1.75}
                      className="shrink-0 text-neutral-muted"
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <span className="text-sm font-medium text-neutral-ink">
                        {step.agent_name}
                      </span>
                      {step.step ? (
                        <span className="text-[13px] text-neutral-muted ml-2">{step.step}</span>
                      ) : null}
                    </div>
                  </div>
                  <span className="text-sm font-medium text-neutral-ink tabular-nums shrink-0">
                    {step.latency_ms !== null ? `${step.latency_ms} ms` : "—"}
                  </span>
                </div>

                <div
                  aria-hidden="true"
                  className="h-1.5 w-full rounded bg-neutral-sunken overflow-hidden"
                >
                  <div
                    className="h-full rounded bg-thread-indigo-solid"
                    style={{ width: `${widthPct}%` }}
                  />
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
