"use client";

import { useState } from "react";
import { Image as ImageIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export interface PieceGalleryProps {
  photoUrls: string[];
  title: string;
}

export function PieceGallery({ photoUrls, title }: PieceGalleryProps) {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const activeUrl = photoUrls[selectedIndex] ?? photoUrls[0] ?? null;

  return (
    <div className="space-y-3">
      <div className="aspect-square w-full rounded bg-neutral-sunken overflow-hidden flex flex-col items-center justify-center text-center">
        {activeUrl ? (
          <img src={activeUrl} alt={title} className="w-full h-full object-cover" />
        ) : (
          <div className="p-8 flex flex-col items-center gap-2">
            <ImageIcon size={28} strokeWidth={1.5} className="text-neutral-muted/70" aria-hidden="true" />
            <span className="text-sm text-neutral-muted">Maker&apos;s own photo</span>
          </div>
        )}
      </div>

      {photoUrls.length > 1 ? (
        <div className="grid grid-cols-3 gap-3 max-w-[300px]">
          {photoUrls.map((url, idx) => {
            const active = idx === selectedIndex;
            return (
              <button
                key={url}
                type="button"
                onClick={() => setSelectedIndex(idx)}
                aria-label={`View photo ${idx + 1} of ${photoUrls.length}`}
                aria-pressed={active}
                className={cn(
                  "aspect-square min-h-[48px] rounded bg-neutral-sunken overflow-hidden border transition-colors",
                  active ? "border-neutral-ink" : "border-neutral-line hover:border-neutral-line-strong"
                )}
              >
                <img src={url} alt="" className="w-full h-full object-cover" />
              </button>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}
