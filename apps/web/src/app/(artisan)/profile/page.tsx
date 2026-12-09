import type { Metadata } from "next";
import { Globe, MapPin, Pencil, User } from "lucide-react";
import { Button } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { MicButton } from "@/components/MicButton";
import { StatusPill } from "@/components/StatusPill";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Profile",
};

const LANGUAGES = [
  { code: "hi", label: "हिन्दी", name: "Hindi", active: true },
  { code: "ta", label: "தமிழ்", name: "Tamil", active: false },
  { code: "bn", label: "বাংলা", name: "Bengali", active: false },
  { code: "en", label: "English", name: "English", active: false },
] as const;

export default function ProfilePage() {
  return (
    <div lang="en" className="space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-sm text-neutral-muted">
            <User size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Maker record</span>
          </div>
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
            Meera Devi
          </h1>
          <p lang="hi" className="text-neutral-muted">
            मीरा देवी
          </p>
        </div>
        <MicButton label="Speak" />
      </header>

      <section aria-label="Workshop details" className="border border-neutral-line rounded p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CraftTag label="Sambalpuri Ikat" thread="lac" />
          <StatusPill status="haan" label="Verified cluster" />
        </div>

        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-base tabular-nums">
          <div>
            <dt className="text-sm text-neutral-muted inline-flex items-center gap-1.5">
              <MapPin size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>Cluster</span>
            </dt>
            <dd className="font-medium text-neutral-ink mt-0.5">Bargarh, Odisha</dd>
          </div>
          <div>
            <dt className="text-sm text-neutral-muted">Looms &amp; pace</dt>
            <dd className="font-medium text-neutral-ink mt-0.5">1 pit loom · 4 days / piece</dd>
          </div>
          <div>
            <dt className="text-sm text-neutral-muted">Fair hourly wage</dt>
            <dd className="font-medium text-neutral-ink mt-0.5">{formatRupees(95)} / hr</dd>
          </div>
        </dl>

        <Button variant="secondary" fullWidth>
          <Pencil size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Update workshop details</span>
        </Button>
      </section>

      <section aria-label="Voice language" className="border border-neutral-line rounded p-5 space-y-3">
        <h2 className="text-xl font-semibold text-neutral-ink inline-flex items-center gap-2">
          <Globe size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Spoken language</span>
        </h2>
        <div className="grid grid-cols-2 gap-3">
          {LANGUAGES.map((langItem) => (
            <button
              key={langItem.code}
              type="button"
              lang={langItem.code}
              aria-pressed={langItem.active}
              className={
                langItem.active
                  ? "min-h-[48px] px-4 py-3 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink text-left font-medium"
                  : "min-h-[48px] px-4 py-3 rounded bg-neutral-canvas text-neutral-ink border border-neutral-line-strong hover:border-neutral-ink text-left font-medium"
              }
            >
              <span className="block text-base">{langItem.label}</span>
              <span
                lang="en"
                className={langItem.active ? "text-[13px] text-neutral-line" : "text-[13px] text-neutral-muted"}
              >
                {langItem.name}
              </span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
