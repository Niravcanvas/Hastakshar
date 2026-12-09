import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { ApprovalsLogClient } from "@/components/admin/ApprovalsLogClient";

export const metadata: Metadata = {
  title: "Approvals log",
};

export default function ApprovalsLogPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
            Approvals log
          </h1>
          <p className="text-sm text-neutral-muted">
            Append-only spoken Haan/Na gate records
          </p>
        </div>

        <Link
          href="/admin"
          className="inline-flex items-center gap-1.5 min-h-[44px] px-3.5 rounded border border-neutral-line-strong bg-neutral-canvas text-sm font-medium text-neutral-ink hover:border-neutral-ink"
        >
          <ArrowLeft size={16} strokeWidth={1.75} aria-hidden="true" />
          <span>Back to overview</span>
        </Link>
      </div>

      <ApprovalsLogClient />
    </div>
  );
}
