import type { ReactNode } from "react";
import { ArtisanShell } from "@/components/ArtisanShell";

export default function ArtisanLayout({ children }: { children: ReactNode }) {
  return <ArtisanShell>{children}</ArtisanShell>;
}
