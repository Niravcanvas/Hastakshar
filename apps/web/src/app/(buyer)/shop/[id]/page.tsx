import type { Metadata } from "next";
import { ArrowLeft, BadgeCheck, MapPin, ShieldCheck } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { StatusPill } from "@/components/StatusPill";
import { PieceBuyPanel } from "@/components/store/PieceBuyPanel";
import { StoryVoiceBox } from "@/components/store/StoryVoiceBox";
import { getDemoProduct } from "@/components/store/demoCatalog";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Piece listing",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function BuyerPiecePage({ params }: PageProps) {
  const { id } = await params;
  const product = getDemoProduct(id);

  return (
    <div lang="en" className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-10 py-8 lg:py-10 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <LinkButton href="/shop" variant="secondary">
          <ArrowLeft size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Back to shop</span>
        </LinkButton>
        <span className="inline-flex items-center px-2.5 py-1 rounded border border-neutral-line bg-neutral-sunken text-[13px] font-medium text-neutral-muted">
          Demo piece · TEST MODE
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-start">
        <div className="aspect-square rounded border border-neutral-line bg-neutral-surface flex flex-col items-center justify-center p-8 text-center">
          <span className="text-5xl font-medium text-neutral-muted select-none" aria-hidden="true">
            {product.title.charAt(0)}
          </span>
          <span className="mt-3 text-sm text-neutral-muted">
            Photo placeholder · {product.id}
          </span>
        </div>

        <div className="space-y-6">
          <header className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <CraftTag label={product.craft.toLowerCase()} thread={product.thread} />
              <CraftTag label={product.secondaryTag.label} thread={product.secondaryTag.thread} />
              <StatusPill status="haan" label="Verified handmade" />
            </div>
            <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
              {product.title}
            </h1>
            <p className="inline-flex items-center gap-1.5 text-base text-neutral-muted">
              <MapPin size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>
                <strong className="text-neutral-ink font-medium">{product.makerName}</strong> ·{" "}
                {product.clusterFull}
              </span>
            </p>
            <p className="text-2xl font-semibold text-neutral-ink tabular-nums">
              {formatRupees(product.priceInr)}
            </p>
            <p className="text-sm text-neutral-body">{product.materialNote}</p>
          </header>

          <StoryVoiceBox
            headline={product.voiceHeadline}
            subtitle={product.voiceSubtitle}
            makerName={product.makerName}
          />

          <section aria-label="Verified evidence" className="border-y border-neutral-line py-4 space-y-2.5">
            <h2 className="text-base font-semibold text-neutral-ink inline-flex items-center gap-2">
              <ShieldCheck size={18} strokeWidth={1.75} className="text-status-haan" aria-hidden="true" />
              <span>Truth-Lock evidence</span>
            </h2>
            <ul className="space-y-2 text-sm text-neutral-body">
              {product.evidenceClaims.map((claim) => (
                <li key={claim} className="flex items-start gap-2">
                  <BadgeCheck
                    size={18}
                    strokeWidth={1.75}
                    className="shrink-0 mt-0.5 text-status-haan"
                    aria-hidden="true"
                  />
                  <span>{claim}</span>
                </li>
              ))}
            </ul>
          </section>

          <PieceBuyPanel product={product} />
        </div>
      </div>
    </div>
  );
}
