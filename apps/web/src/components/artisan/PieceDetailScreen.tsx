"use client";

import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, BadgeCheck, Camera, QrCode } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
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
  const [photoUrls, setPhotoUrls] = useState<Record<string, string>>({});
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

      const urlEntries: Record<string, string> = {};
      await Promise.all(
        loadedPiece.photos.map(async (photo) => {
          if (photo.url) {
            urlEntries[photo.key] = photo.url;
            return;
          }
          try {
            const signed = await getPhotoSignedUrl(loadedPiece.id, photo.key);
            urlEntries[photo.key] = signed.url;
          } catch {
            // Skip signed URL on transient failure.
          }
        })
      );
      setPhotoUrls(urlEntries);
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

  const craftAttr =
    typeof piece.attributes.craft === "string"
      ? piece.attributes.craft
      : artisan?.craft ?? null;

  return (
    <div lang={htmlLang} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <LinkButton href="/pieces" variant="secondary">
          <ArrowLeft size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>{strings.backToPieces}</span>
        </LinkButton>
        <div className="flex items-center gap-2">
          <LinkButton href={`/talk/photos?piece=${encodeURIComponent(piece.id)}`} variant="secondary">
            <Camera size={18} strokeWidth={1.75} aria-hidden="true" />
            <span>{strings.photoLabel}</span>
          </LinkButton>
          <LinkButton href={`/talk?piece=${encodeURIComponent(piece.id)}`} variant="primary">
            <span>{strings.speakLabel}</span>
          </LinkButton>
        </div>
      </div>

      <header className="space-y-3 border border-neutral-line rounded p-5 bg-neutral-canvas">
        <div className="flex flex-wrap items-center justify-between gap-2">
          {craftAttr ? <CraftTag label={craftAttr} thread="lac" /> : <span />}
          <StatusPill
            status={pendingProposal ? "waiting" : piece.truth_lock_passed ? "haan" : "waiting"}
            label={pendingProposal ? strings.waitingAnswer : piece.stage}
            lang={htmlLang}
          />
        </div>
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          {piece.title ?? strings.untitledPiece}
        </h1>
        <p className="text-sm text-neutral-muted font-mono">{piece.id}</p>

        <dl className="grid grid-cols-2 gap-3 pt-2 border-t border-neutral-line tabular-nums">
          <div>
            <dt className="text-[13px] text-neutral-muted">{strings.costFloor}</dt>
            <dd className="text-xl font-semibold text-neutral-ink">
              {formatOptionalRupees(piece.cost_floor_inr)}
            </dd>
          </div>
          <div>
            <dt className="text-[13px] text-neutral-muted">{strings.priceLabel}</dt>
            <dd className="text-xl font-semibold text-neutral-ink">
              {formatOptionalRupees(piece.price_inr)}
            </dd>
          </div>
        </dl>

        <div className="pt-2 border-t border-neutral-line text-sm text-neutral-muted tabular-nums">
          <span>{strings.marketBand}: </span>
          {piece.market_band ? (
            <span className="font-medium text-neutral-ink">
              {formatOptionalRupees(piece.market_band.min)} –{" "}
              {formatOptionalRupees(piece.market_band.p90)} ({piece.market_band.n})
            </span>
          ) : (
            <span>{strings.noBandAvailable}</span>
          )}
        </div>
      </header>

      {piece.photos.length > 0 ? (
        <section aria-label={strings.photosLabel} className="space-y-2">
          <h2 className="text-sm font-medium text-neutral-muted">{strings.photosLabel}</h2>
          <ul className="grid grid-cols-3 gap-2">
            {piece.photos.map((photo, index) => {
              const url = photoUrls[photo.key];
              return (
                <li
                  key={photo.key}
                  className="aspect-square rounded border border-neutral-line bg-neutral-surface overflow-hidden flex items-center justify-center"
                >
                  {url ? (
                    <img
                      src={url}
                      alt={`${piece.title ?? strings.untitledPiece} ${index + 1}`}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <span className="text-xs text-neutral-muted font-mono">#{index + 1}</span>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}

      <section aria-label={strings.onlyWhatsTrue} className="border border-neutral-line rounded p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-xl font-semibold text-neutral-ink">{strings.onlyWhatsTrue}</h2>
          <StatusPill
            status={piece.truth_lock_passed ? "haan" : "waiting"}
            label={piece.truth_lock_passed ? strings.truthLockVerified : strings.truthLockIncomplete}
            lang={htmlLang}
          />
        </div>

        {piece.claims.length === 0 ? (
          <p className="text-base text-neutral-muted">{strings.noClaimsYet}</p>
        ) : (
          <ul className="space-y-2.5 text-base">
            {piece.claims.map((claim) => (
              <li key={`${claim.attribute}-${claim.value}`} className="flex items-start gap-2">
                <BadgeCheck
                  size={20}
                  strokeWidth={1.75}
                  className="shrink-0 mt-0.5 text-status-haan"
                  aria-hidden="true"
                />
                <span>
                  <strong className="font-medium text-neutral-ink">{claim.attribute}:</strong>{" "}
                  {claim.value}
                  {claim.evidence.length > 0 ? (
                    <span className="text-sm text-neutral-muted"> ({claim.evidence.join(", ")})</span>
                  ) : null}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {piece.story_native || piece.story_en ? (
        <section className="border border-neutral-line rounded p-5 space-y-2">
          {piece.story_native ? (
            <p className="text-lg text-neutral-ink">{piece.story_native}</p>
          ) : null}
          {piece.story_en && piece.story_en !== piece.story_native ? (
            <p lang="en" className="text-sm text-neutral-muted">
              {piece.story_en}
            </p>
          ) : null}
        </section>
      ) : (
        <section className="border border-neutral-line rounded p-4 bg-neutral-surface">
          <p className="text-base text-neutral-muted">{strings.noStoryYet}</p>
        </section>
      )}

      {pendingProposal ? (
        <ProposalCard
          title={formatProposalTitle(pendingProposal, strings)}
          spokenSummary={pendingProposal.spoken_summary}
          evidence={buildProposalEvidence(pendingProposal, piece, strings)}
          lang={htmlLang}
          status="waiting"
          statusLabel={strings.waitingAnswer}
          promptText={strings.haanYaNa}
          labels={{ haan: strings.haan, na: strings.na }}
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

      {piece.stage === "PUBLISHED" || piece.stage === "SOLD" ? (
        <LinkButton href={`/story/${encodeURIComponent(piece.id)}`} variant="secondary" fullWidth>
          <QrCode size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>{strings.previewStoryCard}</span>
        </LinkButton>
      ) : null}
    </div>
  );
}
