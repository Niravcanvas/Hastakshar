import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { StatusPill } from "@/components/StatusPill";

export const metadata: Metadata = {
  title: "Settings",
};

const GUARDRAIL_DEFAULTS = [
  {
    name: "Truth-Lock pixel & claim check",
    detail: "Every listed attribute requires photo, measurement, or spoken transcript evidence.",
    value: "Enforced",
  },
  {
    name: "Hash-bound Haan approval gate",
    detail: "Negation checked before affirmation; changing terms creates a new proposal.",
    value: "Enforced",
  },
  {
    name: "Cost floor protection",
    detail: "Retail floor 1.00× cost floor; bulk counter-offers at least 1.15× cost floor.",
    value: "Enforced",
  },
] as const;

export default function AdminSettingsPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Settings</h1>
            <span className="inline-flex items-center px-2.5 py-1 rounded border border-neutral-line bg-neutral-sunken text-[13px] font-medium text-neutral-muted">
              Demo data
            </span>
          </div>
          <p className="text-sm text-neutral-muted">
            Read-only guardrail configuration preview · invariants are enforced in FastAPI
          </p>
        </div>

        <Link
          href="/admin"
          className="inline-flex items-center gap-1.5 min-h-[44px] px-3.5 rounded border border-neutral-line-strong bg-neutral-canvas text-sm font-medium text-neutral-ink hover:border-neutral-ink"
        >
          <ArrowLeft size={16} strokeWidth={1.75} aria-hidden="true" />
          <span>Back to overview</span>
        </Link>
      </div>

      <section
        aria-label="Guardrail policies"
        className="border border-neutral-line rounded bg-neutral-canvas divide-y divide-neutral-line"
      >
        {GUARDRAIL_DEFAULTS.map((item) => (
          <div
            key={item.name}
            className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
          >
            <div className="space-y-1">
              <h2 className="text-base font-semibold text-neutral-ink">{item.name}</h2>
              <p className="text-sm text-neutral-body">{item.detail}</p>
            </div>
            <div className="shrink-0">
              <StatusPill status="haan" label={item.value} />
            </div>
          </div>
        ))}
      </section>
    </div>
  );
}
