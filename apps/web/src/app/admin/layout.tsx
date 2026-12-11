import type { ReactNode } from "react";
import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { AdminAccountFooter } from "@/components/admin/AdminAccountFooter";
import { AdminMobileDrawer } from "@/components/admin/AdminMobileDrawer";
import { AdminNav } from "@/components/admin/AdminNav";

export default function AdminLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh grid grid-cols-1 lg:grid-cols-[240px_1fr] bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <aside className="hidden lg:flex flex-col border-r border-neutral-line bg-neutral-surface">
        <div className="px-5 pt-6 pb-4">
          <Link
            href="/admin"
            className="inline-flex items-center gap-2 min-h-[44px] text-neutral-ink font-semibold text-lg tracking-tight"
          >
            <BrandMark size={20} />
            <span>hastakshar</span>
          </Link>
        </div>

        <div className="flex-1 overflow-y-auto px-3 pb-6">
          <AdminNav />
        </div>

        <AdminAccountFooter />
      </aside>

      <div className="flex flex-col min-h-dvh min-w-0">
        <header className="lg:hidden border-b border-neutral-line bg-neutral-canvas px-4 py-2 flex items-center justify-between gap-3 sticky top-0 z-20 pt-safe">
          <div className="flex items-center gap-2">
            <AdminMobileDrawer />
            <Link
              href="/admin"
              className="inline-flex items-center gap-2 min-h-[48px] text-base font-semibold text-neutral-ink"
            >
              <BrandMark size={18} />
              <span>hastakshar</span>
            </Link>
          </div>
          <AdminAccountFooter variant="header" />
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 pb-safe outline-none">
          {children}
        </main>
      </div>
    </div>
  );
}
