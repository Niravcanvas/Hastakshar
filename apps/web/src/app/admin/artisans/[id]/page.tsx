import type { Metadata } from "next";
import { AdminArtisanDetailClient } from "@/components/admin/AdminArtisanDetailClient";

export const metadata: Metadata = {
  title: "Artisan detail",
};

export default async function AdminArtisanDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <AdminArtisanDetailClient id={id} />
    </div>
  );
}
