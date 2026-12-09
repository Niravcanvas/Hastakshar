import { Suspense } from "react";
import type { Metadata } from "next";
import { PhotoCoachScreen } from "@/components/artisan/PhotoCoachScreen";

export const metadata: Metadata = {
  title: "Photo coach",
};

export default function TalkPhotosPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-dvh flex items-center justify-center bg-neutral-ink text-neutral-canvas text-base">
          Loading…
        </div>
      }
    >
      <PhotoCoachScreen />
    </Suspense>
  );
}
