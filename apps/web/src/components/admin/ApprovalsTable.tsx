import type { AdminApproval } from "@/lib/api";
import { formatTimeShort } from "@/lib/format";
import { cn } from "@/lib/utils";

export type ApprovalStatus = "haan" | "na" | "waiting";

interface ApprovalsTableProps {
  rows: AdminApproval[];
  captionId?: string;
  selectedId?: string | null;
  onSelect?: (row: AdminApproval) => void;
}

export function mapApprovalDecision(decision: string): ApprovalStatus {
  const upper = decision.toUpperCase();
  if (upper === "HAAN") return "haan";
  if (upper === "NA") return "na";
  return "waiting";
}

export function ApprovalsTable({
  rows,
  captionId = "approvals-table-caption",
  selectedId,
  onSelect,
}: ApprovalsTableProps) {
  if (rows.length === 0) {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-6 text-sm text-neutral-muted">
        No approval records yet.
      </div>
    );
  }

  return (
    <div
      tabIndex={0}
      role="region"
      aria-labelledby={captionId}
      className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
    >
      <table className="w-full text-left border-collapse text-sm">
        <caption id={captionId} className="visually-hidden">
          Approvals log showing time, maker, terms, hash, channel, and answer
        </caption>
        <thead>
          <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
            <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
              Time
            </th>
            <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
              Maker
            </th>
            <th scope="col" className="py-3 px-4 font-medium">
              Terms
            </th>
            <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
              Hash
            </th>
            <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
              Channel
            </th>
            <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
              Answer
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-neutral-line">
          {rows.map((row) => {
            const status = mapApprovalDecision(row.decision);
            const label =
              row.decision.toUpperCase() === "UNCLEAR"
                ? "Unclear"
                : row.decision.toUpperCase() === "HAAN"
                  ? "Haan"
                  : row.decision.toUpperCase() === "NA"
                    ? "Na"
                    : row.decision;
            const isSelected = selectedId === row.id;

            return (
              <tr
                key={row.id}
                onClick={onSelect ? () => onSelect(row) : undefined}
                className={cn(
                  onSelect ? "cursor-pointer transition-colors" : "",
                  isSelected ? "bg-neutral-sunken" : "hover:bg-neutral-surface"
                )}
              >
                <td className="py-3 px-4 text-neutral-muted tabular-nums whitespace-nowrap">
                  {onSelect ? (
                    <button
                      type="button"
                      onClick={() => onSelect(row)}
                      className="text-left hover:underline focus-visible:outline-none"
                    >
                      {formatTimeShort(row.created_at)}
                    </button>
                  ) : (
                    formatTimeShort(row.created_at)
                  )}
                </td>
                <th scope="row" className="py-3 px-4 font-medium text-neutral-ink whitespace-nowrap">
                  {row.artisan_name || row.artisan_id || "—"}
                </th>
                <td className="py-3 px-4 text-neutral-body">
                  {row.spoken_summary ||
                    row.proposal_summary ||
                    row.kind ||
                    row.proposal_kind ||
                    row.proposal_id}
                </td>
                <td className="py-3 px-4 font-mono text-[13px] text-neutral-muted whitespace-nowrap">
                  {row.payload_hash.slice(0, 6)}
                </td>
                <td className="py-3 px-4 text-neutral-body whitespace-nowrap">{row.channel}</td>
                <td
                  className={cn(
                    "py-3 px-4 whitespace-nowrap font-medium",
                    status === "haan"
                      ? "text-status-haan"
                      : status === "na"
                        ? "text-status-na"
                        : "text-neutral-body"
                  )}
                >
                  {label}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
