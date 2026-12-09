import type { Metadata } from "next";
import { ProfileLanguageScreen } from "@/components/artisan/ProfileLanguageScreen";

export const metadata: Metadata = {
  title: "Language",
};

export default function ProfileLanguagePage() {
  return <ProfileLanguageScreen />;
}
