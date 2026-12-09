import type { Metadata } from "next";
import { ArrowLeft, BadgeCheck, QrCode } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { MicButton } from "@/components/MicButton";
import { ProposalCard } from "@/components/ProposalCard";
import { StatusPill } from "@/components/StatusPill";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Piece detail",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function PieceDetailPage({ params }: PageProps) {
  const { id } = await params;

  return (
    <div lang="en" className="space-y-6">
      <div className="flex items-center justify-between gap-3">
        <LinkButton href="/pieces" variant="secondary">
          <ArrowLeft size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Back to pieces</span>
        </LinkButton>
        <MicButton label="Speak" />
      </div>

      <header className="space-y-3 border border-neutral-line rounded p-5 bg-neutral-canvas">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CraftTag label="Sambalpuri Ikat" thread="lac" />
          <StatusPill status="waiting" label="Waiting for Haan" />
        </div>
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          Indigo Double-Ikat Cotton Dupatta
        </h1>
        <p className="text-sm text-neutral-muted">Piece ID: {id}</p>

        <dl className="grid grid-cols-2 gap-3 pt-2 border-t border-neutral-line tabular-nums">
          <div>
            <dt className="text-[13px] text-neutral-muted">Cost floor</dt>
            <dd className="text-xl font-semibold text-neutral-ink">{formatRupees(1450)}</dd>
          </div>
          <div>
            <dt className="text-[13px] text-neutral-muted">Suggested price</dt>
            <dd className="text-xl font-semibold text-neutral-ink">{formatRupees(2600)}</dd>
          </div>
        </dl>
      </header>

      <section aria-label="Only what is true" className="border border-neutral-line rounded p-5 space-y-3">
        <h2 className="text-xl font-semibold text-neutral-ink">Only what&apos;s true</h2>
        <ul className="space-y-2.5 text-base">
          <li className="flex items-start gap-2">
            <BadgeCheck size={20} strokeWidth={1.75} className="shrink-0 mt-0.5 text-status-haan" aria-hidden="true" />
            <span>80s count handspun cotton warp and weft (photo 1)</span>
          </li>
          <li className="flex items-start gap-2">
            <BadgeCheck size={20} strokeWidth={1.75} className="shrink-0 mt-0.5 text-status-haan" aria-hidden="true" />
            <span>14 loom hours stated by artisan (voice turn 2)</span>
          </li>
        </ul>
      </section>

      <ProposalCard
        title={`Publish listing at ${formatRupees(2600)}`}
        spokenSummary={`“हम यह दुपट्टा ${formatRupees(2600)} में दुकान और ओएनडीसी पर दिखाएँगे। क्या यह ठीक है?”`}
        lang="hi"
        evidence={[
          `Price ${formatRupees(2600)} is above cost floor ${formatRupees(1450)}`,
          "All 2 product claims have photo or voice evidence",
        ]}
      />

      <LinkButton href={`/story/${id}`} variant="secondary" fullWidth>
        <QrCode size={20} strokeWidth={1.75} aria-hidden="true" />
        <span>Preview QR story card</span>
      </LinkButton>
    </div>
  );
}
