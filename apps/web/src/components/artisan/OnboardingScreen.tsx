"use client";

import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CircleAlert, Mic, Square, Volume2 } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { Button } from "@/components/Button";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import {
  ApiError,
  createIdempotencyKey,
  postAudioTurn,
  updateMe,
  type Artisan,
  type UpdateMePatch,
} from "@/lib/api";
import type { ChromeStrings } from "@/lib/i18n";
import { parseSpokenNumber } from "@/lib/numberWords";
import { playReplyAudio } from "@/lib/media/playback";
import {
  isMediaRecorderSupported,
  MAX_AUDIO_BYTES,
  MAX_AUDIO_SECONDS,
  startAudioCapture,
  type AudioCaptureSession,
} from "@/lib/media/recorder";
import { cn } from "@/lib/utils";

type StepKey = "name" | "village" | "craft" | "looms" | "days" | "wage";

const STEPS: readonly StepKey[] = ["name", "village", "craft", "looms", "days", "wage"];

// Devanagari, Bengali, Gujarati, Tamil and Telugu zeroes; each block is ten digits long.
const INDIC_ZEROES = [0x0966, 0x09e6, 0x0ae6, 0x0be6, 0x0c66];

function toAsciiNumber(raw: string): string {
  return raw
    .replace(/\p{Nd}/gu, (digit) => {
      const code = digit.codePointAt(0) ?? 0;
      const zero = INDIC_ZEROES.find((base) => code >= base && code <= base + 9);
      return zero === undefined ? digit : String(code - zero);
    })
    .replace(/(\d),(?=\d)/g, "$1");
}

function extractPositiveInt(raw: string): number | null {
  const match = toAsciiNumber(raw).match(/\d+/);
  if (match) {
    const parsed = Number.parseInt(match[0], 10);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
  }
  const spoken = parseSpokenNumber(raw);
  return spoken !== null && spoken > 0 ? spoken : null;
}

function extractDecimalWage(raw: string): string | null {
  const match = toAsciiNumber(raw).match(/\d+(?:\.\d+)?/);
  if (match) {
    const num = Number(match[0]);
    return Number.isFinite(num) && num >= 0 ? match[0] : null;
  }
  const spoken = parseSpokenNumber(raw);
  return spoken !== null && spoken >= 0 ? String(spoken) : null;
}

function initialStepValue(artisan: Artisan | null, step: StepKey): string {
  if (!artisan) return "";
  switch (step) {
    case "name":
      return artisan.name_native ?? artisan.name_en ?? "";
    case "village":
      return artisan.village ?? artisan.cluster ?? "";
    case "craft":
      return artisan.craft ?? "";
    case "looms":
      return artisan.looms !== null && artisan.looms !== undefined ? String(artisan.looms) : "";
    case "days":
      return artisan.onboarded &&
        artisan.days_per_piece_default !== null &&
        artisan.days_per_piece_default !== undefined
        ? String(artisan.days_per_piece_default)
        : "";
    case "wage":
      return artisan.onboarded && artisan.wage_rate_inr_hr
        ? String(artisan.wage_rate_inr_hr)
        : "";
  }
}

function getQuestionLabel(step: StepKey, strings: ChromeStrings): string {
  switch (step) {
    case "name":
      return strings.onboardingQ1;
    case "village":
      return strings.onboardingQ2;
    case "craft":
      return strings.onboardingQ3;
    case "looms":
      return strings.onboardingQ4;
    case "days":
      return strings.onboardingQ5;
    case "wage":
      return strings.onboardingQ6;
  }
}

function OnboardingStepForm({
  stepIndex,
  currentStep,
  artisan,
  strings,
  onAdvance,
}: {
  stepIndex: number;
  currentStep: StepKey;
  artisan: Artisan | null;
  strings: ChromeStrings;
  onAdvance: (updated?: Artisan) => void;
}) {
  const inputId = useId();

  const [answerText, setAnswerText] = useState(() => initialStepValue(artisan, currentStep));
  const [recording, setRecording] = useState(false);
  const [sendingAudio, setSendingAudio] = useState(false);
  const [saving, setSaving] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const captureRef = useRef<AudioCaptureSession | null>(null);
  const stopPlaybackRef = useRef<(() => void) | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      captureRef.current?.cancel();
      stopPlaybackRef.current?.();
    };
  }, []);

  async function handleCapturedAudio(blob: Blob) {
    if (blob.size > MAX_AUDIO_BYTES) {
      setErrorMsg(strings.clipTooLarge);
      return;
    }
    setSendingAudio(true);
    setErrorMsg(null);
    try {
      const res = await postAudioTurn({
        audio: blob,
        lang: artisan?.locale,
        idempotencyKey: createIdempotencyKey(),
      });
      if (!mountedRef.current) return;
      if (res.transcript?.text_native) {
        setAnswerText(res.transcript.text_native);
      }
      setAudioUrl(res.reply.audio_url ?? null);
    } catch (err) {
      if (!mountedRef.current) return;
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      if (mountedRef.current) {
        setSendingAudio(false);
      }
    }
  }

  async function handleMicToggle() {
    setErrorMsg(null);
    if (sendingAudio || saving) return;

    if (recording) {
      const session = captureRef.current;
      captureRef.current = null;
      setRecording(false);
      if (session) {
        try {
          const blob = await session.stop();
          await handleCapturedAudio(blob);
        } catch {
          setErrorMsg(strings.micUnavailable);
        }
      }
      return;
    }

    if (!isMediaRecorderSupported()) {
      setErrorMsg(strings.micUnavailable);
      return;
    }

    try {
      setElapsedSeconds(0);
      setRecording(true);
      const session = await startAudioCapture({
        maxSeconds: MAX_AUDIO_SECONDS,
        onTick: (sec) => {
          if (mountedRef.current) setElapsedSeconds(sec);
        },
        onAutoStop: (blob) => {
          captureRef.current = null;
          if (mountedRef.current) {
            setRecording(false);
            void handleCapturedAudio(blob);
          }
        },
        onError: () => {
          captureRef.current = null;
          if (mountedRef.current) {
            setRecording(false);
            setErrorMsg(strings.micUnavailable);
          }
        },
      });
      captureRef.current = session;
    } catch {
      captureRef.current = null;
      setRecording(false);
      setErrorMsg(strings.micUnavailable);
    }
  }

  function handleListen() {
    if (!audioUrl) return;
    if (isPlaying) {
      stopPlaybackRef.current?.();
      stopPlaybackRef.current = null;
      setIsPlaying(false);
      return;
    }
    stopPlaybackRef.current = playReplyAudio({
      audioUrl,
      textNative: getQuestionLabel(currentStep, strings),
      lang: artisan?.locale ?? "hi-IN",
      onStart: () => setIsPlaying(true),
      onEnd: () => setIsPlaying(false),
      onError: () => setIsPlaying(false),
    });
  }

  async function handleConfirmStep(e: React.FormEvent) {
    e.preventDefault();
    if (saving || recording || sendingAudio) return;
    setErrorMsg(null);

    const trimmed = answerText.trim();
    const patch: UpdateMePatch = {};
    if (currentStep === "name" && trimmed) {
      patch.name_native = trimmed;
    } else if (currentStep === "village" && trimmed) {
      patch.village = trimmed;
    } else if (currentStep === "craft" && trimmed) {
      patch.craft = trimmed;
    } else if (currentStep === "looms" && trimmed) {
      const parsed = extractPositiveInt(trimmed);
      if (parsed === null) {
        setErrorMsg(strings.numberNeeded);
        return;
      }
      patch.looms = parsed;
    } else if (currentStep === "days" && trimmed) {
      const days = extractPositiveInt(trimmed);
      if (days === null) {
        setErrorMsg(strings.numberNeeded);
        return;
      }
      patch.days_per_piece_default = days;
    } else if (currentStep === "wage" && trimmed) {
      const wage = extractDecimalWage(trimmed);
      if (wage === null) {
        setErrorMsg(strings.numberNeeded);
        return;
      }
      patch.wage_rate_inr_hr = wage;
    }

    setSaving(true);
    try {
      let updated: Artisan | undefined;
      if (Object.keys(patch).length > 0) {
        updated = await updateMe(patch);
      }
      onAdvance(updated);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="flex-1 w-full max-w-md sm:max-w-lg mx-auto px-4 py-6 pb-safe flex flex-col justify-between gap-6 outline-none"
    >
      <form onSubmit={(e) => void handleConfirmStep(e)} className="space-y-5">
        <div className="space-y-2">
          <p className="text-[13px] font-medium text-neutral-muted tabular-nums">
            {strings.onboardingQuestionCount} {stepIndex + 1} / {STEPS.length}
          </p>
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
            {getQuestionLabel(currentStep, strings)}
          </h1>
        </div>

        {audioUrl ? (
          <Button type="button" variant="secondary" fullWidth onClick={handleListen}>
            <Volume2 size={18} strokeWidth={1.75} aria-hidden="true" />
            <span>{isPlaying ? strings.playingAudio : strings.listenAgain}</span>
          </Button>
        ) : null}

        <div className="border border-neutral-line rounded bg-neutral-surface p-4 space-y-3">
          <label htmlFor={inputId} className="block text-[13px] font-medium text-neutral-muted">
            {strings.youSaidLabel}
          </label>
          <input
            id={inputId}
            type="text"
            inputMode={
              currentStep === "looms" || currentStep === "days"
                ? "numeric"
                : currentStep === "wage"
                  ? "decimal"
                  : "text"
            }
            value={answerText}
            onChange={(e) => setAnswerText(e.target.value)}
            placeholder={strings.typePlaceholder}
            className="w-full min-h-[48px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-lg text-neutral-ink placeholder:text-neutral-muted"
          />
        </div>

        {errorMsg ? (
          <div
            role="alert"
            className="flex items-start gap-2 p-3 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
          >
            <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
            <span>{errorMsg}</span>
          </div>
        ) : null}

        <Button
          type="submit"
          variant="primary"
          fullWidth
          disabled={saving || recording || sendingAudio}
          className="min-h-[56px]"
        >
          {saving
            ? strings.loading
            : stepIndex === STEPS.length - 1
              ? strings.finishOnboarding
              : strings.looksRightNext}
        </Button>
      </form>

      <div className="flex flex-col items-center gap-2 pb-4">
        <button
          type="button"
          aria-pressed={recording}
          disabled={sendingAudio || saving}
          onClick={() => void handleMicToggle()}
          className={cn(
            "w-20 h-20 rounded-full bg-neutral-ink text-neutral-canvas border-4 border-neutral-line-strong hover:bg-neutral-body flex flex-col items-center justify-center gap-1 transition-colors disabled:opacity-50",
            recording && "ring-2 ring-thread-indigo-solid ring-offset-2"
          )}
        >
          {recording ? (
            <Square size={24} strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <Mic size={28} strokeWidth={1.75} aria-hidden="true" />
          )}
          <span className="visually-hidden">
            {recording ? strings.stopLabel : strings.speakLabel}
          </span>
        </button>
        <span className="text-sm text-neutral-muted text-center tabular-nums">
          {recording
            ? `${strings.listening} ${elapsedSeconds}s / ${MAX_AUDIO_SECONDS}s`
            : sendingAudio
              ? strings.sendingTurn
              : strings.holdOrTap}
        </span>
      </div>
    </main>
  );
}

export function OnboardingScreen() {
  const router = useRouter();
  const { artisan, loading, strings, htmlLang, setArtisanState } = useArtisanSession();
  const [stepIndex, setStepIndex] = useState(0);

  if (loading && !artisan) {
    return (
      <div className="min-h-dvh flex items-center justify-center bg-neutral-canvas text-neutral-muted text-base">
        {strings.loading}
      </div>
    );
  }

  const currentStep = STEPS[stepIndex];

  return (
    <div lang={htmlLang} className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        {strings.skipToContent}
      </a>

      <header className="w-full max-w-md sm:max-w-lg mx-auto px-4 pt-4 pt-safe flex items-center justify-between gap-3">
        <div className="inline-flex items-center gap-2 min-h-[48px] text-neutral-ink font-semibold text-lg tracking-tight">
          <BrandMark size={22} />
          <span>hastakshar</span>
        </div>
        <Link
          href="/talk"
          className="inline-flex items-center min-h-[48px] px-2 text-sm font-medium text-neutral-muted hover:text-neutral-ink"
        >
          {strings.skipToTalk}
        </Link>
      </header>

      <OnboardingStepForm
        key={`${currentStep}-${artisan?.id ?? "none"}`}
        stepIndex={stepIndex}
        currentStep={currentStep}
        artisan={artisan}
        strings={strings}
        onAdvance={(updated) => {
          if (updated) {
            setArtisanState(updated);
          }
          if (stepIndex < STEPS.length - 1) {
            setStepIndex((prev) => prev + 1);
          } else {
            router.replace("/talk");
          }
        }}
      />
    </div>
  );
}
