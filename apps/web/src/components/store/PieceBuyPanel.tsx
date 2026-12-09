"use client";

import { useState } from "react";
import { Check, Handshake, QrCode, ShoppingBag } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import { formatRupees } from "@/lib/format";
import type { DemoProduct } from "./demoCatalog";
import { useStore } from "./StoreContext";

export function PieceBuyPanel({ product }: { product: DemoProduct }) {
  const { addToBag } = useStore();
  const [testBought, setTestBought] = useState(false);
  const [addedToBag, setAddedToBag] = useState(false);

  const handleTestBuy = () => {
    setTestBought(true);
  };

  const handleAddToBag = () => {
    addToBag(product);
    setAddedToBag(true);
  };

  return (
    <div className="space-y-4 pt-2">
      <div className="rounded border border-neutral-line bg-neutral-surface px-3.5 py-2.5 text-[13px] text-neutral-muted">
        <strong className="font-semibold text-neutral-ink">TEST MODE:</strong> demo checkout only ·
        no real payment or Razorpay charge is processed.
      </div>

      {testBought && (
        <div
          role="status"
          aria-live="polite"
          className="rounded border border-status-haan/30 bg-status-haan-tint p-4 space-y-1 text-sm text-neutral-ink"
        >
          <p className="font-semibold text-status-haan inline-flex items-center gap-1.5">
            <Check size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>TEST MODE order confirmed (demo)</span>
          </p>
          <p className="tabular-nums">
            {product.title} · {formatRupees(product.priceInr)} — simulated test order recorded locally.
          </p>
        </div>
      )}

      <div className="flex flex-col sm:flex-row gap-3">
        <Button variant="primary" fullWidth onClick={handleTestBuy} className="h-14">
          <span>Buy · {formatRupees(product.priceInr)} (TEST MODE)</span>
        </Button>

        <Button variant="secondary" fullWidth onClick={handleAddToBag} className="h-14">
          <ShoppingBag size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>{addedToBag ? "Added to test bag" : "Add to bag"}</span>
        </Button>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <LinkButton href="/inquiry" variant="secondary" fullWidth>
          <Handshake size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Send bulk inquiry</span>
        </LinkButton>
        <LinkButton href={`/story/${product.id}`} variant="secondary" fullWidth>
          <QrCode size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>View story card</span>
        </LinkButton>
      </div>
    </div>
  );
}
