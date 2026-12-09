import type { Metadata } from "next";
import Link from "next/link";
import { BadgeCheck, FileCheck, MapPin, Package, ShieldCheck } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { LinkButton } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { StoryVoiceBox } from "@/components/store/StoryVoiceBox";
import { getDemoProduct } from "@/components/store/demoCatalog";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Story card",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function StoryPage({ params }: PageProps) {
  const { id } = await params;
  const piece = getDemoProduct(id);

  return (
    <div lang="en" className="min-h-dvh bg-neutral-canvas text-neutral-body flex flex-col">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to story content
      </a>

      <div className="w-full max-w-[390px] mx-auto flex-1 flex flex-col sm:border-x sm:border-neutral-line bg-neutral-canvas">
        {/* Top bar: wordmark + Demo piece pill */}
        <header className="border-b border-neutral-line bg-neutral-canvas px-4 min-h-[56px] flex items-center justify-between gap-3 pt-safe">
          <Link
            href="/shop"
            className="inline-flex items-center gap-2 min-h-[44px] text-neutral-ink font-semibold text-base tracking-tight"
          >
            <BrandMark size={20} />
            <span>hastakshar</span>
          </Link>
          <span className="inline-flex items-center px-2.5 py-1 rounded border border-neutral-line bg-neutral-sunken text-[13px] font-medium text-neutral-muted">
            Demo piece
          </span>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 flex flex-col outline-none">
          {/* 240 px photo placeholder full width */}
          <div className="w-full h-[240px] bg-neutral-surface border-b border-neutral-line flex flex-col items-center justify-center px-4 text-center">
            <span className="text-4xl font-medium text-neutral-muted select-none" aria-hidden="true">
              {piece.title.charAt(0)}
            </span>
            <span className="mt-2 text-[13px] text-neutral-muted">
              Photo placeholder · {piece.craft}
            </span>
          </div>

          <div className="p-4 space-y-5 flex-1 flex flex-col">
            {/* Title + maker/cluster */}
            <header className="space-y-1.5">
              <h1 className="text-[26px] font-semibold text-neutral-ink leading-tight">
                {piece.title}
              </h1>
              <p className="inline-flex items-center gap-1.5 text-sm text-neutral-muted">
                <MapPin size={16} strokeWidth={1.75} className="shrink-0" aria-hidden="true" />
                <span>
                  {piece.makerName} · {piece.clusterFull}
                </span>
              </p>
            </header>

            {/* Voice box */}
            <StoryVoiceBox
              headline={piece.voiceHeadline}
              subtitle={piece.voiceSubtitle}
              makerName={piece.makerName}
            />

            {/* CraftTags: ikat (indigo) and handwoven (neem) */}
            <div className="flex flex-wrap items-center gap-2">
              <CraftTag label={piece.craft.toLowerCase()} thread={piece.thread} />
              <CraftTag label={piece.secondaryTag.label} thread={piece.secondaryTag.thread} />
            </div>

            {/* Verified block between hairlines */}
            <section
              id="verified"
              aria-label="Verified provenance"
              className="border-y border-neutral-line py-4 space-y-2.5"
            >
              <h2 className="visually-hidden">Verification status</h2>
              <ul className="space-y-2.5 text-sm">
                <li className="flex items-start gap-2.5">
                  <BadgeCheck
                    size={18}
                    strokeWidth={1.75}
                    className="shrink-0 mt-0.5 text-status-haan"
                    aria-hidden="true"
                  />
                  <span className="font-medium text-status-haan">Verified handmade</span>
                </li>
                <li className="flex items-start gap-2.5">
                  <ShieldCheck
                    size={18}
                    strokeWidth={1.75}
                    className="shrink-0 mt-0.5 text-neutral-ink"
                    aria-hidden="true"
                  />
                  <span className="text-neutral-ink">
                    Signature valid · key {piece.signatureKeyShort}
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <FileCheck
                    size={18}
                    strokeWidth={1.75}
                    className="shrink-0 mt-0.5 text-neutral-ink"
                    aria-hidden="true"
                  />
                  <span className="text-neutral-body">
                    Every claim comes from {piece.pronounPossessive} photos or{" "}
                    {piece.pronounPossessive} words
                  </span>
                </li>
              </ul>
            </section>

            {/* Bottom CTAs */}
            <div className="mt-auto pt-1 space-y-2.5 pb-safe">
              <Link
                href={`/shop/${piece.id}`}
                className="inline-flex items-center justify-center gap-2 w-full min-h-[56px] px-5 py-3 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body text-base font-medium tabular-nums transition-colors duration-150"
              >
                <span>Buy · {formatRupees(piece.priceInr)}</span>
              </Link>

              <LinkButton href="/inquiry" variant="secondary" fullWidth>
                <Package size={18} strokeWidth={1.75} aria-hidden="true" />
                <span>Send a bulk inquiry</span>
              </LinkButton>
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
