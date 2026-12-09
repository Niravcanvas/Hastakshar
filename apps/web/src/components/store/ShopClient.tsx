"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { BadgeCheck, MapPin, ShieldCheck, X } from "lucide-react";
import { CraftTag } from "@/components/CraftTag";
import { formatRupees } from "@/lib/format";
import { cn } from "@/lib/utils";
import {
  CLUSTER_FILTER_OPTIONS,
  CRAFT_FILTER_OPTIONS,
  DEMO_PRODUCTS,
  MOBILE_CRAFT_CHIPS,
  PRICE_FILTER_OPTIONS,
  type ClusterFilter,
  type CraftName,
  type PriceBucketId,
} from "./demoCatalog";
import { useStore } from "./StoreContext";

function toggleInList<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

export function ShopClient() {
  const { searchQuery, setSearchQuery } = useStore();
  const [selectedCrafts, setSelectedCrafts] = useState<CraftName[]>([]);
  const [selectedClusters, setSelectedClusters] = useState<ClusterFilter[]>([]);
  const [selectedPriceBuckets, setSelectedPriceBuckets] = useState<PriceBucketId[]>([]);

  const filteredProducts = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();

    return DEMO_PRODUCTS.filter((product) => {
      if (selectedCrafts.length > 0 && !selectedCrafts.includes(product.craft)) {
        return false;
      }
      if (
        selectedClusters.length > 0 &&
        !selectedClusters.includes(product.clusterShort as ClusterFilter)
      ) {
        return false;
      }
      if (selectedPriceBuckets.length > 0) {
        const matchesBucket = selectedPriceBuckets.some((bucketId) => {
          const bucket = PRICE_FILTER_OPTIONS.find((opt) => opt.id === bucketId);
          return bucket ? bucket.matches(product.priceInr) : false;
        });
        if (!matchesBucket) return false;
      }
      if (q) {
        const haystack =
          `${product.title} ${product.craft} ${product.makerName} ${product.clusterFull}`.toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });
  }, [searchQuery, selectedCrafts, selectedClusters, selectedPriceBuckets]);

  const hasActiveFilters =
    selectedCrafts.length > 0 ||
    selectedClusters.length > 0 ||
    selectedPriceBuckets.length > 0 ||
    searchQuery.trim().length > 0;

  const clearAllFilters = () => {
    setSelectedCrafts([]);
    setSelectedClusters([]);
    setSelectedPriceBuckets([]);
    setSearchQuery("");
  };

  return (
    <div lang="en" className="max-w-[1340px] mx-auto px-4 lg:px-8 py-5 lg:py-8 space-y-10">
      <div className="lg:grid lg:grid-cols-[220px_minmax(0,1fr)] lg:gap-8 items-start">
        {/* Desktop left filter column (220px) */}
        <aside aria-label="Product filters" className="hidden lg:block space-y-6">
          <div className="flex items-center justify-between gap-2 pb-2 border-b border-neutral-line">
            <h2 className="text-sm font-semibold text-neutral-ink">Filters</h2>
            {hasActiveFilters && (
              <button
                type="button"
                onClick={clearAllFilters}
                className="text-[13px] font-medium text-thread-indigo-ink hover:underline"
              >
                Clear all
              </button>
            )}
          </div>

          <fieldset className="space-y-1">
            <legend className="text-[13px] font-semibold text-neutral-ink mb-2">Craft</legend>
            {CRAFT_FILTER_OPTIONS.map((craft) => {
              const id = `filter-craft-${craft.toLowerCase()}`;
              const checked = selectedCrafts.includes(craft);
              return (
                <label
                  key={craft}
                  htmlFor={id}
                  className="flex items-center gap-2.5 min-h-[40px] px-1 -mx-1 rounded text-sm text-neutral-body hover:text-neutral-ink cursor-pointer"
                >
                  <input
                    id={id}
                    type="checkbox"
                    checked={checked}
                    onChange={() => setSelectedCrafts((prev) => toggleInList(prev, craft))}
                    className="w-4 h-4 rounded border-neutral-line-strong accent-neutral-ink cursor-pointer shrink-0"
                  />
                  <span>{craft}</span>
                </label>
              );
            })}
          </fieldset>

          <fieldset className="space-y-1 pt-4 border-t border-neutral-line">
            <legend className="text-[13px] font-semibold text-neutral-ink mb-2">Cluster</legend>
            {CLUSTER_FILTER_OPTIONS.map((cluster) => {
              const id = `filter-cluster-${cluster.toLowerCase()}`;
              const checked = selectedClusters.includes(cluster);
              return (
                <label
                  key={cluster}
                  htmlFor={id}
                  className="flex items-center gap-2.5 min-h-[40px] px-1 -mx-1 rounded text-sm text-neutral-body hover:text-neutral-ink cursor-pointer"
                >
                  <input
                    id={id}
                    type="checkbox"
                    checked={checked}
                    onChange={() => setSelectedClusters((prev) => toggleInList(prev, cluster))}
                    className="w-4 h-4 rounded border-neutral-line-strong accent-neutral-ink cursor-pointer shrink-0"
                  />
                  <span>{cluster}</span>
                </label>
              );
            })}
          </fieldset>

          <fieldset className="space-y-1 pt-4 border-t border-neutral-line">
            <legend className="text-[13px] font-semibold text-neutral-ink mb-2">Price</legend>
            {PRICE_FILTER_OPTIONS.map((bucket) => {
              const id = `filter-price-${bucket.id}`;
              const checked = selectedPriceBuckets.includes(bucket.id);
              return (
                <label
                  key={bucket.id}
                  htmlFor={id}
                  className="flex items-center gap-2.5 min-h-[40px] px-1 -mx-1 rounded text-sm text-neutral-body hover:text-neutral-ink cursor-pointer"
                >
                  <input
                    id={id}
                    type="checkbox"
                    checked={checked}
                    onChange={() =>
                      setSelectedPriceBuckets((prev) => toggleInList(prev, bucket.id))
                    }
                    className="w-4 h-4 rounded border-neutral-line-strong accent-neutral-ink cursor-pointer shrink-0"
                  />
                  <span className="tabular-nums">{bucket.label}</span>
                </label>
              );
            })}
          </fieldset>
        </aside>

        {/* Main storefront column */}
        <div className="min-w-0 space-y-5">
          <header className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h1 className="text-2xl lg:text-[28px] font-semibold text-neutral-ink leading-tight">
                Handmade, by the maker
              </h1>
              <span className="inline-flex items-center px-2.5 py-1 rounded border border-neutral-line bg-neutral-sunken text-[13px] font-medium text-neutral-muted">
                Sample products · demo data
              </span>
            </div>
            <p className="text-sm lg:text-base text-neutral-body">
              Every piece carries a signature you can check.
            </p>
          </header>

          {/* Mobile (< 1024px) filter chips */}
          <div
            role="group"
            aria-label="Filter by craft"
            className="flex lg:hidden items-center gap-2 overflow-x-auto scrollbar-none pb-1"
          >
            {MOBILE_CRAFT_CHIPS.map((chip) => {
              const pressed = selectedCrafts.includes(chip.craft);
              return (
                <button
                  key={chip.craft}
                  type="button"
                  aria-pressed={pressed}
                  onClick={() => setSelectedCrafts((prev) => toggleInList(prev, chip.craft))}
                  className={cn(
                    "inline-flex items-center min-h-[44px] rounded border px-1.5 py-1 shrink-0 transition-colors",
                    pressed
                      ? "border-neutral-ink bg-neutral-sunken"
                      : "border-transparent bg-transparent hover:bg-neutral-surface"
                  )}
                >
                  <CraftTag label={chip.label} thread={chip.thread} />
                </button>
              );
            })}

            {hasActiveFilters && (
              <button
                type="button"
                onClick={clearAllFilters}
                className="inline-flex items-center gap-1 min-h-[44px] px-3 rounded border border-neutral-line-strong text-[13px] font-medium text-neutral-ink shrink-0"
              >
                <X size={14} strokeWidth={1.75} aria-hidden="true" />
                <span>Clear</span>
              </button>
            )}
          </div>

          {/* Live result summary when filters active */}
          {hasActiveFilters && (
            <div
              role="status"
              aria-live="polite"
              className="flex flex-wrap items-center justify-between gap-2 text-[13px] text-neutral-muted border-y border-neutral-line py-2"
            >
              <span className="tabular-nums">
                Showing {filteredProducts.length} of {DEMO_PRODUCTS.length} sample pieces
              </span>
              <button
                type="button"
                onClick={clearAllFilters}
                className="font-medium text-thread-indigo-ink hover:underline"
              >
                Reset filters
              </button>
            </div>
          )}

          {/* Product grid: 2 columns on mobile, 4 columns on desktop */}
          {filteredProducts.length === 0 ? (
            <div className="border border-neutral-line rounded bg-neutral-surface p-8 text-center space-y-3">
              <p className="text-base font-medium text-neutral-ink">
                No sample pieces match these filters.
              </p>
              <button
                type="button"
                onClick={clearAllFilters}
                className="inline-flex items-center justify-center min-h-[44px] px-4 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-sm font-medium text-neutral-ink hover:border-neutral-ink"
              >
                Show all {DEMO_PRODUCTS.length} pieces
              </button>
            </div>
          ) : (
            <section
              aria-label="Catalogue"
              className="grid grid-cols-2 lg:grid-cols-4 gap-3 lg:gap-4"
            >
              {filteredProducts.map((item) => (
                <Link
                  key={item.id}
                  href={`/shop/${item.id}`}
                  className="group block min-w-0 rounded border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong transition-colors"
                >
                  <article className="flex flex-col h-full">
                    <div className="aspect-square w-full bg-neutral-surface border-b border-neutral-line flex flex-col items-center justify-center p-4 text-center">
                      <span
                        className="text-3xl font-medium text-neutral-muted select-none"
                        aria-hidden="true"
                      >
                        {item.title.charAt(0)}
                      </span>
                      <span className="mt-1.5 text-[12px] text-neutral-muted">
                        Photo placeholder
                      </span>
                    </div>

                    <div className="p-3 flex-1 flex flex-col justify-between gap-2.5">
                      <div className="space-y-1.5">
                        {/* Mobile: stacked name + bold price; Desktop: single row */}
                        <div className="flex flex-col lg:flex-row lg:items-baseline lg:justify-between gap-0.5 lg:gap-2">
                          <h2 className="text-sm lg:text-[15px] font-semibold text-neutral-ink leading-snug group-hover:underline truncate">
                            {item.title}
                          </h2>
                          <span className="text-sm lg:text-[15px] font-semibold text-neutral-ink tabular-nums shrink-0">
                            {formatRupees(item.priceInr)}
                          </span>
                        </div>

                        <p className="inline-flex items-center gap-1.5 text-[13px] text-neutral-muted min-w-0">
                          <MapPin
                            size={14}
                            strokeWidth={1.75}
                            className="lg:hidden shrink-0 text-neutral-muted"
                            aria-hidden="true"
                          />
                          <BadgeCheck
                            size={15}
                            strokeWidth={1.75}
                            className="hidden lg:inline-block shrink-0 text-status-haan"
                            aria-hidden="true"
                          />
                          <span className="truncate">
                            {item.makerName} · {item.clusterShort}
                          </span>
                        </p>
                      </div>

                      <div className="hidden lg:block pt-1">
                        <CraftTag label={item.craft.toLowerCase()} thread={item.thread} />
                      </div>
                    </div>
                  </article>
                </Link>
              ))}
            </section>
          )}

          <p className="text-[13px] text-neutral-muted pt-1">Sample products · demo data</p>
        </div>
      </div>

      {/* Anchor targets for desktop top nav links */}
      <div className="border-t border-neutral-line pt-8 grid grid-cols-1 md:grid-cols-2 gap-6">
        <section id="makers" className="border border-neutral-line rounded bg-neutral-canvas p-5 space-y-2">
          <h2 className="text-base font-semibold text-neutral-ink">Makers in this demo</h2>
          <p className="text-sm text-neutral-body">
            Six weavers and craftspeople across Pochampally, Birbhum, Dhaka-Tangail, Kutch, and
            Patan. Every listing carries the maker&apos;s name, cluster, and voice card.
          </p>
          <Link
            href="/story/ikat-dupatta"
            className="inline-flex items-center min-h-[44px] text-sm font-medium text-thread-indigo-ink hover:underline"
          >
            Open Lakshmi&apos;s Pochampally story card
          </Link>
        </section>

        <section
          id="how-verified"
          className="border border-neutral-line rounded bg-neutral-canvas p-5 space-y-2"
        >
          <h2 className="text-base font-semibold text-neutral-ink inline-flex items-center gap-2">
            <ShieldCheck size={18} strokeWidth={1.75} className="text-status-haan" aria-hidden="true" />
            <span>How it is verified</span>
          </h2>
          <p className="text-sm text-neutral-body">
            Truth-Lock ensures every listed claim traces to the maker&apos;s photos or spoken words,
            and prices publish only after an explicit Haan approval.
          </p>
          <Link
            href="/inquiry"
            className="inline-flex items-center min-h-[44px] text-sm font-medium text-thread-indigo-ink hover:underline"
          >
            Send a bulk inquiry
          </Link>
        </section>
      </div>
    </div>
  );
}
