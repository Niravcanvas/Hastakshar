"use client";

import { useId, useState } from "react";
import { CircleAlert, Volume2 } from "lucide-react";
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
  const qtyId = useId();
  const priceId = useId();
  const daysId = useId();
  const buyerNameId = useId();
  const buyerContactId = useId();

  const matchedPiece = initialPieceId
    ? availablePieces.find((item) => item.id === initialPieceId)
    : undefined;

  const [pieceId, setPieceId] = useState(
    initialPieceId || availablePieces[0]?.id || ""
  );
  const [qty, setQty] = useState("");
  const [unitPrice, setUnitPrice] = useState("");
  const [requestedDays, setRequestedDays] = useState("");
  const [buyerName, setBuyerName] = useState("");
  const [buyerContact, setBuyerContact] = useState("");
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
    const cleanPrice = unitPrice.replace(/,/g, "").trim();

    if (!targetPieceId || !name || !contact || !cleanPrice || !qty.trim() || !requestedDays.trim()) {
      setErrorMsg("Please fill out all required fields.");
      return;
    }
    if (!Number.isInteger(parsedQty) || parsedQty < 1) {
      setErrorMsg("Quantity must be a positive whole number.");
      return;
    }
    if (!Number.isInteger(parsedDays) || parsedDays < 1) {
      setErrorMsg("Needed within (days) must be a positive whole number.");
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

  if (submitted) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="max-w-[440px] mx-auto px-5 py-16 text-center space-y-5"
      >
        <div className="flex justify-center">
          <Volume2 size={32} strokeWidth={1.75} className="text-neutral-ink" aria-hidden="true" />
        </div>
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          Request sent to the maker
        </h1>
        <p className="text-base text-neutral-body">
          They will hear it read aloud and answer. You will get a counter-offer or a no at the
          contact you gave.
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
      <header className="space-y-2">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          Ask for a bulk order
        </h1>
        <p className="text-base text-neutral-body">
          The maker sees your request with a check of loom time and cost. Nothing is accepted until
          they say haan.
        </p>
      </header>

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
        {matchedPiece ? (
          <div className="border-b border-neutral-line pb-4 flex items-baseline justify-between gap-4 text-sm">
            <span className="text-neutral-muted shrink-0">Piece</span>
            <span className="font-medium text-neutral-ink text-right tabular-nums">
              {matchedPiece.title ?? matchedPiece.id} · listed{" "}
              {formatOptionalRupees(matchedPiece.price_inr)}
            </span>
          </div>
        ) : availablePieces.length > 0 ? (
          <div className="space-y-1.5">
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
          </div>
        ) : (
          <div className="space-y-1.5">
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
          </div>
        )}

        <div className="space-y-1.5">
          <label htmlFor={qtyId} className="block text-sm font-medium text-neutral-ink">
            Quantity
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
            placeholder="e.g. 12"
            className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink tabular-nums placeholder:text-neutral-muted"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor={priceId} className="block text-sm font-medium text-neutral-ink">
            Your price per piece (₹)
          </label>
          <input
            id={priceId}
            name="offeredUnitPrice"
            type="text"
            inputMode="decimal"
            required
            value={unitPrice}
            onChange={(e) => setUnitPrice(e.target.value)}
            placeholder="e.g. 2,300"
            className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink tabular-nums placeholder:text-neutral-muted"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor={daysId} className="block text-sm font-medium text-neutral-ink">
            Needed within (days)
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
            placeholder="e.g. 30"
            className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink tabular-nums placeholder:text-neutral-muted"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor={buyerNameId} className="block text-sm font-medium text-neutral-ink">
            Your name
          </label>
          <input
            id={buyerNameId}
            name="buyerName"
            type="text"
            autoComplete="name"
            required
            value={buyerName}
            onChange={(e) => setBuyerName(e.target.value)}
            placeholder="Full name or shop name"
            className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink placeholder:text-neutral-muted"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor={buyerContactId} className="block text-sm font-medium text-neutral-ink">
            Phone or email
          </label>
          <input
            id={buyerContactId}
            name="buyerContact"
            type="text"
            autoComplete="tel"
            required
            value={buyerContact}
            onChange={(e) => setBuyerContact(e.target.value)}
            placeholder="Where we reply"
            className="w-full min-h-[48px] px-3.5 py-2.5 rounded border border-neutral-line-strong bg-neutral-canvas text-base text-neutral-ink placeholder:text-neutral-muted"
          />
        </div>

        <div className="pt-2">
          <Button type="submit" variant="primary" fullWidth disabled={submitting}>
            {submitting ? "Sending…" : "Send request"}
          </Button>
        </div>
      </form>
    </div>
  );
}
