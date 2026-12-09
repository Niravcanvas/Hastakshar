import type { Metadata } from "next";
import { ProfileCardsScreen } from "@/components/artisan/ProfileCardsScreen";

export const metadata: Metadata = {
  title: "My story cards",
};

export default function ProfileCardsPage() {
  return <ProfileCardsScreen />;
}
