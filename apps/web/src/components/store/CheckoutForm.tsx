"use client";

import { useId, useRef, useState } from "react";
import { Check, CircleAlert, Image as ImageIcon, Lock } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import {
  ApiError,
  createIdempotencyKey,
  createPublicCheckout,
  type PublicCheckoutResponse,
  type PublicPiece,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import { getPublicCluster, getPublicMakerName, getPublicPhotoUrl } from "@/lib/publicPiece";

export function CheckoutForm({ product }: { product: PublicPiece }) {
  const nameId = useId();
  const nameErrorId = useId();
  const contactId = useId();
  const contactErrorId = useId();
  const nameInputRef = useRef<HTMLInputElement>(null);
  const contactInputRef = useRef<HTMLInputElement>(null);

  const [buyerName, setBuyerName] = useState("");
  const [buyerContact, setBuyerContact] = useState("");
  const [nameError, setNameError] = useState<string | null>(null);
  const [contactError, setContactError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [checkoutRes, setCheckoutRes] = useState<PublicCheckoutResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const title = product.title ?? "Handmade piece";
  const makerName = getPublicMakerName(product);
  const cluster = getPublicCluster(product);
  const photoUrl = getPublicPhotoUrl(product);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (submitting) return;

    const name = buyerName.trim();
    const contact = buyerContact.trim();
    const nextNameErr = name ? null : "Enter your name.";
    const nextContactErr = contact ? null : "Enter a phone number or email.";

    setNameError(nextNameErr);
    setContactError(nextContactErr);
    setErrorMsg(null);

    if (nextNameErr) {
      nameInputRef.current?.focus();
      return;
    }
    if (nextContactErr) {
      contactInputRef.current?.focus();
      return;
    }

    setSubmitting(true);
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

  if (checkoutRes) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="max-w-[440px] mx-auto px-5 py-16 text-center space-y-5"
      >
        <div className="flex justify-center">
          <Check size={32} strokeWidth={1.75} className="text-status-haan" aria-hidden="true" />
        </div>
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          Test order created
        </h1>
        <p className="text-base text-neutral-body tabular-nums">
          Order reference <span className="font-mono">{checkoutRes.razorpay_order_id}</span> ·{" "}
          {formatOptionalRupees(checkoutRes.amount_inr)}. Payment is confirmed only after Razorpay
          tells our server.
        </p>
        <div className="pt-2">
          <LinkButton href="/shop" variant="secondary" fullWidth>
            Back to the shop
          </LinkButton>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-[440px] mx-auto px-5 py-8 lg:py-12 space-y-6">
      <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Buy this piece</h1>

      <div className="flex items-center gap-4">
        <div className="w-16 h-16 rounded bg-neutral-sunken overflow-hidden shrink-0 flex items-center justify-center">
          {photoUrl ? (
            <img src={photoUrl} alt={title} className="w-full h-full object-cover" />
          ) : (
            <ImageIcon
              size={22}
              strokeWidth={1.5}
              className="text-neutral-muted/70"
              aria-hidden="true"
            />
          )}
        </div>
        <div className="min-w-0">
          <p className="text-base font-medium text-neutral-ink truncate">{title}</p>
          <p className="text-sm text-neutral-muted truncate">
            {cluster ? `${makerName} · ${cluster}` : makerName}
          </p>
        </div>
      </div>

      <p className="text-2xl font-semibold text-neutral-ink tabular-nums">
        {formatOptionalRupees(product.price_inr)}
      </p>

      {errorMsg ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 p-3.5 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
        >
          <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      ) : null}

      <form onSubmit={(e) => void handleSubmit(e)} noValidate className="space-y-4">
        <div className="space-y-1.5">
          <label htmlFor={nameId} className="block text-sm font-medium text-neutral-ink">
            Your name
          </label>
          <input
            ref={nameInputRef}
            id={nameId}
            name="buyerName"
            type="text"
            autoComplete="name"
            required
            aria-invalid={Boolean(nameError)}
            aria-describedby={nameError ? nameErrorId : undefined}
            value={buyerName}
            onChange={(e) => {
              setBuyerName(e.target.value);
              if (nameError) setNameError(null);
            }}
            onBlur={() => {
              if (!buyerName.trim()) setNameError("Enter your name.");
            }}
            placeholder="Full name"
            className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink placeholder:text-neutral-muted"
          />
          {nameError ? (
            <p id={nameErrorId} className="text-[13px] text-status-na">
              {nameError}
            </p>
          ) : null}
        </div>

        <div className="space-y-1.5">
          <label htmlFor={contactId} className="block text-sm font-medium text-neutral-ink">
            Phone or email
          </label>
          <input
            ref={contactInputRef}
            id={contactId}
            name="buyerContact"
            type="text"
            autoComplete="tel"
            required
            aria-invalid={Boolean(contactError)}
            aria-describedby={contactError ? contactErrorId : undefined}
            value={buyerContact}
            onChange={(e) => {
              setBuyerContact(e.target.value);
              if (contactError) setContactError(null);
            }}
            onBlur={() => {
              if (!buyerContact.trim()) setContactError("Enter a phone number or email.");
            }}
            placeholder="So the maker's order can reach you"
            className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink placeholder:text-neutral-muted"
          />
          {contactError ? (
            <p id={contactErrorId} className="text-[13px] text-status-na">
              {contactError}
            </p>
          ) : null}
        </div>

        <p className="inline-flex items-center gap-2 text-[13px] text-neutral-muted pt-1">
          <Lock size={14} strokeWidth={1.75} aria-hidden="true" />
          <span>Razorpay test mode. No real money is charged.</span>
        </p>

        <div className="space-y-3 pt-1">
          <Button type="submit" variant="primary" fullWidth disabled={submitting}>
            {submitting ? "Creating test order…" : "Continue to payment"}
          </Button>

          <LinkButton
            href={`/shop/${encodeURIComponent(product.id)}`}
            variant="secondary"
            fullWidth
          >
            Back to the piece
          </LinkButton>
        </div>
      </form>
    </div>
  );
}
