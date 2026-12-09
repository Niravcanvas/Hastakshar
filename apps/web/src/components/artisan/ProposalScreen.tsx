"use client";

import { useState } from "react";
import Link from "next/link";
import { BadgeCheck, ChevronLeft, Clock, Lock, Volume2 } from "lucide-react";
import { Button } from "@/components/Button";
import { HaanNaButtons } from "@/components/HaanNaButtons";
import { DemoDataPill } from "@/components/artisan/DemoDataPill";
import { formatRupees } from "@/lib/format";

export interface ProposalScreenProps {
  onHaan?: () => void;
  onNa?: () => void;
}

const DEMO_PROPOSAL_HASH = "#9f3c1a";

export function ProposalScreen({ onHaan, onNa }: ProposalScreenProps) {
  const [isPlaying, setIsPlaying] = useState(false);

  return (
    <div className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <header className="sticky top-0 z-20 bg-neutral-canvas border-b border-neutral-line pt-safe">
        <div className="w-full max-w-md mx-auto px-4 min-h-[60px] flex items-center justify-between gap-2">
          <Link
            href="/talk"
            className="inline-flex items-center gap-1 min-h-[48px] px-2 -ml-2 rounded text-base font-medium text-neutral-ink hover:bg-neutral-surface transition-colors"
          >
            <ChevronLeft size={22} strokeWidth={1.75} aria-hidden="true" />
            <span lang="hi">वापस</span>
          </Link>

          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-neutral-line-strong bg-neutral-sunken text-[13px] font-medium text-neutral-body">
            <Clock
              size={16}
              strokeWidth={1.75}
              className="text-neutral-muted shrink-0"
              aria-hidden="true"
            />
            <span lang="hi">आपके जवाब का इंतज़ार</span>
          </span>
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 w-full max-w-md mx-auto px-4 py-6 pb-safe flex flex-col justify-between gap-6 text-lg outline-none"
      >
        <div className="space-y-6">
          <section aria-label="Piece summary" className="flex items-start gap-4">
            <div
              aria-hidden="true"
              className="w-16 h-16 rounded border border-neutral-line bg-neutral-surface shrink-0 flex items-center justify-center"
            >
              <span lang="hi" className="text-sm font-medium text-neutral-muted">
                इकत
              </span>
            </div>

            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex items-center justify-between gap-2">
                <p lang="hi" className="text-sm font-medium text-neutral-muted">
                  कीमत तय करें
                </p>
                <DemoDataPill />
              </div>
              <h1
                lang="hi"
                className="text-[28px] font-semibold text-neutral-ink leading-tight"
              >
                इकत दुपट्टा
              </h1>
              <p lang="hi" className="text-base text-neutral-muted">
                1 टुकड़ा
              </p>
            </div>
          </section>

          <div className="space-y-5">
            <p className="text-[64px] font-semibold text-neutral-ink leading-none tracking-tight tabular-nums">
              {formatRupees(2600)}
            </p>

            <dl className="border-y border-neutral-line divide-y divide-neutral-line">
              <div className="flex items-baseline justify-between gap-4 py-3.5">
                <dt lang="hi" className="text-lg text-neutral-body">
                  आपकी लागत (इससे कम नहीं)
                </dt>
                <dd className="text-lg font-semibold text-neutral-ink tabular-nums shrink-0">
                  {formatRupees(1450)}
                </dd>
              </div>

              <div className="flex items-baseline justify-between gap-4 py-3.5">
                <dt lang="hi" className="text-lg text-neutral-body">
                  बाज़ार में इसी तरह के
                </dt>
                <dd className="text-lg font-semibold text-neutral-ink tabular-nums shrink-0">
                  ₹2,400 – ₹3,100
                </dd>
              </div>
            </dl>

            <div className="flex items-center gap-2 text-status-haan text-lg font-medium">
              <BadgeCheck
                size={20}
                strokeWidth={1.75}
                className="shrink-0"
                aria-hidden="true"
              />
              <span lang="hi">ज़री: आपकी आवाज़ से</span>
            </div>

            <Button
              variant="secondary"
              fullWidth
              aria-pressed={isPlaying}
              onClick={() => setIsPlaying((prev) => !prev)}
            >
              <Volume2 size={20} strokeWidth={1.75} aria-hidden="true" />
              <span lang="hi">{isPlaying ? "सुन रहे हैं…" : "फिर से सुनें"}</span>
            </Button>

            <div aria-live="polite" className="min-h-[20px] text-sm text-neutral-muted">
              {isPlaying ? "Reading proposal aloud (demo)." : null}
            </div>
          </div>
        </div>

        <section
          aria-label="Approval decision"
          className="pt-4 border-t border-neutral-line space-y-3"
        >
          <HaanNaButtons
            lang="hi"
            onHaan={onHaan}
            onNa={onNa}
            labels={{
              haan: "हाँ",
              haanSub: "haan",
              na: "ना",
              naSub: "na",
            }}
          />

          <p className="flex items-start gap-2 text-[13px] text-neutral-muted">
            <Lock
              size={16}
              strokeWidth={1.75}
              className="shrink-0 mt-0.5"
              aria-hidden="true"
            />
            <span lang="hi">
              शर्तें <span className="font-mono text-neutral-body">{DEMO_PROPOSAL_HASH}</span>{" "}
              तय हैं। कुछ बदला तो नया प्रस्ताव।
            </span>
          </p>
        </section>
      </main>
    </div>
  );
}
