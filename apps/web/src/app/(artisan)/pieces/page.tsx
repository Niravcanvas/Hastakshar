import type { Metadata } from "next";
import { PiecesScreen } from "@/components/artisan/PiecesScreen";

export const metadata: Metadata = {
  title: "Pieces",
};

export default function PiecesPage() {
  return <PiecesScreen />;
}
