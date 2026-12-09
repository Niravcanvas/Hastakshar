import { Suspense } from "react";
import type { Metadata } from "next";
import { TalkScreen } from "@/components/artisan/TalkScreen";

export const metadata: Metadata = {
  title: "Talk",
};

export default function TalkPage() {
  return (
    <Suspense
      fallback={
        <div className="py-12 text-center text-base text-neutral-muted">Loading…</div>
      }
    >
      <TalkScreen />
    </Suspense>
  );
}
