import type { Metadata } from "next";
import { AdminPiecesClient } from "@/components/admin/AdminPiecesClient";

export const metadata: Metadata = {
  title: "Pieces",
};

export default function AdminPiecesPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <AdminPiecesClient />
    </div>
  );
}
