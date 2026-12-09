import type { Metadata } from "next";
import Image from "next/image";
import { Check, IndianRupee, ShieldCheck, X } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";

export const metadata: Metadata = {
  title: { absolute: "hastakshar · Your craft. Your words. Your price." },
  description:
    "Tell Hastakshar about a piece in your own language. It writes the listing, works out a price that covers your costs, and does nothing until you say haan.",
};

const STEPS = [
  {
    step: "Step 1",
    title: "Speak and show",
    body: "Send a voice note and a few photos. If a photo is dark or blurred, you are asked to take it again.",
    image: "/photos/hands-fringe.jpg",
    alt: "Hands finishing the knotted fringe of a handwoven textile",
  },
  {
    step: "Step 2",
    title: "Hear it back",
    body: "The story and the price are read to you in your language, with the cost floor first.",
    image: "/photos/woman-loom.jpg",
    alt: "Weaver seated at a wooden handloom",
  },
  {
    step: "Step 3",
    title: "Say haan or na",
    body: "Haan publishes it. Na changes it. If the answer is unclear, you are asked again.",
    image: "/photos/dyed-yarn.jpg",
    alt: "Rows of brightly dyed yarn drying in the sun",
  },
] as const;

const PROMISES = [
  {
    icon: ShieldCheck,
    title: "Only what's true",
    body: "Every claim on a listing comes from a photo, a measurement or your own words.",
  },
  {
    icon: Check,
    title: "Your haan, every time",
    body: "No price, order, discount or deadline takes effect until you approve it.",
  },
  {
    icon: IndianRupee,
    title: "Never below your cost",
    body: "Materials, your hours and overheads are added up. No offer goes under that line.",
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
    a: "It is designed for Hindi, Marathi, Tamil, Bengali, Telugu, Gujarati and English. Check the sign-in screen for what is available today.",
  },
  {
    q: "Can it sell without asking me?",
    a: "No. Every commitment waits for your haan.",
  },
  {
    q: "Does a signature prove the piece is handmade?",
    a: "It proves the record came from Hastakshar and has not been altered. It is not a government certification.",
  },
] as const;

export default function HomePage() {
  return (
    <PublicSiteShell>
      {/* Hero */}
      <section className="py-12 lg:py-24">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 grid grid-cols-1 lg:grid-cols-2 items-center gap-10 lg:gap-16">
          <div className="space-y-6">
            <h1 className="text-[36px] sm:text-[40px] leading-[1.15] font-semibold text-neutral-ink tracking-tight">
              Your craft.
              <br />
              Your words.
              <br />
              Your price.
            </h1>
            <p className="text-base sm:text-lg text-neutral-body leading-relaxed max-w-md">
              Tell Hastakshar about a piece in your own language. It writes the listing, works out
              a price that covers your costs, and does nothing until you say haan.
            </p>
            <div className="flex flex-col sm:flex-row gap-3 pt-1">
              <LinkButton href="/signin" variant="primary" className="w-full sm:w-auto">
                I make things
              </LinkButton>
              <LinkButton href="/shop" variant="secondary" className="w-full sm:w-auto">
                Browse the shop
              </LinkButton>
            </div>
          </div>

          <div className="relative aspect-[4/3] w-full overflow-hidden rounded border border-neutral-line bg-neutral-surface">
            <Image
              src="/photos/man-loom.jpg"
              alt="Weaver working at a wooden handloom with blue and white ikat cloth"
              fill
              priority
              sizes="(min-width: 1024px) 540px, 100vw"
              className="object-cover"
            />
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how" className="bg-neutral-surface border-y border-neutral-line py-12 lg:py-24 scroll-mt-20">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 space-y-10">
          <h2 className="text-[24px] sm:text-[28px] font-semibold text-neutral-ink leading-tight">
            Say it once. The rest is paperwork we do.
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 lg:gap-8">
            {STEPS.map((item) => (
              <div key={item.step} className="space-y-3">
                <div className="relative aspect-[16/10] w-full overflow-hidden rounded border border-neutral-line bg-neutral-canvas">
                  <Image
                    src={item.image}
                    alt={item.alt}
                    fill
                    loading="lazy"
                    sizes="(min-width: 768px) 360px, 100vw"
                    className="object-cover"
                  />
                </div>
                <div className="space-y-1">
                  <div className="text-[13px] text-neutral-muted">{item.step}</div>
                  <h3 className="text-base font-semibold text-neutral-ink">{item.title}</h3>
                  <p className="text-sm text-neutral-body leading-relaxed">{item.body}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Nothing happens without your haan */}
      <section className="py-12 lg:py-24">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 grid grid-cols-1 lg:grid-cols-2 items-center gap-10 lg:gap-16">
          <div className="space-y-4">
            <h2 className="text-[24px] sm:text-[28px] font-semibold text-neutral-ink leading-tight">
              Nothing happens without your haan.
            </h2>
            <p className="text-base text-neutral-body leading-relaxed max-w-md">
              A price, a listing, a bulk deal: each one is read aloud and waits for you. The words
              you approve are the words that are carried out. Silence is never taken as yes.
            </p>
          </div>

          <div
            aria-label="Example price proposal"
            className="rounded border border-neutral-line bg-neutral-canvas p-5 sm:p-6 space-y-4"
          >
            <div className="text-[13px] text-neutral-muted">Example · price proposal</div>
            <p lang="hi" className="text-base font-medium text-neutral-ink">
              आपकी लागत ₹1,450 है। सुझाई गई कीमत ₹2,600 है। हाँ या ना?
            </p>
            <p className="text-[13px] text-neutral-muted">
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
      </section>

      {/* Three promises */}
      <section className="bg-neutral-surface border-y border-neutral-line py-12 lg:py-24">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 space-y-10">
          <h2 className="text-[24px] sm:text-[28px] font-semibold text-neutral-ink leading-tight">
            Three promises, built into the code
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {PROMISES.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="rounded border border-neutral-line bg-neutral-canvas p-6 space-y-3"
                >
                  <Icon size={20} strokeWidth={1.75} className="text-neutral-ink" aria-hidden="true" />
                  <h3 className="text-base font-semibold text-neutral-ink">{item.title}</h3>
                  <p className="text-sm text-neutral-body leading-relaxed">{item.body}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Census figures */}
      <section className="py-12 lg:py-24">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 space-y-10">
          <h2 className="text-[24px] sm:text-[28px] font-semibold text-neutral-ink leading-tight">
            The cloth sells for thousands. The maker keeps hundreds.
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            {CENSUS_FIGURES.map((item) => (
              <div key={item.figure} className="space-y-2">
                <div className="text-[32px] sm:text-[36px] font-semibold text-neutral-ink leading-tight tabular-nums">
                  {item.figure}
                </div>
                <p className="text-sm text-neutral-body leading-relaxed">{item.description}</p>
                <p className="text-[13px] text-neutral-muted">{item.source}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Scan the card */}
      <section className="bg-neutral-surface border-y border-neutral-line py-12 lg:py-24">
        <div className="max-w-[1200px] mx-auto px-5 lg:px-8 grid grid-cols-1 lg:grid-cols-2 items-center gap-10 lg:gap-16">
          <div className="relative aspect-[4/3] w-full overflow-hidden rounded border border-neutral-line bg-neutral-canvas">
            <Image
              src="/photos/loom-still.jpg"
              alt="Wooden handloom with patterned cloth in natural daylight"
              fill
              loading="lazy"
              sizes="(min-width: 1024px) 540px, 100vw"
              className="object-cover"
            />
          </div>

          <div className="space-y-4">
            <h2 className="text-[24px] sm:text-[28px] font-semibold text-neutral-ink leading-tight">
              Scan the card. Meet the maker.
            </h2>
            <p className="text-base text-neutral-body leading-relaxed max-w-md">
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
      <section className="py-12 lg:py-24">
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

      {/* Bottom CTA */}
      <section className="bg-neutral-surface border-t border-neutral-line py-16 lg:py-24">
        <div className="max-w-[680px] mx-auto px-5 lg:px-8 text-center space-y-6">
          <h2 className="text-[28px] sm:text-[32px] font-semibold text-neutral-ink leading-tight">
            Tell us about one piece.
          </h2>
          <div>
            <LinkButton href="/signin" variant="primary">
              Start with your voice
            </LinkButton>
          </div>
        </div>
      </section>
    </PublicSiteShell>
  );
}
