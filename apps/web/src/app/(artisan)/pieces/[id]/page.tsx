import type { Metadata } from "next";
import { PieceDetailScreen } from "@/components/artisan/PieceDetailScreen";

export const metadata: Metadata = {
  title: "Piece detail",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function PieceDetailPage({ params }: PageProps) {
  const { id } = await params;
  return <PieceDetailScreen pieceId={id} />;
}
