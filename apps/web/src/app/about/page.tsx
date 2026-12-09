import type { Metadata } from "next";
import { AmbientVideo } from "@/components/site/AmbientVideo";
import { NewsletterSection } from "@/components/site/NewsletterSection";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";
import { assetUrl } from "@/lib/assets";

export const metadata: Metadata = {
  title: "Our story",
  description:
    "Hastakshar means signature. We are building it for people who make things by hand and sell them through someone else.",
};

const SECTIONS = [
  {
    heading: "What we saw",
    body: "A handwoven piece can pass through several hands before it is sold. Along the way the maker's name falls off, the story is rewritten, and the price is set by someone who did not spend the days at the loom.",
  },
  {
    heading: "What we are building",
    body: "A helper you talk to in your own language. It turns what you say and show into a listing, works out a price from your own costs, and reads it back to you. Nothing happens until you say haan.",
  },
  {
    heading: "Three rules we will not trade",
    body: "Only what is true goes on a listing. Every commitment waits for the maker. No price goes below the maker's cost.",
  },
  {
    heading: "Where we are",
    body: "Hastakshar is a prototype made by The Legendary Tea Party for a hackathon on agentic AI. Parts of it are not connected yet, and the pages say so where that is the case.",
  },
] as const;

export default function AboutPage() {
  return (
    <PublicSiteShell>
      <article>
        <header className="max-w-[1200px] mx-auto px-5 lg:px-8 pt-12 pb-10 lg:pt-20 lg:pb-14">
          <h1 className="text-[44px] sm:text-[60px] lg:text-[clamp(64px,6.6vw,96px)] font-semibold text-neutral-ink leading-[1.08] tracking-tight">
            A signature is a promise
          </h1>
        </header>

        <div className="relative aspect-[4/3] lg:aspect-[5/2] w-full overflow-clip bg-neutral-surface">
          <AmbientVideo
            src={assetUrl("/videos/weaving-story.mp4")}
            poster={assetUrl("/videos/weaving-story.jpg")}
            ariaLabel="Hands weaving red and green cloth on a wooden loom"
          />
        </div>

        <div className="max-w-[680px] mx-auto px-5 lg:px-0 py-12 lg:py-20 space-y-10">
          <p className="text-xl sm:text-2xl font-medium text-neutral-ink leading-relaxed">
            Hastakshar means signature. We are building it for people who make things by hand and
            sell them through someone else.
          </p>

          <div className="divide-y divide-neutral-line border-t border-neutral-line">
            {SECTIONS.map((section) => (
              <section key={section.heading} className="py-8 space-y-2.5">
                <h2 className="text-lg font-semibold text-neutral-ink">{section.heading}</h2>
                <p className="text-base text-neutral-body leading-relaxed">{section.body}</p>
              </section>
            ))}
          </div>
        </div>
      </article>

      <NewsletterSection />
    </PublicSiteShell>
  );
}
