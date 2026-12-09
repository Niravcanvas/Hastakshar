"use client";

import { useState } from "react";
import { Check, CircleAlert } from "lucide-react";
import { ArtisanSubpageHeader } from "@/components/artisan/ArtisanSubpageHeader";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { ApiError } from "@/lib/api";
import {
  ALL_LANGUAGE_OPTIONS,
  normalizeLocale,
  setStoredLocale,
  type SupportedLocale,
} from "@/lib/i18n";

export function ProfileLanguageScreen() {
  const { artisan, strings, htmlLang, updateLocale } = useArtisanSession();
  const [savingCode, setSavingCode] = useState<SupportedLocale | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const activeLocale = normalizeLocale(artisan?.locale);

  async function handleSelect(code: SupportedLocale) {
    if (savingCode) return;
    setErrorMsg(null);
    setSavingCode(code);
    try {
      setStoredLocale(code);
      await updateLocale(code);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setSavingCode(null);
    }
  }

  return (
    <div lang={htmlLang}>
      <ArtisanSubpageHeader
        backHref="/profile"
        backLabel={strings.back}
        title={strings.languageSection}
      />

      {errorMsg ? (
        <div
          role="alert"
          className="mb-4 flex items-start gap-2 p-3 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
        >
          <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      ) : null}

      <ul className="divide-y divide-neutral-line border-b border-neutral-line">
        {ALL_LANGUAGE_OPTIONS.map((option) => {
          const isCurrent = activeLocale === option.code;
          return (
            <li key={option.code}>
              <button
                type="button"
                aria-pressed={isCurrent}
                disabled={savingCode !== null}
                onClick={() => void handleSelect(option.code)}
                className="w-full py-4 min-h-[64px] -mx-4 px-4 flex items-center justify-between gap-3 text-left hover:bg-neutral-surface transition-colors disabled:opacity-60"
              >
                <div>
                  <span
                    lang={option.htmlLang}
                    className="block text-lg font-medium text-neutral-ink leading-snug"
                  >
                    {option.nativeName}
                  </span>
                  <span className="block text-sm text-neutral-muted">{option.englishName}</span>
                </div>
                {isCurrent ? (
                  <Check size={20} strokeWidth={1.75} className="text-neutral-ink shrink-0" aria-hidden="true" />
                ) : null}
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
