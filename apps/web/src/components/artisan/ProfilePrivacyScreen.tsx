"use client";

import { ArtisanSubpageHeader } from "@/components/artisan/ArtisanSubpageHeader";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";

export function ProfilePrivacyScreen() {
  const { strings, htmlLang } = useArtisanSession();

  const sections = [
    { heading: strings.privacyVoiceHeading, body: strings.privacyVoiceBody },
    { heading: strings.privacyHaanHeading, body: strings.privacyHaanBody },
    { heading: strings.privacyBuyersHeading, body: strings.privacyBuyersBody },
  ] as const;

  return (
    <div lang={htmlLang}>
      <ArtisanSubpageHeader
        backHref="/profile"
        backLabel={strings.back}
        title={strings.voicePrivacyTitle}
      />

      <div className="space-y-6">
        {sections.map((section) => (
          <section key={section.heading} className="space-y-1.5">
            <h2 className="text-lg font-semibold text-neutral-ink">{section.heading}</h2>
            <p className="text-base text-neutral-body leading-relaxed">{section.body}</p>
          </section>
        ))}
      </div>
    </div>
  );
}
