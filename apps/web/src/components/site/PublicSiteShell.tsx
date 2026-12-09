import type { ReactNode } from "react";
import { StoreFooter } from "@/components/store/StoreFooter";
import { StoreHeader } from "@/components/store/StoreHeader";

export function PublicSiteShell({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>
      <StoreHeader />
      <main id="main-content" tabIndex={-1} className="flex-1 outline-none">
        {children}
      </main>
      <StoreFooter />
    </div>
  );
}
