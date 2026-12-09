import type { Metadata } from "next";
import { PiecePhotosScreen } from "@/components/artisan/PiecePhotosScreen";

export const metadata: Metadata = {
  title: "Photos",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function PiecePhotosPage({ params }: PageProps) {
  const { id } = await params;
  return <PiecePhotosScreen pieceId={id} />;
}
