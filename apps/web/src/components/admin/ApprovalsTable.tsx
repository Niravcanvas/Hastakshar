import { StatusPill } from "@/components/StatusPill";
import type { AdminApprovalRow } from "./demoAdminData";

interface ApprovalsTableProps {
  rows: AdminApprovalRow[];
  captionId?: string;
  showExtraDetails?: boolean;
}

export function ApprovalsTable({
  rows,
  captionId = "approvals-table-caption",
  showExtraDetails = false,
}: ApprovalsTableProps) {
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
          {rows.map((row) => (
            <tr key={row.id} className="hover:bg-neutral-surface">
              <td className="py-3 px-4 text-neutral-muted tabular-nums whitespace-nowrap">
                {row.time}
              </td>
              <th scope="row" className="py-3 px-4 font-medium text-neutral-ink whitespace-nowrap">
                {row.artisan}
              </th>
              <td className="py-3 px-4 text-neutral-body">{row.proposal}</td>
              <td className="py-3 px-4 font-mono text-[13px] text-neutral-muted whitespace-nowrap">
                {row.termsHash}
              </td>
              <td className="py-3 px-4 whitespace-nowrap">
                <StatusPill status={row.decision} />
              </td>
              {showExtraDetails && (
                <>
                  <td className="py-3 px-4 text-neutral-ink" lang={row.utteranceLang}>
                    {row.utterance}
                  </td>
                  <td className="py-3 px-4 text-neutral-muted whitespace-nowrap">{row.channel}</td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
