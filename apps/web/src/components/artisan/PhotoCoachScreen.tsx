"use client";

import { useState } from "react";
import Link from "next/link";
import { Aperture, Check, Play, RotateCcw, Scan, X } from "lucide-react";
import { DemoDataPill } from "@/components/artisan/DemoDataPill";

export function PhotoCoachScreen() {
  const [isPlaying, setIsPlaying] = useState(false);
  const [shutterCount, setShutterCount] = useState(0);

  return (
    <div className="min-h-dvh bg-neutral-ink text-neutral-canvas flex flex-col">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <div className="flex-1 w-full max-w-md mx-auto px-4 py-4 pt-safe pb-safe flex flex-col justify-between gap-4">
        <header className="flex items-center justify-between gap-2">
          <Link
            href="/talk"
            className="inline-flex items-center justify-center gap-1 min-h-[48px] min-w-[48px] px-2.5 rounded border border-neutral-canvas/25 text-neutral-canvas hover:bg-neutral-canvas/10 transition-colors focus-visible:outline-neutral-canvas"
          >
            <X size={20} strokeWidth={1.75} aria-hidden="true" />
            <span lang="hi" className="text-[13px] font-medium">
              बंद
            </span>
          </Link>

          <span
            lang="hi"
            className="text-base font-medium text-neutral-canvas tabular-nums"
          >
            फ़ोटो 2 / 4
          </span>

          <span
            lang="hi"
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-neutral-canvas/25 bg-neutral-canvas/10 text-[13px] font-medium text-neutral-canvas"
          >
            <Check size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>फ़ोटो 1 ठीक</span>
          </span>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 flex flex-col justify-center gap-5 outline-none"
        >
          <h1 className="visually-hidden">Darpan photo coach</h1>

          <div className="aspect-square w-full max-w-[272px] mx-auto border-2 border-dashed border-neutral-canvas rounded bg-neutral-canvas/5 flex flex-col items-center justify-center gap-2 p-4 text-center">
            <Scan
              size={40}
              strokeWidth={1.5}
              className="text-neutral-canvas/90"
              aria-hidden="true"
            />
            <span lang="hi" className="text-sm text-neutral-canvas/85">
              ज़री फ़्रेम में रखें
            </span>
          </div>

          <section
            aria-label="Darpan photo feedback"
            className="bg-neutral-canvas text-neutral-ink border border-neutral-line rounded p-4 space-y-3"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-sm font-medium text-neutral-muted">
                <Aperture size={16} strokeWidth={1.75} aria-hidden="true" />
                <span>Darpan · photos</span>
              </span>
              <DemoDataPill />
            </div>

            <p lang="hi" className="text-lg font-medium text-neutral-ink">
              थोड़ा पास आइए, ज़री साफ़ दिखनी चाहिए।
            </p>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <span
                lang="hi"
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-status-na/30 bg-status-na-tint text-status-na text-[13px] font-medium"
              >
                <RotateCcw size={16} strokeWidth={1.75} aria-hidden="true" />
                <span>धुंधली · फिर लें</span>
              </span>

              <button
                type="button"
                aria-pressed={isPlaying}
                onClick={() => setIsPlaying((prev) => !prev)}
                className="inline-flex items-center gap-1.5 min-h-[48px] px-3 rounded text-base font-medium text-thread-indigo-ink hover:bg-neutral-surface transition-colors"
              >
                <Play size={18} strokeWidth={1.75} aria-hidden="true" />
                <span lang="hi">{isPlaying ? "सुन रहे हैं…" : "सुनें"}</span>
              </button>
            </div>
          </section>

          <div aria-live="polite" className="min-h-[20px] text-center text-sm text-neutral-line">
            {shutterCount > 0
              ? `Demo shutter pressed (${shutterCount}). Live camera capture connects later.`
              : isPlaying
                ? "Playing Darpan guidance (demo)."
                : null}
          </div>
        </main>

        <footer className="pb-2 flex flex-col items-center">
          <button
            type="button"
            aria-label="Take photo"
            onClick={() => setShutterCount((count) => count + 1)}
            className="w-20 h-20 rounded-full p-1 border-2 border-neutral-canvas flex items-center justify-center hover:opacity-90 active:scale-[0.98] transition-transform focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-neutral-canvas"
          >
            <span className="w-full h-full rounded-full bg-neutral-canvas block" aria-hidden="true" />
          </button>
        </footer>
      </div>
    </div>
  );
}
