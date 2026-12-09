import type { Metadata } from "next";
import { AdminTruthLockClient } from "@/components/admin/AdminTruthLockClient";

export const metadata: Metadata = {
  title: "Truth-Lock",
};

export default function AdminTruthLockPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <AdminTruthLockClient />
    </div>
  );
}
