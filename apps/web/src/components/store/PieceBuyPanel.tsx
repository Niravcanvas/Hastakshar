"use client";

import { useId, useState } from "react";
import { Check, CircleAlert, Handshake, QrCode, ShoppingBag } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import {
  ApiError,
  createIdempotencyKey,
  createPublicCheckout,
  type PublicCheckoutResponse,
  type PublicPiece,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import { useStore } from "./StoreContext";

export function PieceBuyPanel({ product }: { product: PublicPiece }) {
  const { addToBag } = useStore();
  const nameId = useId();
  const contactId = useId();

  const [buyerName, setBuyerName] = useState("");
  const [buyerContact, setBuyerContact] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [checkoutRes, setCheckoutRes] = useState<PublicCheckoutResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [addedToBag, setAddedToBag] = useState(false);

  const handleCheckout = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (submitting) return;
    const name = buyerName.trim();
    const contact = buyerContact.trim();
    if (!name || !contact) {
      setErrorMsg("Enter your name and phone or email.");
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);
    try {
      const res = await createPublicCheckout(
        {
          piece_id: product.id,
          buyer_name: name,
          buyer_contact: contact,
        },
        createIdempotencyKey()
      );
      setCheckoutRes(res);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? "Checkout is not available yet." : err.message);
      } else {
        setErrorMsg("Could not create checkout order.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleAddToBag = () => {
    addToBag(product);
    setAddedToBag(true);
  };

  const priceDisplay = formatOptionalRupees(product.price_inr);

  return (
    <div className="space-y-4 pt-2">
      <div className="rounded border border-neutral-line bg-neutral-surface px-3.5 py-2.5 text-[13px] text-neutral-muted">
        <strong className="font-semibold text-neutral-ink">Test mode:</strong> Razorpay test-mode
        order creation · no real money is charged.
      </div>

      {checkoutRes ? (
        <div
          role="status"
          aria-live="polite"
          className="rounded border border-status-haan/30 bg-status-haan-tint p-4 space-y-1 text-sm text-neutral-ink"
        >
          <p className="font-semibold text-status-haan inline-flex items-center gap-1.5">
            <Check size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>
              Order created
              {checkoutRes.test_mode ? " (Test mode)" : ""}
              {checkoutRes.mock ? " · Mock" : ""}
            </span>
          </p>
          <p className="tabular-nums">
            {product.title ?? product.id} · {formatOptionalRupees(checkoutRes.amount_inr)}
          </p>
          <p className="font-mono text-xs text-neutral-muted">
            Order ref: {checkoutRes.razorpay_order_id}
          </p>
        </div>
      ) : null}

      {errorMsg ? (
        <div
          role="alert"
          className="flex items-start gap-2 p-3 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
        >
          <CircleAlert size={16} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      ) : null}

      <form onSubmit={(e) => void handleCheckout(e)} className="space-y-3 border border-neutral-line rounded p-4 bg-neutral-canvas">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div className="space-y-1">
            <label htmlFor={nameId} className="block text-xs font-medium text-neutral-ink">
              Your name
            </label>
            <input
              id={nameId}
              name="buyerName"
              type="text"
              autoComplete="name"
              required
              value={buyerName}
              onChange={(e) => setBuyerName(e.target.value)}
              className="w-full min-h-[44px] px-3 rounded border border-neutral-line-strong text-sm text-neutral-ink"
            />
          </div>
          <div className="space-y-1">
            <label htmlFor={contactId} className="block text-xs font-medium text-neutral-ink">
              Phone or email
            </label>
            <input
              id={contactId}
              name="buyerContact"
              type="text"
              autoComplete="tel"
              required
              value={buyerContact}
              onChange={(e) => setBuyerContact(e.target.value)}
              className="w-full min-h-[44px] px-3 rounded border border-neutral-line-strong text-sm text-neutral-ink"
            />
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-3 pt-1">
          <Button type="submit" variant="primary" fullWidth disabled={submitting} className="h-14">
            <span>
              {submitting ? "Creating order…" : `Buy · ${priceDisplay} (Test mode)`}
            </span>
          </Button>

          <Button variant="secondary" fullWidth onClick={handleAddToBag} className="h-14">
            <ShoppingBag size={20} strokeWidth={1.75} aria-hidden="true" />
            <span>{addedToBag ? "Added to bag" : "Add to bag"}</span>
          </Button>
        </div>
      </form>

      <div className="flex flex-col sm:flex-row gap-3">
        <LinkButton href={`/inquiry?piece_id=${encodeURIComponent(product.id)}`} variant="secondary" fullWidth>
          <Handshake size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Send bulk inquiry</span>
        </LinkButton>
        <LinkButton href={`/story/${encodeURIComponent(product.id)}`} variant="secondary" fullWidth>
          <QrCode size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>View story card</span>
        </LinkButton>
      </div>
    </div>
  );
}
