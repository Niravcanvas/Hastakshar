import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";

export function StoreFooter() {
  return (
    <footer className="bg-neutral-surface border-t border-neutral-line mt-auto pb-safe">
      <div className="max-w-[1200px] mx-auto px-5 lg:px-8 py-12 flex flex-col md:flex-row md:items-start justify-between gap-10">
        <div className="space-y-2 max-w-xs">
          <Link
            href="/"
            className="inline-flex items-center gap-2 text-base font-semibold text-neutral-ink tracking-tight"
          >
            <BrandMark size={20} />
            <span>hastakshar</span>
          </Link>
          <p className="text-[13px] text-neutral-muted">
            The maker&apos;s signature, carried to the buyer.
          </p>
        </div>

        <nav
          aria-label="Footer navigation"
          className="grid grid-cols-1 sm:grid-cols-2 gap-8 sm:gap-16 text-sm"
        >
          <div className="space-y-2">
            <div className="text-[13px] font-semibold text-neutral-ink">Buy</div>
            <ul className="space-y-1">
              <li>
                <Link
                  href="/shop"
                  className="inline-flex items-center min-h-[40px] sm:min-h-[32px] text-neutral-body hover:text-neutral-ink"
                >
                  Shop
                </Link>
              </li>
              <li>
                <Link
                  href="/inquiry"
                  className="inline-flex items-center min-h-[40px] sm:min-h-[32px] text-neutral-body hover:text-neutral-ink"
                >
                  Bulk inquiry
                </Link>
              </li>
              <li>
                <Link
                  href="/verify"
                  className="inline-flex items-center min-h-[40px] sm:min-h-[32px] text-neutral-body hover:text-neutral-ink"
                >
                  How it is verified
                </Link>
              </li>
            </ul>
          </div>

          <div className="space-y-2">
            <div className="text-[13px] font-semibold text-neutral-ink">Make</div>
            <ul className="space-y-1">
              <li>
                <Link
                  href="/signin"
                  className="inline-flex items-center min-h-[40px] sm:min-h-[32px] text-neutral-body hover:text-neutral-ink"
                >
                  Sign in
                </Link>
              </li>
              <li>
                <Link
                  href="/#how"
                  className="inline-flex items-center min-h-[40px] sm:min-h-[32px] text-neutral-body hover:text-neutral-ink"
                >
                  How it works
                </Link>
              </li>
            </ul>
          </div>
        </nav>
      </div>
    </footer>
  );
}
