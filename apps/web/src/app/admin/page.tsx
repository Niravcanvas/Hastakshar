import type { Metadata } from "next";
import { AdminOverviewClient } from "@/components/admin/AdminOverviewClient";

export const metadata: Metadata = {
  title: "Overview",
};

export default function AdminOverviewPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Overview</h1>
        <p className="text-[13px] text-neutral-muted">Computed from PostgreSQL</p>
      </header>

      <AdminOverviewClient />
    </div>
  );
}
