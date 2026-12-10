import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Offline",
};

export default function OfflinePage() {
  return (
    <main className="min-h-dvh bg-neutral-canvas text-neutral-body flex items-center justify-center px-6 py-12">
      <div className="max-w-[420px] w-full text-center space-y-6">
        <div className="space-y-2">
          <p className="text-sm font-medium text-neutral-muted">hastakshar</p>
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
            You are offline
          </h1>
          <p className="text-base text-neutral-body">
            Anything already saved on this phone will send when the connection returns.
          </p>
        </div>
        <div className="flex flex-col sm:flex-row gap-3 justify-center">
          <Link
            href="/talk"
            className="inline-flex items-center justify-center min-h-12 px-6 rounded bg-neutral-ink text-neutral-canvas text-base font-medium"
          >
            Back to Talk
          </Link>
        </div>
      </div>
    </main>
  );
}
