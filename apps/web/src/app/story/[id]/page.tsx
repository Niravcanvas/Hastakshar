import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, BadgeCheck, ShieldCheck, Volume2 } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { Button, LinkButton } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { StatusPill } from "@/components/StatusPill";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Provenance story",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function StoryPage({ params }: PageProps) {
  const { id } = await params;

  return (
    <div lang="en" className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to story content
      </a>

      <header className="border-b border-neutral-line bg-neutral-canvas pt-safe">
        <div className="max-w-2xl mx-auto px-4 min-h-[60px] flex items-center justify-between gap-3">
          <Link
            href="/shop"
            className="inline-flex items-center gap-2 min-h-[48px] text-neutral-ink font-semibold text-lg"
          >
            <BrandMark size={22} />
            <span>hastakshar</span>
          </Link>
          <LinkButton href={`/shop/${id}`} variant="secondary">
            <ArrowLeft size={18} strokeWidth={1.75} aria-hidden="true" />
            <span>View piece</span>
          </LinkButton>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="flex-1 w-full max-w-2xl mx-auto px-4 py-8 space-y-6 outline-none">
        <header className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <CraftTag label="Sambalpuri Ikat" thread="lac" />
            <StatusPill status="haan" label="Verified by Hastakshar" />
          </div>
          <h1 className="text-3xl font-semibold text-neutral-ink leading-tight">
            Indigo Double-Ikat Cotton Dupatta
          </h1>
          <p className="text-base text-neutral-body">
            Made by <strong className="text-neutral-ink font-medium">Meera Devi</strong> · Bargarh
            cluster, Odisha
          </p>
        </header>

        <section aria-label="Maker voice story" className="border border-neutral-line rounded p-5 bg-neutral-surface space-y-4">
          <Button variant="primary" fullWidth>
            <Volume2 size={20} strokeWidth={1.75} aria-hidden="true" />
            <span>Play artisan greeting</span>
          </Button>
          <blockquote lang="hi" className="text-lg text-neutral-ink font-medium">
            “मेरा नाम मीरा देवी है। यह दुपट्टा मैंने बिना बिजली के करघे पर प्राकृतिक नील के रंग से बुना है।”
          </blockquote>
          <p className="text-base text-neutral-body">
            “My name is Meera Devi. I wove this dupatta on a hand pit-loom using natural indigo
            dye.”
          </p>
        </section>

        <section aria-label="Verified provenance" className="border border-neutral-line rounded p-5 space-y-4">
          <h2 className="text-xl font-semibold text-neutral-ink inline-flex items-center gap-2">
            <ShieldCheck size={20} strokeWidth={1.75} className="text-status-haan" aria-hidden="true" />
            <span>Pehchaan provenance record</span>
          </h2>

          <ul className="space-y-2.5 text-base">
            <li className="flex items-start gap-2">
              <BadgeCheck size={20} strokeWidth={1.75} className="shrink-0 mt-0.5 text-status-haan" aria-hidden="true" />
              <span>Evidence: 3 workshop photos + spoken yarn details</span>
            </li>
            <li className="flex items-start gap-2">
              <BadgeCheck size={20} strokeWidth={1.75} className="shrink-0 mt-0.5 text-status-haan" aria-hidden="true" />
              <span className="tabular-nums">
                Maker-approved price: {formatRupees(2600)} (Proposal #41)
              </span>
            </li>
          </ul>

          <dl className="pt-3 border-t border-neutral-line grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-neutral-muted">Piece ID</dt>
              <dd className="font-medium text-neutral-ink">{id}</dd>
            </div>
            <div>
              <dt className="text-neutral-muted">Signature status (shell)</dt>
              <dd className="font-medium text-status-haan">Ed25519 verified placeholder</dd>
            </div>
          </dl>
        </section>
      </main>

      <footer className="border-t border-neutral-line py-6 px-4 text-center text-sm text-neutral-muted pb-safe">
        <span lang="hi">हस्ताक्षर</span> · hastakshar provenance card
      </footer>
    </div>
  );
}
