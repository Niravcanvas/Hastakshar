import type { Metadata } from "next";
import { InquiryForm } from "@/components/store/InquiryForm";
import { listPublicPieces, type PublicPiece } from "@/lib/api";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Bulk inquiry",
};

interface InquiryPageProps {
  searchParams: Promise<{ piece_id?: string }>;
}

export default async function InquiryPage({ searchParams }: InquiryPageProps) {
  const { piece_id } = await searchParams;
  let availablePieces: PublicPiece[] = [];
  try {
    const res = await listPublicPieces({}, { cache: "no-store" });
    availablePieces = res.items;
  } catch {
    availablePieces = [];
  }

  return (
    <div lang="en">
      <InquiryForm initialPieceId={piece_id ?? ""} availablePieces={availablePieces} />
    </div>
  );
}
