import { Check, Clock, X } from "lucide-react";
import { cn } from "@/lib/utils";

export type ApprovalStatus = "haan" | "na" | "waiting";

const STATUS_STYLES: Record<ApprovalStatus, string> = {
  haan: "text-status-haan",
  na: "text-status-na",
  waiting: "text-neutral-muted",
};

const DEFAULT_LABELS: Record<ApprovalStatus, string> = {
  haan: "Haan",
  na: "Na",
  waiting: "Waiting",
};

export interface StatusPillProps {
  status: ApprovalStatus;
  label?: string;
  lang?: string;
  className?: string;
}

export function StatusPill({ status, label, lang, className }: StatusPillProps) {
  const text = label ?? DEFAULT_LABELS[status];

  return (
    <span
      lang={lang}
      className={cn(
        "inline-flex items-center gap-1.5 text-[13px] font-medium leading-snug",
        STATUS_STYLES[status],
        className
      )}
    >
      {status === "haan" && <Check size={16} strokeWidth={1.75} aria-hidden="true" />}
      {status === "na" && <X size={16} strokeWidth={1.75} aria-hidden="true" />}
      {status === "waiting" && (
        <Clock size={16} strokeWidth={1.75} className="text-neutral-muted" aria-hidden="true" />
      )}
      <span>{text}</span>
    </span>
  );
}
