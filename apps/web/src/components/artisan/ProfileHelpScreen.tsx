"use client";

import { ArtisanSubpageHeader } from "@/components/artisan/ArtisanSubpageHeader";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";

export function ProfileHelpScreen() {
  const { strings, htmlLang } = useArtisanSession();

  const items = [
    { q: strings.helpQ1, a: strings.helpA1 },
    { q: strings.helpQ2, a: strings.helpA2 },
    { q: strings.helpQ3, a: strings.helpA3 },
  ] as const;

  return (
    <div lang={htmlLang}>
      <ArtisanSubpageHeader
        backHref="/profile"
        backLabel={strings.back}
        title={strings.helpTitle}
      />

      <div className="space-y-4">
        {items.map((item) => (
          <section
            key={item.q}
            className="border border-neutral-line rounded bg-neutral-canvas p-5 space-y-2"
          >
            <h2 className="text-lg font-semibold text-neutral-ink leading-snug">{item.q}</h2>
            <p className="text-base text-neutral-body leading-relaxed">{item.a}</p>
          </section>
        ))}
      </div>
    </div>
  );
}
