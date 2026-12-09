import type { Metadata } from "next";
import { ShieldCheck } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { StatusPill } from "@/components/StatusPill";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Impact overview",
};

const KPI_TILES = [
  {
    label: "Share reaching artisan",
    value: "84%",
    sub: "Direct payout · shell target",
  },
  {
    label: "Artisan payout (demo)",
    value: formatRupees(125000),
    sub: "48 verified pieces",
  },
  {
    label: "Unapproved commitments",
    value: "0",
    sub: "Hash-bound Haan gate",
  },
  {
    label: "Below-floor quotes",
    value: "0",
    sub: "Floor computed in code",
  },
] as const;

const AGENT_LATENCY_SERIES = [
  { agent: "Kahani (story)", ms: 420, pct: 70, dotClass: "bg-thread-indigo-solid" },
  { agent: "Darpan (truth-lock)", ms: 510, pct: 85, dotClass: "bg-thread-lac-solid" },
  { agent: "Mol (pricing)", ms: 290, pct: 48, dotClass: "bg-thread-rose-solid" },
  { agent: "Saudā (capacity)", ms: 340, pct: 57, dotClass: "bg-thread-turmeric-solid" },
  { agent: "Bazaar (publish)", ms: 380, pct: 63, dotClass: "bg-thread-neem-solid" },
] as const;

export default function AdminImpactPage() {
  return (
    <div lang="en" className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-10 py-8 sm:py-10 space-y-10">
      <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1">
          <p className="text-[13px] font-medium text-neutral-muted">
            Cluster impact &amp; guardrail telemetry (shell)
          </p>
          <h1 className="text-3xl font-semibold text-neutral-ink leading-tight">
            Impact overview
          </h1>
        </div>
        <StatusPill status="haan" label="All 3 guardrails active" />
      </header>

      <section aria-label="Key impact metrics">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-px bg-neutral-line border border-neutral-line rounded overflow-hidden">
          {KPI_TILES.map((tile) => (
            <div key={tile.label} className="bg-neutral-canvas p-6 space-y-2">
              <div className="text-[13px] font-medium text-neutral-muted">{tile.label}</div>
              <div className="text-3xl font-semibold text-neutral-ink tabular-nums leading-none">
                {tile.value}
              </div>
              <div className="text-[13px] text-neutral-muted">{tile.sub}</div>
            </div>
          ))}
        </div>
      </section>

      <section
        aria-label="Agent pipeline latency"
        className="border border-neutral-line rounded bg-neutral-canvas p-6 space-y-6"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-semibold text-neutral-ink">
            Agent turn latency (five threads)
          </h2>
          <span className="text-[13px] text-neutral-muted tabular-nums">
            Target budget: &lt; 600 ms / turn
          </span>
        </div>

        <figure className="space-y-4">
          <div className="space-y-3">
            {AGENT_LATENCY_SERIES.map((series) => (
              <div key={series.agent} className="grid grid-cols-1 sm:grid-cols-[200px_1fr_72px] gap-2 items-center">
                <div className="inline-flex items-center gap-2 text-sm font-medium text-neutral-ink">
                  <span
                    className={`w-2.5 h-2.5 rounded-full shrink-0 ${series.dotClass}`}
                    aria-hidden="true"
                  />
                  <span>{series.agent}</span>
                </div>
                <div className="h-3 rounded bg-neutral-sunken overflow-hidden border border-neutral-line">
                  <div
                    className={`h-full ${series.dotClass}`}
                    style={{ width: `${series.pct}%` }}
                  />
                </div>
                <div className="text-sm text-neutral-body tabular-nums sm:text-right">
                  {series.ms} ms
                </div>
              </div>
            ))}
          </div>
          <figcaption className="text-[13px] text-neutral-muted">
            Placeholder latency series rendered in brand chart order: indigo, lac, rose, turmeric,
            neem.
          </figcaption>
        </figure>
      </section>

      <section aria-label="Quick navigation" className="flex flex-wrap gap-3">
        <LinkButton href="/admin/approvals" variant="primary">
          <ShieldCheck size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Open approvals log</span>
        </LinkButton>
        <LinkButton href="/talk" variant="secondary">
          <span>Open artisan voice view</span>
        </LinkButton>
        <LinkButton href="/shop" variant="secondary">
          <span>Open buyer storefront</span>
        </LinkButton>
      </section>
    </div>
  );
}
