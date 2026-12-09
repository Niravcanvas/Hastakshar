import type { Metadata } from "next";
import { AdminOverviewClient } from "@/components/admin/AdminOverviewClient";

export const metadata: Metadata = {
  title: "Dashboard",
};

export default function AdminOverviewPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <header className="space-y-1">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Dashboard</h1>
        <p className="text-sm text-neutral-muted">Everything that needs a look today.</p>
      </header>

      <AdminOverviewClient />
    </div>
  );
}
