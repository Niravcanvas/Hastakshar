import type { Metadata } from "next";
import { ArtisanSessionProvider } from "@/components/artisan/ArtisanSessionContext";
import { OnboardingScreen } from "@/components/artisan/OnboardingScreen";

export const metadata: Metadata = {
  title: "Setup",
};

export default function OnboardingPage() {
  return (
    <ArtisanSessionProvider>
      <OnboardingScreen />
    </ArtisanSessionProvider>
  );
}
