import type { Metadata } from "next";
import Link from "next/link";
import { ChevronRight, Globe, MapPin, ShieldCheck, User } from "lucide-react";
import { CraftTag } from "@/components/CraftTag";
import { DemoDataPill } from "@/components/artisan/DemoDataPill";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Profile",
};

export default function ProfilePage() {
  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <div className="flex items-center justify-between gap-2">
          <div className="inline-flex items-center gap-1.5 text-sm text-neutral-muted">
            <User size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>
              <span lang="hi">मैं</span> · Maker profile
            </span>
          </div>
          <DemoDataPill />
        </div>

        <h1
          lang="hi"
          className="text-[28px] font-semibold text-neutral-ink leading-tight"
        >
          मीरा देवी
        </h1>
        <p className="text-base text-neutral-muted">Meera Devi</p>
      </header>

      <section
        aria-label="Workshop details"
        className="border border-neutral-line rounded bg-neutral-canvas p-4 space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CraftTag label="Sambalpuri Ikat" thread="lac" />
          <span className="inline-flex items-center gap-1.5 text-sm text-neutral-muted">
            <MapPin size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Bargarh, Odisha</span>
          </span>
        </div>

        <dl className="grid grid-cols-2 gap-4 pt-3 border-t border-neutral-line tabular-nums">
          <div>
            <dt className="text-sm text-neutral-muted">Loom pace</dt>
            <dd className="text-lg font-medium text-neutral-ink mt-0.5">
              1 pit loom · 4 days
            </dd>
          </div>
          <div>
            <dt className="text-sm text-neutral-muted">Fair wage</dt>
            <dd className="text-lg font-medium text-neutral-ink mt-0.5">
              {formatRupees(95)} / hr
            </dd>
          </div>
        </dl>
      </section>

      <section aria-label="Language setting" className="space-y-2">
        <h2 className="text-[13px] font-medium text-neutral-muted">
          <span lang="hi">भाषा</span> · Language
        </h2>
        <Link
          href="/"
          className="flex items-center justify-between gap-3 min-h-[60px] p-4 rounded border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong transition-colors"
        >
          <div className="flex items-center gap-3 min-w-0">
            <Globe
              size={20}
              strokeWidth={1.75}
              className="text-neutral-ink shrink-0"
              aria-hidden="true"
            />
            <div className="min-w-0">
              <span
                lang="hi"
                className="block text-lg font-medium text-neutral-ink leading-snug"
              >
                हिन्दी
              </span>
              <span className="block text-sm text-neutral-muted">
                Hindi · Tap to change language
              </span>
            </div>
          </div>

          <ChevronRight
            size={20}
            strokeWidth={1.75}
            className="text-neutral-muted shrink-0"
            aria-hidden="true"
          />
        </Link>
      </section>

      <section
        aria-label="Voice and privacy"
        className="border border-neutral-line rounded bg-neutral-surface p-4 space-y-2"
      >
        <h2 className="text-lg font-semibold text-neutral-ink inline-flex items-center gap-2">
          <ShieldCheck size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Voice and privacy</span>
        </h2>
        <p lang="hi" className="text-lg text-neutral-body">
          आपकी आवाज़ फ़ोन पर सुरक्षित रहती है। आपकी “हाँ” के बिना कोई कीमत, प्रकाशन या
          सौदा तय नहीं होता।
        </p>
        <p className="text-sm text-neutral-muted">
          Voice notes stay saved on your phone until sent. Nothing is priced,
          published, or accepted without your spoken Haan.
        </p>
      </section>
    </div>
  );
}
