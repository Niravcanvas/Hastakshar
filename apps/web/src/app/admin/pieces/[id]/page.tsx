import type { Metadata } from "next";
import { AdminPieceDetailClient } from "@/components/admin/AdminPieceDetailClient";

export const metadata: Metadata = {
  title: "Piece detail",
};

export default async function AdminPieceDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <AdminPieceDetailClient id={id} />
    </div>
  );
}
