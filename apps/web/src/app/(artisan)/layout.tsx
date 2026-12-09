import type { ReactNode } from "react";
import { ArtisanChrome } from "@/components/artisan/ArtisanChrome";
import { ArtisanSessionProvider } from "@/components/artisan/ArtisanSessionContext";

export default function ArtisanLayout({ children }: { children: ReactNode }) {
  return (
    <ArtisanSessionProvider>
      <ArtisanChrome>{children}</ArtisanChrome>
    </ArtisanSessionProvider>
  );
}
