"use client";

import { Check, X } from "lucide-react";
import { cn } from "@/lib/utils";

export interface HaanNaLabels {
  haan?: string;
  na?: string;
  haanSub?: string;
  naSub?: string;
}

export interface HaanNaButtonsProps {
  labels?: HaanNaLabels;
  onHaan?: () => void;
  onNa?: () => void;
  disabled?: boolean;
  lang?: string;
  className?: string;
}

export function HaanNaButtons({
  labels,
  onHaan,
  onNa,
  disabled = false,
  lang,
  className,
}: HaanNaButtonsProps) {
  const haanLabel = labels?.haan ?? "Haan";
  const naLabel = labels?.na ?? "Na";

  return (
    <div className={cn("grid grid-cols-2 gap-3", className)}>
      <button
        type="button"
        onClick={onHaan}
        disabled={disabled}
        lang={lang}
        className={cn(
          "inline-flex items-center justify-center gap-2.5 min-h-[64px] px-4 py-3 rounded",
          "bg-neutral-ink text-neutral-canvas border border-neutral-ink",
          "hover:bg-neutral-body active:scale-[0.98] transition-colors duration-150",
          "text-lg font-medium disabled:opacity-50 disabled:cursor-not-allowed"
        )}
      >
        <Check size={20} strokeWidth={1.75} className="shrink-0 text-status-haan-tint" aria-hidden="true" />
        <span className="flex flex-col items-start leading-tight">
          <span>{haanLabel}</span>
          {labels?.haanSub ? (
            <span className="text-[13px] font-normal text-neutral-line">{labels.haanSub}</span>
          ) : null}
        </span>
      </button>

      <button
        type="button"
        onClick={onNa}
        disabled={disabled}
        lang={lang}
        className={cn(
          "inline-flex items-center justify-center gap-2.5 min-h-[64px] px-4 py-3 rounded",
          "bg-neutral-canvas text-status-na border border-status-na",
          "hover:bg-status-na-tint active:scale-[0.98] transition-colors duration-150",
          "text-lg font-medium disabled:opacity-50 disabled:cursor-not-allowed"
        )}
      >
        <X size={20} strokeWidth={1.75} className="shrink-0" aria-hidden="true" />
        <span className="flex flex-col items-start leading-tight">
          <span>{naLabel}</span>
          {labels?.naSub ? (
            <span className="text-[13px] font-normal text-status-na">{labels.naSub}</span>
          ) : null}
        </span>
      </button>
    </div>
  );
}
