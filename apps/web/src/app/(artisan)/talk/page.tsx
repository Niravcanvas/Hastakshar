import type { Metadata } from "next";
import { Camera, MessageSquareText, Scale } from "lucide-react";
import { Button } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { MicButton } from "@/components/MicButton";
import { ProposalCard } from "@/components/ProposalCard";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Talk",
};

export default function TalkPage() {
  return (
    <div lang="en" className="space-y-6">
      <header className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <CraftTag label="Sambalpuri Ikat" thread="lac" />
          <span className="inline-flex items-center gap-1.5 text-sm text-neutral-muted">
            <Scale size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Mol · Pricing</span>
          </span>
        </div>
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          Speak about your piece
        </h1>
        <p className="text-base text-neutral-body">
          Share yarn weight, loom hours, or ask for a price check in your own language.
        </p>
      </header>

      <section aria-label="Voice controls" className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-4">
        <p lang="hi" className="text-neutral-ink font-medium">
          “इस दुपट्टे के बारे में बताइए — कितना समय और सामग्री लगी?”
        </p>
        <p className="text-sm text-neutral-muted">
          Tell us about this dupatta — how many days and materials went into it?
        </p>
        <div className="flex flex-wrap items-center gap-3 pt-1">
          <MicButton label="Speak" />
          <div className="flex flex-col gap-2 flex-1 min-w-[160px]">
            <Button variant="secondary" fullWidth>
              <Camera size={20} strokeWidth={1.75} aria-hidden="true" />
              <span>Add photo</span>
            </Button>
            <Button variant="secondary" fullWidth>
              <MessageSquareText size={20} strokeWidth={1.75} aria-hidden="true" />
              <span>Type instead</span>
            </Button>
          </div>
        </div>
      </section>

      <section aria-label="Pending proposal">
        <ProposalCard
          title={`Set price at ${formatRupees(2600)}`}
          lang="hi"
          spokenSummary={`“एक जैसे इकत दुपट्टे ${formatRupees(2400)} से ${formatRupees(3100)} में बिकते हैं। आपकी लागत सीमा ${formatRupees(1450)} है। मेरा सुझाव ${formatRupees(2600)} है। हाँ या ना?”`}
          evidence={[
            `Cost floor ${formatRupees(1450)} (silk yarn + natural dye + 14 loom hours)`,
            "Photo 1: verified double-ikat weft border",
            "Artisan transcript: hand-dyed in Bargarh cluster",
          ]}
          labels={{
            haan: "हाँ",
            haanSub: "Haan · Yes",
            na: "नहीं",
            naSub: "Na · No",
          }}
        />
      </section>
    </div>
  );
}
