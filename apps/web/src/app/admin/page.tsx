import type { Metadata } from "next";
import Link from "next/link";
import { AgentTracePanel } from "@/components/admin/AgentTracePanel";
import { ApprovalsTable } from "@/components/admin/ApprovalsTable";
import { ADMIN_APPROVALS, ADMIN_METRICS } from "@/components/admin/demoAdminData";

export const metadata: Metadata = {
  title: "Overview",
};

export default function AdminOverviewPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Overview</h1>
          <span className="inline-flex items-center px-2.5 py-1 rounded border border-neutral-line bg-neutral-sunken text-[13px] font-medium text-neutral-muted">
            Demo data
          </span>
        </div>
        <p className="text-[13px] text-neutral-muted">
          Static demonstration values · not yet wired to FastAPI
        </p>
      </header>

      {/* Four metrics separated by hairlines */}
      <section aria-label="Guardrail and reply metrics">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-px bg-neutral-line border border-neutral-line rounded overflow-hidden">
          {ADMIN_METRICS.map((metric) => (
            <div key={metric.label} className="bg-neutral-canvas p-5 space-y-1.5">
              <div className="text-2xl sm:text-[28px] font-semibold text-neutral-ink tabular-nums leading-tight">
                {metric.value}
              </div>
              <div className="text-[13px] text-neutral-muted leading-snug">{metric.label}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Two columns: Approvals log table + right 400px Agent trace */}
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
          <ApprovalsTable rows={ADMIN_APPROVALS} captionId="approvals-section-heading" />
        </section>

        <AgentTracePanel />
      </div>
    </div>
  );
}
