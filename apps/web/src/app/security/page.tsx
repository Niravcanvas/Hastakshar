import type { Metadata } from "next";
import { LegalLayout } from "@/components/site/LegalLayout";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";

export const metadata: Metadata = {
  title: "Security",
  description: "How Hastakshar protects your work, your approvals, and your word.",
};

const PROTECTIONS = [
  {
    heading: "Your approval is tied to the exact terms",
    body: "What is read to you is fingerprinted. Only those terms can be carried out.",
  },
  {
    heading: "Silence is not yes",
    body: "A no is checked before a yes, and an unclear answer is asked again.",
  },
  {
    heading: "Each maker sees only their own data",
    body: "Every request is limited to the signed-in maker.",
  },
  {
    heading: "Signed records",
    body: "Published pieces carry an Ed25519 signature that anyone can check.",
  },
  {
    heading: "Sign-in",
    body: "By phone and one-time code, with limits on repeated attempts. In this prototype the code is shown on screen and no SMS is sent.",
  },
  {
    heading: "Admin access is read-only for decisions",
    body: "An administrator cannot approve or price anything for a maker, and sees phone numbers masked.",
  },
] as const;

export default function SecurityPage() {
  return (
    <PublicSiteShell>
      <LegalLayout>
        <header className="space-y-3">
          <h1 className="text-[36px] sm:text-[44px] font-semibold text-neutral-ink leading-[1.1] tracking-tight">
            How we protect your work and your word
          </h1>
          <p className="text-[13px] text-neutral-muted">
            Draft for a prototype · last updated 10 December 2026 · not reviewed by a lawyer.
          </p>
        </header>

        <ul className="divide-y divide-neutral-line border-t border-b border-neutral-line">
          {PROTECTIONS.map((item) => (
            <li key={item.heading} className="py-5 space-y-1.5">
              <h2 className="text-base font-semibold text-neutral-ink">{item.heading}</h2>
              <p className="text-base text-neutral-body leading-relaxed">{item.body}</p>
            </li>
          ))}
        </ul>

        <div className="space-y-6">
          <section className="space-y-1.5">
            <h2 className="text-lg font-semibold text-neutral-ink">Not done yet</h2>
            <p className="text-base text-neutral-body leading-relaxed">
              No independent security audit. Please do not enter real payment details.
            </p>
          </section>

          <section className="space-y-1.5">
            <h2 className="text-lg font-semibold text-neutral-ink">Reporting a problem</h2>
            <p className="text-base text-neutral-body leading-relaxed">
              A reporting address will be published before launch.
            </p>
          </section>
        </div>
      </LegalLayout>
    </PublicSiteShell>
  );
}
