"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  Camera,
  ChevronRight,
  CircleAlert,
  Clock,
  Image as ImageIcon,
  IndianRupee,
  Mic,
  Pencil,
  Play,
  Scale,
  Square,
  Volume2,
  WifiOff,
} from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import { ProposalCard } from "@/components/ProposalCard";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { LanguagePicker } from "@/components/artisan/LanguagePicker";
import {
  ApiError,
  createIdempotencyKey,
  getPendingProposal,
  getPhotoSignedUrl,
  getPiece,
  postAudioTurn,
  postButtonDecision,
  postTextTurn,
  type Piece,
  type Proposal,
  type TurnNeeds,
  type TurnResponse,
} from "@/lib/api";
import { formatNewOrderNotice, getStoredLocale, toHtmlLang, type SupportedLocale } from "@/lib/i18n";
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

function formatTimer(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}:${secs.toString().padStart(2, "0")}`;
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
    queueCount,
    pendingOrdersCount,
    online,
    refreshArtisan,
    updateLocale,
    subscribeFlushedTurns,
  } = useArtisanSession();

  const [languageStepActive, setLanguageStepActive] = useState(false);
  const [onboardingLangPicked, setOnboardingLangPicked] = useState(() => getStoredLocale() !== null);

  const [phase, setPhase] = useState<RecorderPhase>("idle");
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [showComposer, setShowComposer] = useState(false);
  const [draftText, setDraftText] = useState("");
  const [entries, setEntries] = useState<ConversationEntry[]>([]);
  const [activePiece, setActivePiece] = useState<Piece | null>(null);
  const [signedThumb, setSignedThumb] = useState<{ key: string; url: string } | null>(null);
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

  const firstActivePhoto = activePiece?.photos?.[0];
  const activePieceThumb =
    firstActivePhoto?.url ??
    (firstActivePhoto && signedThumb?.key === firstActivePhoto.key ? signedThumb.url : null);

  useEffect(() => {
    if (!activePiece || !firstActivePhoto || firstActivePhoto.url) {
      return;
    }
    let cancelled = false;
    void getPhotoSignedUrl(activePiece.id, firstActivePhoto.key)
      .then((res) => {
        if (!cancelled) {
          setSignedThumb({ key: firstActivePhoto.key, url: res.url });
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [activePiece, firstActivePhoto]);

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

  const handleCancelRecording = () => {
    captureRef.current?.cancel();
    captureRef.current = null;
    setElapsedSeconds(0);
    setPhase("idle");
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

  const photoHref = activePiece
    ? `/talk/photos?piece=${encodeURIComponent(activePiece.id)}`
    : "/talk/photos";

  const needsHint = (needs: TurnNeeds | null | undefined): string | null => {
    if (needs === "repeat") return strings.repeatPrompt;
    if (needs === "photo_retake") return strings.retakePrompt;
    if (needs === "type_instead") return strings.typeInsteadPrompt;
    return null;
  };

  // A7: Full focus listening view while recording
  if (phase === "recording") {
    const barHeights = [20, 38, 56, 44, 72, 84, 62, 48, 76, 52, 34, 24];
    return (
      <div className="flex flex-col items-center justify-center min-h-[calc(100dvh-11.5rem)] gap-6 py-8">
        <h1 className="text-[28px] font-semibold text-neutral-ink text-center">
          {strings.listening}
        </h1>

        <div
          aria-hidden="true"
          className="flex items-center justify-center gap-1.5 h-24 px-4"
        >
          {barHeights.map((h, idx) => (
            <span
              key={idx}
              style={{ height: `${h}px` }}
              className="w-1.5 rounded-full bg-neutral-ink"
            />
          ))}
        </div>

        <p
          aria-live="polite"
          className="text-base text-neutral-muted tabular-nums"
        >
          {formatTimer(elapsedSeconds)} / {formatTimer(MAX_AUDIO_SECONDS)}
        </p>

        <div className="w-full space-y-3">
          <button
            type="button"
            onClick={() => void handleMicToggle()}
            className="w-full min-h-[56px] px-5 py-3 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body text-lg font-medium transition-colors"
          >
            {strings.stopLabel}
          </button>

          <Button type="button" variant="secondary" fullWidth onClick={handleCancelRecording}>
            {strings.cancel}
          </Button>
        </div>
      </div>
    );
  }

  const lastEntry = entries[entries.length - 1];
  const isRepeatState =
    lastEntry?.role === "assistant" &&
    (lastEntry.needs === "repeat" || lastEntry.needs === "type_instead");
  const isRetakeState =
    lastEntry?.role === "assistant" && lastEntry.needs === "photo_retake";

  return (
    <div className="flex flex-col justify-between min-h-[calc(100dvh-11.5rem)] gap-6">
      <h1 className="visually-hidden">{strings.talkHeading}</h1>

      <div className="space-y-4">
        {activePiece ? (
          <Link
            href={`/pieces/${encodeURIComponent(activePiece.id)}`}
            className="-mx-4 px-4 py-3 border-b border-neutral-line flex items-center gap-3 bg-neutral-canvas hover:bg-neutral-surface transition-colors min-h-[72px]"
          >
            <div className="w-12 h-12 rounded border border-neutral-line bg-neutral-surface shrink-0 overflow-hidden flex items-center justify-center text-neutral-muted">
              {activePieceThumb ? (
                <img
                  src={activePieceThumb}
                  alt={activePiece.title ?? strings.untitledPiece}
                  className="w-full h-full object-cover"
                />
              ) : (
                <ImageIcon size={20} strokeWidth={1.75} aria-hidden="true" />
              )}
            </div>
            <div className="min-w-0 flex-1">
              <span className="block text-base font-medium text-neutral-ink leading-snug truncate">
                {activePiece.title ?? strings.untitledPiece}
              </span>
              <span className="mt-0.5 inline-flex items-center gap-1.5 text-sm text-neutral-muted">
                <Clock size={14} strokeWidth={1.75} className="shrink-0" aria-hidden="true" />
                <span>
                  {pendingProposal ? strings.waitingAnswer : activePiece.stage}
                </span>
              </span>
            </div>
            <ChevronRight size={20} strokeWidth={1.75} className="shrink-0 text-neutral-muted" aria-hidden="true" />
          </Link>
        ) : null}

        {/* A9 Offline / Queue Banner */}
        {!online ? (
          <div className="border border-neutral-line rounded bg-neutral-surface p-4 space-y-2">
            <p className="inline-flex items-center gap-2 text-sm font-medium text-neutral-muted">
              <WifiOff size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>{strings.noInternetTitle}</span>
            </p>
            <p className="text-lg text-neutral-ink">{strings.queuedNotice}</p>
          </div>
        ) : null}

        {pendingOrdersCount > 0 ? (
          <Link
            href="/sales"
            className="flex items-center justify-between gap-3 p-4 rounded border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong transition-colors min-h-[56px]"
          >
            <span className="inline-flex items-center gap-2 text-base font-medium text-neutral-ink tabular-nums">
              <IndianRupee size={18} strokeWidth={1.75} className="text-neutral-muted shrink-0" aria-hidden="true" />
              <span>{formatNewOrderNotice(strings, pendingOrdersCount)}</span>
            </span>
            <ChevronRight size={18} strokeWidth={1.75} className="text-neutral-muted shrink-0" aria-hidden="true" />
          </Link>
        ) : null}

        {queueCount > 0 ? (
          <Link
            href="/talk/queue"
            className="flex items-center justify-between gap-3 p-4 rounded border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong transition-colors min-h-[56px]"
          >
            <span className="inline-flex items-center gap-2 text-base font-medium text-neutral-ink tabular-nums">
              <Clock size={18} strokeWidth={1.75} className="text-neutral-muted shrink-0" aria-hidden="true" />
              <span>
                {strings.waitingToSendTitle} · {queueCount}
              </span>
            </span>
            <ChevronRight size={18} strokeWidth={1.75} className="text-neutral-muted shrink-0" aria-hidden="true" />
          </Link>
        ) : null}

        {/* A8 Did not hear / Type instead prompt */}
        {isRepeatState ? (
          <div className="border border-neutral-line rounded bg-neutral-surface p-4 space-y-2">
            <p className="inline-flex items-center gap-2 text-sm font-medium text-neutral-muted">
              <Volume2 size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>{strings.didNotHearTitle}</span>
            </p>
            <p className="text-lg text-neutral-ink">{lastEntry.textNative}</p>
          </div>
        ) : null}

        {/* A10 Retake photo prompt */}
        {isRetakeState ? (
          <div className="space-y-4">
            <div className="aspect-[4/3] w-full rounded border border-neutral-line bg-neutral-surface overflow-hidden flex flex-col items-center justify-center gap-2 text-neutral-muted">
              {activePieceThumb ? (
                <img
                  src={activePieceThumb}
                  alt={activePiece?.title ?? strings.yourPhotoLabel}
                  className="w-full h-full object-cover"
                />
              ) : (
                <>
                  <ImageIcon size={32} strokeWidth={1.5} aria-hidden="true" />
                  <span className="text-sm">{strings.yourPhotoLabel}</span>
                </>
              )}
            </div>
            <div className="border border-status-na/30 rounded bg-status-na-tint p-4 space-y-1.5">
              <p className="inline-flex items-center gap-2 text-sm font-medium text-status-na">
                <CircleAlert size={16} strokeWidth={1.75} aria-hidden="true" />
                <span>{strings.photoBlurryTitle}</span>
              </p>
              <p className="text-lg text-neutral-ink">{lastEntry.textNative}</p>
            </div>
            <LinkButton href={photoHref} variant="primary" fullWidth className="min-h-[56px]">
              {strings.retakePhotoBtn}
            </LinkButton>
          </div>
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

        {entries.length === 0 && !pendingProposal && online ? (
          <div className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-2">
            <p className="text-lg text-neutral-ink">
              {artisan && !artisan.onboarded ? strings.onboardingPrompt : strings.emptyTalkPrompt}
            </p>
          </div>
        ) : null}

        {!isRepeatState && !isRetakeState && entries.length > 0 ? (
          <div className="space-y-3">
            {entries.map((entry) => {
              if (entry.role === "user") {
                return (
                  <div key={entry.id} className="flex justify-end">
                    <div className="max-w-[85%] bg-neutral-sunken rounded px-4 py-3 space-y-1">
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
              const hasRealAudio = Boolean(entry.audioUrl);

              return (
                <article
                  key={entry.id}
                  aria-label={strings.assistantLabel}
                  className="bg-neutral-canvas border border-neutral-line rounded p-4 space-y-2.5"
                >
                  <p className="inline-flex items-center gap-1.5 text-[13px] font-medium text-neutral-muted">
                    <Scale size={14} strokeWidth={1.75} aria-hidden="true" />
                    <span>{strings.assistantLabel}</span>
                  </p>
                  <p lang={toHtmlLang(entry.lang)} className="text-lg text-neutral-ink">
                    {entry.textNative}
                  </p>

                  {hint ? (
                    <p className="text-sm font-medium text-neutral-body">{hint}</p>
                  ) : null}

                  {hasRealAudio ? (
                    <button
                      type="button"
                      aria-pressed={isPlaying}
                      onClick={() => (isPlaying ? stopPlayback() : playEntryAudio(entry))}
                      className="inline-flex items-center gap-2 min-h-[48px] px-3 -ml-3 rounded text-base font-medium text-neutral-ink hover:bg-neutral-surface transition-colors"
                    >
                      {isPlaying ? (
                        <Square size={16} strokeWidth={1.75} aria-hidden="true" />
                      ) : (
                        <Play size={18} strokeWidth={1.75} aria-hidden="true" />
                      )}
                      <span>{isPlaying ? strings.playingAudio : strings.listenAgain}</span>
                    </button>
                  ) : null}
                </article>
              );
            })}
          </div>
        ) : null}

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
          {phase === "sending" ? strings.sendingTurn : null}
        </div>
      </div>

      {isRepeatState ? (
        <section aria-label="Voice and text controls" className="space-y-4 pt-2">
          <div className="flex flex-col items-center gap-1.5">
            <button
              type="button"
              disabled={phase === "sending"}
              onClick={() => void handleMicToggle()}
              className="w-20 h-20 rounded-full bg-neutral-ink text-neutral-canvas border-4 border-neutral-line-strong hover:bg-neutral-body flex flex-col items-center justify-center transition-colors disabled:opacity-50"
            >
              <Mic size={28} strokeWidth={1.75} aria-hidden="true" />
              <span className="visually-hidden">{strings.speakLabel}</span>
            </button>
            <span className="text-sm text-neutral-muted">{strings.speakAgain}</span>
          </div>

          <Button
            type="button"
            variant="secondary"
            fullWidth
            onClick={() => setShowComposer(true)}
          >
            {strings.typeInsteadBtn}
          </Button>
        </section>
      ) : !isRetakeState ? (
        <section
          aria-label="Voice and photo controls"
          className="pt-4 grid grid-cols-[1fr_auto_1fr] items-start gap-4"
        >
          <Link
            href={photoHref}
            className="justify-self-end mt-2 flex flex-col items-center gap-1.5 group"
          >
            <span className="w-12 h-12 rounded border border-neutral-line-strong bg-neutral-canvas group-hover:border-neutral-ink group-hover:bg-neutral-surface flex items-center justify-center text-neutral-ink transition-colors">
              <Camera size={22} strokeWidth={1.75} aria-hidden="true" />
            </span>
            <span className="text-[13px] font-medium text-neutral-muted leading-snug">
              {strings.photoLabel}
            </span>
          </Link>

          <div className="flex flex-col items-center gap-1.5">
            <button
              type="button"
              aria-pressed={false}
              disabled={phase === "sending"}
              onClick={() => void handleMicToggle()}
              className="w-20 h-20 rounded-full bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body flex flex-col items-center justify-center gap-1 transition-colors disabled:opacity-50"
            >
              <Mic size={28} strokeWidth={1.75} aria-hidden="true" />
              <span className="visually-hidden">{strings.speakLabel}</span>
            </button>
            <span className="text-sm text-neutral-muted text-center">
              {!online ? strings.speakMoreHint : strings.holdOrTap}
            </span>
          </div>

          <button
            type="button"
            aria-expanded={showComposer}
            onClick={() => setShowComposer((prev) => !prev)}
            className="justify-self-start mt-2 flex flex-col items-center gap-1.5 group"
          >
            <span className="w-12 h-12 rounded border border-neutral-line-strong bg-neutral-canvas group-hover:border-neutral-ink group-hover:bg-neutral-surface flex items-center justify-center text-neutral-ink transition-colors">
              <Pencil size={22} strokeWidth={1.75} aria-hidden="true" />
            </span>
            <span className="text-[13px] font-medium text-neutral-muted leading-snug">
              {strings.typeLabel}
            </span>
          </button>
        </section>
      ) : null}
    </div>
  );
}
