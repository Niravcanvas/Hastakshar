import type { Metadata } from "next";
import { ProfileHelpScreen } from "@/components/artisan/ProfileHelpScreen";

export const metadata: Metadata = {
  title: "Help",
};

export default function ProfileHelpPage() {
  return <ProfileHelpScreen />;
}
