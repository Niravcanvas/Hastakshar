import type { Metadata } from "next";
import { PieceStoryScreen } from "@/components/artisan/PieceStoryScreen";

export const metadata: Metadata = {
  title: "Story",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function PieceStoryPage({ params }: PageProps) {
  const { id } = await params;
  return <PieceStoryScreen pieceId={id} />;
}
