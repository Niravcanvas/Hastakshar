import type { Metadata } from "next";
import { AdminComparablesClient } from "@/components/admin/AdminComparablesClient";

export const metadata: Metadata = {
  title: "Comparables",
};

export default function AdminComparablesPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <AdminComparablesClient />
    </div>
  );
}
