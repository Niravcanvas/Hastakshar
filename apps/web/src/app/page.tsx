import type { Metadata } from "next";
import { LanguagePicker } from "@/components/artisan/LanguagePicker";

export const metadata: Metadata = {
  title: "Choose your language",
};

export default function HomePage() {
  return <LanguagePicker />;
}
