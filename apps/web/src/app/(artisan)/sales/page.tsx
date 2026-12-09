import type { Metadata } from "next";
import { CheckCircle2, Handshake, PackageCheck, Truck } from "lucide-react";
import { Button } from "@/components/Button";
import { MicButton } from "@/components/MicButton";
import { ProposalCard } from "@/components/ProposalCard";
import { StatusPill } from "@/components/StatusPill";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Sales",
};

const ORDER_STEPS = [
  { label: "Pending", done: true },
  { label: "Accepted", done: true },
  { label: "Dispatched", done: false },
  { label: "Delivered", done: false },
] as const;

export default function SalesPage() {
  return (
    <div lang="en" className="space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-sm text-neutral-muted">
            <Handshake size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Orders &amp; bulk inquiries</span>
          </div>
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Sales</h1>
        </div>
        <MicButton label="Speak" />
      </header>

      <section aria-label="Active order" className="border border-neutral-line rounded p-5 space-y-4 bg-neutral-canvas">
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="text-sm text-neutral-muted tabular-nums">Order HS26-0142</p>
            <h2 className="text-xl font-semibold text-neutral-ink">
              Handspun Muslin Jamdani Stole
            </h2>
          </div>
          <StatusPill status="haan" label="Accepted" />
        </div>

        <p className="text-base text-neutral-body tabular-nums">
          Buyer payout: <strong className="text-neutral-ink">{formatRupees(4200)}</strong>
        </p>

        <ol aria-label="Order progress" className="grid grid-cols-2 gap-2 pt-2 border-t border-neutral-line text-sm">
          {ORDER_STEPS.map((step) => (
            <li
              key={step.label}
              className="flex items-center gap-2 px-3 py-2 rounded border border-neutral-line bg-neutral-surface"
            >
              <CheckCircle2
                size={16}
                strokeWidth={1.75}
                className={step.done ? "text-status-haan" : "text-neutral-muted"}
                aria-hidden="true"
              />
              <span className={step.done ? "font-medium text-neutral-ink" : "text-neutral-muted"}>
                {step.label}
              </span>
            </li>
          ))}
        </ol>

        <div className="grid grid-cols-2 gap-3 pt-1">
          <Button variant="primary">
            <Truck size={20} strokeWidth={1.75} aria-hidden="true" />
            <span>Mark dispatched</span>
          </Button>
          <Button variant="secondary" disabled>
            <PackageCheck size={20} strokeWidth={1.75} aria-hidden="true" />
            <span>Delivered</span>
          </Button>
        </div>
      </section>

      <section aria-label="Bulk inquiry counter-offer">
        <ProposalCard
          title="Counter-offer for 12 dupattas"
          lang="hi"
          spokenSummary={`“खरीदार ने 12 दुपट्टे 7 दिन में ${formatRupees(1500)} प्रति नग पर माँगे। आपकी थोक न्यूनतम सीमा ${formatRupees(1670)} है। सौदा का प्रस्ताव: 6 नग 10 दिन में ${formatRupees(2200)} प्रति नग पर। हाँ या ना?”`}
          evidence={[
            `Bulk unit floor: ${formatRupees(1670)} (cost floor × 1.15)`,
            "Free loom capacity in next 10 days: 6 pieces",
          ]}
        />
      </section>
    </div>
  );
}
