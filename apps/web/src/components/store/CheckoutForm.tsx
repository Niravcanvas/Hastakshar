"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Check, CircleAlert, Image as ImageIcon, Lock } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import {
  ApiError,
  createIdempotencyKey,
  createPublicCheckout,
  verifyPublicCheckout,
  type PublicCheckoutResponse,
  type PublicCheckoutVerifyResponse,
  type PublicPiece,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import { getPublicCluster, getPublicMakerName, getPublicPhotoUrl } from "@/lib/publicPiece";

const RAZORPAY_SCRIPT_URL = "https://checkout.razorpay.com/v1/checkout.js";

interface RazorpayPaymentSuccess {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}

interface RazorpayPaymentFailed {
  error?: {
    description?: string;
    reason?: string;
  };
}

interface RazorpayCheckoutOptions {
  key: string;
  amount: number;
  currency: string;
  name: string;
  description: string;
  order_id: string;
  prefill?: {
    name?: string;
    email?: string;
    contact?: string;
  };
  notes?: Record<string, string>;
  handler: (response: RazorpayPaymentSuccess) => void | Promise<void>;
  modal?: {
    ondismiss?: () => void;
  };
}

interface RazorpayInstance {
  open: () => void;
  on?: (event: "payment.failed", cb: (resp: RazorpayPaymentFailed) => void) => void;
}

type RazorpayConstructor = new (options: RazorpayCheckoutOptions) => RazorpayInstance;

declare global {
  interface Window {
    Razorpay?: RazorpayConstructor;
  }
}

function loadRazorpayCheckoutScript(): Promise<boolean> {
  if (typeof window === "undefined") return Promise.resolve(false);
  if (window.Razorpay) return Promise.resolve(true);

  const existing = document.querySelector<HTMLScriptElement>(
    `script[src="${RAZORPAY_SCRIPT_URL}"]`
  );
  if (existing) {
    return new Promise((resolve) => {
      existing.addEventListener("load", () => resolve(Boolean(window.Razorpay)), { once: true });
      existing.addEventListener("error", () => resolve(false), { once: true });
    });
  }

  return new Promise((resolve) => {
    const script = document.createElement("script");
    script.src = RAZORPAY_SCRIPT_URL;
    script.async = true;
    script.onload = () => resolve(Boolean(window.Razorpay));
    script.onerror = () => resolve(false);
    document.head.appendChild(script);
  });
}

function rupeesToPaiseFallback(amountInr: string): number {
  const cleaned = amountInr.trim();
  const [wholePart, fracPart = ""] = cleaned.split(".");
  const whole = Number.parseInt(wholePart || "0", 10);
  const paddedFrac = (fracPart + "00").slice(0, 2);
  const frac = Number.parseInt(paddedFrac, 10);
  if (!Number.isFinite(whole) || !Number.isFinite(frac)) return 0;
  return whole * 100 + frac;
}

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
  const [verifying, setVerifying] = useState(false);
  const [checkoutRes, setCheckoutRes] = useState<PublicCheckoutResponse | null>(null);
  const [pendingVerify, setPendingVerify] = useState<RazorpayPaymentSuccess | null>(null);
  const [verifyRes, setVerifyRes] = useState<PublicCheckoutVerifyResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    void loadRazorpayCheckoutScript();
  }, []);

  const title = product.title ?? "Handmade piece";
  const makerName = getPublicMakerName(product);
  const cluster = getPublicCluster(product);
  const photoUrl = getPublicPhotoUrl(product);

  const runVerification = async (payload: RazorpayPaymentSuccess) => {
    setVerifying(true);
    setErrorMsg(null);
    setPendingVerify(payload);
    try {
      const verified = await verifyPublicCheckout(payload, createIdempotencyKey());
      setVerifyRes(verified);
      setPendingVerify(null);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? err.message || "Payments are not set up." : err.message);
      } else {
        setErrorMsg("Could not verify test payment.");
      }
    } finally {
      setVerifying(false);
    }
  };

  const openRazorpayModal = async (order: PublicCheckoutResponse, name: string, contact: string) => {
    const loaded = await loadRazorpayCheckoutScript();
    const RazorpayCtor = window.Razorpay;
    if (!loaded || !RazorpayCtor) {
      setErrorMsg("Could not load Razorpay test checkout. Please check your connection and try again.");
      return;
    }

    const amountPaise = order.amount_paise ?? rupeesToPaiseFallback(order.amount_inr);
    const rzp = new RazorpayCtor({
      key: order.key_id,
      amount: amountPaise,
      currency: order.currency ?? "INR",
      name: "Hastakshar (Test mode)",
      description: title,
      order_id: order.razorpay_order_id,
      prefill: {
        name,
        ...(contact.includes("@") ? { email: contact } : { contact }),
      },
      notes: {
        piece_id: product.id,
        test_mode: "true",
      },
      handler: (paymentSuccess) => {
        void runVerification(paymentSuccess);
      },
      modal: {
        ondismiss: () => {
          setSubmitting(false);
        },
      },
    });
    rzp.on?.("payment.failed", (evt) => {
      setSubmitting(false);
      setErrorMsg(evt.error?.description ?? "Test payment did not complete. No charge was made.");
    });
    rzp.open();
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (submitting || verifying) return;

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
      await openRazorpayModal(res, name, contact);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? err.message || "Payments are not set up." : err.message);
      } else {
        setErrorMsg("Could not create checkout order.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  if (verifyRes) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="max-w-[440px] mx-auto px-5 py-16 text-center space-y-5"
      >
        <div className="flex justify-center">
          <Check size={32} strokeWidth={1.75} className="text-status-haan" aria-hidden="true" />
        </div>
        <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-neutral-line bg-neutral-surface text-xs font-medium text-neutral-ink">
          <Lock size={12} strokeWidth={1.75} aria-hidden="true" />
          <span>Test mode · No real money charged</span>
        </div>
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          Test payment confirmed
        </h1>
        <p className="text-base text-neutral-body tabular-nums">
          Order <span className="font-mono">{verifyRes.order_id}</span> ·{" "}
          {formatOptionalRupees(verifyRes.amount_inr)} ({verifyRes.status}). The maker will confirm
          this order before dispatch. Refunds are not implemented in test mode.
        </p>
        <p className="text-xs font-mono text-neutral-muted">
          Ref {verifyRes.razorpay_order_id} · {verifyRes.razorpay_payment_id}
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
      <div className="space-y-2">
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-neutral-line bg-neutral-surface text-xs font-medium text-neutral-ink">
          <Lock size={12} strokeWidth={1.75} aria-hidden="true" />
          <span>Test mode</span>
        </span>
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Buy this piece</h1>
      </div>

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
          className="space-y-2 p-3.5 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
        >
          <div className="flex items-start gap-2.5">
            <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
            <span>{errorMsg}</span>
          </div>
          {pendingVerify ? (
            <Button
              type="button"
              variant="secondary"
              fullWidth
              disabled={verifying}
              onClick={() => void runVerification(pendingVerify)}
            >
              {verifying ? "Verifying test payment…" : "Retry verification"}
            </Button>
          ) : null}
        </div>
      ) : null}

      {checkoutRes && !pendingVerify && !verifying ? (
        <div className="rounded border border-neutral-line bg-neutral-surface p-3.5 text-sm text-neutral-body space-y-2">
          <p>
            Test order <span className="font-mono">{checkoutRes.razorpay_order_id}</span> ready for{" "}
            {formatOptionalRupees(checkoutRes.amount_inr)}.
          </p>
          <Button
            type="button"
            variant="secondary"
            fullWidth
            onClick={() => void openRazorpayModal(checkoutRes, buyerName.trim(), buyerContact.trim())}
          >
            Reopen Razorpay test checkout
          </Button>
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
          <span>Razorpay test mode. No real money is charged. Refunds are not implemented.</span>
        </p>

        <div className="space-y-3 pt-1">
          <Button type="submit" variant="primary" fullWidth disabled={submitting || verifying}>
            {verifying
              ? "Confirming test payment…"
              : submitting
                ? "Opening Razorpay test checkout…"
                : "Continue to test payment"}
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
