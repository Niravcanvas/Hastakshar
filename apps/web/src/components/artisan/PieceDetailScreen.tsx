"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, ChevronRight, Image as ImageIcon, QrCode } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import { ProposalCard } from "@/components/ProposalCard";
import { StatusPill } from "@/components/StatusPill";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import {
  ApiError,
  createIdempotencyKey,
  getPendingProposal,
  getPhotoSignedUrl,
  getPiece,
  postButtonDecision,
  type Piece,
  type Proposal,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import { enqueueTurn } from "@/lib/offline/turnQueue";
import { buildProposalEvidence, formatProposalTitle } from "@/lib/proposalDisplay";

export function PieceDetailScreen({ pieceId }: { pieceId: string }) {
  const { artisan, strings, htmlLang } = useArtisanSession();
  const [piece, setPiece] = useState<Piece | null>(null);
  const [pendingProposal, setPendingProposal] = useState<Proposal | null>(null);
  const [heroPhotoUrl, setHeroPhotoUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submittingDecision, setSubmittingDecision] = useState(false);

  const fetchPiece = useCallback(async () => {
    try {
      const [loadedPiece, pending] = await Promise.all([
        getPiece(pieceId),
        getPendingProposal().catch(() => null),
      ]);
      setPiece(loadedPiece);
      setPendingProposal(pending?.piece_id === loadedPiece.id ? pending : null);
      setNotFound(false);
      setUnavailable(false);
      setErrorMsg(null);

      const firstPhoto = loadedPiece.photos[0];
      if (firstPhoto) {
        if (firstPhoto.url) {
          setHeroPhotoUrl(firstPhoto.url);
        } else {
          try {
            const signed = await getPhotoSignedUrl(loadedPiece.id, firstPhoto.key);
            setHeroPhotoUrl(signed.url);
          } catch {
            setHeroPhotoUrl(null);
          }
        }
      } else {
        setHeroPhotoUrl(null);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setNotFound(true);
      } else if (err instanceof ApiError && err.isUnavailable) {
        setUnavailable(true);
      } else if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setLoading(false);
    }
  }, [pieceId, strings.errorGeneric]);

  const loadPiece = useCallback(async () => {
    setLoading(true);
    setNotFound(false);
    setUnavailable(false);
    setErrorMsg(null);
    await fetchPiece();
  }, [fetchPiece]);

  useEffect(() => {
    if (!artisan) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchPiece();
    });
    return () => {
      active = false;
    };
  }, [artisan, fetchPiece]);

  async function handleProposalDecision(decision: "HAAN" | "NA") {
    if (!pendingProposal || submittingDecision) return;
    setSubmittingDecision(true);
    setErrorMsg(null);
    const idempotencyKey = createIdempotencyKey();

    try {
      if (typeof navigator !== "undefined" && navigator.onLine === false) {
        await enqueueTurn({
          kind: "button",
          proposalId: pendingProposal.id,
          decision,
          idempotencyKey,
        });
        setPendingProposal(null);
        return;
      }

      const res = await postButtonDecision({
        proposalId: pendingProposal.id,
        decision,
        idempotencyKey,
      });
      if (res.piece) {
        setPiece(res.piece);
      }
      setPendingProposal(res.proposal ?? null);
    } catch (err) {
      if (err instanceof ApiError && err.isNetworkError) {
        await enqueueTurn({
          kind: "button",
          proposalId: pendingProposal.id,
          decision,
          idempotencyKey,
        });
        setPendingProposal(null);
      } else if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setSubmittingDecision(false);
    }
  }

  if (loading) {
    return (
      <div lang={htmlLang} className="py-12 text-center text-base text-neutral-muted" role="status">
        {strings.loading}
      </div>
    );
  }

  if (notFound) {
    return (
      <div lang={htmlLang} className="space-y-4">
        <LinkButton href="/pieces" variant="secondary">
          <ArrowLeft size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>{strings.backToPieces}</span>
        </LinkButton>
        <div className="border border-neutral-line rounded bg-neutral-surface p-5">
          <p className="text-base font-medium text-neutral-ink">{strings.pieceNotFound}</p>
        </div>
      </div>
    );
  }

  if (unavailable || !piece) {
    return (
      <div lang={htmlLang} className="space-y-4">
        <LinkButton href="/pieces" variant="secondary">
          <ArrowLeft size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>{strings.backToPieces}</span>
        </LinkButton>
        <div className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-3">
          <p className="text-base font-medium text-neutral-ink">
            {unavailable ? strings.notAvailableYet : errorMsg ?? strings.errorGeneric}
          </p>
          <Button variant="secondary" onClick={() => void loadPiece()}>
            {strings.retry}
          </Button>
        </div>
      </div>
    );
  }

  const encodedId = encodeURIComponent(piece.id);
  const title = piece.title ?? strings.untitledPiece;
  const hasStory = Boolean(piece.story_native || piece.story_en);

  return (
    <div lang={htmlLang} className="space-y-5">
      <div className="aspect-[16/10] w-full rounded border border-neutral-line bg-neutral-surface overflow-hidden flex flex-col items-center justify-center gap-2 text-neutral-muted">
        {heroPhotoUrl ? (
          <img src={heroPhotoUrl} alt={title} className="w-full h-full object-cover" />
        ) : (
          <>
            <ImageIcon size={32} strokeWidth={1.5} aria-hidden="true" />
            <span className="text-sm">{strings.yourPhotoLabel}</span>
          </>
        )}
      </div>

      <header className="space-y-2">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">{title}</h1>
        <StatusPill
          status={pendingProposal ? "waiting" : piece.truth_lock_passed ? "haan" : "waiting"}
          label={pendingProposal ? strings.waitingAnswer : piece.stage}
          lang={htmlLang}
        />
      </header>

      <div className="divide-y divide-neutral-line border-t border-b border-neutral-line">
        <Link
          href={`/pieces/${encodedId}/photos`}
          className="flex items-center justify-between gap-3 py-3.5 min-h-[52px] hover:bg-neutral-surface -mx-4 px-4 transition-colors"
        >
          <span className="text-base text-neutral-muted">{strings.photosLabel}</span>
          <span className="inline-flex items-center gap-2 text-base font-medium text-neutral-ink tabular-nums">
            <span>{piece.photos.length}</span>
            <ChevronRight size={18} strokeWidth={1.75} className="text-neutral-muted" aria-hidden="true" />
          </span>
        </Link>

        <Link
          href={`/pieces/${encodedId}/story`}
          className="flex items-center justify-between gap-3 py-3.5 min-h-[52px] hover:bg-neutral-surface -mx-4 px-4 transition-colors"
        >
          <span className="text-base text-neutral-muted">{strings.storyLabel}</span>
          <span className="inline-flex items-center gap-2 text-base font-medium text-neutral-ink">
            <span>{hasStory ? strings.readyLabel : strings.notSetYet}</span>
            <ChevronRight size={18} strokeWidth={1.75} className="text-neutral-muted" aria-hidden="true" />
          </span>
        </Link>

        {piece.claims.map((claim) => (
          <div
            key={`${claim.attribute}-${claim.value}`}
            className="flex items-baseline justify-between gap-4 py-3.5"
          >
            <span className="text-base text-neutral-muted">{claim.attribute}</span>
            <span className="text-base font-medium text-neutral-ink text-right">
              {claim.value}
              {claim.evidence.length > 0 ? ` · ${claim.evidence[0]}` : ""}
            </span>
          </div>
        ))}

        <div className="flex items-baseline justify-between gap-4 py-3.5">
          <span className="text-base text-neutral-muted">{strings.costFloor}</span>
          <span className="text-base font-semibold text-neutral-ink tabular-nums">
            {formatOptionalRupees(piece.cost_floor_inr)}
          </span>
        </div>

        <div className="flex items-baseline justify-between gap-4 py-3.5">
          <span className="text-base text-neutral-muted">
            {piece.price_inr ? strings.priceLabel : strings.suggestedPrice}
          </span>
          <span className="text-base font-semibold text-neutral-ink tabular-nums">
            {formatOptionalRupees(piece.price_inr)}
          </span>
        </div>
      </div>

      {pendingProposal ? (
        <ProposalCard
          title={formatProposalTitle(pendingProposal, strings)}
          spokenSummary={pendingProposal.spoken_summary}
          evidence={buildProposalEvidence(pendingProposal, piece, strings)}
          lang={htmlLang}
          status="waiting"
          statusLabel={strings.waitingAnswer}
          promptText={strings.haanYaNa}
          labels={{
            haan: strings.haan,
            na: strings.na,
            haanSub: strings.haanSub,
            naSub: strings.naSub,
          }}
          onHaan={() => void handleProposalDecision("HAAN")}
          onNa={() => void handleProposalDecision("NA")}
          disabled={submittingDecision}
        />
      ) : null}

      {errorMsg ? (
        <p role="alert" className="text-sm font-medium text-status-na">
          {errorMsg}
        </p>
      ) : null}

      <div className="space-y-3 pt-1">
        <LinkButton href={`/talk?piece=${encodedId}`} variant="primary" fullWidth className="min-h-[56px]">
          {strings.talkAboutThisBtn}
        </LinkButton>

        {piece.stage === "PUBLISHED" || piece.stage === "SOLD" ? (
          <LinkButton href={`/story/${encodedId}`} variant="secondary" fullWidth>
            <QrCode size={20} strokeWidth={1.75} aria-hidden="true" />
            <span>{strings.previewStoryCard}</span>
          </LinkButton>
        ) : null}
      </div>
    </div>
  );
}
