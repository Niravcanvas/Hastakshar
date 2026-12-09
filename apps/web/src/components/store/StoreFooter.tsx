import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";

const FOOTER_COLUMNS = [
  {
    heading: "Buy",
    links: [
      { href: "/shop", label: "Shop" },
      { href: "/inquiry", label: "Bulk inquiry" },
      { href: "/verify", label: "How it is verified" },
    ],
  },
  {
    heading: "Make",
    links: [
      { href: "/signin", label: "Sign in" },
      { href: "/#how", label: "How it works" },
    ],
  },
  {
    heading: "Company",
    links: [
      { href: "/", label: "Home" },
      { href: "/about", label: "Our story" },
      { href: "/journal", label: "Journal" },
    ],
  },
  {
    heading: "Legal",
    links: [
      { href: "/privacy", label: "Privacy policy" },
      { href: "/security", label: "Security" },
      { href: "/terms", label: "Terms of service" },
      { href: "/cookies", label: "Cookie settings" },
    ],
  },
] as const;

export function StoreFooter() {
  return (
    <footer className="bg-neutral-surface border-t border-neutral-line mt-auto pb-safe">
      <div className="max-w-[1200px] mx-auto px-5 lg:px-8 py-12 lg:py-16 space-y-10">
        <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-10">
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
            className="grid grid-cols-2 sm:grid-cols-4 gap-8 lg:gap-12 text-sm"
          >
            {FOOTER_COLUMNS.map((col) => (
              <div key={col.heading} className="space-y-2">
                <div className="text-[13px] font-semibold text-neutral-ink">{col.heading}</div>
                <ul className="space-y-1">
                  {col.links.map((item) => (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        className="inline-flex items-center min-h-[44px] sm:min-h-[32px] text-neutral-body hover:text-neutral-ink"
                      >
                        {item.label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>
        </div>

        <div className="border-t border-neutral-line pt-6 text-[13px] text-neutral-muted">
          Prototype. Payments are in test mode.
        </div>
      </div>
    </footer>
  );
}
