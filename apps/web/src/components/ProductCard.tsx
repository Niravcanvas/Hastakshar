import Link from "next/link";
import { BadgeCheck, Volume2 } from "lucide-react";
import { formatRupees } from "@/lib/format";
import { CraftTag, type ThreadName } from "./CraftTag";

export interface StoreProductItem {
  id: string;
  title: string;
  craft: string;
  thread: ThreadName;
  makerName: string;
  cluster: string;
  priceInr: number;
}

export function ProductCard({ item }: { item: StoreProductItem }) {
  const monogram = item.title.charAt(0).toUpperCase();

  return (
    <Link
      href={`/shop/${item.id}`}
      className="group block rounded border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong transition-colors"
    >
      <div className="aspect-[4/5] bg-neutral-surface border-b border-neutral-line flex flex-col items-center justify-center p-6 text-center">
        <span
          className="text-4xl font-medium text-neutral-muted select-none"
          aria-hidden="true"
        >
          {monogram}
        </span>
        <span className="mt-2 text-[13px] text-neutral-muted">{item.craft}</span>
      </div>

      <div className="p-4 space-y-3">
        <div className="flex items-start justify-between gap-2">
          <CraftTag label={item.craft} thread={item.thread} />
          <span className="text-base font-semibold text-neutral-ink tabular-nums">
            {formatRupees(item.priceInr)}
          </span>
        </div>

        <div>
          <h2 className="text-base font-semibold text-neutral-ink leading-snug group-hover:underline">
            {item.title}
          </h2>
          <p className="mt-1 text-sm text-neutral-muted">
            {item.makerName} · {item.cluster}
          </p>
        </div>

        <div className="pt-2 border-t border-neutral-line flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px] font-medium text-neutral-body">
          <span className="inline-flex items-center gap-1.5">
            <BadgeCheck
              size={16}
              strokeWidth={1.75}
              className="text-status-haan"
              aria-hidden="true"
            />
            <span>Verified handmade</span>
          </span>
          <span className="inline-flex items-center gap-1.5 text-thread-indigo-ink">
            <Volume2 size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Hear the maker</span>
          </span>
        </div>
      </div>
    </Link>
  );
}
