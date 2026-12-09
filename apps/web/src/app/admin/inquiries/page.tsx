import type { Metadata } from "next";
import { AdminInquiriesClient } from "@/components/admin/AdminInquiriesClient";

export const metadata: Metadata = {
  title: "Bulk requests",
};

export default function AdminInquiriesPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <AdminInquiriesClient />
    </div>
  );
}
