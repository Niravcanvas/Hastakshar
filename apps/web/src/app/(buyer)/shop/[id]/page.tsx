import type { Metadata } from "next";
import { ArrowLeft, BadgeCheck, Handshake, QrCode, Volume2 } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { StatusPill } from "@/components/StatusPill";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Piece listing",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function BuyerPiecePage({ params }: PageProps) {
  const { id } = await params;

  return (
    <div lang="en" className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-8">
      <LinkButton href="/shop" variant="secondary">
        <ArrowLeft size={20} strokeWidth={1.75} aria-hidden="true" />
        <span>Back to shop</span>
      </LinkButton>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-start">
        <div className="aspect-[4/5] rounded border border-neutral-line bg-neutral-surface flex flex-col items-center justify-center p-8 text-center">
          <span className="text-5xl font-medium text-neutral-muted select-none" aria-hidden="true">
            I
          </span>
          <span className="mt-3 text-sm text-neutral-muted">
            Placeholder frame · {id}
          </span>
        </div>

        <div className="space-y-6">
          <header className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <CraftTag label="Sambalpuri Ikat" thread="lac" />
              <StatusPill status="haan" label="Verified handmade" />
            </div>
            <h1 className="text-3xl font-semibold text-neutral-ink leading-tight">
              Indigo Double-Ikat Cotton Dupatta
            </h1>
            <p className="text-base text-neutral-muted">
              Woven by <strong className="text-neutral-ink font-medium">Meera Devi</strong> ·
              Bargarh, Odisha
            </p>
            <p className="text-2xl font-semibold text-neutral-ink tabular-nums">
              {formatRupees(2600)}
            </p>
          </header>

          <section aria-label="Maker greeting" className="border border-neutral-line rounded p-4 bg-neutral-surface space-y-3">
            <Button variant="secondary" fullWidth>
              <Volume2 size={20} strokeWidth={1.75} aria-hidden="true" />
              <span>Hear the maker</span>
            </Button>
            <p lang="hi" className="text-neutral-ink">
              “यह इकत दुपट्टा मैंने अपने करघे पर 14 घंटे में बुना है।”
            </p>
            <p className="text-sm text-neutral-muted">
              “I wove this ikat dupatta on my pit loom over 14 hours.”
            </p>
          </section>

          <section aria-label="Verified evidence" className="space-y-2.5">
            <h2 className="text-xl font-semibold text-neutral-ink">Truth-Lock evidence</h2>
            <ul className="space-y-2 text-base text-neutral-body">
              <li className="flex items-start gap-2">
                <BadgeCheck size={20} strokeWidth={1.75} className="shrink-0 mt-0.5 text-status-haan" aria-hidden="true" />
                <span>Double-ikat tie-resist pattern verified in maker photo</span>
              </li>
              <li className="flex items-start gap-2">
                <BadgeCheck size={20} strokeWidth={1.75} className="shrink-0 mt-0.5 text-status-haan" aria-hidden="true" />
                <span>Price approved by artisan (Proposal #41)</span>
              </li>
            </ul>
          </section>

          <div className="flex flex-col sm:flex-row gap-3 pt-2">
            <LinkButton href="/inquiry" variant="primary" fullWidth>
              <Handshake size={20} strokeWidth={1.75} aria-hidden="true" />
              <span>Send bulk inquiry</span>
            </LinkButton>
            <LinkButton href={`/story/${id}`} variant="secondary" fullWidth>
              <QrCode size={20} strokeWidth={1.75} aria-hidden="true" />
              <span>View QR story card</span>
            </LinkButton>
          </div>
        </div>
      </div>
    </div>
  );
}
