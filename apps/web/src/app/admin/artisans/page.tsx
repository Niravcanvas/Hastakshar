import type { Metadata } from "next";
import { AdminArtisansClient } from "@/components/admin/AdminArtisansClient";

export const metadata: Metadata = {
  title: "Artisans",
};

export default function AdminArtisansPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <AdminArtisansClient />
    </div>
  );
}
