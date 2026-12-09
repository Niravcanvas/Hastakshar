import type { Metadata } from "next";
import Image from "next/image";
import { notFound } from "next/navigation";
import { NewsletterSection } from "@/components/site/NewsletterSection";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";
import { JOURNAL_ENTRIES, getJournalEntry } from "@/content/journal";

interface JournalEntryPageProps {
  params: Promise<{ slug: string }>;
}

export async function generateStaticParams() {
  return JOURNAL_ENTRIES.map((entry) => ({ slug: entry.slug }));
}

export async function generateMetadata({ params }: JournalEntryPageProps): Promise<Metadata> {
  const { slug } = await params;
  const entry = getJournalEntry(slug);
  if (!entry) {
    return { title: "Entry not found" };
  }
  return {
    title: entry.title,
    description: entry.lead,
  };
}

export default async function JournalEntryPage({ params }: JournalEntryPageProps) {
  const { slug } = await params;
  const entry = getJournalEntry(slug);
  if (!entry) {
    notFound();
  }

  return (
    <PublicSiteShell>
      <article>
        <header className="max-w-[680px] mx-auto px-5 lg:px-0 pt-12 pb-10 lg:pt-20 lg:pb-12 space-y-4">
          <p className="text-[13px] text-neutral-muted">
            {entry.date} · {entry.author}
          </p>
          <h1 className="text-[34px] sm:text-[44px] font-semibold text-neutral-ink leading-[1.1] tracking-tight">
            {entry.title}
          </h1>
          <p className="text-lg sm:text-xl text-neutral-body leading-relaxed">{entry.lead}</p>
        </header>

        <div className="relative aspect-[4/3] lg:aspect-[5/2] w-full overflow-clip bg-neutral-surface">
            <Image
              src={entry.image}
              alt={entry.imageAlt}
              fill
              priority
              sizes="100vw"
              className="object-cover"
            />
          </div>

        <div className="max-w-[680px] mx-auto px-5 lg:px-0 py-12 lg:py-16 space-y-6">
          {entry.paragraphs.map((paragraph, index) => (
            <p key={index} className="text-base sm:text-[17px] text-neutral-body leading-[1.7]">
              {paragraph}
            </p>
          ))}
        </div>
      </article>

      <NewsletterSection />
    </PublicSiteShell>
  );
}
