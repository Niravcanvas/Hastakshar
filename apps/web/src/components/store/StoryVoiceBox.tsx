"use client";

import { useEffect, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";
import { playReplyAudio } from "@/lib/media/playback";

interface StoryVoiceBoxProps {
  headline: string;
  storyText?: string | null;
  storyLang?: string;
  audioUrl?: string | null;
  makerName: string;
}

export function StoryVoiceBox({
  headline,
  storyText,
  storyLang = "en-IN",
  audioUrl,
  makerName,
}: StoryVoiceBoxProps) {
  const [playing, setPlaying] = useState(false);
  const stopRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    return () => {
      stopRef.current?.();
    };
  }, []);

  const hasContent = Boolean(storyText?.trim() || audioUrl);

  const togglePlay = () => {
    if (!hasContent) return;
    if (playing) {
      stopRef.current?.();
      stopRef.current = null;
      setPlaying(false);
      return;
    }

    stopRef.current = playReplyAudio({
      audioUrl: audioUrl ?? null,
      textNative: storyText ?? "",
      lang: storyLang,
      degraded: audioUrl ? [] : ["tts_fallback"],
      onStart: () => setPlaying(true),
      onEnd: () => setPlaying(false),
      onError: () => setPlaying(false),
    });
  };

  return (
    <section
      aria-label="Maker voice note"
      className="border border-neutral-line rounded bg-neutral-canvas p-4 space-y-2.5"
    >
      <div className="flex items-center gap-3.5">
        <button
          type="button"
          onClick={togglePlay}
          disabled={!hasContent}
          aria-pressed={playing}
          aria-label={
            playing ? `Pause ${makerName}'s story` : `Play ${makerName}'s story`
          }
          className="w-12 h-12 rounded-full bg-neutral-ink text-neutral-canvas inline-flex items-center justify-center shrink-0 hover:bg-neutral-body transition-colors disabled:opacity-40"
        >
          {playing ? (
            <Pause size={20} strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <Play size={20} strokeWidth={1.75} className="translate-x-0.5" aria-hidden="true" />
          )}
        </button>

        <div className="min-w-0 space-y-0.5">
          <p className="text-base font-medium text-neutral-ink leading-snug">{headline}</p>
          <p className="text-sm text-neutral-body leading-snug">
            {storyText?.trim() || "No story recorded yet."}
          </p>
        </div>
      </div>

      <p role="status" aria-live="polite" className="text-[13px] text-neutral-muted">
        {!hasContent
          ? "Audio not available yet."
          : playing
            ? `Reading ${makerName}'s story.`
            : "Tap play to hear the maker's story."}
      </p>
    </section>
  );
}
