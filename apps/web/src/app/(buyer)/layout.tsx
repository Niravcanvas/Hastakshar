import type { ReactNode } from "react";
import { StoreProvider } from "@/components/store/StoreContext";
import { StoreFooter } from "@/components/store/StoreFooter";
import { StoreHeader } from "@/components/store/StoreHeader";

export default function BuyerLayout({ children }: { children: ReactNode }) {
  return (
    <StoreProvider>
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
    </StoreProvider>
  );
}
