import type { Metadata } from "next";
import { Send } from "lucide-react";
import { Button } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { StatusPill } from "@/components/StatusPill";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Bulk inquiry",
};

export default function InquiryPage() {
  return (
    <div lang="en" className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-8">
      <header className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <CraftTag label="Saudā · Bulk protection" thread="indigo" />
          <StatusPill status="waiting" label="Artisan approval required" />
        </div>
        <h1 className="text-3xl font-semibold text-neutral-ink leading-tight">
          Request a bulk weaving order
        </h1>
        <p className="text-base text-neutral-body">
          Inquiries are checked against the artisan&apos;s loom capacity and cost floor before any
          terms are accepted.
        </p>
      </header>

      <form className="border border-neutral-line rounded p-6 space-y-5 bg-neutral-canvas">
        <div className="space-y-1.5">
          <label htmlFor="buyer-name" className="block text-sm font-medium text-neutral-ink">
            Your name or boutique
          </label>
          <p id="buyer-name-hint" className="text-[13px] text-neutral-muted">
            Shared with the weaver when presenting your inquiry.
          </p>
          <input
            id="buyer-name"
            name="buyerName"
            type="text"
            autoComplete="name"
            aria-describedby="buyer-name-hint"
            required
            placeholder="Aarav Textiles, Pune"
            className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink placeholder:text-neutral-muted"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="space-y-1.5">
            <label htmlFor="qty" className="block text-sm font-medium text-neutral-ink">
              Quantity (pieces)
            </label>
            <input
              id="qty"
              name="qty"
              type="number"
              min={1}
              defaultValue={12}
              required
              className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink tabular-nums"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="unit-price" className="block text-sm font-medium text-neutral-ink">
              Offered unit price (₹)
            </label>
            <input
              id="unit-price"
              name="unitPrice"
              type="number"
              min={100}
              defaultValue={2200}
              required
              className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink tabular-nums"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="days" className="block text-sm font-medium text-neutral-ink">
              Requested days
            </label>
            <input
              id="days"
              name="requestedDays"
              type="number"
              min={1}
              defaultValue={10}
              required
              className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink tabular-nums"
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="notes" className="block text-sm font-medium text-neutral-ink">
            Notes for the weaver
          </label>
          <textarea
            id="notes"
            name="notes"
            rows={3}
            placeholder="Natural indigo border preferred; flexible on delivery window."
            className="w-full min-h-[96px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink placeholder:text-neutral-muted"
          />
        </div>

        <div className="pt-1 flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-t border-neutral-line">
          <p className="text-[13px] text-neutral-muted tabular-nums">
            Shell preview only · minimum bulk floor {formatRupees(1670)} / piece
          </p>
          <Button type="submit" variant="primary">
            <Send size={20} strokeWidth={1.75} aria-hidden="true" />
            <span>Submit inquiry</span>
          </Button>
        </div>
      </form>
    </div>
  );
}
