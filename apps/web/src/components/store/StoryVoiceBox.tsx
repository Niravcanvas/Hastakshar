"use client";

import { useEffect, useState } from "react";
import { Pause, Play } from "lucide-react";

interface StoryVoiceBoxProps {
  headline: string;
  subtitle: string;
  makerName: string;
}

export function StoryVoiceBox({ headline, subtitle, makerName }: StoryVoiceBoxProps) {
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setTimeout(() => setPlaying(false), 5000);
    return () => {
      window.clearTimeout(timer);
    };
  }, [playing]);

  const togglePlay = () => {
    setPlaying((prev) => !prev);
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
          aria-pressed={playing}
          aria-label={playing ? `Pause ${makerName}'s voice preview` : `Play ${makerName}'s voice preview`}
          className="w-12 h-12 rounded-full bg-neutral-ink text-neutral-canvas inline-flex items-center justify-center shrink-0 hover:bg-neutral-body transition-colors"
        >
          {playing ? (
            <Pause size={20} strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <Play size={20} strokeWidth={1.75} className="translate-x-0.5" aria-hidden="true" />
          )}
        </button>

        <div className="min-w-0 space-y-0.5">
          <p className="text-base font-medium text-neutral-ink leading-snug">{headline}</p>
          <p className="text-sm text-neutral-body leading-snug">{subtitle}</p>
        </div>
      </div>

      <p role="status" aria-live="polite" className="text-[13px] text-neutral-muted">
        {playing
          ? `Playing demo voice preview for ${makerName} (sample audio placeholder)`
          : "Tap play to preview demo voice card"}
      </p>
    </section>
  );
}
