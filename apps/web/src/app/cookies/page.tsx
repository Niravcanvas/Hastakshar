import type { Metadata } from "next";
import { CookieClearButton } from "@/components/site/CookieClearButton";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";

export const metadata: Metadata = {
  title: "Cookie settings",
  description: "What Hastakshar stores on your device and how to clear it.",
};

const STORED_ITEMS = [
  {
    name: "Sign-in session",
    detail: "hastakshar.session, browser storage",
    why: "Keeps you signed in",
    when: "When you sign out",
  },
  {
    name: "Chosen language",
    detail: "hastakshar.locale, browser storage",
    why: "Shows the app in your language",
    when: "When you clear it",
  },
  {
    name: "Messages waiting to send",
    detail: "browser database",
    why: "Keeps voice notes safe without a network",
    when: "After they are sent",
  },
] as const;

export default function CookiesPage() {
  return (
    <PublicSiteShell>
      <div className="max-w-[760px] mx-auto px-5 lg:px-8 py-12 lg:py-20 space-y-8">
        <header className="space-y-3">
          <h1 className="text-[36px] sm:text-[44px] font-semibold text-neutral-ink leading-[1.1] tracking-tight">
            What is stored on your device
          </h1>
          <p className="text-base text-neutral-body leading-relaxed">
            We set no advertising or analytics cookies, so there is nothing to opt in to.
          </p>
        </header>

        <div className="border-t border-b border-neutral-line divide-y divide-neutral-line">
          {STORED_ITEMS.map((item) => (
            <div
              key={item.name}
              className="py-5 grid grid-cols-1 sm:grid-cols-12 gap-2 sm:gap-4 items-baseline"
            >
              <div className="sm:col-span-4">
                <div className="text-sm font-semibold text-neutral-ink">{item.name}</div>
                <div className="text-[13px] text-neutral-muted">{item.detail}</div>
              </div>
              <div className="sm:col-span-5 text-sm text-neutral-body">{item.why}</div>
              <div className="sm:col-span-3 text-sm text-neutral-muted sm:text-right">
                {item.when}
              </div>
            </div>
          ))}
        </div>

        <CookieClearButton />
      </div>
    </PublicSiteShell>
  );
}
