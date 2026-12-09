import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, Check, X } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { AmbientVideo } from "@/components/site/AmbientVideo";
import { NewsletterSection } from "@/components/site/NewsletterSection";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";
import { JOURNAL_ENTRIES } from "@/content/journal";
import { assetUrl } from "@/lib/assets";

export const metadata: Metadata = {
  title: { absolute: "hastakshar · Your craft. Your words. Your price." },
  description:
    "Tell Hastakshar about a piece in your own language. It writes the listing, works out a price that covers your costs, and does nothing until you say haan.",
};

const STEPS = [
  {
    number: "01",
    title: "Speak and show",
    body: "Send a voice note and a few photos. If a photo is dark or blurred, you are asked to take it again.",
  },
  {
    number: "02",
    title: "Hear it back",
    body: "The story and the price are read to you in your language, with the cost floor first.",
  },
  {
    number: "03",
    title: "Say haan or na",
    body: "Haan publishes it. Na changes it. If the answer is unclear, you are asked again.",
  },
] as const;

const CRAFTS = [
  {
    name: "Ikat",
    native: "इकत",
    description: "The thread is tied and dyed before it is woven.",
    threadClass: "bg-thread-indigo-solid",
  },
  {
    name: "Jamdani",
    native: "जामदानी",
    description: "Motifs are added by hand on the loom, thread by thread.",
    threadClass: "bg-thread-lac-solid",
  },
  {
    name: "Kantha",
    native: "कांथा",
    description: "Layers of cloth held and drawn on with a running stitch.",
    threadClass: "bg-thread-rose-solid",
  },
  {
    name: "Bandhani",
    native: "बांधनी",
    description: "Tiny knots are tied, dyed around, then opened.",
    threadClass: "bg-thread-turmeric-solid",
  },
] as const;

const CENSUS_FIGURES = [
  {
    figure: "26.7 lakh",
    description: "handloom weavers in India, with 8.5 lakh allied workers",
    source: "4th All India Handloom Census, 2019–20",
  },
  {
    figure: "71%",
    description: "of them are women, and about 90% are rural",
    source: "4th All India Handloom Census, 2019–20",
  },
  {
    figure: "≈ ₹270",
    description: "of value added per craft worker per day",
    source: "IHD and Crafts Council, Economics of Indian Craft, 2026",
  },
] as const;

const QUESTIONS = [
  {
    q: "Do I need to type?",
    a: "No. You can speak and tap. Typing is there if you prefer it.",
  },
  {
    q: "Which languages?",
    a: "It is designed for Hindi, Marathi, Tamil, Bengali, Telugu, Gujarati and English.",
  },
  {
    q: "Can it sell without asking me?",
    a: "No. Every commitment waits for your haan.",
  },
  {
    q: "Does a signature prove the piece is handmade?",
    a: "It proves the record has not been altered. It is not a government certification.",
  },
] as const;

const THREAD_BARS = [
  "bg-thread-indigo-solid",
  "bg-thread-lac-solid",
  "bg-thread-rose-solid",
  "bg-thread-turmeric-solid",
  "bg-thread-neem-solid",
] as const;

export default function HomePage() {
  const [featuredEntry, ...otherEntries] = JOURNAL_ENTRIES;

  return (
    <PublicSiteShell>
      {/* Hero */}
      <section className="pt-10 pb-14 lg:pt-20 lg:pb-20">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 space-y-10 lg:space-y-14">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 lg:items-end">
            <h1 className="lg:col-span-7 text-[52px] sm:text-[64px] lg:text-[clamp(68px,7.4vw,112px)] leading-[1.02] font-semibold text-neutral-ink tracking-tight">
              Your craft.
              <br />
              Your words.
              <br />
              Your price.
            </h1>

            <div className="lg:col-span-5 space-y-6">
              <p className="text-base sm:text-lg text-neutral-body leading-relaxed">
                Tell Hastakshar about a piece in your own language. It writes the listing, works out
                a price that covers your costs, and does nothing until you say haan.
              </p>
              <div className="flex flex-col sm:flex-row gap-3">
                <LinkButton href="/signin" variant="primary" className="w-full sm:w-auto">
                  I make things
                </LinkButton>
                <LinkButton href="/shop" variant="secondary" className="w-full sm:w-auto">
                  Browse the shop
                </LinkButton>
              </div>
            </div>
          </div>

        </div>
          <div className="relative aspect-[4/3] lg:aspect-[2/1] w-full overflow-clip bg-neutral-surface mt-10 lg:mt-14">
            <Image
              src={assetUrl("/photos/man-loom.jpg")}
              alt="Weaver working at a wooden handloom with blue and white ikat cloth"
              fill
              priority
              sizes="100vw"
              className="object-cover editorial-parallax-img"
            />
          </div>
      </section>

      {/* Editorial statement */}
      <section className="py-12 lg:py-20 editorial-reveal">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 space-y-8">
          <p className="text-[26px] sm:text-[32px] lg:text-[40px] leading-[1.2] font-semibold text-neutral-ink tracking-tight max-w-4xl">
            A handwoven piece passes through many hands. The maker&apos;s name should not fall off
            on the way.
          </p>
          <div className="flex items-center gap-2" aria-hidden="true">
            {THREAD_BARS.map((colorClass) => (
              <span key={colorClass} className={`h-[3px] w-10 rounded-full ${colorClass}`} />
            ))}
          </div>
        </div>
      </section>

      {/* How it works (sticky photo on desktop) */}
      <section
        id="how"
        className="bg-neutral-surface border-y border-neutral-line py-14 lg:py-24 scroll-mt-20"
      >
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-16 items-start">
          <div className="lg:col-span-5 lg:sticky lg:top-24">
            <div className="relative aspect-[4/3] lg:aspect-[4/5] w-full overflow-clip rounded border border-neutral-line bg-neutral-canvas">
              <AmbientVideo
                src={assetUrl("/videos/weaving-hands.mp4")}
                poster={assetUrl("/videos/weaving-hands.jpg")}
                ariaLabel="A weaver working a loom with a white fringe"
              />
            </div>
          </div>

          <div className="lg:col-span-7 space-y-10 lg:space-y-14">
            <h2 className="text-[28px] sm:text-[36px] font-semibold text-neutral-ink leading-tight tracking-tight">
              Say it once. The rest is paperwork we do.
            </h2>

            <ol className="divide-y divide-neutral-line border-t border-b border-neutral-line">
              {STEPS.map((item) => (
                <li
                  key={item.number}
                  className="py-8 lg:py-12 grid grid-cols-1 sm:grid-cols-12 gap-3 sm:gap-6 items-baseline editorial-reveal"
                >
                  <span className="sm:col-span-2 text-2xl sm:text-3xl font-semibold text-neutral-line-strong tabular-nums">
                    {item.number}
                  </span>
                  <div className="sm:col-span-10 space-y-2">
                    <h3 className="text-lg sm:text-xl font-semibold text-neutral-ink">
                      {item.title}
                    </h3>
                    <p className="text-base text-neutral-body leading-relaxed">{item.body}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      {/* Loom video */}
      <section className="w-full overflow-clip bg-neutral-surface">
        <div className="relative aspect-video w-full lg:max-h-[90svh]">
          <AmbientVideo
            src={assetUrl("/videos/weaving-loom.mp4")}
            poster={assetUrl("/videos/weaving-loom.jpg")}
            ariaLabel="Hands working a wooden handloom"
          />
        </div>
      </section>

      {/* Made for work like this */}
      <section className="py-14 lg:py-24 editorial-reveal">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 space-y-8">
          <h2 className="text-[24px] sm:text-[28px] font-semibold text-neutral-ink leading-tight">
            Made for work like this
          </h2>

          <ul className="divide-y divide-neutral-line border-t border-b border-neutral-line">
            {CRAFTS.map((craft) => (
              <li
                key={craft.name}
                className="py-6 sm:py-7 flex flex-col md:flex-row md:items-center gap-3 md:gap-8"
              >
                <div className="flex items-center gap-4 md:w-1/3">
                  <span
                    className={`hidden md:block w-[3px] h-9 shrink-0 rounded-full ${craft.threadClass}`}
                    aria-hidden="true"
                  />
                  <span
                    className={`md:hidden h-[3px] w-8 shrink-0 rounded-full ${craft.threadClass}`}
                    aria-hidden="true"
                  />
                  <span className="text-[28px] sm:text-[34px] font-semibold text-neutral-ink tracking-tight leading-none">
                    {craft.name}
                  </span>
                </div>
                <div lang="hi" className="text-base text-neutral-muted md:w-1/5">
                  {craft.native}
                </div>
                <p className="text-sm sm:text-base text-neutral-body md:flex-1">
                  {craft.description}
                </p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Haan or na */}
      <section className="bg-neutral-surface border-y border-neutral-line py-14 lg:py-24 editorial-reveal">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 grid grid-cols-1 lg:grid-cols-12 items-start gap-10 lg:gap-16">
          <div className="lg:col-span-5 space-y-4">
            <h2 className="text-[26px] sm:text-[32px] lg:text-[40px] font-semibold leading-[1.15] tracking-tight text-neutral-ink">
              Nothing happens without your haan.
            </h2>
            <p className="text-base text-neutral-body leading-relaxed max-w-md">
              A price, a listing, a bulk deal: each one is read aloud and waits for you. Silence is
              never taken as yes.
            </p>
          </div>

          <div className="lg:col-span-7">
            <div
              aria-label="Example price proposal"
              className="border-t border-neutral-ink pt-6 space-y-5"
            >
              <div className="text-[13px] text-neutral-muted">Example · price proposal</div>
              <p lang="hi" className="text-[22px] sm:text-[28px] font-semibold text-neutral-ink leading-snug text-balance">
                आपकी लागत ₹1,450 है। सुझाई गई कीमत ₹2,600 है। हाँ या ना?
              </p>
              <p className="text-sm text-neutral-muted">
                Your cost floor is ₹1,450. Suggested price ₹2,600. Yes or no?
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
                <div className="flex flex-col items-center justify-center rounded bg-neutral-ink text-neutral-canvas px-4 py-3 min-h-[56px]">
                  <span className="inline-flex items-center gap-2 text-base font-medium">
                    <Check size={18} strokeWidth={2} aria-hidden="true" />
                    <span>Haan</span>
                  </span>
                  <span lang="hi" className="text-xs text-neutral-canvas/80">
                    हाँ · yes
                  </span>
                </div>
                <div className="flex flex-col items-center justify-center rounded border border-neutral-line-strong bg-neutral-canvas text-status-na px-4 py-3 min-h-[56px]">
                  <span className="inline-flex items-center gap-2 text-base font-medium">
                    <X size={18} strokeWidth={2} aria-hidden="true" />
                    <span>Na</span>
                  </span>
                  <span lang="hi" className="text-xs text-status-na/80">
                    ना · no
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Census figures */}
      <section className="py-14 lg:py-24 editorial-reveal">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 space-y-10">
          <h2 className="text-[24px] sm:text-[28px] font-semibold text-neutral-ink leading-tight">
            The cloth sells for thousands. The maker keeps hundreds.
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8 border-t border-neutral-line pt-8">
            {CENSUS_FIGURES.map((item) => (
              <div key={item.figure} className="space-y-2">
                <div className="text-[36px] sm:text-[42px] font-semibold text-neutral-ink leading-tight tabular-nums tracking-tight">
                  {item.figure}
                </div>
                <p className="text-sm sm:text-base text-neutral-body leading-relaxed">
                  {item.description}
                </p>
                <p className="text-[13px] text-neutral-muted">{item.source}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Journal */}
      <section className="bg-neutral-surface border-y border-neutral-line py-14 lg:py-24 editorial-reveal">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 space-y-10">
          <div className="flex items-baseline justify-between gap-4">
            <h2 className="text-[24px] sm:text-[28px] font-semibold text-neutral-ink leading-tight">
              Journal
            </h2>
            <Link
              href="/journal"
              className="inline-flex items-center gap-1.5 min-h-[44px] text-sm font-medium text-neutral-ink hover:underline underline-offset-4"
            >
              <span>All entries</span>
              <ArrowRight size={16} strokeWidth={1.75} aria-hidden="true" />
            </Link>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            <article className="lg:col-span-6 space-y-4">
              <Link href={`/journal/${featuredEntry.slug}`} className="group block space-y-4">
                <div className="relative aspect-[4/3] w-full overflow-clip rounded border border-neutral-line bg-neutral-canvas">
                  <Image
                    src={featuredEntry.image}
                    alt={featuredEntry.imageAlt}
                    fill
                    loading="lazy"
                    sizes="(min-width: 1024px) 540px, 100vw"
                    className="object-cover"
                  />
                </div>
                <div className="space-y-1.5">
                  <h3 className="text-xl sm:text-2xl font-semibold text-neutral-ink group-hover:underline underline-offset-4">
                    {featuredEntry.title}
                  </h3>
                  <p className="text-sm sm:text-base text-neutral-body leading-relaxed">
                    {featuredEntry.lead}
                  </p>
                  <p className="text-[13px] text-neutral-muted">{featuredEntry.date}</p>
                </div>
              </Link>
            </article>

            {otherEntries.map((entry) => (
              <article key={entry.slug} className="lg:col-span-3 space-y-3">
                <Link href={`/journal/${entry.slug}`} className="group block space-y-3">
                  <div className="relative aspect-[4/3] w-full overflow-clip rounded border border-neutral-line bg-neutral-canvas">
                    <Image
                      src={entry.image}
                      alt={entry.imageAlt}
                      fill
                      loading="lazy"
                      sizes="(min-width: 1024px) 260px, 100vw"
                      className="object-cover"
                    />
                  </div>
                  <div className="space-y-1.5">
                    <h3 className="text-base sm:text-lg font-semibold text-neutral-ink group-hover:underline underline-offset-4 leading-snug">
                      {entry.title}
                    </h3>
                    <p className="text-sm text-neutral-body leading-relaxed">{entry.lead}</p>
                    <p className="text-[13px] text-neutral-muted">{entry.date}</p>
                  </div>
                </Link>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Scan the card */}
      <section className="py-14 lg:py-24 editorial-reveal">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 grid grid-cols-1 lg:grid-cols-12 items-center gap-10 lg:gap-16">
          <div className="lg:col-span-7 relative aspect-[4/3] w-full overflow-clip rounded border border-neutral-line bg-neutral-surface">
            <Image
              src={assetUrl("/photos/woman-loom.jpg")}
              alt="Weaver seated at a wooden handloom"
              fill
              loading="lazy"
              sizes="(min-width: 1024px) 640px, 100vw"
              className="object-cover editorial-parallax-img"
            />
          </div>

          <div className="lg:col-span-5 space-y-4">
            <h2 className="text-[24px] sm:text-[28px] font-semibold text-neutral-ink leading-tight">
              Scan the card. Meet the maker.
            </h2>
            <p className="text-base text-neutral-body leading-relaxed">
              Each published piece gets a signed record and a story page. You can read who made it,
              in their words, and check that the record has not been changed.
            </p>
            <div className="pt-1">
              <LinkButton href="/verify" variant="secondary">
                How it is verified
              </LinkButton>
            </div>
          </div>
        </div>
      </section>

      {/* Questions */}
      <section className="border-t border-neutral-line py-14 lg:py-24 editorial-reveal">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 space-y-8">
          <h2 className="text-[24px] sm:text-[28px] font-semibold text-neutral-ink leading-tight">
            Questions
          </h2>

          <dl className="divide-y divide-neutral-line border-t border-b border-neutral-line max-w-3xl">
            {QUESTIONS.map((item) => (
              <div key={item.q} className="py-5 space-y-1.5">
                <dt className="text-base font-semibold text-neutral-ink">{item.q}</dt>
                <dd className="text-sm text-neutral-body leading-relaxed">{item.a}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {/* Newsletter */}
      <NewsletterSection />
    </PublicSiteShell>
  );
}
