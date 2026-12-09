"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, CircleAlert, Volume2 } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { ApiError, updateMe } from "@/lib/api";
import {
  ALL_LANGUAGE_OPTIONS,
  ENGLISH_OPTION,
  getChromeStrings,
  LANGUAGE_OPTIONS,
  normalizeLocale,
  type LanguageOption,
  type SupportedLocale,
} from "@/lib/i18n";
import { hasSession } from "@/lib/session";
import { cn } from "@/lib/utils";

export interface LanguagePickerProps {
  mode?: "standalone" | "onboarding";
  initialLocale?: string | null;
  onSelectLocale?: (locale: SupportedLocale) => Promise<void> | void;
  embedded?: boolean;
}

function speakLanguageSample(option: LanguageOption) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  if (typeof SpeechSynthesisUtterance === "undefined") return;
  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(option.nativeName);
    utterance.lang = option.code;
    window.speechSynthesis.speak(utterance);
  } catch {
    // Ignore speech synthesis errors on unsupported browsers.
  }
}

export function LanguagePicker({
  mode = "standalone",
  initialLocale,
  onSelectLocale,
  embedded = false,
}: LanguagePickerProps) {
  const router = useRouter();
  const [selectedCode, setSelectedCode] = useState<SupportedLocale>(() =>
    normalizeLocale(initialLocale ?? "hi-IN")
  );
  const [heardCode, setHeardCode] = useState<SupportedLocale | null>(null);
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const strings = getChromeStrings(selectedCode);
  const selectedLanguage =
    ALL_LANGUAGE_OPTIONS.find((item) => item.code === selectedCode) ?? LANGUAGE_OPTIONS[0];

  async function commitSelection(code: SupportedLocale) {
    if (saving) return;
    setErrorMsg(null);
    setSaving(true);
    try {
      if (onSelectLocale) {
        await onSelectLocale(code);
        return;
      }
      if (hasSession()) {
        await updateMe({ locale: code });
        router.push("/talk");
        return;
      }
      router.push(`/signin?locale=${encodeURIComponent(code)}`);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setSaving(false);
    }
  }

  function handleCardTap(option: LanguageOption) {
    if (selectedCode === option.code) {
      void commitSelection(option.code);
      return;
    }
    setSelectedCode(option.code);
    setHeardCode(option.code);
    speakLanguageSample(option);
  }

  const content = (
    <div className="flex-1 w-full max-w-md mx-auto flex flex-col justify-between gap-6">
      <div className="space-y-5">
        <div className="space-y-2">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight [text-wrap:balance]">
            {strings.chooseLangTitle}
          </h1>
          <p className="text-lg text-neutral-body leading-snug">{strings.chooseLangSubtitle}</p>
        </div>

        <div role="group" aria-label="Languages" className="grid grid-cols-2 gap-3">
          {LANGUAGE_OPTIONS.map((lang) => {
            const isSelected = selectedCode === lang.code;
            return (
              <button
                key={lang.code}
                type="button"
                aria-pressed={isSelected}
                disabled={saving}
                onClick={() => handleCardTap(lang)}
                className={cn(
                  "min-h-[104px] rounded text-left flex flex-col justify-between gap-3 transition-colors disabled:opacity-60",
                  isSelected
                    ? "p-4 border-2 border-neutral-ink bg-neutral-surface"
                    : "p-[17px] border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong"
                )}
              >
                <div className="flex items-start justify-between gap-2 w-full">
                  <span
                    lang={lang.htmlLang}
                    className="text-xl font-semibold text-neutral-ink leading-snug"
                  >
                    {lang.nativeName}
                  </span>
                  <Volume2
                    size={20}
                    strokeWidth={1.75}
                    className={cn(
                      "shrink-0 mt-1",
                      isSelected ? "text-neutral-ink" : "text-neutral-muted"
                    )}
                    aria-hidden="true"
                  />
                </div>

                <div className="flex items-center justify-between gap-2 w-full">
                  <span className="text-[13px] text-neutral-muted leading-snug">
                    {lang.englishName}
                  </span>
                  {isSelected ? (
                    <span className="text-[12px] font-medium text-neutral-ink">
                      {strings.tapAgain}
                    </span>
                  ) : null}
                </div>
              </button>
            );
          })}
        </div>

        <button
          type="button"
          aria-pressed={selectedCode === ENGLISH_OPTION.code}
          disabled={saving}
          onClick={() => handleCardTap(ENGLISH_OPTION)}
          className={cn(
            "w-full min-h-[52px] px-4 py-3 rounded flex items-center justify-between gap-2 text-base font-medium transition-colors disabled:opacity-60",
            selectedCode === ENGLISH_OPTION.code
              ? "border-2 border-neutral-ink bg-neutral-surface text-neutral-ink"
              : "border border-neutral-line bg-neutral-canvas text-neutral-body hover:border-neutral-line-strong"
          )}
        >
          <span>English</span>
          <span className="text-[13px] text-neutral-muted">en-IN</span>
        </button>

        {errorMsg ? (
          <div
            role="alert"
            className="flex items-start gap-2 p-3 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
          >
            <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
            <span>{errorMsg}</span>
          </div>
        ) : null}

        <div aria-live="polite" className="min-h-[24px] text-sm text-neutral-muted">
          {heardCode
            ? `${selectedLanguage.englishName} (${selectedLanguage.nativeName})`
            : null}
        </div>
      </div>

      <div className="space-y-3 pt-2">
        <button
          type="button"
          disabled={saving}
          onClick={() => void commitSelection(selectedCode)}
          className="w-full min-h-[56px] px-5 py-3 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body inline-flex items-center justify-center gap-2 text-lg font-medium transition-colors disabled:opacity-60"
        >
          <span>
            {saving
              ? strings.loading
              : `${strings.continueBtn} (${selectedLanguage.nativeName})`}
          </span>
          <ArrowRight size={18} strokeWidth={1.75} aria-hidden="true" />
        </button>

        {mode === "standalone" ? (
          <div className="flex items-center justify-center gap-4 text-sm text-neutral-muted">
            <Link href={`/signin?locale=${encodeURIComponent(selectedCode)}`} className="underline hover:text-neutral-ink">
              {strings.signInTitle}
            </Link>
            <span aria-hidden="true">·</span>
            <Link href="/shop" className="underline hover:text-neutral-ink">
              Shop
            </Link>
          </div>
        ) : null}
      </div>
    </div>
  );

  if (embedded) {
    return content;
  }

  return (
    <div className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        {strings.skipToContent}
      </a>

      <header className="w-full max-w-md mx-auto px-4 pt-4 pt-safe flex items-center justify-between gap-3">
        <div className="inline-flex items-center gap-2 min-h-[48px] text-neutral-ink font-semibold text-lg tracking-tight">
          <BrandMark size={22} />
          <span>hastakshar</span>
        </div>
        <Link
          href="/shop"
          className="inline-flex items-center min-h-[44px] px-3 rounded border border-neutral-line-strong text-sm font-medium text-neutral-ink hover:bg-neutral-surface"
        >
          Shop
        </Link>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 w-full max-w-md mx-auto px-4 py-6 pb-safe flex flex-col text-lg outline-none"
      >
        {content}
      </main>
    </div>
  );
}
