"use client";

import { useState } from "react";
import Link from "next/link";
import {
  Camera,
  ChevronRight,
  Clock,
  Mic,
  Pencil,
  Play,
  Scale,
} from "lucide-react";
import { DemoDataPill } from "@/components/artisan/DemoDataPill";
import { cn } from "@/lib/utils";

export function TalkScreen() {
  const [isReplaying, setIsReplaying] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [showComposer, setShowComposer] = useState(false);
  const [draftNote, setDraftNote] = useState("");
  const [savedNote, setSavedNote] = useState<string | null>(null);

  return (
    <div className="flex flex-col justify-between min-h-[calc(100dvh-11.5rem)] gap-6">
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-sm font-medium text-neutral-muted">
            <span lang="hi">बातचीत</span> · Talk
          </h1>
          <DemoDataPill />
        </div>

        <Link
          href="/talk/proposal"
          className="flex items-center gap-3 p-3 rounded border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong transition-colors min-h-[76px]"
        >
          <div
            aria-hidden="true"
            className="w-14 h-14 rounded border border-neutral-line bg-neutral-surface shrink-0 flex items-center justify-center"
          >
            <span lang="hi" className="text-xs font-medium text-neutral-muted">
              इकत
            </span>
          </div>

          <div className="min-w-0 flex-1">
            <span
              lang="hi"
              className="block text-lg font-medium text-neutral-ink leading-snug"
            >
              इकत दुपट्टा
            </span>
            <span className="mt-0.5 inline-flex items-center gap-1.5 text-sm text-neutral-muted">
              <Clock size={16} strokeWidth={1.75} className="shrink-0" aria-hidden="true" />
              <span>Price · waiting for you</span>
            </span>
          </div>

          <ChevronRight
            size={20}
            strokeWidth={1.75}
            className="shrink-0 text-neutral-muted"
            aria-hidden="true"
          />
        </Link>

        <article
          aria-label="Mol price message"
          className="bg-neutral-surface border border-neutral-line rounded p-4 space-y-3"
        >
          <div className="inline-flex items-center gap-1.5 text-sm font-medium text-neutral-muted">
            <Scale size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Mol · price</span>
          </div>

          <p lang="hi" className="text-lg text-neutral-ink">
            आपके दुपट्टे की कीमत ₹2,600 सुझाई है। आपकी लागत ₹1,450 है। हाँ या ना?
          </p>

          <button
            type="button"
            aria-pressed={isReplaying}
            onClick={() => setIsReplaying((prev) => !prev)}
            className="inline-flex items-center gap-2 min-h-[48px] px-3 -ml-3 rounded text-base font-medium text-thread-indigo-ink hover:bg-neutral-canvas transition-colors"
          >
            <Play size={18} strokeWidth={1.75} aria-hidden="true" />
            <span lang="hi">{isReplaying ? "सुन रहे हैं…" : "फिर से सुनें"}</span>
            <span className="text-[13px] font-normal text-neutral-muted">
              Listen again
            </span>
          </button>
        </article>

        <div className="flex justify-end">
          <div className="max-w-[82%] bg-neutral-sunken border border-neutral-line rounded px-4 py-3">
            <p lang="hi" className="text-lg text-neutral-ink">
              हाँ, ठीक है
            </p>
          </div>
        </div>

        {savedNote ? (
          <div className="flex justify-end">
            <div className="max-w-[82%] bg-neutral-sunken border border-neutral-line rounded px-4 py-3">
              <p lang="hi" className="text-lg text-neutral-ink">
                {savedNote}
              </p>
              <span className="block text-[12px] text-neutral-muted mt-1">
                Saved locally (demo)
              </span>
            </div>
          </div>
        ) : null}

        {showComposer ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const trimmed = draftNote.trim();
              if (!trimmed) return;
              setSavedNote(trimmed);
              setDraftNote("");
              setShowComposer(false);
            }}
            className="border border-neutral-line-strong rounded p-3 bg-neutral-canvas space-y-2"
          >
            <label htmlFor="artisan-type-input" className="block text-sm font-medium text-neutral-ink">
              <span lang="hi">संदेश लिखें</span> · Type a note (demo)
            </label>
            <div className="flex gap-2">
              <input
                id="artisan-type-input"
                type="text"
                value={draftNote}
                onChange={(e) => setDraftNote(e.target.value)}
                placeholder="Write a short note..."
                className="flex-1 min-h-[48px] px-3 rounded border border-neutral-line-strong bg-neutral-surface text-base text-neutral-ink"
              />
              <button
                type="submit"
                className="min-h-[48px] px-4 rounded bg-neutral-ink text-neutral-canvas text-base font-medium hover:bg-neutral-body"
              >
                Save
              </button>
            </div>
          </form>
        ) : null}

        <div aria-live="polite" className="min-h-[20px] text-sm text-neutral-muted text-center">
          {isListening
            ? "Listening (demo) — speak in your language."
            : isReplaying
              ? "Playing Mol voice summary (demo)."
              : null}
        </div>
      </div>

      <section
        aria-label="Voice and photo controls"
        className="pt-4 border-t border-neutral-line grid grid-cols-[1fr_auto_1fr] items-start gap-4"
      >
        <Link
          href="/talk/photos"
          className="justify-self-end mt-2 min-h-[48px] min-w-[72px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-neutral-ink hover:border-neutral-ink hover:bg-neutral-surface flex flex-col items-center justify-center gap-1 transition-colors"
        >
          <Camera size={22} strokeWidth={1.75} aria-hidden="true" />
          <span lang="hi" className="text-[13px] font-medium leading-snug">
            फ़ोटो
          </span>
          <span className="text-[11px] text-neutral-muted leading-none">Photo</span>
        </Link>

        <div className="flex flex-col items-center gap-1.5">
          <button
            type="button"
            aria-pressed={isListening}
            onClick={() => {
              setIsReplaying(false);
              setIsListening((prev) => !prev);
            }}
            className={cn(
              "w-20 h-20 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body flex flex-col items-center justify-center gap-1 transition-colors",
              isListening && "ring-2 ring-thread-indigo-solid ring-offset-2"
            )}
          >
            <Mic size={28} strokeWidth={1.75} aria-hidden="true" />
            <span lang="hi" className="text-[13px] font-medium leading-none">
              {isListening ? "सुन रहे…" : "बोलें"}
            </span>
          </button>
          <span lang="hi" className="text-sm text-neutral-muted text-center">
            बोलने के लिए दबाएँ
          </span>
        </div>

        <button
          type="button"
          aria-expanded={showComposer}
          onClick={() => setShowComposer((prev) => !prev)}
          className="justify-self-start mt-2 min-h-[48px] min-w-[72px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-neutral-ink hover:border-neutral-ink hover:bg-neutral-surface flex flex-col items-center justify-center gap-1 transition-colors"
        >
          <Pencil size={22} strokeWidth={1.75} aria-hidden="true" />
          <span lang="hi" className="text-[13px] font-medium leading-snug">
            लिखें
          </span>
          <span className="text-[11px] text-neutral-muted leading-none">Type</span>
        </button>
      </section>
    </div>
  );
}
