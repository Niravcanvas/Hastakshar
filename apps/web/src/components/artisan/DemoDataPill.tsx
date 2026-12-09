import { cn } from "@/lib/utils";

export interface DemoDataPillProps {
  tone?: "light" | "dark";
  className?: string;
}

export function DemoDataPill({ tone = "light", className }: DemoDataPillProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center px-2.5 py-0.5 rounded border text-[13px] font-medium leading-snug shrink-0",
        tone === "dark"
          ? "border-neutral-canvas/25 bg-neutral-canvas/10 text-neutral-line"
          : "border-neutral-line bg-neutral-surface text-neutral-muted",
        className
      )}
    >
      Demo data
    </span>
  );
}
