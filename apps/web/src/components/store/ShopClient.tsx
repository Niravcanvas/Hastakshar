"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { BadgeCheck, MapPin, ShieldCheck, X } from "lucide-react";
import { CraftTag } from "@/components/CraftTag";
import { StateArt } from "@/components/StateArt";
import type { PublicPiece } from "@/lib/api";
import { formatOptionalRupees, parseRupeeNumber } from "@/lib/format";
import {
  getPublicCluster,
  getPublicCraft,
  getPublicMakerName,
  getPublicPhotoUrl,
  threadForCraft,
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

  return (
    <div lang="en" className="max-w-[1340px] mx-auto px-4 lg:px-8 py-5 lg:py-8 space-y-10">
      <div className="lg:grid lg:grid-cols-[220px_minmax(0,1fr)] lg:gap-8 items-start">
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

          {craftOptions.length > 0 ? (
            <fieldset className="space-y-1">
              <legend className="text-[13px] font-semibold text-neutral-ink mb-2">Craft</legend>
              {craftOptions.map((craft) => {
                const id = `filter-craft-${craft.toLowerCase().replace(/\s+/g, "-")}`;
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
          ) : null}

          {clusterOptions.length > 0 ? (
            <fieldset className="space-y-1 pt-4 border-t border-neutral-line">
              <legend className="text-[13px] font-semibold text-neutral-ink mb-2">Cluster</legend>
              {clusterOptions.map((cluster) => {
                const id = `filter-cluster-${cluster.toLowerCase().replace(/\s+/g, "-")}`;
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
          ) : null}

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

        <div className="min-w-0 space-y-5">
          <header className="space-y-2">
            <h1 className="text-2xl lg:text-[28px] font-semibold text-neutral-ink leading-tight">
              Handmade, by the maker
            </h1>
            <p className="text-sm lg:text-base text-neutral-body">
              Every piece carries a signature you can check.
            </p>
          </header>

          {craftOptions.length > 0 ? (
            <div
              role="group"
              aria-label="Filter by craft"
              className="flex lg:hidden items-center gap-2 overflow-x-auto scrollbar-none pb-1"
            >
              {craftOptions.map((craft) => {
                const pressed = selectedCrafts.includes(craft);
                return (
                  <button
                    key={craft}
                    type="button"
                    aria-pressed={pressed}
                    onClick={() => setSelectedCrafts((prev) => toggleInList(prev, craft))}
                    className={cn(
                      "inline-flex items-center min-h-[44px] rounded border px-1.5 py-1 shrink-0 transition-colors",
                      pressed
                        ? "border-neutral-ink bg-neutral-sunken"
                        : "border-transparent bg-transparent hover:bg-neutral-surface"
                    )}
                  >
                    <CraftTag label={craft.toLowerCase()} thread={threadForCraft(craft)} />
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
          ) : null}

          {hasActiveFilters && initialPieces.length > 0 && (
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

          {status === "unavailable" ? (
            <div className="border border-neutral-line rounded bg-neutral-surface p-8 text-center space-y-2">
              <p className="text-base font-medium text-neutral-ink">
                Storefront catalog is not available yet.
              </p>
            </div>
          ) : status === "error" ? (
            <div className="border border-status-na/30 rounded bg-status-na-tint p-8 text-center space-y-2 text-status-na">
              <p className="text-base font-medium">
                {errorMessage || "Could not load published pieces."}
              </p>
            </div>
          ) : initialPieces.length === 0 ? (
            <div className="border border-neutral-line rounded bg-neutral-surface p-8 text-center space-y-3">
              <StateArt name="plant" />
              <p className="text-base font-medium text-neutral-ink">No published pieces yet.</p>
              <p className="text-sm text-neutral-muted">
                Pieces appear here once an artisan approves and publishes them.
              </p>
            </div>
          ) : filteredProducts.length === 0 ? (
            <div className="border border-neutral-line rounded bg-neutral-surface p-8 text-center space-y-3">
              <p className="text-base font-medium text-neutral-ink">
                No pieces match these filters.
              </p>
              <button
                type="button"
                onClick={clearAllFilters}
                className="inline-flex items-center justify-center min-h-[44px] px-4 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-sm font-medium text-neutral-ink hover:border-neutral-ink"
              >
                Show all {initialPieces.length} pieces
              </button>
            </div>
          ) : (
            <section
              aria-label="Catalogue"
              className="grid grid-cols-2 lg:grid-cols-4 gap-3 lg:gap-4"
            >
              {filteredProducts.map((piece) => {
                const title = piece.title ?? "Handmade piece";
                const craft = getPublicCraft(piece);
                const makerName = getPublicMakerName(piece);
                const cluster = getPublicCluster(piece);
                const photoUrl = getPublicPhotoUrl(piece);

                return (
                  <Link
                    key={piece.id}
                    href={`/shop/${encodeURIComponent(piece.id)}`}
                    className="group block min-w-0 rounded border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong transition-colors"
                  >
                    <article className="flex flex-col h-full">
                      <div className="aspect-square w-full bg-neutral-surface border-b border-neutral-line overflow-hidden flex flex-col items-center justify-center text-center">
                        {photoUrl ? (
                          <img
                            src={photoUrl}
                            alt={title}
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <span
                            className="text-3xl font-medium text-neutral-muted select-none"
                            aria-hidden="true"
                          >
                            {title.charAt(0).toUpperCase()}
                          </span>
                        )}
                      </div>

                      <div className="p-3 flex-1 flex flex-col justify-between gap-2.5">
                        <div className="space-y-1.5">
                          <div className="flex flex-col lg:flex-row lg:items-baseline lg:justify-between gap-0.5 lg:gap-2">
                            <h2 className="text-sm lg:text-[15px] font-semibold text-neutral-ink leading-snug group-hover:underline truncate">
                              {title}
                            </h2>
                            <span className="text-sm lg:text-[15px] font-semibold text-neutral-ink tabular-nums shrink-0">
                              {formatOptionalRupees(piece.price_inr)}
                            </span>
                          </div>

                          <p className="inline-flex items-center gap-1.5 text-[13px] text-neutral-muted min-w-0">
                            <MapPin
                              size={14}
                              strokeWidth={1.75}
                              className="lg:hidden shrink-0 text-neutral-muted"
                              aria-hidden="true"
                            />
                            {piece.truth_lock_passed ? (
                              <BadgeCheck
                                size={15}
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

                        <div className="hidden lg:block pt-1">
                          <CraftTag label={craft.toLowerCase()} thread={threadForCraft(craft)} />
                        </div>
                      </div>
                    </article>
                  </Link>
                );
              })}
            </section>
          )}
        </div>
      </div>

      <div className="border-t border-neutral-line pt-8 grid grid-cols-1 md:grid-cols-2 gap-6">
        <section id="makers" className="border border-neutral-line rounded bg-neutral-canvas p-5 space-y-2">
          <h2 className="text-base font-semibold text-neutral-ink">Direct from the maker</h2>
          <p className="text-sm text-neutral-body">
            Every published piece carries the maker&apos;s name, cluster, and signed provenance
            card so buyers know who wove it.
          </p>
          <Link
            href="/talk"
            className="inline-flex items-center min-h-[44px] text-sm font-medium text-thread-indigo-ink hover:underline"
          >
            Open artisan voice app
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
