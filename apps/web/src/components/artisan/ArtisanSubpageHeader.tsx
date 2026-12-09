"use client";

import Link from "next/link";
import { ChevronLeft } from "lucide-react";

export interface ArtisanSubpageHeaderProps {
  backHref: string;
  backLabel: string;
  title: string;
}

export function ArtisanSubpageHeader({
  backHref,
  backLabel,
  title,
}: ArtisanSubpageHeaderProps) {
  return (
    <header className="-mx-4 px-4 pb-3 mb-5 border-b border-neutral-line flex items-center gap-2 pt-safe">
      <Link
        href={backHref}
        aria-label={backLabel}
        className="inline-flex items-center justify-center min-w-[48px] min-h-[48px] -ml-2 rounded text-neutral-ink hover:bg-neutral-surface transition-colors shrink-0"
      >
        <ChevronLeft size={22} strokeWidth={1.75} aria-hidden="true" />
      </Link>
      <h1 className="text-lg font-semibold text-neutral-ink leading-snug truncate">{title}</h1>
    </header>
  );
}
