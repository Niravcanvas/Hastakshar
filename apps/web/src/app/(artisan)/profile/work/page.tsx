import type { Metadata } from "next";
import { ProfileWorkScreen } from "@/components/artisan/ProfileWorkScreen";

export const metadata: Metadata = {
  title: "My work",
};

export default function ProfileWorkPage() {
  return <ProfileWorkScreen />;
}
