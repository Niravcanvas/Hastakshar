import { cn } from "@/lib/utils";

export type ThreadName = "indigo" | "lac" | "rose" | "turmeric" | "neem";

const THREAD_SURFACE: Record<ThreadName, string> = {
  indigo: "bg-thread-indigo-tint border-thread-indigo-line text-thread-indigo-ink",
  lac: "bg-thread-lac-tint border-thread-lac-line text-thread-lac-ink",
  rose: "bg-thread-rose-tint border-thread-rose-line text-thread-rose-ink",
  turmeric: "bg-thread-turmeric-tint border-thread-turmeric-line text-thread-turmeric-ink",
  neem: "bg-thread-neem-tint border-thread-neem-line text-thread-neem-ink",
};

const THREAD_DOT: Record<ThreadName, string> = {
  indigo: "bg-thread-indigo-solid",
  lac: "bg-thread-lac-solid",
  rose: "bg-thread-rose-solid",
  turmeric: "bg-thread-turmeric-solid",
  neem: "bg-thread-neem-solid",
};

export interface CraftTagProps {
  label: string;
  thread?: ThreadName;
  lang?: string;
  className?: string;
}

export function CraftTag({ label, thread = "lac", lang, className }: CraftTagProps) {
  return (
    <span
      lang={lang}
      className={cn(
        "inline-flex items-center gap-2 px-2.5 py-1 rounded border text-[13px] font-medium leading-snug",
        THREAD_SURFACE[thread],
        className
      )}
    >
      <span className={cn("w-2 h-2 rounded-full shrink-0", THREAD_DOT[thread])} aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
