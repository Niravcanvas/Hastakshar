"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { CircleAlert, Search, ShoppingBag, Trash2, X } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { Button, LinkButton } from "@/components/Button";
import { ApiError, createIdempotencyKey, createPublicCheckout } from "@/lib/api";
import { formatOptionalRupees, formatRupees, parseRupeeNumber } from "@/lib/format";
import { getPublicMakerName } from "@/lib/publicPiece";
import { cn } from "@/lib/utils";
import { useStore } from "./StoreContext";

const DESKTOP_NAV = [
  { href: "/shop", label: "Shop", matchPrefix: "/shop" },
  { href: "/shop#makers", label: "Makers", matchPrefix: null },
  { href: "/shop#how-verified", label: "How it is verified", matchPrefix: null },
] as const;

export function StoreHeader() {
  const pathname = usePathname();
  const router = useRouter();
  const { searchQuery, setSearchQuery, bagItems, removeFromBag, clearBag } = useStore();
  const [mobileSearchOpen, setMobileSearchOpen] = useState(false);
  const [bagOpen, setBagOpen] = useState(false);
  const [buyerName, setBuyerName] = useState("");
  const [buyerContact, setBuyerContact] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [checkoutError, setCheckoutError] = useState<string | null>(null);
  const [checkoutReceipt, setCheckoutReceipt] = useState<{
    orders: { orderId: string; amountInr: string; testMode: boolean }[];
  } | null>(null);

  const bagDialogRef = useRef<HTMLDialogElement>(null);
  const mobileSearchInputRef = useRef<HTMLInputElement>(null);

  const totalCount = bagItems.reduce((sum, item) => sum + item.quantity, 0);
  const totalInr = bagItems.reduce(
    (sum, item) => sum + (parseRupeeNumber(item.product.price_inr) ?? 0) * item.quantity,
    0
  );

  const openBag = () => {
    setCheckoutReceipt(null);
    setCheckoutError(null);
    bagDialogRef.current?.showModal();
    setBagOpen(true);
  };

  const closeBag = () => {
    bagDialogRef.current?.close();
    setBagOpen(false);
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (pathname !== "/shop") {
      router.push("/shop");
    }
  };

  const toggleMobileSearch = () => {
    setMobileSearchOpen((prev) => {
      const next = !prev;
      if (next) {
        requestAnimationFrame(() => mobileSearchInputRef.current?.focus());
      }
      return next;
    });
  };

  const handleBagCheckout = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (submitting || bagItems.length === 0) return;

    const name = buyerName.trim();
    const contact = buyerContact.trim();
    if (!name || !contact) {
      setCheckoutError("Enter your name and phone or email.");
      return;
    }

    setSubmitting(true);
    setCheckoutError(null);
    try {
      const orders: { orderId: string; amountInr: string; testMode: boolean }[] = [];
      for (const item of bagItems) {
        const res = await createPublicCheckout(
          {
            piece_id: item.product.id,
            buyer_name: name,
            buyer_contact: contact,
          },
          createIdempotencyKey()
        );
        orders.push({
          orderId: res.razorpay_order_id,
          amountInr: res.amount_inr,
          testMode: res.test_mode,
        });
      }
      clearBag();
      setCheckoutReceipt({ orders });
    } catch (err) {
      if (err instanceof ApiError) {
        setCheckoutError(err.isUnavailable ? "Checkout is not available yet." : err.message);
      } else {
        setCheckoutError("Could not start checkout.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <header className="sticky top-0 z-30 bg-neutral-canvas border-b border-neutral-line pt-safe">
      <div className="max-w-[1340px] mx-auto px-4 lg:px-8 min-h-[60px] flex items-center justify-between gap-4">
        <div className="flex items-center gap-8 min-w-0">
          <Link
            href="/shop"
            className="inline-flex items-center gap-2 min-h-[48px] text-neutral-ink font-semibold text-lg tracking-tight shrink-0"
          >
            <BrandMark size={22} />
            <span>hastakshar</span>
          </Link>

          <nav aria-label="Primary" className="hidden lg:flex items-center gap-1">
            {DESKTOP_NAV.map((item) => {
              const active =
                item.matchPrefix !== null &&
                (pathname === item.matchPrefix || pathname.startsWith(`${item.matchPrefix}/`));
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "inline-flex items-center min-h-[44px] px-3 rounded text-sm font-medium transition-colors whitespace-nowrap",
                    active
                      ? "bg-neutral-sunken text-neutral-ink"
                      : "text-neutral-body hover:text-neutral-ink hover:bg-neutral-surface"
                  )}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-1 lg:hidden">
          <button
            type="button"
            onClick={toggleMobileSearch}
            aria-expanded={mobileSearchOpen}
            aria-controls="mobile-store-search"
            aria-label={mobileSearchOpen ? "Close search" : "Search handmade pieces"}
            className="inline-flex items-center justify-center min-h-[48px] min-w-[48px] rounded text-neutral-ink hover:bg-neutral-surface"
          >
            {mobileSearchOpen ? (
              <X size={20} strokeWidth={1.75} aria-hidden="true" />
            ) : (
              <Search size={20} strokeWidth={1.75} aria-hidden="true" />
            )}
          </button>
        </div>

        <div className="hidden lg:flex items-center gap-3">
          <search>
            <form onSubmit={handleSearchSubmit} className="relative flex items-center">
              <label htmlFor="desktop-store-search" className="visually-hidden">
                Search crafts or makers
              </label>
              <Search
                size={16}
                strokeWidth={1.75}
                className="pointer-events-none absolute left-3 text-neutral-muted"
                aria-hidden="true"
              />
              <input
                id="desktop-store-search"
                name="q"
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search crafts, makers..."
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
                className="w-60 min-h-[40px] pl-9 pr-3 py-1.5 rounded border border-neutral-line-strong bg-neutral-sunken text-sm text-neutral-ink placeholder:text-neutral-muted focus:bg-neutral-canvas"
              />
            </form>
          </search>

          <button
            type="button"
            onClick={openBag}
            aria-expanded={bagOpen}
            aria-controls="store-bag-dialog"
            aria-label={`Shopping bag, ${totalCount} ${totalCount === 1 ? "item" : "items"}`}
            className="relative inline-flex items-center justify-center gap-1.5 min-h-[44px] min-w-[44px] px-2.5 rounded border border-neutral-line bg-neutral-canvas text-neutral-ink hover:border-neutral-line-strong"
          >
            <ShoppingBag size={20} strokeWidth={1.75} aria-hidden="true" />
            {totalCount > 0 && (
              <span className="text-[13px] font-semibold tabular-nums">{totalCount}</span>
            )}
          </button>
        </div>
      </div>

      {mobileSearchOpen && (
        <div id="mobile-store-search" className="lg:hidden border-t border-neutral-line bg-neutral-canvas px-4 py-3">
          <search>
            <form onSubmit={handleSearchSubmit} className="flex items-center gap-2">
              <label htmlFor="mobile-search-input" className="visually-hidden">
                Search crafts or makers
              </label>
              <input
                ref={mobileSearchInputRef}
                id="mobile-search-input"
                name="q"
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search crafts, makers..."
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
                className="flex-1 min-h-[44px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-sunken text-base text-neutral-ink placeholder:text-neutral-muted"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery("")}
                  className="min-h-[44px] px-3 rounded border border-neutral-line-strong text-sm font-medium text-neutral-ink"
                >
                  Clear
                </button>
              )}
            </form>
          </search>
        </div>
      )}

      <dialog
        ref={bagDialogRef}
        id="store-bag-dialog"
        aria-labelledby="bag-dialog-title"
        onClose={() => setBagOpen(false)}
        onClick={(e) => {
          if (e.target === bagDialogRef.current) closeBag();
        }}
        className="m-auto w-[min(92vw,440px)] rounded border border-neutral-line-strong bg-neutral-canvas p-0 text-neutral-body backdrop:bg-neutral-ink/30"
      >
        <div className="p-5 space-y-4">
          <div className="flex items-start justify-between gap-3 border-b border-neutral-line pb-3">
            <div>
              <h2 id="bag-dialog-title" className="text-lg font-semibold text-neutral-ink">
                Your bag
              </h2>
              <p className="text-[13px] text-neutral-muted">
                Test mode checkout · no live charge
              </p>
            </div>
            <button
              type="button"
              onClick={closeBag}
              aria-label="Close bag"
              className="inline-flex items-center justify-center min-h-[44px] min-w-[44px] rounded border border-neutral-line text-neutral-ink hover:bg-neutral-surface"
            >
              <X size={18} strokeWidth={1.75} aria-hidden="true" />
            </button>
          </div>

          {checkoutReceipt ? (
            <div className="rounded border border-status-haan/30 bg-status-haan-tint p-4 space-y-2 text-sm text-neutral-ink">
              <p className="font-semibold text-status-haan">
                Order created {checkoutReceipt.orders.some((o) => o.testMode) ? "(Test mode)" : ""}
              </p>
              <ul className="space-y-1 font-mono text-xs">
                {checkoutReceipt.orders.map((ord) => (
                  <li key={ord.orderId}>
                    {ord.orderId} · {formatOptionalRupees(ord.amountInr)}
                  </li>
                ))}
              </ul>
            </div>
          ) : bagItems.length === 0 ? (
            <div className="py-4 space-y-3 text-sm text-neutral-muted">
              <p>Your bag is empty.</p>
              <LinkButton href="/shop" variant="secondary" onClick={closeBag}>
                Browse pieces
              </LinkButton>
            </div>
          ) : (
            <form onSubmit={(e) => void handleBagCheckout(e)} className="space-y-4">
              <ul className="divide-y divide-neutral-line">
                {bagItems.map(({ product, quantity }) => (
                  <li key={product.id} className="py-3 flex items-center justify-between gap-3">
                    <div className="min-w-0">
                      <div className="font-medium text-neutral-ink truncate">
                        {product.title ?? product.id}
                      </div>
                      <div className="text-[13px] text-neutral-muted tabular-nums">
                        {getPublicMakerName(product)} · {quantity} ×{" "}
                        {formatOptionalRupees(product.price_inr)}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => removeFromBag(product.id)}
                      aria-label={`Remove ${product.title ?? product.id}`}
                      className="inline-flex items-center justify-center min-h-[44px] min-w-[44px] rounded border border-neutral-line text-neutral-muted hover:text-neutral-ink"
                    >
                      <Trash2 size={16} strokeWidth={1.75} aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>

              <div className="space-y-2.5 border-t border-neutral-line pt-3">
                <div className="space-y-1">
                  <label htmlFor="bag-buyer-name" className="block text-xs font-medium text-neutral-ink">
                    Your name
                  </label>
                  <input
                    id="bag-buyer-name"
                    type="text"
                    required
                    value={buyerName}
                    onChange={(e) => setBuyerName(e.target.value)}
                    autoComplete="name"
                    className="w-full min-h-[44px] px-3 rounded border border-neutral-line-strong text-sm text-neutral-ink"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="bag-buyer-contact" className="block text-xs font-medium text-neutral-ink">
                    Phone or email
                  </label>
                  <input
                    id="bag-buyer-contact"
                    type="text"
                    required
                    value={buyerContact}
                    onChange={(e) => setBuyerContact(e.target.value)}
                    autoComplete="tel"
                    className="w-full min-h-[44px] px-3 rounded border border-neutral-line-strong text-sm text-neutral-ink"
                  />
                </div>
              </div>

              {checkoutError ? (
                <div
                  role="alert"
                  className="flex items-start gap-2 p-2.5 rounded border border-status-na/30 bg-status-na-tint text-status-na text-xs font-medium"
                >
                  <CircleAlert size={16} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
                  <span>{checkoutError}</span>
                </div>
              ) : null}

              <div className="border-t border-neutral-line pt-3 flex items-center justify-between text-base font-semibold text-neutral-ink tabular-nums">
                <span>Total</span>
                <span>{formatRupees(totalInr)}</span>
              </div>

              <Button type="submit" variant="primary" fullWidth disabled={submitting}>
                {submitting ? "Creating order…" : `Checkout (Test mode) · ${formatRupees(totalInr)}`}
              </Button>
            </form>
          )}
        </div>
      </dialog>
    </header>
  );
}
