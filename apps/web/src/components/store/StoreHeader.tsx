"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Search, ShoppingBag, Trash2, X } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { Button, LinkButton } from "@/components/Button";
import { formatRupees } from "@/lib/format";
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
  const [testCheckoutDone, setTestCheckoutDone] = useState(false);
  const bagDialogRef = useRef<HTMLDialogElement>(null);
  const mobileSearchInputRef = useRef<HTMLInputElement>(null);

  const totalCount = bagItems.reduce((sum, item) => sum + item.quantity, 0);
  const totalInr = bagItems.reduce((sum, item) => sum + item.product.priceInr * item.quantity, 0);

  const openBag = () => {
    setTestCheckoutDone(false);
    bagDialogRef.current?.showModal();
    setBagOpen(true);
  };

  const closeBag = () => {
    bagDialogRef.current?.close();
    setBagOpen(false);
  };

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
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

        {/* Mobile (< 1024px): wordmark + search icon */}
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

        {/* Desktop (>= 1024px): search box + bag icon */}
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
                onChange={(e) => handleSearchChange(e.target.value)}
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
            aria-label={`Test shopping bag, ${totalCount} ${totalCount === 1 ? "item" : "items"}`}
            className="relative inline-flex items-center justify-center gap-1.5 min-h-[44px] min-w-[44px] px-2.5 rounded border border-neutral-line bg-neutral-canvas text-neutral-ink hover:border-neutral-line-strong"
          >
            <ShoppingBag size={20} strokeWidth={1.75} aria-hidden="true" />
            {totalCount > 0 && (
              <span className="text-[13px] font-semibold tabular-nums">{totalCount}</span>
            )}
          </button>
        </div>
      </div>

      {/* Expandable mobile search bar */}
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
                onChange={(e) => handleSearchChange(e.target.value)}
                placeholder="Search crafts, makers..."
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
                className="flex-1 min-h-[44px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-sunken text-base text-neutral-ink placeholder:text-neutral-muted"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => handleSearchChange("")}
                  className="min-h-[44px] px-3 rounded border border-neutral-line-strong text-sm font-medium text-neutral-ink"
                >
                  Clear
                </button>
              )}
            </form>
          </search>
        </div>
      )}

      {/* TEST MODE Bag dialog */}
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
                TEST MODE · demo checkout only, no real payment charged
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

          {testCheckoutDone ? (
            <div className="rounded border border-status-haan/30 bg-status-haan-tint p-4 space-y-2 text-sm text-neutral-ink">
              <p className="font-semibold text-status-haan">TEST MODE order recorded</p>
              <p>
                This is a static demo confirmation. No payment or ONDC order was submitted.
              </p>
            </div>
          ) : bagItems.length === 0 ? (
            <div className="py-4 space-y-3 text-sm text-neutral-muted">
              <p>Your test bag is empty. Open any piece to add it in TEST MODE.</p>
              <LinkButton href="/shop/ikat-dupatta" variant="secondary" onClick={closeBag}>
                Open Ikat dupatta
              </LinkButton>
            </div>
          ) : (
            <>
              <ul className="divide-y divide-neutral-line">
                {bagItems.map(({ product, quantity }) => (
                  <li key={product.id} className="py-3 flex items-center justify-between gap-3">
                    <div className="min-w-0">
                      <div className="font-medium text-neutral-ink truncate">{product.title}</div>
                      <div className="text-[13px] text-neutral-muted tabular-nums">
                        {product.makerName} · {quantity} × {formatRupees(product.priceInr)}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => removeFromBag(product.id)}
                      aria-label={`Remove ${product.title}`}
                      className="inline-flex items-center justify-center min-h-[44px] min-w-[44px] rounded border border-neutral-line text-neutral-muted hover:text-neutral-ink"
                    >
                      <Trash2 size={16} strokeWidth={1.75} aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>

              <div className="border-t border-neutral-line pt-3 flex items-center justify-between text-base font-semibold text-neutral-ink tabular-nums">
                <span>Total (TEST MODE)</span>
                <span>{formatRupees(totalInr)}</span>
              </div>

              <Button
                variant="primary"
                fullWidth
                onClick={() => {
                  clearBag();
                  setTestCheckoutDone(true);
                }}
              >
                Place TEST MODE order · {formatRupees(totalInr)}
              </Button>
            </>
          )}
        </div>
      </dialog>
    </header>
  );
}
