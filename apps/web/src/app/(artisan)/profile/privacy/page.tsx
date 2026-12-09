import type { Metadata } from "next";
import { ProfilePrivacyScreen } from "@/components/artisan/ProfilePrivacyScreen";

export const metadata: Metadata = {
  title: "Voice and privacy",
};

export default function ProfilePrivacyPage() {
  return <ProfilePrivacyScreen />;
}
