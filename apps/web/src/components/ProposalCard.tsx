import { BadgeCheck } from "lucide-react";
import { cn } from "@/lib/utils";
import { HaanNaButtons, type HaanNaLabels } from "./HaanNaButtons";
import { StatusPill, type ApprovalStatus } from "./StatusPill";

export interface ProposalCardProps {
  title: string;
  spokenSummary: string;
  evidence: string[];
  lang?: string;
  status?: ApprovalStatus;
  statusLabel?: string;
  promptText?: string;
  labels?: HaanNaLabels;
  onHaan?: () => void;
  onNa?: () => void;
  disabled?: boolean;
  className?: string;
}

export function ProposalCard({
  title,
  spokenSummary,
  evidence,
  lang,
  status = "waiting",
  statusLabel,
  promptText = "Haan ya na?",
  labels,
  onHaan,
  onNa,
  disabled = false,
  className,
}: ProposalCardProps) {
  return (
    <article
      className={cn(
        "bg-neutral-canvas border border-neutral-line-strong rounded p-5 space-y-4",
        className
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <h2 className="text-xl font-semibold text-neutral-ink leading-snug">{title}</h2>
        <StatusPill status={status} label={statusLabel} lang={lang} />
      </div>

      <div
        lang={lang}
        className="bg-neutral-surface border border-neutral-line rounded p-4 text-lg text-neutral-ink"
      >
        {spokenSummary}
      </div>

      {evidence.length > 0 && (
        <ul className="space-y-2" aria-label="Verified evidence">
          {evidence.map((line) => (
            <li key={line} className="flex items-start gap-2 text-base text-neutral-body">
              <BadgeCheck
                size={20}
                strokeWidth={1.75}
                className="shrink-0 mt-0.5 text-neutral-ink"
                aria-hidden="true"
              />
              <span>{line}</span>
            </li>
          ))}
        </ul>
      )}

      <div className="pt-1">
        <p lang={lang} className="text-sm font-medium text-neutral-muted mb-3">
          {promptText}
        </p>
        <HaanNaButtons
          labels={labels}
          onHaan={onHaan}
          onNa={onNa}
          disabled={disabled}
          lang={lang}
        />
      </div>
    </article>
  );
}
