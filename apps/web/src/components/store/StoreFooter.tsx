import Link from "next/link";

export function StoreFooter() {
  return (
    <footer className="bg-neutral-canvas border-t border-neutral-line mt-auto pb-safe">
      <div className="max-w-[1340px] mx-auto px-4 lg:px-8 py-8 flex flex-col sm:flex-row sm:items-center justify-between gap-6">
        <div className="space-y-1">
          <div className="text-base font-semibold text-neutral-ink">hastakshar</div>
          <p className="text-sm text-neutral-muted">
            <span lang="hi">हस्ताक्षर</span> · the maker&apos;s signature, carried all the way to the
            buyer.
          </p>
          <p className="text-[13px] text-neutral-muted">Sample products · demo data</p>
        </div>

        <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
          <Link
            href="/shop"
            className="inline-flex items-center min-h-[44px] text-neutral-body hover:text-neutral-ink"
          >
            Shop
          </Link>
          <Link
            href="/story/ikat-dupatta"
            className="inline-flex items-center min-h-[44px] text-neutral-body hover:text-neutral-ink"
          >
            Story card
          </Link>
          <Link
            href="/inquiry"
            className="inline-flex items-center min-h-[44px] text-neutral-body hover:text-neutral-ink"
          >
            Bulk inquiry
          </Link>
          <Link
            href="/talk"
            className="inline-flex items-center min-h-[44px] text-neutral-body hover:text-neutral-ink"
          >
            Artisan app
          </Link>
          <Link
            href="/admin"
            className="inline-flex items-center min-h-[44px] text-neutral-body hover:text-neutral-ink"
          >
            Admin console
          </Link>
        </nav>
      </div>
    </footer>
  );
}
