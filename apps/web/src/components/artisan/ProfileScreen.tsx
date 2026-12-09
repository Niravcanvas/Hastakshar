"use client";

import { useId, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ChevronRight,
  Languages,
  Lock,
  MessageCircle,
  QrCode,
  User,
} from "lucide-react";
import { Button } from "@/components/Button";
import { StatusPill } from "@/components/StatusPill";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { logout } from "@/lib/api";
import { getLanguageOption } from "@/lib/i18n";
import { clearTurnQueue } from "@/lib/offline/turnQueue";
import { clearSession } from "@/lib/session";

export function ProfileScreen() {
  const router = useRouter();
  const { artisan, loading, error, strings, htmlLang, refreshArtisan } = useArtisanSession();
  const [signingOut, setSigningOut] = useState(false);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const signOutTitleId = useId();

  async function handleConfirmSignOut() {
    setSigningOut(true);
    try {
      await Promise.allSettled([logout(), clearTurnQueue()]);
    } finally {
      clearSession();
      dialogRef.current?.close();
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
  const locationParts = [artisan.village, artisan.cluster].filter(Boolean);
  const subtitleParts = [artisan.phone_masked, ...locationParts].filter(Boolean);

  const menuRows = [
    {
      href: "/profile/work",
      icon: User,
      title: strings.myWorkTitle,
      subtitle: artisan.craft || strings.myWorkSubtitle,
    },
    {
      href: "/profile/language",
      icon: Languages,
      title: strings.languageSection,
      subtitle: langOption.nativeName,
    },
    {
      href: "/profile/cards",
      icon: QrCode,
      title: strings.myStoryCardsTitle,
      subtitle: null,
    },
    {
      href: "/profile/privacy",
      icon: Lock,
      title: strings.voicePrivacyTitle,
      subtitle: null,
    },
    {
      href: "/profile/help",
      icon: MessageCircle,
      title: strings.helpTitle,
      subtitle: null,
    },
  ] as const;

  return (
    <div lang={htmlLang} className="space-y-6">
      <header className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-sm text-neutral-muted">{strings.profileTitle}</span>
          <StatusPill
            status={artisan.onboarded ? "haan" : "waiting"}
            label={artisan.onboarded ? strings.onboardedBadge : strings.onboardingNeededBadge}
            lang={htmlLang}
          />
        </div>

        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          {displayName}
        </h1>
        <p className="text-base text-neutral-muted">{subtitleParts.join(" · ")}</p>
      </header>

      <nav aria-label={strings.profileTitle}>
        <ul className="divide-y divide-neutral-line border-t border-b border-neutral-line">
          {menuRows.map((row) => {
            const Icon = row.icon;
            return (
              <li key={row.href}>
                <Link
                  href={row.href}
                  className="flex items-center justify-between gap-3 py-4 min-h-[64px] -mx-4 px-4 hover:bg-neutral-surface transition-colors"
                >
                  <div className="flex items-center gap-3.5 min-w-0">
                    <Icon
                      size={20}
                      strokeWidth={1.75}
                      className="text-neutral-ink shrink-0"
                      aria-hidden="true"
                    />
                    <div className="min-w-0">
                      <span className="block text-lg font-medium text-neutral-ink leading-snug">
                        {row.title}
                      </span>
                      {row.subtitle ? (
                        <span className="block text-sm text-neutral-muted truncate">
                          {row.subtitle}
                        </span>
                      ) : null}
                    </div>
                  </div>
                  <ChevronRight
                    size={20}
                    strokeWidth={1.75}
                    className="text-neutral-muted shrink-0"
                    aria-hidden="true"
                  />
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      <Button
        type="button"
        variant="secondary"
        fullWidth
        disabled={signingOut}
        onClick={() => dialogRef.current?.showModal()}
      >
        <span>{strings.signOut}</span>
      </Button>

      {/* P7: Native modal sign-out confirmation */}
      <dialog
        ref={dialogRef}
        aria-labelledby={signOutTitleId}
        className="m-auto w-[calc(100%-2rem)] max-w-sm rounded border border-neutral-line-strong bg-neutral-canvas p-6 text-neutral-body backdrop:bg-neutral-ink/40"
      >
        <div className="space-y-5 text-center">
          <div className="space-y-2">
            <h1 id={signOutTitleId} className="text-2xl font-semibold text-neutral-ink leading-tight">
              {strings.signOutConfirmTitle}
            </h1>
            <p className="text-base text-neutral-body">{strings.signOutConfirmBody}</p>
          </div>

          <div className="space-y-3">
            <Button
              type="button"
              variant="primary"
              fullWidth
              disabled={signingOut}
              onClick={() => void handleConfirmSignOut()}
            >
              {signingOut ? strings.loading : strings.signOutConfirmYes}
            </Button>
            <Button
              type="button"
              variant="secondary"
              fullWidth
              autoFocus
              disabled={signingOut}
              onClick={() => dialogRef.current?.close()}
            >
              {strings.signOutConfirmNo}
            </Button>
          </div>
        </div>
      </dialog>
    </div>
  );
}
