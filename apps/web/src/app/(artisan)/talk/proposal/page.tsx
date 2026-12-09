import { Suspense } from "react";
import type { Metadata } from "next";
import { ProposalScreen } from "@/components/artisan/ProposalScreen";

export const metadata: Metadata = {
  title: "Proposal",
};

export default function TalkProposalPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-dvh flex items-center justify-center bg-neutral-canvas text-neutral-muted text-base">
          Loading…
        </div>
      }
    >
      <ProposalScreen />
    </Suspense>
  );
}
