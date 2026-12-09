"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Image as ImageIcon, MapPin, X } from "lucide-react";
import { StateArt } from "@/components/StateArt";
import type { PublicPiece } from "@/lib/api";
import { formatOptionalRupees, parseRupeeNumber } from "@/lib/format";
import {
  getPublicCluster,
  getPublicCraft,
  getPublicMakerName,
  getPublicPhotoUrl,
} from "@/lib/publicPiece";
import { cn } from "@/lib/utils";
import { useStore } from "./StoreContext";

type PriceBucketId = "under-2000" | "2000-5000" | "over-5000";

const PRICE_FILTER_OPTIONS: {
  id: PriceBucketId;
  label: string;
  matches: (priceInr: number) => boolean;
}[] = [
  { id: "under-2000", label: "Under ₹2,000", matches: (p) => p < 2000 },
  { id: "2000-5000", label: "₹2,000 – ₹5,000", matches: (p) => p >= 2000 && p <= 5000 },
  { id: "over-5000", label: "Over ₹5,000", matches: (p) => p > 5000 },
];

function toggleInList<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

export interface ShopClientProps {
  initialPieces: PublicPiece[];
  status: "ok" | "unavailable" | "error";
  errorMessage?: string;
}

export function ShopClient({ initialPieces, status, errorMessage }: ShopClientProps) {
  const { searchQuery, setSearchQuery } = useStore();
  const [selectedCrafts, setSelectedCrafts] = useState<string[]>([]);
  const [selectedClusters, setSelectedClusters] = useState<string[]>([]);
  const [selectedPriceBuckets, setSelectedPriceBuckets] = useState<PriceBucketId[]>([]);

  const craftOptions = useMemo(() => {
    const set = new Set<string>();
    for (const piece of initialPieces) {
      set.add(getPublicCraft(piece));
    }
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [initialPieces]);

  const clusterOptions = useMemo(() => {
    const set = new Set<string>();
    for (const piece of initialPieces) {
      const cluster = getPublicCluster(piece);
      if (cluster) set.add(cluster);
    }
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [initialPieces]);

  const filteredProducts = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();

    return initialPieces.filter((piece) => {
      const craft = getPublicCraft(piece);
      const cluster = getPublicCluster(piece);
      const makerName = getPublicMakerName(piece);
      const priceNum = parseRupeeNumber(piece.price_inr);

      if (selectedCrafts.length > 0 && !selectedCrafts.includes(craft)) {
        return false;
      }
      if (selectedClusters.length > 0 && !selectedClusters.includes(cluster)) {
        return false;
      }
      if (selectedPriceBuckets.length > 0) {
        if (priceNum === null) return false;
        const matchesBucket = selectedPriceBuckets.some((bucketId) => {
          const bucket = PRICE_FILTER_OPTIONS.find((opt) => opt.id === bucketId);
          return bucket ? bucket.matches(priceNum) : false;
        });
        if (!matchesBucket) return false;
      }
      if (q) {
        const haystack = `${piece.title ?? ""} ${craft} ${makerName} ${cluster}`.toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });
  }, [initialPieces, searchQuery, selectedCrafts, selectedClusters, selectedPriceBuckets]);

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

  if (status === "unavailable") {
    return (
      <div lang="en" className="max-w-[1340px] mx-auto px-5 lg:px-10 py-16">
        <div className="max-w-md mx-auto border border-neutral-line rounded bg-neutral-surface p-8 text-center space-y-2">
          <h1 className="text-xl font-semibold text-neutral-ink">
            Storefront catalog is not available yet.
          </h1>
          <p className="text-sm text-neutral-muted">
            Please try again when the storefront service is running.
          </p>
        </div>
      </div>
    );
  }

  if (status === "error") {
    return (
      <div lang="en" className="max-w-[1340px] mx-auto px-5 lg:px-10 py-16">
        <div className="max-w-md mx-auto border border-status-na/30 rounded bg-status-na-tint p-8 text-center space-y-2 text-status-na">
          <h1 className="text-xl font-semibold">
            {errorMessage || "Could not load published pieces."}
          </h1>
        </div>
      </div>
    );
  }

  if (initialPieces.length === 0) {
    return (
      <div lang="en" className="max-w-[1340px] mx-auto px-5 lg:px-10 py-16 lg:py-24">
        <div className="max-w-md mx-auto text-center space-y-4">
          <StateArt name="plant" />
          <h1 className="text-2xl font-semibold text-neutral-ink">No pieces yet</h1>
          <p className="text-base text-neutral-body">
            When a maker approves a piece, it appears here.
          </p>
          <p className="visually-hidden">No published pieces yet.</p>
        </div>
      </div>
    );
  }

  return (
    <div lang="en" className="max-w-[1340px] mx-auto px-5 lg:px-10 py-6 lg:py-10">
      <div className="lg:grid lg:grid-cols-[200px_minmax(0,1fr)] lg:gap-10 items-start">
        <aside aria-label="Product filters" className="hidden lg:block space-y-6">
          <div className="flex items-center justify-between gap-2 pb-2">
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

          {craftOptions.length > 0 ? (
            <fieldset className="space-y-1">
              <legend className="text-[13px] font-medium text-neutral-muted mb-2">Craft</legend>
              {craftOptions.map((craft) => {
                const id = `filter-craft-${craft.toLowerCase().replace(/\s+/g, "-")}`;
                const checked = selectedCrafts.includes(craft);
                return (
                  <label
                    key={craft}
                    htmlFor={id}
                    className="flex items-center gap-2.5 min-h-[36px] px-1 -mx-1 rounded text-sm text-neutral-body hover:text-neutral-ink cursor-pointer"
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
          ) : null}

          {clusterOptions.length > 0 ? (
            <fieldset className="space-y-1 pt-2">
              <legend className="text-[13px] font-medium text-neutral-muted mb-2">Cluster</legend>
              {clusterOptions.map((cluster) => {
                const id = `filter-cluster-${cluster.toLowerCase().replace(/\s+/g, "-")}`;
                const checked = selectedClusters.includes(cluster);
                return (
                  <label
                    key={cluster}
                    htmlFor={id}
                    className="flex items-center gap-2.5 min-h-[36px] px-1 -mx-1 rounded text-sm text-neutral-body hover:text-neutral-ink cursor-pointer"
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
          ) : null}

          <fieldset className="space-y-1 pt-2">
            <legend className="text-[13px] font-medium text-neutral-muted mb-2">Price</legend>
            {PRICE_FILTER_OPTIONS.map((bucket) => {
              const id = `filter-price-${bucket.id}`;
              const checked = selectedPriceBuckets.includes(bucket.id);
              return (
                <label
                  key={bucket.id}
                  htmlFor={id}
                  className="flex items-center gap-2.5 min-h-[36px] px-1 -mx-1 rounded text-sm text-neutral-body hover:text-neutral-ink cursor-pointer"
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

        <div className="min-w-0 space-y-6">
          <header className="hidden lg:block space-y-1.5">
            <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
              Handmade, by the maker
            </h1>
            <p className="text-base text-neutral-body">
              Every piece carries a signature you can check.
            </p>
          </header>

          <h1 className="sr-only lg:hidden">Handmade, by the maker</h1>

          {craftOptions.length > 0 ? (
            <div
              role="group"
              aria-label="Filter by craft"
              className="flex lg:hidden items-center gap-5 overflow-x-auto scrollbar-none pb-1"
            >
              <button
                type="button"
                aria-pressed={selectedCrafts.length === 0}
                onClick={() => setSelectedCrafts([])}
                className={cn(
                  "inline-flex items-center min-h-[48px] text-base shrink-0 transition-colors",
                  selectedCrafts.length === 0
                    ? "font-medium text-neutral-ink underline underline-offset-8 decoration-2"
                    : "text-neutral-muted hover:text-neutral-ink"
                )}
              >
                All
              </button>

              {craftOptions.map((craft) => {
                const pressed = selectedCrafts.includes(craft);
                return (
                  <button
                    key={craft}
                    type="button"
                    aria-pressed={pressed}
                    onClick={() => setSelectedCrafts((prev) => toggleInList(prev, craft))}
                    className={cn(
                      "inline-flex items-center min-h-[48px] text-base shrink-0 transition-colors",
                      pressed
                        ? "font-medium text-neutral-ink underline underline-offset-8 decoration-2"
                        : "text-neutral-muted hover:text-neutral-ink"
                    )}
                  >
                    {craft}
                  </button>
                );
              })}

              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={clearAllFilters}
                  className="inline-flex items-center gap-1 min-h-[48px] px-3 rounded border border-neutral-line-strong text-[13px] font-medium text-neutral-ink shrink-0"
                >
                  <X size={14} strokeWidth={1.75} aria-hidden="true" />
                  <span>Clear</span>
                </button>
              )}
            </div>
          ) : null}

          {hasActiveFilters && (
            <div
              role="status"
              aria-live="polite"
              className="flex flex-wrap items-center justify-between gap-2 text-[13px] text-neutral-muted border-y border-neutral-line py-2"
            >
              <span className="tabular-nums">
                Showing {filteredProducts.length} of {initialPieces.length} pieces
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

          {filteredProducts.length === 0 ? (
            <div className="border border-neutral-line rounded bg-neutral-surface p-8 text-center space-y-3">
              <p className="text-base font-medium text-neutral-ink">
                No pieces match these filters.
              </p>
              <button
                type="button"
                onClick={clearAllFilters}
                className="inline-flex items-center justify-center min-h-[48px] px-4 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-sm font-medium text-neutral-ink hover:border-neutral-ink"
              >
                Show all {initialPieces.length} pieces
              </button>
            </div>
          ) : (
            <section
              aria-label="Catalogue"
              className="grid grid-cols-2 lg:grid-cols-4 gap-x-4 gap-y-6"
            >
              {filteredProducts.map((piece) => {
                const title = piece.title ?? "Handmade piece";
                const makerName = getPublicMakerName(piece);
                const cluster = getPublicCluster(piece);
                const photoUrl = getPublicPhotoUrl(piece);

                return (
                  <Link
                    key={piece.id}
                    href={`/shop/${encodeURIComponent(piece.id)}`}
                    className="group block min-w-0"
                  >
                    <article className="flex flex-col h-full">
                      <div className="aspect-square w-full rounded bg-neutral-sunken overflow-hidden flex items-center justify-center">
                        {photoUrl ? (
                          <img
                            src={photoUrl}
                            alt={title}
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <ImageIcon
                            size={28}
                            strokeWidth={1.5}
                            className="text-neutral-muted/60"
                            aria-hidden="true"
                          />
                        )}
                      </div>

                      <div className="mt-2.5 space-y-0.5">
                        <div className="flex flex-col lg:flex-row lg:items-baseline lg:justify-between gap-0.5 lg:gap-2">
                          <h2 className="text-sm lg:text-[15px] font-semibold text-neutral-ink leading-snug group-hover:underline truncate">
                            {title}
                          </h2>
                          <span className="text-sm lg:text-[15px] font-semibold text-neutral-ink tabular-nums shrink-0">
                            {formatOptionalRupees(piece.price_inr)}
                          </span>
                        </div>

                        <p className="inline-flex items-center gap-1.5 text-[13px] text-neutral-muted min-w-0 max-w-full">
                          <MapPin
                            size={14}
                            strokeWidth={1.75}
                            className="lg:hidden shrink-0 text-neutral-muted"
                            aria-hidden="true"
                          />
                          {piece.truth_lock_passed ? (
                            <CheckCircle2
                              size={14}
                              strokeWidth={1.75}
                              className="hidden lg:inline-block shrink-0 text-status-haan"
                              aria-hidden="true"
                            />
                          ) : null}
                          <span className="truncate">
                            {cluster ? `${makerName} · ${cluster}` : makerName}
                          </span>
                        </p>
                      </div>
                    </article>
                  </Link>
                );
              })}
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
