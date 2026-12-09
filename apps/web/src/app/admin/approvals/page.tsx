import type { Metadata } from "next";
import { ArrowLeft, ShieldCheck } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { StatusPill, type ApprovalStatus } from "@/components/StatusPill";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Approvals log",
};

interface ApprovalRow {
  id: string;
  piece: string;
  kind: string;
  amountInr: number;
  status: ApprovalStatus;
  statusLabel: string;
  utterance: string;
  utteranceLang: string;
  payloadHash: string;
  channel: string;
}

const SAMPLE_APPROVALS: ApprovalRow[] = [
  {
    id: "APR-041",
    piece: "Indigo Double-Ikat Cotton Dupatta",
    kind: "price",
    amountInr: 2600,
    status: "haan",
    statusLabel: "Haan",
    utterance: "हाँ, यह कीमत ठीक है",
    utteranceLang: "hi",
    payloadHash: "sha256:9f2a…4c1e",
    channel: "PWA voice",
  },
  {
    id: "APR-040",
    piece: "Indigo Double-Ikat Cotton Dupatta",
    kind: "price",
    amountInr: 2100,
    status: "na",
    statusLabel: "Na",
    utterance: "नहीं जी, थोड़ा कम है",
    utteranceLang: "hi",
    payloadHash: "sha256:3b08…7a90",
    channel: "PWA voice",
  },
  {
    id: "APR-039",
    piece: "Mulberry Silk Zari Border Saree",
    kind: "publish",
    amountInr: 18500,
    status: "haan",
    statusLabel: "Haan",
    utterance: "சரி, வெளியிடலாம்",
    utteranceLang: "ta",
    payloadHash: "sha256:61d4…e20b",
    channel: "Haan button",
  },
  {
    id: "APR-038",
    piece: "Handspun Muslin Jamdani Stole",
    kind: "counter_offer",
    amountInr: 3900,
    status: "waiting",
    statusLabel: "Waiting",
    utterance: "অপেক্ষায় আছে",
    utteranceLang: "bn",
    payloadHash: "sha256:c04e…19f3",
    channel: "WhatsApp",
  },
];

export default function ApprovalsLogPage() {
  return (
    <div lang="en" className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-10 py-8 sm:py-10 space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-[13px] font-medium text-neutral-muted">
            <ShieldCheck size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Append-only audit trail (shell)</span>
          </div>
          <h1 className="text-3xl font-semibold text-neutral-ink leading-tight">
            Approvals log
          </h1>
        </div>
        <LinkButton href="/admin" variant="secondary">
          <ArrowLeft size={18} strokeWidth={1.75} aria-hidden="true" />
          <span>Back to impact overview</span>
        </LinkButton>
      </div>

      <div className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto">
        <table className="w-full text-left border-collapse text-sm">
          <caption className="visually-hidden">
            Artisan approval gate records showing proposal kind, terms, decision, utterance, and
            payload hash
          </caption>
          <thead>
            <tr className="border-b border-neutral-line-strong bg-neutral-surface text-[13px] text-neutral-muted">
              <th scope="col" className="py-3 px-4 font-medium">
                ID
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                Piece &amp; kind
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                Terms
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                Decision
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                Utterance
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                Payload hash
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                Channel
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-line">
            {SAMPLE_APPROVALS.map((row) => (
              <tr key={row.id} className="hover:bg-neutral-surface">
                <td className="py-3.5 px-4 font-medium text-neutral-ink tabular-nums whitespace-nowrap">
                  {row.id}
                </td>
                <td className="py-3.5 px-4">
                  <div className="font-medium text-neutral-ink">{row.piece}</div>
                  <div className="text-[13px] text-neutral-muted">{row.kind}</div>
                </td>
                <td className="py-3.5 px-4 font-medium text-neutral-ink tabular-nums whitespace-nowrap">
                  {formatRupees(row.amountInr)}
                </td>
                <td className="py-3.5 px-4 whitespace-nowrap">
                  <StatusPill status={row.status} label={row.statusLabel} />
                </td>
                <td className="py-3.5 px-4 text-neutral-ink" lang={row.utteranceLang}>
                  {row.utterance}
                </td>
                <td className="py-3.5 px-4 font-mono text-[13px] text-neutral-muted whitespace-nowrap">
                  {row.payloadHash}
                </td>
                <td className="py-3.5 px-4 text-neutral-body whitespace-nowrap">
                  {row.channel}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
