import type { ReactNode } from "react";
import Link from "next/link";
import { AdminMobileNav } from "@/components/AdminMobileNav";
import { AdminSidebar } from "@/components/AdminSidebar";
import { BrandMark } from "@/components/BrandMark";

export default function AdminLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh grid grid-cols-1 lg:grid-cols-[260px_1fr] bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <aside className="hidden lg:flex flex-col border-r border-neutral-line bg-neutral-canvas">
        <div className="px-6 pt-7 pb-5 border-b border-neutral-line">
          <Link
            href="/admin"
            className="inline-flex flex-col justify-center min-h-[48px] text-neutral-ink"
          >
            <span className="inline-flex items-center gap-2 text-lg font-semibold tracking-tight">
              <BrandMark size={20} />
              <span>hastakshar</span>
            </span>
            <span className="text-[13px] text-neutral-muted">Impact &amp; approvals console</span>
          </Link>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-4">
          <AdminSidebar />
        </div>

        <div className="border-t border-neutral-line px-6 py-4 text-[13px] text-neutral-muted">
          Shell only · static placeholders
        </div>
      </aside>

      <div className="flex flex-col min-h-dvh min-w-0">
        <header className="lg:hidden border-b border-neutral-line bg-neutral-canvas px-4 py-2 flex items-center justify-between gap-3 sticky top-0 z-20 pt-safe">
          <div className="flex items-center gap-2">
            <AdminMobileNav />
            <Link
              href="/admin"
              className="inline-flex items-center gap-2 min-h-[48px] text-base font-semibold text-neutral-ink"
            >
              <BrandMark size={18} />
              <span>hastakshar · admin</span>
            </Link>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 pb-safe outline-none">
          {children}
        </main>
      </div>
    </div>
  );
}
