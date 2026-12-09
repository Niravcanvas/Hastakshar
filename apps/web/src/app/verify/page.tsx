import type { Metadata } from "next";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";
import { VerifyKeyCard } from "@/components/site/VerifyKeyCard";

export const metadata: Metadata = {
  title: "How a piece is verified",
};

const SECTIONS = [
  {
    heading: "1. The claims",
    body: "Each detail on a listing is tied to a photo, a measurement or the maker's own words. Anything without that is left out.",
  },
  {
    heading: "2. The maker's haan",
    body: "The listing is published only after the maker approves exactly what is shown.",
  },
  {
    heading: "3. The signature",
    body: "We sign the record with our private key. The story page checks it every time it is opened.",
  },
  {
    heading: "What it does not prove",
    body: "It is not a Geographical Indication mark or a government certificate, and it cannot see how the cloth was woven.",
  },
] as const;

export default function VerifyPage() {
  return (
    <PublicSiteShell>
      <div className="max-w-[680px] mx-auto px-5 lg:px-8 py-12 lg:py-20 space-y-8">
        <h1 className="text-[28px] lg:text-[32px] font-semibold text-neutral-ink leading-tight">
          How a piece is verified
        </h1>

        <div className="space-y-6">
          {SECTIONS.map((section) => (
            <section key={section.heading} className="space-y-2">
              <h2 className="text-base font-semibold text-neutral-ink">{section.heading}</h2>
              <p className="text-base text-neutral-body leading-relaxed">{section.body}</p>
            </section>
          ))}
        </div>

        <VerifyKeyCard />
      </div>
    </PublicSiteShell>
  );
}
