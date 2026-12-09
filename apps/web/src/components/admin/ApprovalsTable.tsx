import { StatusPill, type ApprovalStatus } from "@/components/StatusPill";
import type { AdminApproval } from "@/lib/api";
import { formatTimeShort } from "@/lib/format";

interface ApprovalsTableProps {
  rows: AdminApproval[];
  captionId?: string;
  showExtraDetails?: boolean;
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
  showExtraDetails = false,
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
          Approvals log showing time, artisan, proposal, terms hash, and decision
        </caption>
        <thead>
          <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
            <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
              Time
            </th>
            <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
              Artisan
            </th>
            <th scope="col" className="py-3 px-4 font-medium">
              Proposal
            </th>
            <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
              Terms
            </th>
            <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
              Decision
            </th>
            {showExtraDetails && (
              <>
                <th scope="col" className="py-3 px-4 font-medium">
                  Spoken utterance
                </th>
                <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
                  Channel
                </th>
              </>
            )}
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

            return (
              <tr key={row.id} className="hover:bg-neutral-surface">
                <td className="py-3 px-4 text-neutral-muted tabular-nums whitespace-nowrap">
                  {formatTimeShort(row.created_at)}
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
                  #{row.payload_hash.slice(0, 8)}
                </td>
                <td className="py-3 px-4 whitespace-nowrap">
                  <StatusPill status={status} label={label} />
                </td>
                {showExtraDetails && (
                  <>
                    <td className="py-3 px-4 text-neutral-ink" lang={row.utterance_lang ?? undefined}>
                      {row.utterance_native || "—"}
                    </td>
                    <td className="py-3 px-4 text-neutral-muted whitespace-nowrap">
                      {row.channel}
                    </td>
                  </>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
