import type { Metadata } from "next";
import { AdminHealthClient } from "@/components/admin/AdminHealthClient";

export const metadata: Metadata = {
  title: "Health",
};

export default function AdminHealthPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <AdminHealthClient />
    </div>
  );
}
