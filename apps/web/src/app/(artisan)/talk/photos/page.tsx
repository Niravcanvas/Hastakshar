import type { Metadata } from "next";
import { PhotoCoachScreen } from "@/components/artisan/PhotoCoachScreen";

export const metadata: Metadata = {
  title: "Photo coach",
};

export default function TalkPhotosPage() {
  return <PhotoCoachScreen />;
}
