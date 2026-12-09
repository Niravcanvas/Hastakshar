import { Suspense } from "react";
import type { Metadata } from "next";
import { SignInScreen } from "@/components/auth/SignInScreen";

export const metadata: Metadata = {
  title: "Sign in",
};

export default function SignInPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-dvh flex items-center justify-center bg-neutral-canvas text-neutral-muted text-base">
          Loading…
        </div>
      }
    >
      <SignInScreen />
    </Suspense>
  );
}
