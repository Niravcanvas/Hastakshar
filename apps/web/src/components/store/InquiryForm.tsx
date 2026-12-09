"use client";

import { useState } from "react";
import { Check, Send } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import { formatRupees } from "@/lib/format";

export function InquiryForm() {
  const [submitted, setSubmitted] = useState<{
    buyerName: string;
    qty: number;
    unitPrice: number;
    requestedDays: number;
  } | null>(null);

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);
    setSubmitted({
      buyerName: String(formData.get("buyerName") ?? "").trim(),
      qty: Number(formData.get("qty") ?? 12),
      unitPrice: Number(formData.get("unitPrice") ?? 2200),
      requestedDays: Number(formData.get("requestedDays") ?? 10),
    });
  };

  return (
    <div className="space-y-6">
      {submitted && (
        <div
          role="status"
          aria-live="polite"
          className="rounded border border-status-haan/30 bg-status-haan-tint p-5 space-y-2 text-sm text-neutral-ink"
        >
          <p className="font-semibold text-status-haan inline-flex items-center gap-1.5">
            <Check size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Demo inquiry preview recorded (TEST MODE)</span>
          </p>
          <p className="tabular-nums">
            {submitted.buyerName || "Buyer"} · {submitted.qty} pieces at{" "}
            {formatRupees(submitted.unitPrice)} in {submitted.requestedDays} days. Not yet sent to
            FastAPI; in production, Saudā checks loom capacity and cost floor before asking the
            artisan for a Haan.
          </p>
          <div className="pt-1">
            <LinkButton href="/shop" variant="secondary">
              Back to storefront
            </LinkButton>
          </div>
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="border border-neutral-line rounded p-6 space-y-5 bg-neutral-canvas"
      >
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

        <div className="pt-3 flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-t border-neutral-line">
          <p className="text-[13px] text-neutral-muted tabular-nums">
            Demo preview · TEST MODE · sample bulk floor {formatRupees(1670)} / piece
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
