import type { Metadata } from "next";
import { BrandMark } from "@/components/BrandMark";
import { LinkButton } from "@/components/Button";
import { StateArt } from "@/components/StateArt";

export const metadata: Metadata = {
  title: "Page not found",
};

export default function NotFound() {
  return (
    <div lang="en" className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <header className="w-full max-w-md mx-auto px-4 pt-4 pt-safe flex items-center justify-between gap-3">
        <div className="inline-flex items-center gap-2 min-h-[48px] text-neutral-ink font-semibold text-lg tracking-tight">
          <BrandMark size={22} />
          <span>hastakshar</span>
        </div>
      </header>

      <main className="flex-1 w-full max-w-md mx-auto px-4 py-8 pb-safe flex flex-col justify-center">
        <div className="border border-neutral-line rounded bg-neutral-surface p-6 text-center space-y-4">
          <StateArt name="clumsy" />
          <div className="space-y-2">
            <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
              Page not found
            </h1>
            <p className="text-base text-neutral-muted">
              This page does not exist or may have moved.
            </p>
          </div>
          <div>
            <LinkButton href="/" variant="primary">
              Go home
            </LinkButton>
          </div>
        </div>
      </main>
    </div>
  );
}
