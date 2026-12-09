"use client";

import { useId, useState } from "react";
import { Check, CircleAlert, Send } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import {
  ApiError,
  createIdempotencyKey,
  createPublicInquiry,
  type PublicInquiryResponse,
  type PublicPiece,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import { getPublicMakerName } from "@/lib/publicPiece";

export interface InquiryFormProps {
  initialPieceId?: string;
  availablePieces: PublicPiece[];
}

export function InquiryForm({ initialPieceId = "", availablePieces }: InquiryFormProps) {
  const pieceSelectId = useId();
  const pieceInputId = useId();
  const buyerNameId = useId();
  const buyerNameHintId = useId();
  const buyerContactId = useId();
  const qtyId = useId();
  const priceId = useId();
  const daysId = useId();

  const [pieceId, setPieceId] = useState(
    initialPieceId || availablePieces[0]?.id || ""
  );
  const [buyerName, setBuyerName] = useState("");
  const [buyerContact, setBuyerContact] = useState("");
  const [qty, setQty] = useState("10");
  const [unitPrice, setUnitPrice] = useState("2000");
  const [requestedDays, setRequestedDays] = useState("14");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState<PublicInquiryResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (submitting) return;
    setErrorMsg(null);

    const targetPieceId = pieceId.trim();
    const name = buyerName.trim();
    const contact = buyerContact.trim();
    const parsedQty = Number(qty);
    const parsedDays = Number(requestedDays);
    const cleanPrice = unitPrice.trim();

    if (!targetPieceId || !name || !contact || !cleanPrice) {
      setErrorMsg("Please fill out all required fields.");
      return;
    }
    if (!Number.isInteger(parsedQty) || parsedQty < 1) {
      setErrorMsg("Quantity must be a positive whole number.");
      return;
    }
    if (!Number.isInteger(parsedDays) || parsedDays < 1) {
      setErrorMsg("Requested days must be a positive whole number.");
      return;
    }
    if (!/^\d+(\.\d{1,2})?$/.test(cleanPrice)) {
      setErrorMsg("Enter a valid rupee amount.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await createPublicInquiry(
        {
          piece_id: targetPieceId,
          buyer_name: name,
          buyer_contact: contact,
          qty: parsedQty,
          offered_unit_price_inr: cleanPrice,
          requested_days: parsedDays,
        },
        createIdempotencyKey()
      );
      setSubmitted(res);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.isRateLimited) {
          setErrorMsg(
            err.retryAfterSeconds !== undefined
              ? `Too many inquiries. Wait ${err.retryAfterSeconds}s and retry.`
              : "Too many inquiries. Please wait before retrying."
          );
        } else if (err.isUnavailable) {
          setErrorMsg("Bulk inquiry service is not available yet.");
        } else {
          setErrorMsg(err.message);
        }
      } else {
        setErrorMsg("Could not submit inquiry.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {submitted ? (
        <div
          role="status"
          aria-live="polite"
          className="rounded border border-status-haan/30 bg-status-haan-tint p-5 space-y-2 text-sm text-neutral-ink"
        >
          <p className="font-semibold text-status-haan inline-flex items-center gap-1.5">
            <Check size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Bulk inquiry submitted</span>
          </p>
          <p className="tabular-nums">
            Inquiry ID: <span className="font-mono">{submitted.id}</span> · {qty} pieces at{" "}
            {formatOptionalRupees(unitPrice)} in {requestedDays} days.
          </p>
          <p className="text-neutral-body">
            Saudā checks loom capacity and cost floor before asking the artisan for a Haan.
          </p>
          <div className="pt-1">
            <LinkButton href="/shop" variant="secondary">
              Back to storefront
            </LinkButton>
          </div>
        </div>
      ) : null}

      {errorMsg ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 p-3.5 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
        >
          <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      ) : null}

      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="border border-neutral-line rounded p-6 space-y-5 bg-neutral-canvas"
      >
        <div className="space-y-1.5">
          {availablePieces.length > 0 ? (
            <>
              <label htmlFor={pieceSelectId} className="block text-sm font-medium text-neutral-ink">
                Piece
              </label>
              <select
                id={pieceSelectId}
                name="pieceId"
                value={pieceId}
                onChange={(e) => setPieceId(e.target.value)}
                required
                className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink"
              >
                {availablePieces.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.title ?? item.id} · {getPublicMakerName(item)} (
                    {formatOptionalRupees(item.price_inr)})
                  </option>
                ))}
              </select>
            </>
          ) : (
            <>
              <label htmlFor={pieceInputId} className="block text-sm font-medium text-neutral-ink">
                Piece ID
              </label>
              <input
                id={pieceInputId}
                name="pieceId"
                type="text"
                required
                value={pieceId}
                onChange={(e) => setPieceId(e.target.value)}
                placeholder="UUID of a published piece"
                className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas font-mono text-sm text-neutral-ink placeholder:text-neutral-muted"
              />
            </>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label htmlFor={buyerNameId} className="block text-sm font-medium text-neutral-ink">
              Your name or boutique
            </label>
            <p id={buyerNameHintId} className="text-[13px] text-neutral-muted">
              Shared with the weaver when presenting your inquiry.
            </p>
            <input
              id={buyerNameId}
              name="buyerName"
              type="text"
              autoComplete="name"
              aria-describedby={buyerNameHintId}
              required
              value={buyerName}
              onChange={(e) => setBuyerName(e.target.value)}
              className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor={buyerContactId} className="block text-sm font-medium text-neutral-ink">
              Phone or email
            </label>
            <p className="text-[13px] text-neutral-muted">
              Where the artisan&apos;s response is sent.
            </p>
            <input
              id={buyerContactId}
              name="buyerContact"
              type="text"
              autoComplete="tel"
              required
              value={buyerContact}
              onChange={(e) => setBuyerContact(e.target.value)}
              className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="space-y-1.5">
            <label htmlFor={qtyId} className="block text-sm font-medium text-neutral-ink">
              Quantity (pieces)
            </label>
            <input
              id={qtyId}
              name="qty"
              type="text"
              inputMode="numeric"
              pattern="\d+"
              required
              value={qty}
              onChange={(e) => setQty(e.target.value.replace(/\D/g, ""))}
              className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink tabular-nums"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor={priceId} className="block text-sm font-medium text-neutral-ink">
              Offered unit price (₹)
            </label>
            <input
              id={priceId}
              name="unitPrice"
              type="text"
              inputMode="decimal"
              required
              value={unitPrice}
              onChange={(e) => setUnitPrice(e.target.value)}
              className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink tabular-nums"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor={daysId} className="block text-sm font-medium text-neutral-ink">
              Requested days
            </label>
            <input
              id={daysId}
              name="requestedDays"
              type="text"
              inputMode="numeric"
              pattern="\d+"
              required
              value={requestedDays}
              onChange={(e) => setRequestedDays(e.target.value.replace(/\D/g, ""))}
              className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink tabular-nums"
            />
          </div>
        </div>

        <div className="pt-3 flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-t border-neutral-line">
          <p className="text-[13px] text-neutral-muted">
            Artisan approval via spoken Haan is required before any terms take effect.
          </p>
          <Button type="submit" variant="primary" disabled={submitting}>
            <Send size={20} strokeWidth={1.75} aria-hidden="true" />
            <span>{submitting ? "Submitting…" : "Submit inquiry"}</span>
          </Button>
        </div>
      </form>
    </div>
  );
}
