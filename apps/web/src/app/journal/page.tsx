import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { NewsletterSection } from "@/components/site/NewsletterSection";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";
import { JOURNAL_ENTRIES } from "@/content/journal";

export const metadata: Metadata = {
  title: "Journal",
  description: "How Hastakshar works, and why. By the Hastakshar team.",
};

export default function JournalIndexPage() {
  return (
    <PublicSiteShell>
      <div className="max-w-[1200px] mx-auto px-5 lg:px-8 pt-12 pb-16 lg:pt-20 lg:pb-24 space-y-10">
        <header className="space-y-3">
          <h1 className="text-[40px] sm:text-[52px] font-semibold text-neutral-ink leading-[1.08] tracking-tight">
            Journal
          </h1>
          <p className="text-base sm:text-lg text-neutral-body">
            How Hastakshar works, and why. By the Hastakshar team.
          </p>
        </header>

        <div className="divide-y divide-neutral-line border-t border-b border-neutral-line">
          {JOURNAL_ENTRIES.map((entry) => (
            <article key={entry.slug} className="py-8 lg:py-10">
              <Link
                href={`/journal/${entry.slug}`}
                className="group grid grid-cols-1 md:grid-cols-12 gap-6 lg:gap-10 items-center"
              >
                <div className="md:col-span-5 relative aspect-[16/10] w-full overflow-clip rounded border border-neutral-line bg-neutral-surface">
                  <Image
                    src={entry.image}
                    alt={entry.imageAlt}
                    fill
                    sizes="(min-width: 768px) 440px, 100vw"
                    className="object-cover"
                  />
                </div>
                <div className="md:col-span-7 space-y-2.5">
                  <p className="text-[13px] text-neutral-muted">{entry.date}</p>
                  <h2 className="text-2xl sm:text-[28px] font-semibold text-neutral-ink leading-snug group-hover:underline underline-offset-4">
                    {entry.title}
                  </h2>
                  <p className="text-base text-neutral-body leading-relaxed">{entry.lead}</p>
                </div>
              </Link>
            </article>
          ))}
        </div>
      </div>

      <NewsletterSection />
    </PublicSiteShell>
  );
}
