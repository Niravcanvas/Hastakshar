import { Aperture, AudioLines, Route, Scale, Volume2 } from "lucide-react";
import { AGENT_TRACE_STEPS, type AgentTraceStep } from "./demoAdminData";

const STEP_ICONS: Record<AgentTraceStep["id"], typeof Route> = {
  coordinator: Route,
  stt: AudioLines,
  mol: Scale,
  "truth-lock": Aperture,
  tts: Volume2,
};

export function AgentTracePanel() {
  const maxMs = Math.max(...AGENT_TRACE_STEPS.map((step) => step.ms), 1);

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
        <span className="text-[13px] text-neutral-muted tabular-nums">Demo ms</span>
      </div>

      <ul className="space-y-4">
        {AGENT_TRACE_STEPS.map((step) => {
          const Icon = STEP_ICONS[step.id];
          const widthPct = Math.max(4, Math.round((step.ms / maxMs) * 100));

          return (
            <li key={step.id} className="space-y-1.5">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 min-w-0">
                  <Icon
                    size={16}
                    strokeWidth={1.75}
                    className="shrink-0 text-neutral-muted"
                    aria-hidden="true"
                  />
                  <div className="min-w-0">
                    <span className="text-sm font-medium text-neutral-ink">{step.agent}</span>
                    <span className="text-[13px] text-neutral-muted ml-2">{step.shortLabel}</span>
                  </div>
                </div>
                <span className="text-sm font-medium text-neutral-ink tabular-nums shrink-0">
                  {step.ms} ms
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
    </section>
  );
}
