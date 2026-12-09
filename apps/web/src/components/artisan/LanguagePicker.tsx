"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Mic, Volume2 } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { DemoDataPill } from "@/components/artisan/DemoDataPill";
import { cn } from "@/lib/utils";

interface LanguageOption {
  code: string;
  nativeName: string;
  englishName: string;
}

const LANGUAGES: readonly LanguageOption[] = [
  { code: "hi", nativeName: "हिन्दी", englishName: "Hindi" },
  { code: "ta", nativeName: "தமிழ்", englishName: "Tamil" },
  { code: "bn", nativeName: "বাংলা", englishName: "Bengali" },
  { code: "mr", nativeName: "मराठी", englishName: "Marathi" },
  { code: "te", nativeName: "తెలుగు", englishName: "Telugu" },
  { code: "gu", nativeName: "ગુજરાતી", englishName: "Gujarati" },
];

export function LanguagePicker() {
  const router = useRouter();
  const [selectedCode, setSelectedCode] = useState<string>("hi");
  const [heardCode, setHeardCode] = useState<string | null>(null);
  const [isListening, setIsListening] = useState(false);

  const selectedLanguage =
    LANGUAGES.find((item) => item.code === selectedCode) ?? LANGUAGES[0];

  function handleCardTap(option: LanguageOption) {
    setIsListening(false);
    if (selectedCode === option.code) {
      router.push("/talk");
      return;
    }
    setSelectedCode(option.code);
    setHeardCode(option.code);
  }

  return (
    <div className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <header className="w-full max-w-md mx-auto px-4 pt-4 pt-safe flex items-center justify-between gap-3">
        <div className="inline-flex items-center gap-2 min-h-[48px] text-neutral-ink font-semibold text-lg tracking-tight">
          <BrandMark size={22} />
          <span>hastakshar</span>
        </div>
        <DemoDataPill />
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 w-full max-w-md mx-auto px-4 py-6 pb-safe flex flex-col justify-between gap-6 text-lg outline-none"
      >
        <div className="space-y-5">
          <div className="space-y-2">
            <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight [text-wrap:balance]">
              Choose your language
            </h1>
            <p className="text-lg text-neutral-body leading-snug">
              Tap a card to hear it. Tap again to choose.
            </p>
          </div>

          <div
            role="group"
            aria-label="Languages"
            className="grid grid-cols-2 gap-3"
          >
            {LANGUAGES.map((lang) => {
              const isSelected = selectedCode === lang.code;
              const isHearing = heardCode === lang.code;
              return (
                <button
                  key={lang.code}
                  type="button"
                  aria-pressed={isSelected}
                  onClick={() => handleCardTap(lang)}
                  className={cn(
                    "min-h-[104px] rounded text-left flex flex-col justify-between gap-3 transition-colors",
                    isSelected
                      ? "p-4 border-2 border-neutral-ink bg-neutral-surface"
                      : "p-[17px] border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong"
                  )}
                >
                  <div className="flex items-start justify-between gap-2 w-full">
                    <span
                      lang={lang.code}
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
                        {isHearing ? "Playing · tap again" : "Tap again"}
                      </span>
                    ) : null}
                  </div>
                </button>
              );
            })}
          </div>

          <div aria-live="polite" className="min-h-[24px] text-sm text-neutral-muted">
            {isListening
              ? "Listening (demo) — say your language name."
              : heardCode
                ? `Hearing ${selectedLanguage.englishName} (${selectedLanguage.nativeName}). Tap again or press Continue.`
                : null}
          </div>
        </div>

        <div className="space-y-3 pt-2">
          <Link
            href="/talk"
            className="w-full min-h-[48px] px-4 py-3 rounded border border-neutral-line-strong bg-neutral-canvas text-neutral-ink hover:border-neutral-ink hover:bg-neutral-surface inline-flex items-center justify-center gap-2 text-base font-medium transition-colors"
          >
            <span>Continue ({selectedLanguage.englishName})</span>
            <ArrowRight size={18} strokeWidth={1.75} aria-hidden="true" />
          </Link>

          <button
            type="button"
            aria-pressed={isListening}
            onClick={() => setIsListening((prev) => !prev)}
            className={cn(
              "w-full min-h-[56px] px-5 py-3 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body inline-flex items-center justify-center gap-2.5 text-lg font-medium transition-colors",
              isListening && "ring-2 ring-thread-indigo-solid ring-offset-2"
            )}
          >
            <Mic size={22} strokeWidth={1.75} aria-hidden="true" />
            <span>{isListening ? "Listening…" : "Say your language"}</span>
          </button>

          <p className="text-sm text-neutral-muted text-center">
            Or speak. We will find it for you.
          </p>
        </div>
      </main>
    </div>
  );
}
