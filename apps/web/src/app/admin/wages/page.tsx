import type { Metadata } from "next";
import { AdminWagesClient } from "@/components/admin/AdminWagesClient";

export const metadata: Metadata = {
  title: "Wage table",
};

export default function AdminWagesPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <AdminWagesClient />
    </div>
  );
}
