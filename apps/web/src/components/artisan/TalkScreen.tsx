"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  Camera,
  ChevronRight,
  CircleAlert,
  Clock,
  Globe,
  Mic,
  Pencil,
  Play,
  Square,
} from "lucide-react";
import { Button } from "@/components/Button";
import { ProposalCard } from "@/components/ProposalCard";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { LanguagePicker } from "@/components/artisan/LanguagePicker";
import {
  ApiError,
  createIdempotencyKey,
  getPendingProposal,
  getPiece,
  postAudioTurn,
  postButtonDecision,
  postTextTurn,
  type Piece,
  type Proposal,
  type TurnNeeds,
  type TurnResponse,
} from "@/lib/api";
import { getLanguageOption, toHtmlLang, type SupportedLocale } from "@/lib/i18n";
import { playReplyAudio } from "@/lib/media/playback";
import {
  isMediaRecorderSupported,
  MAX_AUDIO_BYTES,
  MAX_AUDIO_SECONDS,
  startAudioCapture,
  type AudioCaptureSession,
} from "@/lib/media/recorder";
import { enqueueTurn } from "@/lib/offline/turnQueue";
import { buildProposalEvidence, formatProposalTitle } from "@/lib/proposalDisplay";
import { cn } from "@/lib/utils";

type RecorderPhase = "idle" | "recording" | "sending";

interface ConversationEntry {
  id: string;
  role: "user" | "assistant";
  textNative: string;
  textEn?: string;
  lang: string;
  audioUrl?: string | null;
  degraded?: string[];
  needs?: TurnNeeds | null;
  queued?: boolean;
}

export function TalkScreen() {
  const searchParams = useSearchParams();
  const pieceParam = searchParams.get("piece");
  const chooseLanguageParam = searchParams.get("choose_language") === "1";
  const typeInputId = useId();

  const {
    artisan,
    loading: sessionLoading,
    error: sessionError,
    strings,
    htmlLang,
    refreshArtisan,
    updateLocale,
    subscribeFlushedTurns,
  } = useArtisanSession();

  const [languageStepActive, setLanguageStepActive] = useState(false);
  const [onboardingLangPicked, setOnboardingLangPicked] = useState(false);

  const [phase, setPhase] = useState<RecorderPhase>("idle");
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [showComposer, setShowComposer] = useState(false);
  const [draftText, setDraftText] = useState("");
  const [entries, setEntries] = useState<ConversationEntry[]>([]);
  const [activePiece, setActivePiece] = useState<Piece | null>(null);
  const [pendingProposal, setPendingProposal] = useState<Proposal | null>(null);
  const [playingEntryId, setPlayingEntryId] = useState<string | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);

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

  const stopPlayback = useCallback(() => {
    stopPlaybackRef.current?.();
    stopPlaybackRef.current = null;
    setPlayingEntryId(null);
  }, []);

  const playEntryAudio = useCallback(
    (entry: ConversationEntry) => {
      stopPlayback();
      const cancel = playReplyAudio({
        audioUrl: entry.audioUrl,
        textNative: entry.textNative,
        lang: entry.lang,
        degraded: entry.degraded,
        onStart: () => {
          if (mountedRef.current) setPlayingEntryId(entry.id);
        },
        onEnd: () => {
          if (mountedRef.current) setPlayingEntryId(null);
        },
        onError: () => {
          if (mountedRef.current) setPlayingEntryId(null);
        },
      });
      stopPlaybackRef.current = cancel;
    },
    [stopPlayback]
  );

  const applyTurnResponse = useCallback(
    (res: TurnResponse, fallbackUserText?: string) => {
      const replyEntryId = `${res.turn_id}-reply`;
      const nextEntries: ConversationEntry[] = [];

      if (res.transcript?.text_native) {
        nextEntries.push({
          id: `${res.turn_id}-user`,
          role: "user",
          textNative: res.transcript.text_native,
          lang: toHtmlLang(res.transcript.lang),
        });
      } else if (fallbackUserText) {
        nextEntries.push({
          id: `${res.turn_id}-user`,
          role: "user",
          textNative: fallbackUserText,
          lang: htmlLang,
        });
      }

      const replyEntry: ConversationEntry = {
        id: replyEntryId,
        role: "assistant",
        textNative: res.reply.text_native ?? res.reply.text_en,
        textEn: res.reply.text_en,
        lang: res.reply.lang,
        audioUrl: res.reply.audio_url ?? null,
        degraded: res.degraded,
        needs: res.needs ?? null,
      };
      nextEntries.push(replyEntry);

      setEntries((prev) => [...prev, ...nextEntries]);
      if (res.piece) {
        setActivePiece(res.piece);
      }
      setPendingProposal(res.proposal ?? null);

      if (res.needs === "type_instead") {
        setShowComposer(true);
      }

      playEntryAudio(replyEntry);

      if (artisan && !artisan.onboarded) {
        void refreshArtisan();
      }
    },
    [artisan, htmlLang, playEntryAudio, refreshArtisan]
  );

  useEffect(() => {
    return subscribeFlushedTurns((res) => {
      applyTurnResponse(res);
    });
  }, [subscribeFlushedTurns, applyTurnResponse]);

  const artisanId = artisan?.id;
  useEffect(() => {
    if (!artisanId) return;

    let cancelled = false;
    const loadContext = async () => {
      try {
        const [proposal, piece] = await Promise.all([
          getPendingProposal().catch((err) => {
            if (err instanceof ApiError && err.isUnavailable) return null;
            throw err;
          }),
          pieceParam ? getPiece(pieceParam).catch(() => null) : Promise.resolve(null),
        ]);
        if (cancelled) return;
        setPendingProposal(proposal);
        if (piece) {
          setActivePiece(piece);
        } else if (proposal?.piece_id) {
          const proposalPiece = await getPiece(proposal.piece_id).catch(() => null);
          if (!cancelled && proposalPiece) setActivePiece(proposalPiece);
        }
      } catch (err) {
        if (!cancelled && err instanceof ApiError && !err.isUnavailable && !err.isNetworkError) {
          setStatusError(err.message);
        }
      }
    };

    void loadContext();
    return () => {
      cancelled = true;
    };
  }, [artisanId, pieceParam]);

  const showLanguageChooser =
    languageStepActive ||
    chooseLanguageParam ||
    (artisan !== null && !artisan.onboarded && !onboardingLangPicked);

  const handleLanguageChosen = async (locale: SupportedLocale) => {
    await updateLocale(locale);
    setOnboardingLangPicked(true);
    setLanguageStepActive(false);
  };

  const queueAudioOffline = async (audio: Blob, idempotencyKey: string) => {
    await enqueueTurn({
      kind: "audio",
      audio,
      pieceId: activePiece?.id ?? pieceParam ?? undefined,
      lang: artisan?.locale,
      idempotencyKey,
    });
    setEntries((prev) => [
      ...prev,
      {
        id: `queued-${Date.now()}`,
        role: "user",
        textNative: strings.queuedNotice,
        lang: htmlLang,
        queued: true,
      },
    ]);
  };

  const handleCapturedAudio = async (blob: Blob) => {
    setStatusError(null);
    if (blob.size > MAX_AUDIO_BYTES) {
      setPhase("idle");
      setStatusError(strings.clipTooLarge);
      return;
    }

    const idempotencyKey = createIdempotencyKey();
    const pieceId = activePiece?.id ?? pieceParam ?? undefined;
    const lang = artisan?.locale;

    if (typeof navigator !== "undefined" && navigator.onLine === false) {
      await queueAudioOffline(blob, idempotencyKey);
      setPhase("idle");
      return;
    }

    setPhase("sending");
    try {
      const response = await postAudioTurn({
        audio: blob,
        pieceId,
        lang,
        idempotencyKey,
      });
      if (!mountedRef.current) return;
      applyTurnResponse(response);
    } catch (err) {
      if (!mountedRef.current) return;
      if ((err instanceof ApiError && err.isNetworkError) || (typeof navigator !== "undefined" && !navigator.onLine)) {
        await queueAudioOffline(blob, idempotencyKey);
      } else if (err instanceof ApiError) {
        if (err.code === "proposal_pending") {
          const current = await getPendingProposal().catch(() => null);
          setPendingProposal(current);
        }
        setStatusError(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setStatusError(strings.errorGeneric);
      }
    } finally {
      if (mountedRef.current) {
        setPhase("idle");
      }
    }
  };

  const handleMicToggle = async () => {
    setStatusError(null);
    stopPlayback();

    if (phase === "sending") return;

    if (phase === "recording") {
      const session = captureRef.current;
      captureRef.current = null;
      if (session) {
        try {
          const blob = await session.stop();
          await handleCapturedAudio(blob);
        } catch (err) {
          setPhase("idle");
          setStatusError(err instanceof Error ? err.message : strings.micUnavailable);
        }
      } else {
        setPhase("idle");
      }
      return;
    }

    if (!isMediaRecorderSupported()) {
      setStatusError(strings.micUnavailable);
      setShowComposer(true);
      return;
    }

    try {
      setElapsedSeconds(0);
      setPhase("recording");
      const session = await startAudioCapture({
        maxSeconds: MAX_AUDIO_SECONDS,
        onTick: (sec) => {
          if (mountedRef.current) setElapsedSeconds(sec);
        },
        onAutoStop: (blob) => {
          captureRef.current = null;
          if (mountedRef.current) {
            void handleCapturedAudio(blob);
          }
        },
        onError: () => {
          captureRef.current = null;
          if (mountedRef.current) {
            setPhase("idle");
            setStatusError(strings.micUnavailable);
            setShowComposer(true);
          }
        },
      });
      captureRef.current = session;
    } catch {
      captureRef.current = null;
      setPhase("idle");
      setStatusError(strings.micUnavailable);
      setShowComposer(true);
    }
  };

  const handleTextSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const trimmed = draftText.trim();
    if (!trimmed || phase !== "idle") return;

    setStatusError(null);
    stopPlayback();

    const idempotencyKey = createIdempotencyKey();
    const pieceId = activePiece?.id ?? pieceParam ?? undefined;
    const lang = artisan?.locale;

    setDraftText("");
    setShowComposer(false);

    if (typeof navigator !== "undefined" && navigator.onLine === false) {
      await enqueueTurn({
        kind: "text",
        text: trimmed,
        pieceId,
        lang,
        idempotencyKey,
      });
      setEntries((prev) => [
        ...prev,
        {
          id: `queued-${Date.now()}`,
          role: "user",
          textNative: trimmed,
          lang: htmlLang,
          queued: true,
        },
      ]);
      return;
    }

    setPhase("sending");
    try {
      const response = await postTextTurn({
        text: trimmed,
        pieceId,
        lang,
        idempotencyKey,
      });
      if (!mountedRef.current) return;
      applyTurnResponse(response, trimmed);
    } catch (err) {
      if (!mountedRef.current) return;
      if ((err instanceof ApiError && err.isNetworkError) || (typeof navigator !== "undefined" && !navigator.onLine)) {
        await enqueueTurn({
          kind: "text",
          text: trimmed,
          pieceId,
          lang,
          idempotencyKey,
        });
        setEntries((prev) => [
          ...prev,
          {
            id: `queued-${Date.now()}`,
            role: "user",
            textNative: trimmed,
            lang: htmlLang,
            queued: true,
          },
        ]);
      } else if (err instanceof ApiError) {
        if (err.code === "proposal_pending") {
          const current = await getPendingProposal().catch(() => null);
          setPendingProposal(current);
        }
        setStatusError(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setStatusError(strings.errorGeneric);
      }
    } finally {
      if (mountedRef.current) {
        setPhase("idle");
      }
    }
  };

  const handleButtonDecision = async (decision: "HAAN" | "NA") => {
    if (!pendingProposal || phase !== "idle") return;
    setStatusError(null);
    stopPlayback();

    const proposalId = pendingProposal.id;
    const idempotencyKey = createIdempotencyKey();
    const labelText = decision === "HAAN" ? strings.haan : strings.na;

    if (typeof navigator !== "undefined" && navigator.onLine === false) {
      await enqueueTurn({
        kind: "button",
        proposalId,
        decision,
        idempotencyKey,
      });
      setEntries((prev) => [
        ...prev,
        {
          id: `queued-${Date.now()}`,
          role: "user",
          textNative: labelText,
          lang: htmlLang,
          queued: true,
        },
      ]);
      return;
    }

    setPhase("sending");
    try {
      const response = await postButtonDecision({
        proposalId,
        decision,
        idempotencyKey,
      });
      if (!mountedRef.current) return;
      applyTurnResponse(response, labelText);
    } catch (err) {
      if (!mountedRef.current) return;
      if ((err instanceof ApiError && err.isNetworkError) || (typeof navigator !== "undefined" && !navigator.onLine)) {
        await enqueueTurn({
          kind: "button",
          proposalId,
          decision,
          idempotencyKey,
        });
        setEntries((prev) => [
          ...prev,
          {
            id: `queued-${Date.now()}`,
            role: "user",
            textNative: labelText,
            lang: htmlLang,
            queued: true,
          },
        ]);
      } else if (err instanceof ApiError) {
        setStatusError(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setStatusError(strings.errorGeneric);
      }
    } finally {
      if (mountedRef.current) {
        setPhase("idle");
      }
    }
  };

  if (sessionLoading && !artisan) {
    return (
      <div className="py-12 text-center text-base text-neutral-muted" role="status">
        {strings.loading}
      </div>
    );
  }

  if (sessionError && !artisan && !(sessionError instanceof ApiError && sessionError.isNetworkError)) {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-3">
        <p className="text-base text-neutral-ink font-medium">{strings.errorGeneric}</p>
        <p className="text-sm text-neutral-muted">{sessionError.message}</p>
        <Button variant="secondary" onClick={() => void refreshArtisan()}>
          {strings.retry}
        </Button>
      </div>
    );
  }

  if (showLanguageChooser) {
    return (
      <LanguagePicker
        mode="onboarding"
        embedded
        initialLocale={artisan?.locale}
        onSelectLocale={handleLanguageChosen}
      />
    );
  }

  const activeLangOption = getLanguageOption(artisan?.locale);
  const photoHref = activePiece
    ? `/talk/photos?piece=${encodeURIComponent(activePiece.id)}`
    : "/talk/photos";

  const needsHint = (needs: TurnNeeds | null | undefined): string | null => {
    if (needs === "repeat") return strings.repeatPrompt;
    if (needs === "photo_retake") return strings.retakePrompt;
    if (needs === "type_instead") return strings.typeInsteadPrompt;
    return null;
  };

  return (
    <div className="flex flex-col justify-between min-h-[calc(100dvh-11.5rem)] gap-6">
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-sm font-medium text-neutral-muted">{strings.talkHeading}</h1>
          <button
            type="button"
            onClick={() => setLanguageStepActive(true)}
            className="inline-flex items-center gap-1.5 min-h-[36px] px-2.5 py-1 rounded border border-neutral-line bg-neutral-surface text-[13px] font-medium text-neutral-ink hover:border-neutral-line-strong"
          >
            <Globe size={14} strokeWidth={1.75} aria-hidden="true" />
            <span>{activeLangOption.nativeName}</span>
          </button>
        </div>

        {activePiece ? (
          <Link
            href={`/pieces/${encodeURIComponent(activePiece.id)}`}
            className="flex items-center gap-3 p-3 rounded border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong transition-colors min-h-[72px]"
          >
            <div
              aria-hidden="true"
              className="w-12 h-12 rounded border border-neutral-line bg-neutral-surface shrink-0 flex items-center justify-center text-sm font-semibold text-neutral-muted"
            >
              {(activePiece.title ?? strings.untitledPiece).charAt(0).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              <span className="block text-base font-medium text-neutral-ink leading-snug truncate">
                {activePiece.title ?? strings.untitledPiece}
              </span>
              <span className="mt-0.5 inline-flex items-center gap-1.5 text-sm text-neutral-muted">
                <Clock size={14} strokeWidth={1.75} className="shrink-0" aria-hidden="true" />
                <span>{activePiece.stage}</span>
              </span>
            </div>
            <ChevronRight size={20} strokeWidth={1.75} className="shrink-0 text-neutral-muted" aria-hidden="true" />
          </Link>
        ) : null}

        {pendingProposal ? (
          <ProposalCard
            title={formatProposalTitle(pendingProposal, strings)}
            spokenSummary={pendingProposal.spoken_summary}
            evidence={buildProposalEvidence(pendingProposal, activePiece, strings)}
            lang={htmlLang}
            status="waiting"
            statusLabel={strings.waitingAnswer}
            promptText={strings.haanYaNa}
            labels={{
              haan: strings.haan,
              na: strings.na,
            }}
            onHaan={() => void handleButtonDecision("HAAN")}
            onNa={() => void handleButtonDecision("NA")}
            disabled={phase !== "idle"}
          />
        ) : null}

        {entries.length === 0 && !pendingProposal ? (
          <div className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-2">
            <p className="text-lg text-neutral-ink">
              {artisan && !artisan.onboarded ? strings.onboardingPrompt : strings.emptyTalkPrompt}
            </p>
          </div>
        ) : null}

        <div className="space-y-3">
          {entries.map((entry) => {
            if (entry.role === "user") {
              return (
                <div key={entry.id} className="flex justify-end">
                  <div className="max-w-[85%] bg-neutral-sunken border border-neutral-line rounded px-4 py-3 space-y-1">
                    <p lang={toHtmlLang(entry.lang)} className="text-lg text-neutral-ink">
                      {entry.textNative}
                    </p>
                    {entry.queued ? (
                      <span className="block text-[12px] text-neutral-muted">
                        {strings.savedOnPhone}
                      </span>
                    ) : null}
                  </div>
                </div>
              );
            }

            const isPlaying = playingEntryId === entry.id;
            const hint = needsHint(entry.needs);
            return (
              <article
                key={entry.id}
                aria-label={strings.assistantLabel}
                className="bg-neutral-surface border border-neutral-line rounded p-4 space-y-3"
              >
                <p lang={toHtmlLang(entry.lang)} className="text-lg text-neutral-ink">
                  {entry.textNative}
                </p>

                {hint ? (
                  <p className="text-sm font-medium text-neutral-body">{hint}</p>
                ) : null}

                <button
                  type="button"
                  aria-pressed={isPlaying}
                  onClick={() => (isPlaying ? stopPlayback() : playEntryAudio(entry))}
                  className="inline-flex items-center gap-2 min-h-[48px] px-3 -ml-3 rounded text-base font-medium text-thread-indigo-ink hover:bg-neutral-canvas transition-colors"
                >
                  {isPlaying ? (
                    <Square size={16} strokeWidth={1.75} aria-hidden="true" />
                  ) : (
                    <Play size={18} strokeWidth={1.75} aria-hidden="true" />
                  )}
                  <span>{isPlaying ? strings.playingAudio : strings.listenAgain}</span>
                </button>
              </article>
            );
          })}
        </div>

        {showComposer ? (
          <form
            onSubmit={(e) => void handleTextSubmit(e)}
            className="border border-neutral-line-strong rounded p-3 bg-neutral-canvas space-y-2"
          >
            <label htmlFor={typeInputId} className="block text-sm font-medium text-neutral-ink">
              {strings.typeNoteLabel}
            </label>
            <div className="flex gap-2">
              <input
                id={typeInputId}
                type="text"
                value={draftText}
                onChange={(e) => setDraftText(e.target.value)}
                placeholder={strings.typePlaceholder}
                disabled={phase !== "idle"}
                className="flex-1 min-h-[48px] px-3 rounded border border-neutral-line-strong bg-neutral-surface text-base text-neutral-ink placeholder:text-neutral-muted"
              />
              <button
                type="submit"
                disabled={phase !== "idle" || draftText.trim().length === 0}
                className="min-h-[48px] px-4 rounded bg-neutral-ink text-neutral-canvas text-base font-medium hover:bg-neutral-body disabled:opacity-50"
              >
                {strings.sendText}
              </button>
            </div>
          </form>
        ) : null}

        {statusError ? (
          <div
            role="alert"
            className="flex items-start gap-2 p-3 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
          >
            <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
            <span>{statusError}</span>
          </div>
        ) : null}

        <div aria-live="polite" className="min-h-[20px] text-sm text-neutral-muted text-center tabular-nums">
          {phase === "recording"
            ? `${strings.listening} ${elapsedSeconds}s / ${MAX_AUDIO_SECONDS}s`
            : phase === "sending"
              ? strings.sendingTurn
              : null}
        </div>
      </div>

      <section
        aria-label="Voice and photo controls"
        className="pt-4 border-t border-neutral-line grid grid-cols-[1fr_auto_1fr] items-start gap-4"
      >
        <Link
          href={photoHref}
          className="justify-self-end mt-2 min-h-[48px] min-w-[72px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-neutral-ink hover:border-neutral-ink hover:bg-neutral-surface flex flex-col items-center justify-center gap-1 transition-colors"
        >
          <Camera size={22} strokeWidth={1.75} aria-hidden="true" />
          <span className="text-[13px] font-medium leading-snug">{strings.photoLabel}</span>
        </Link>

        <div className="flex flex-col items-center gap-1.5">
          <button
            type="button"
            aria-pressed={phase === "recording"}
            disabled={phase === "sending"}
            onClick={() => void handleMicToggle()}
            className={cn(
              "w-20 h-20 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body flex flex-col items-center justify-center gap-1 transition-colors disabled:opacity-50",
              phase === "recording" && "ring-2 ring-thread-indigo-solid ring-offset-2"
            )}
          >
            {phase === "recording" ? (
              <Square size={24} strokeWidth={1.75} aria-hidden="true" />
            ) : (
              <Mic size={28} strokeWidth={1.75} aria-hidden="true" />
            )}
            <span className="text-[13px] font-medium leading-none">
              {phase === "recording" ? strings.stopLabel : strings.speakLabel}
            </span>
          </button>
          <span className="text-sm text-neutral-muted text-center">{strings.holdOrTap}</span>
        </div>

        <button
          type="button"
          aria-expanded={showComposer}
          onClick={() => setShowComposer((prev) => !prev)}
          className="justify-self-start mt-2 min-h-[48px] min-w-[72px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-neutral-ink hover:border-neutral-ink hover:bg-neutral-surface flex flex-col items-center justify-center gap-1 transition-colors"
        >
          <Pencil size={22} strokeWidth={1.75} aria-hidden="true" />
          <span className="text-[13px] font-medium leading-snug">{strings.typeLabel}</span>
        </button>
      </section>
    </div>
  );
}
