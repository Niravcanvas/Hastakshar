import type { Metadata } from "next";
import { LegalLayout } from "@/components/site/LegalLayout";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";

export const metadata: Metadata = {
  title: "Terms of service",
  description: "Plain-language terms for the Hastakshar prototype.",
};

const TERMS = [
  {
    heading: "1. This is a prototype",
    body: "It may change, stop or lose data. Do not depend on it for your livelihood yet.",
  },
  {
    heading: "2. Payments are test payments",
    body: "No money moves and nothing is shipped through this prototype.",
  },
  {
    heading: "3. Makers",
    body: "Tell us only what is true about your work, and use only photos of your own pieces. Nothing is published or committed without your haan.",
  },
  {
    heading: "4. Buyers",
    body: "A listing records what the maker said and showed. A signature is not a certificate of authenticity.",
  },
  {
    heading: "5. Content",
    body: "Your photos, words and stories remain yours. By publishing a piece you let us show them on its listing and story card.",
  },
  {
    heading: "6. Acceptable use",
    body: "Do not copy another maker's work as your own, send automated requests, or try to reach data that is not yours.",
  },
  {
    heading: "7. Liability and law",
    body: "To be set out before any public launch.",
  },
] as const;

export default function TermsPage() {
  return (
    <PublicSiteShell>
      <LegalLayout>
        <header className="space-y-3">
          <h1 className="text-[36px] sm:text-[44px] font-semibold text-neutral-ink leading-[1.1] tracking-tight">
            Terms of service
          </h1>
          <p className="text-[13px] text-neutral-muted">
            Draft for a prototype · last updated 10 December 2026 · not reviewed by a lawyer.
          </p>
        </header>

        <ol className="space-y-7">
          {TERMS.map((item) => (
            <li key={item.heading} className="space-y-1.5">
              <h2 className="text-lg font-semibold text-neutral-ink">{item.heading}</h2>
              <p className="text-base text-neutral-body leading-relaxed">{item.body}</p>
            </li>
          ))}
        </ol>
      </LegalLayout>
    </PublicSiteShell>
  );
}
