import type { ReactNode } from "react";
import { ArtisanChrome } from "@/components/artisan/ArtisanChrome";

export default function ArtisanLayout({ children }: { children: ReactNode }) {
  return <ArtisanChrome>{children}</ArtisanChrome>;
}
