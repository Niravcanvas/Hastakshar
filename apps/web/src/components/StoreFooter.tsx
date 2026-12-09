import Link from "next/link";

export function StoreFooter() {
  return (
    <footer className="bg-neutral-canvas border-t border-neutral-line mt-auto pb-safe">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-10 py-10 grid grid-cols-1 sm:grid-cols-3 gap-8">
        <div>
          <div className="text-base font-semibold text-neutral-ink">hastakshar</div>
          <p className="mt-2 text-sm text-neutral-muted">
            <span lang="hi">हस्ताक्षर</span> · the maker&apos;s signature, carried all the way to the
            buyer.
          </p>
        </div>

        <nav aria-label="Buyer links" className="flex flex-col gap-1">
          <div className="text-[13px] font-medium text-neutral-muted mb-1">Storefront</div>
          <Link
            href="/shop"
            className="inline-flex items-center min-h-[48px] text-sm text-neutral-body hover:text-neutral-ink"
          >
            Browse handmade pieces
          </Link>
          <Link
            href="/inquiry"
            className="inline-flex items-center min-h-[48px] text-sm text-neutral-body hover:text-neutral-ink"
          >
            Send a bulk inquiry
          </Link>
          <Link
            href="/story/sample-ikat"
            className="inline-flex items-center min-h-[48px] text-sm text-neutral-body hover:text-neutral-ink"
          >
            Sample provenance story
          </Link>
        </nav>

        <nav aria-label="Workspace links" className="flex flex-col gap-1">
          <div className="text-[13px] font-medium text-neutral-muted mb-1">Platform</div>
          <Link
            href="/talk"
            className="inline-flex items-center min-h-[48px] text-sm text-neutral-body hover:text-neutral-ink"
          >
            Artisan voice app
          </Link>
          <Link
            href="/admin"
            className="inline-flex items-center min-h-[48px] text-sm text-neutral-body hover:text-neutral-ink"
          >
            Impact &amp; approvals console
          </Link>
        </nav>
      </div>
    </footer>
  );
}
