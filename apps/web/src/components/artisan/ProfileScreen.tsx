"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronRight, Globe, LogOut, MapPin, ShieldCheck, User } from "lucide-react";
import { Button } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { StatusPill } from "@/components/StatusPill";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { logout } from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import { getLanguageOption } from "@/lib/i18n";
import { clearSession } from "@/lib/session";

export function ProfileScreen() {
  const router = useRouter();
  const { artisan, loading, error, strings, htmlLang, refreshArtisan } = useArtisanSession();
  const [signingOut, setSigningOut] = useState(false);

  async function handleSignOut() {
    setSigningOut(true);
    try {
      await logout().catch(() => {});
    } finally {
      clearSession();
      router.replace("/signin");
    }
  }

  if (loading && !artisan) {
    return (
      <div lang={htmlLang} className="py-12 text-center text-base text-neutral-muted" role="status">
        {strings.loading}
      </div>
    );
  }

  if (error && !artisan) {
    return (
      <div lang={htmlLang} className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-3">
        <p className="text-base font-medium text-neutral-ink">{error.message}</p>
        <Button variant="secondary" onClick={() => void refreshArtisan()}>
          {strings.retry}
        </Button>
      </div>
    );
  }

  if (!artisan) return null;

  const langOption = getLanguageOption(artisan.locale);
  const displayName = artisan.name_native || artisan.name_en || artisan.phone_masked;
  const secondaryName =
    artisan.name_native && artisan.name_en && artisan.name_native !== artisan.name_en
      ? artisan.name_en
      : artisan.phone_masked;
  const locationParts = [artisan.village, artisan.cluster].filter(Boolean);

  return (
    <div lang={htmlLang} className="space-y-6">
      <header className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <div className="inline-flex items-center gap-1.5 text-sm text-neutral-muted">
            <User size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>{strings.profileTitle}</span>
          </div>
          <StatusPill
            status={artisan.onboarded ? "haan" : "waiting"}
            label={artisan.onboarded ? strings.onboardedBadge : strings.onboardingNeededBadge}
            lang={htmlLang}
          />
        </div>

        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          {displayName}
        </h1>
        <p className="text-base text-neutral-muted">{secondaryName}</p>
      </header>

      <section
        aria-label={strings.workshopDetails}
        className="border border-neutral-line rounded bg-neutral-canvas p-4 space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          {artisan.craft ? (
            <CraftTag label={artisan.craft} thread="lac" />
          ) : (
            <span className="text-sm text-neutral-muted">{strings.notSetYet}</span>
          )}

          {locationParts.length > 0 ? (
            <span className="inline-flex items-center gap-1.5 text-sm text-neutral-muted">
              <MapPin size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>{locationParts.join(", ")}</span>
            </span>
          ) : null}
        </div>

        <dl className="grid grid-cols-3 gap-3 pt-3 border-t border-neutral-line tabular-nums">
          <div>
            <dt className="text-xs text-neutral-muted">{strings.loomsLabel}</dt>
            <dd className="text-lg font-medium text-neutral-ink mt-0.5">
              {artisan.looms ?? "—"}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-neutral-muted">{strings.daysPerPieceLabel}</dt>
            <dd className="text-lg font-medium text-neutral-ink mt-0.5">
              {artisan.days_per_piece_default ?? "—"}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-neutral-muted">{strings.fairWageLabel}</dt>
            <dd className="text-lg font-medium text-neutral-ink mt-0.5">
              {artisan.wage_rate_inr_hr ? `${formatOptionalRupees(artisan.wage_rate_inr_hr)}/hr` : "—"}
            </dd>
          </div>
        </dl>
      </section>

      <section aria-label={strings.languageSection} className="space-y-2">
        <h2 className="text-[13px] font-medium text-neutral-muted">{strings.languageSection}</h2>
        <Link
          href="/talk?choose_language=1"
          className="flex items-center justify-between gap-3 min-h-[60px] p-4 rounded border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong transition-colors"
        >
          <div className="flex items-center gap-3 min-w-0">
            <Globe size={20} strokeWidth={1.75} className="text-neutral-ink shrink-0" aria-hidden="true" />
            <div className="min-w-0">
              <span lang={langOption.htmlLang} className="block text-lg font-medium text-neutral-ink leading-snug">
                {langOption.nativeName}
              </span>
              <span className="block text-sm text-neutral-muted">
                {langOption.englishName} · {strings.tapToChangeLanguage}
              </span>
            </div>
          </div>

          <ChevronRight size={20} strokeWidth={1.75} className="text-neutral-muted shrink-0" aria-hidden="true" />
        </Link>
      </section>

      <section
        aria-label={strings.voicePrivacyTitle}
        className="border border-neutral-line rounded bg-neutral-surface p-4 space-y-2"
      >
        <h2 className="text-lg font-semibold text-neutral-ink inline-flex items-center gap-2">
          <ShieldCheck size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>{strings.voicePrivacyTitle}</span>
        </h2>
        <p className="text-base text-neutral-body">{strings.voicePrivacyBody}</p>
      </section>

      <Button
        variant="secondary"
        fullWidth
        disabled={signingOut}
        onClick={() => void handleSignOut()}
      >
        <LogOut size={18} strokeWidth={1.75} aria-hidden="true" />
        <span>{strings.signOut}</span>
      </Button>
    </div>
  );
}
