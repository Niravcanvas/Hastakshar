import type { Metadata } from "next";
import Link from "next/link";
import { Handshake } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { ProductCard, type StoreProductItem } from "@/components/ProductCard";

export const metadata: Metadata = {
  title: "Shop",
};

const CRAFT_FILTERS = [
  { href: "/shop", label: "All crafts", active: true },
  { href: "/shop?craft=ikat", label: "Ikat", active: false },
  { href: "/shop?craft=jamdani", label: "Jamdani", active: false },
  { href: "/shop?craft=tussar", label: "Tussar", active: false },
] as const;

const SAMPLE_CATALOG: StoreProductItem[] = [
  {
    id: "sample-ikat",
    title: "Indigo Double-Ikat Cotton Dupatta",
    craft: "Sambalpuri Ikat",
    thread: "lac",
    makerName: "Meera Devi",
    cluster: "Bargarh, Odisha",
    priceInr: 2600,
  },
  {
    id: "jamdani-stole",
    title: "Handspun Muslin Jamdani Stole",
    craft: "Dhakai Jamdani",
    thread: "indigo",
    makerName: "Ratan Basak",
    cluster: "Fulia, West Bengal",
    priceInr: 4200,
  },
  {
    id: "kanjeevaram-pallu",
    title: "Mulberry Silk Zari Border Saree",
    craft: "Kanjeevaram",
    thread: "lac",
    makerName: "Lakshmi N",
    cluster: "Kanchipuram, Tamil Nadu",
    priceInr: 18500,
  },
];

export default function ShopPage() {
  return (
    <div lang="en" className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-8">
      <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-neutral-line pb-6">
        <div className="space-y-2">
          <p className="text-[13px] font-medium text-neutral-muted">
            Direct from the maker&apos;s loom · ONDC sandbox &amp; storefront
          </p>
          <h1 className="text-3xl sm:text-[40px] font-semibold text-neutral-ink leading-tight">
            Verified handmade pieces
          </h1>
        </div>
        <LinkButton href="/inquiry" variant="secondary">
          <Handshake size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Bulk inquiry</span>
        </LinkButton>
      </header>

      <nav aria-label="Filter by craft" className="flex flex-wrap gap-2">
        {CRAFT_FILTERS.map((filter) => (
          <Link
            key={filter.label}
            href={filter.href}
            aria-current={filter.active ? "page" : undefined}
            className={
              filter.active
                ? "inline-flex items-center min-h-[48px] px-4 py-2 rounded border border-neutral-ink bg-neutral-ink text-neutral-canvas text-sm font-medium"
                : "inline-flex items-center min-h-[48px] px-4 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-neutral-body hover:border-neutral-ink hover:text-neutral-ink text-sm font-medium"
            }
          >
            {filter.label}
          </Link>
        ))}
      </nav>

      <section
        aria-label="Catalogue"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6"
      >
        {SAMPLE_CATALOG.map((item) => (
          <ProductCard key={item.id} item={item} />
        ))}
      </section>
    </div>
  );
}
