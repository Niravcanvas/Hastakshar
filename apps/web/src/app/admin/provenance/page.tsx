import type { Metadata } from "next";
import { AdminProvenanceClient } from "@/components/admin/AdminProvenanceClient";

export const metadata: Metadata = {
  title: "Provenance",
};

export default function AdminProvenancePage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <AdminProvenanceClient />
    </div>
  );
}
