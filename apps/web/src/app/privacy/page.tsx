import type { Metadata } from "next";
import { LegalLayout } from "@/components/site/LegalLayout";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";

export const metadata: Metadata = {
  title: "Privacy policy",
  description: "What Hastakshar collects, how it is used, and what is never done with your data.",
};

const SECTIONS = [
  {
    heading: "What we collect from makers",
    body: "Phone number; name, village, craft, looms, days per piece and wage; voice recordings and their transcripts; typed messages; photos; prices; and your haan or na answers.",
  },
  {
    heading: "What we collect from buyers",
    body: "The name and contact you type into an order or bulk request, and what you asked for.",
  },
  {
    heading: "What we use it for",
    body: "Running your account, preparing listings and prices, carrying out only what you approved, and keeping a record of approvals.",
  },
  {
    heading: "Who else processes it",
    body: "Google's Gemini service turns speech into text and text into speech, and processes text to understand it and word replies. Razorpay handles payments, in test mode only. Photos and recordings are kept in our own file storage.",
  },
  {
    heading: "What is public",
    body: "For a published piece: the maker's name, village or cluster, story, photos, claims and price. Never the phone number.",
  },
  {
    heading: "How long we keep it",
    body: "A retention period has not been set. Approval records and completed orders are kept as a permanent record. There is no self-serve deletion yet.",
  },
  {
    heading: "What we do not do",
    body: "No advertising, no analytics trackers, no selling of data.",
  },
] as const;

export default function PrivacyPage() {
  return (
    <PublicSiteShell>
      <LegalLayout>
        <header className="space-y-3">
          <h1 className="text-[36px] sm:text-[44px] font-semibold text-neutral-ink leading-[1.1] tracking-tight">
            Privacy policy
          </h1>
          <p className="text-[13px] text-neutral-muted">
            Draft for a prototype · last updated 10 December 2026 · not reviewed by a lawyer.
          </p>
        </header>

        <div className="space-y-7">
          {SECTIONS.map((section) => (
            <section key={section.heading} className="space-y-1.5">
              <h2 className="text-lg font-semibold text-neutral-ink">{section.heading}</h2>
              <p className="text-base text-neutral-body leading-relaxed">{section.body}</p>
            </section>
          ))}
        </div>
      </LegalLayout>
    </PublicSiteShell>
  );
}
