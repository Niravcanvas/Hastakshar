"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { BadgeCheck, ChevronLeft, CircleAlert, Clock, Lock, Volume2 } from "lucide-react";
import { Button } from "@/components/Button";
import { HaanNaButtons } from "@/components/HaanNaButtons";
import { StatusPill } from "@/components/StatusPill";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import {
  ApiError,
  createIdempotencyKey,
  getPendingProposal,
  getPiece,
  getProposal,
  postButtonDecision,
  type Piece,
  type Proposal,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import { playReplyAudio } from "@/lib/media/playback";
import { enqueueTurn } from "@/lib/offline/turnQueue";
import { formatProposalTitle } from "@/lib/proposalDisplay";

export function ProposalScreen() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const proposalIdParam = searchParams.get("id");
  const { artisan, strings, htmlLang } = useArtisanSession();

  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [piece, setPiece] = useState<Piece | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [unavailable, setUnavailable] = useState(false);
  const stopAudioRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    return () => {
      stopAudioRef.current?.();
    };
  }, []);

  useEffect(() => {
    if (!artisan) return;
    let cancelled = false;

    const load = async () => {
      try {
        const loaded = proposalIdParam
          ? await getProposal(proposalIdParam)
          : await getPendingProposal();
        if (cancelled) return;
        setProposal(loaded);
        setUnavailable(false);
        setErrorMsg(null);
        if (loaded?.piece_id) {
          const loadedPiece = await getPiece(loaded.piece_id).catch(() => null);
          if (!cancelled) setPiece(loadedPiece);
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 404) {
          setProposal(null);
        } else if (err instanceof ApiError && err.isUnavailable) {
          setUnavailable(true);
        } else if (err instanceof ApiError) {
          setErrorMsg(err.message);
        } else {
          setErrorMsg(strings.errorGeneric);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void load();
    return () => {
      cancelled = true;
    };
  }, [artisan, proposalIdParam, strings.errorGeneric]);

  function togglePlay() {
    if (!proposal) return;
    if (isPlaying) {
      stopAudioRef.current?.();
      stopAudioRef.current = null;
      setIsPlaying(false);
      return;
    }
    stopAudioRef.current = playReplyAudio({
      textNative: proposal.spoken_summary,
      lang: artisan?.locale ?? "en-IN",
      degraded: ["tts_fallback"],
      onStart: () => setIsPlaying(true),
      onEnd: () => setIsPlaying(false),
      onError: () => setIsPlaying(false),
    });
  }

  async function handleDecision(decision: "HAAN" | "NA") {
    if (!proposal || submitting) return;
    setErrorMsg(null);
    setSubmitting(true);
    stopAudioRef.current?.();
    setIsPlaying(false);

    const idempotencyKey = createIdempotencyKey();
    try {
      if (typeof navigator !== "undefined" && navigator.onLine === false) {
        await enqueueTurn({
          kind: "button",
          proposalId: proposal.id,
          decision,
          idempotencyKey,
        });
        router.push("/talk");
        return;
      }

      await postButtonDecision({
        proposalId: proposal.id,
        decision,
        idempotencyKey,
      });
      router.push(piece ? `/talk?piece=${encodeURIComponent(piece.id)}` : "/talk");
    } catch (err) {
      if (err instanceof ApiError && err.isNetworkError) {
        await enqueueTurn({
          kind: "button",
          proposalId: proposal.id,
          decision,
          idempotencyKey,
        });
        router.push("/talk");
        return;
      }
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setSubmitting(false);
    }
  }

  const payload = proposal?.payload ?? {};
  const rawPrimaryPrice = payload.price_inr ?? payload.unit_price_inr ?? piece?.price_inr;
  const primaryPrice =
    typeof rawPrimaryPrice === "string" || typeof rawPrimaryPrice === "number"
      ? rawPrimaryPrice
      : null;
  const rawCostFloor = payload.cost_floor_inr ?? piece?.cost_floor_inr;
  const costFloor =
    typeof rawCostFloor === "string" || typeof rawCostFloor === "number"
      ? rawCostFloor
      : null;
  const band = piece?.market_band ?? null;
  const isPending = proposal?.status === "pending";

  return (
    <div lang={htmlLang} className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        {strings.skipToContent}
      </a>

      <header className="sticky top-0 z-20 bg-neutral-canvas border-b border-neutral-line pt-safe">
        <div className="w-full max-w-md mx-auto px-4 min-h-[60px] flex items-center justify-between gap-2">
          <Link
            href="/talk"
            className="inline-flex items-center gap-1 min-h-[48px] px-2 -ml-2 rounded text-base font-medium text-neutral-ink hover:bg-neutral-surface transition-colors"
          >
            <ChevronLeft size={22} strokeWidth={1.75} aria-hidden="true" />
            <span>{strings.back}</span>
          </Link>

          {proposal ? (
            <StatusPill
              status={
                proposal.status === "approved"
                  ? "haan"
                  : proposal.status === "rejected"
                    ? "na"
                    : "waiting"
              }
              label={
                proposal.status === "pending"
                  ? strings.waitingAnswer
                  : proposal.status === "approved"
                    ? strings.haan
                    : proposal.status === "rejected"
                      ? strings.na
                      : proposal.status
              }
              lang={htmlLang}
            />
          ) : (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
              <Clock size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>{strings.waitingAnswer}</span>
            </span>
          )}
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 w-full max-w-md mx-auto px-4 py-6 pb-safe flex flex-col justify-between gap-6 text-lg outline-none"
      >
        {loading ? (
          <div className="py-12 text-center text-base text-neutral-muted" role="status">
            {strings.loading}
          </div>
        ) : unavailable ? (
          <div className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-3">
            <p className="text-base font-medium text-neutral-ink">{strings.notAvailableYet}</p>
            <Link href="/talk" className="text-sm font-medium text-thread-indigo-ink hover:underline">
              {strings.back}
            </Link>
          </div>
        ) : errorMsg && !proposal ? (
          <div className="border border-status-na/30 rounded bg-status-na-tint p-5 space-y-3 text-status-na">
            <p className="text-base font-medium">{errorMsg}</p>
            <Link href="/talk" className="text-sm font-medium underline">
              {strings.back}
            </Link>
          </div>
        ) : !proposal ? (
          <div className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-3">
            <p className="text-base font-medium text-neutral-ink">{strings.noPendingProposal}</p>
            <Link href="/talk" className="inline-flex items-center min-h-[44px] text-sm font-medium text-thread-indigo-ink hover:underline">
              {strings.back}
            </Link>
          </div>
        ) : (
          <>
            <div className="space-y-6">
              <section aria-label="Proposal summary" className="space-y-2">
                <p className="text-sm font-medium text-neutral-muted">
                  {formatProposalTitle(proposal, strings)}
                </p>
                <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
                  {piece?.title ?? strings.untitledPiece}
                </h1>
              </section>

              <div className="space-y-5">
                {primaryPrice !== null ? (
                  <p className="text-[56px] font-semibold text-neutral-ink leading-none tracking-tight tabular-nums">
                    {formatOptionalRupees(primaryPrice)}
                  </p>
                ) : null}

                <div className="bg-neutral-surface border border-neutral-line rounded p-4 text-lg text-neutral-ink">
                  {proposal.spoken_summary}
                </div>

                {costFloor !== null || band !== null ? (
                  <dl className="border-y border-neutral-line divide-y divide-neutral-line">
                    {costFloor !== null ? (
                      <div className="flex items-baseline justify-between gap-4 py-3.5">
                        <dt className="text-lg text-neutral-body">{strings.costFloor}</dt>
                        <dd className="text-lg font-semibold text-neutral-ink tabular-nums shrink-0">
                          {formatOptionalRupees(costFloor)}
                        </dd>
                      </div>
                    ) : null}

                    {band ? (
                      <div className="flex items-baseline justify-between gap-4 py-3.5">
                        <dt className="text-lg text-neutral-body">{strings.marketBand}</dt>
                        <dd className="text-lg font-semibold text-neutral-ink tabular-nums shrink-0">
                          {formatOptionalRupees(band.min)} – {formatOptionalRupees(band.p90)}
                        </dd>
                      </div>
                    ) : null}
                  </dl>
                ) : null}

                {piece && piece.claims.length > 0 ? (
                  <ul className="space-y-2" aria-label={strings.onlyWhatsTrue}>
                    {piece.claims.map((claim) => (
                      <li
                        key={`${claim.attribute}-${claim.value}`}
                        className="flex items-center gap-2 text-status-haan text-base font-medium"
                      >
                        <BadgeCheck size={18} strokeWidth={1.75} className="shrink-0" aria-hidden="true" />
                        <span>
                          {claim.attribute}: {claim.value}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : null}

                <Button
                  variant="secondary"
                  fullWidth
                  aria-pressed={isPlaying}
                  onClick={togglePlay}
                >
                  <Volume2 size={20} strokeWidth={1.75} aria-hidden="true" />
                  <span>{isPlaying ? strings.playingAudio : strings.listenAgain}</span>
                </Button>

                {errorMsg ? (
                  <div
                    role="alert"
                    className="flex items-start gap-2 p-3 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
                  >
                    <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
                    <span>{errorMsg}</span>
                  </div>
                ) : null}
              </div>
            </div>

            <section
              aria-label="Approval decision"
              className="pt-4 border-t border-neutral-line space-y-3"
            >
              {isPending ? (
                <HaanNaButtons
                  lang={htmlLang}
                  disabled={submitting}
                  onHaan={() => void handleDecision("HAAN")}
                  onNa={() => void handleDecision("NA")}
                  labels={{
                    haan: strings.haan,
                    na: strings.na,
                  }}
                />
              ) : null}

              <p className="flex items-start gap-2 text-[13px] text-neutral-muted">
                <Lock size={16} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
                <span>
                  <span className="font-mono text-neutral-body">
                    #{proposal.payload_hash.slice(0, 8)}
                  </span>{" "}
                  · {strings.termsLocked}
                </span>
              </p>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
