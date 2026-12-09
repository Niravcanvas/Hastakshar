"use client";

import { Mic } from "lucide-react";
import { cn } from "@/lib/utils";

export interface MicButtonProps {
  label?: string;
  lang?: string;
  listening?: boolean;
  disabled?: boolean;
  onClick?: () => void;
  className?: string;
}

export function MicButton({
  label = "Speak",
  lang,
  listening = false,
  disabled = false,
  onClick,
  className,
}: MicButtonProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-pressed={listening}
      lang={lang}
      className={cn(
        "inline-flex flex-col items-center justify-center gap-1 min-h-[80px] min-w-[80px] px-6 py-3 rounded",
        "bg-neutral-ink text-neutral-canvas border border-neutral-ink",
        "hover:bg-neutral-body active:scale-[0.98] transition-colors duration-150",
        "disabled:opacity-50 disabled:cursor-not-allowed",
        listening && "ring-2 ring-thread-indigo-solid ring-offset-2",
        className
      )}
    >
      <Mic size={24} strokeWidth={1.75} aria-hidden="true" />
      <span className="text-sm font-medium leading-tight">{label}</span>
    </button>
  );
}
