"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  BadgeCheck,
  Check,
  ChevronLeft,
  CircleAlert,
  Clock,
  Image as ImageIcon,
  Lock,
} from "lucide-react";
import { StoryQr } from "@/components/StoryQr";
import { BrandMark } from "@/components/BrandMark";
import { LinkButton } from "@/components/Button";
import { HaanNaButtons } from "@/components/HaanNaButtons";
import { StatusPill } from "@/components/StatusPill";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import {
  ApiError,
  createIdempotencyKey,
  getPendingProposal,
  getPhotoSignedUrl,
  getPiece,
  getProposal,
  postButtonDecision,
  type Piece,
  type Proposal,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import { enqueueTurn } from "@/lib/offline/turnQueue";
import { formatProposalTitle } from "@/lib/proposalDisplay";

function asText(val: unknown): string | null {
  if (typeof val === "string" && val.trim()) return val;
  if (typeof val === "number") return String(val);
  return null;
}

export function ProposalScreen() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const proposalIdParam = searchParams.get("id");
  const { artisan, strings, htmlLang } = useArtisanSession();

  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [piece, setPiece] = useState<Piece | null>(null);
  const [piecePhotoUrl, setPiecePhotoUrl] = useState<string | null>(null);
  const [publishedPieceId, setPublishedPieceId] = useState<string | null>(null);
  const [shareNote, setShareNote] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [unavailable, setUnavailable] = useState(false);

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
          if (cancelled) return;
          setPiece(loadedPiece);
          const firstPhoto = loadedPiece?.photos?.[0];
          if (loadedPiece && firstPhoto) {
            if (firstPhoto.url) {
              setPiecePhotoUrl(firstPhoto.url);
            } else {
              const signed = await getPhotoSignedUrl(loadedPiece.id, firstPhoto.key).catch(() => null);
              if (!cancelled && signed) setPiecePhotoUrl(signed.url);
            }
          }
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

  async function handleDecision(decision: "HAAN" | "NA") {
    if (!proposal || submitting) return;
    setErrorMsg(null);
    setSubmitting(true);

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

      const res = await postButtonDecision({
        proposalId: proposal.id,
        decision,
        idempotencyKey,
      });

      if (decision === "HAAN" && proposal.kind === "publish") {
        const targetPieceId = res.piece?.id ?? piece?.id ?? proposal.piece_id;
        if (targetPieceId) {
          setPublishedPieceId(targetPieceId);
          return;
        }
      }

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

  async function handleShareCard() {
    if (!publishedPieceId || typeof window === "undefined") return;
    const storyUrl = `${window.location.origin}/story/${encodeURIComponent(publishedPieceId)}`;
    try {
      if (navigator.share) {
        await navigator.share({
          title: piece?.title ?? "hastakshar",
          url: storyUrl,
        });
        return;
      }
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(storyUrl);
        setShareNote(strings.cardLinkCopied);
      }
    } catch {
      // Ignore cancelled share sheets.
    }
  }

  // A13: Published confirmation with QR story card
  if (publishedPieceId) {
    return (
      <div lang={htmlLang} className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
        <header className="w-full max-w-md sm:max-w-lg mx-auto px-4 pt-4 pt-safe flex items-center gap-2">
          <BrandMark size={22} />
          <span className="text-neutral-ink font-semibold text-lg tracking-tight">hastakshar</span>
        </header>

        <main className="flex-1 w-full max-w-md sm:max-w-lg mx-auto px-4 py-8 pb-safe flex flex-col justify-center items-center text-center gap-6">
          <Check size={44} strokeWidth={2} className="text-status-haan" aria-hidden="true" />

          <div className="space-y-2">
            <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
              {strings.publishedTitle}
            </h1>
            <p className="text-base text-neutral-body">{strings.publishedSubtitle}</p>
          </div>

          <Link
            href={`/story/${encodeURIComponent(publishedPieceId)}`}
            className="w-48 h-48 rounded border border-neutral-line bg-neutral-surface flex items-center justify-center hover:border-neutral-line-strong transition-colors"
            aria-label={strings.previewStoryCard}
          >
            <StoryQr
              pieceId={publishedPieceId}
              label={strings.previewStoryCard}
              className="w-40 h-40"
            />
          </Link>

          {shareNote ? (
            <p role="status" className="text-sm font-medium text-status-haan">
              {shareNote}
            </p>
          ) : null}

          <div className="w-full space-y-3 pt-2">
            <button
              type="button"
              onClick={() => void handleShareCard()}
              className="w-full min-h-[56px] px-5 py-3 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body text-lg font-medium transition-colors"
            >
              {strings.sendCardBtn}
            </button>
            <LinkButton href="/talk" variant="secondary" fullWidth className="min-h-[52px]">
              {strings.homeBtn}
            </LinkButton>
          </div>
        </main>
      </div>
    );
  }

  const payload = proposal?.payload ?? {};
  const rawPrimaryPrice = payload.price_inr ?? payload.unit_price_inr ?? piece?.price_inr;
  const primaryPrice =
    typeof rawPrimaryPrice === "string" || typeof rawPrimaryPrice === "number"
      ? rawPrimaryPrice
      : null;
  const rawCostFloor = payload.cost_floor_inr ?? payload.bulk_floor_inr ?? piece?.cost_floor_inr;
  const costFloor =
    typeof rawCostFloor === "string" || typeof rawCostFloor === "number"
      ? rawCostFloor
      : null;
  const band = piece?.market_band ?? null;
  const isPending = proposal?.status === "pending";
  const isPublishKind = proposal?.kind === "publish";
  const isCounterOfferKind = proposal?.kind === "counter_offer";

  const qtyText = asText(payload.qty);
  const daysText = asText(payload.days ?? payload.requested_days);
  const offeredQty = asText(payload.offered_qty ?? payload.requested_qty ?? payload.qty);
  const offeredPrice = asText(payload.offered_unit_price_inr ?? payload.offered_price_inr);
  const offeredDays = asText(payload.requested_days);
  const capacitySummary = asText(payload.capacity_summary ?? payload.can_make_summary);

  return (
    <div lang={htmlLang} className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
      <a href="#main-content" className="skip-link visually-hidden">
        {strings.skipToContent}
      </a>

      <header className="sticky top-0 z-20 bg-neutral-canvas border-b border-neutral-line pt-safe">
        <div className="w-full max-w-md sm:max-w-lg mx-auto px-4 min-h-[56px] flex items-center justify-between gap-2">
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
            <span className="inline-flex items-center gap-1.5 text-[13px] text-neutral-muted">
              <Clock size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>{strings.waitingAnswer}</span>
            </span>
          )}
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 w-full max-w-md sm:max-w-lg mx-auto px-4 py-6 pb-safe flex flex-col justify-between gap-6 text-lg outline-none"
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
            <Link href="/talk" className="inline-flex items-center min-h-[48px] text-sm font-medium text-thread-indigo-ink hover:underline">
              {strings.back}
            </Link>
          </div>
        ) : isPublishKind ? (
          /* A12: Publish proposal */
          <>
            <div className="space-y-5">
              <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
                {strings.publishQuestionTitle}
              </h1>

              <div className="border border-neutral-line rounded bg-neutral-canvas p-4 space-y-4">
                <div className="aspect-[16/10] w-full rounded border border-neutral-line bg-neutral-surface overflow-hidden flex flex-col items-center justify-center gap-1.5 text-neutral-muted">
                  {piecePhotoUrl ? (
                    <img
                      src={piecePhotoUrl}
                      alt={piece?.title ?? strings.untitledPiece}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <>
                      <ImageIcon size={28} strokeWidth={1.5} aria-hidden="true" />
                      <span className="text-sm">{strings.yourPhotoLabel}</span>
                    </>
                  )}
                </div>

                <dl className="divide-y divide-neutral-line">
                  <div className="flex items-baseline justify-between gap-4 py-3">
                    <dt className="text-base text-neutral-muted">{strings.pieceLabel}</dt>
                    <dd className="text-base font-medium text-neutral-ink text-right">
                      {piece?.title ?? strings.untitledPiece}
                    </dd>
                  </div>
                  {primaryPrice !== null ? (
                    <div className="flex items-baseline justify-between gap-4 py-3">
                      <dt className="text-base text-neutral-muted">{strings.priceLabel}</dt>
                      <dd className="text-base font-semibold text-neutral-ink tabular-nums">
                        {formatOptionalRupees(primaryPrice)}
                      </dd>
                    </div>
                  ) : null}
                </dl>

                {proposal.spoken_summary ? (
                  <p className="text-base text-neutral-body pt-1 border-t border-neutral-line">
                    {proposal.spoken_summary}
                  </p>
                ) : null}
              </div>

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

            <section aria-label="Approval decision" className="space-y-3">
              {isPending ? (
                <HaanNaButtons
                  lang={htmlLang}
                  disabled={submitting}
                  onHaan={() => void handleDecision("HAAN")}
                  onNa={() => void handleDecision("NA")}
                  labels={{
                    haan: strings.haan,
                    na: strings.na,
                    haanSub: strings.haanSub,
                    naSub: strings.naSub,
                  }}
                  className="!grid-cols-1"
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
        ) : isCounterOfferKind ? (
          /* A14: Bulk counter-offer proposal */
          <>
            <div className="space-y-5">
              <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
                {strings.bulkOrderTitle}
              </h1>

              <div className="border border-neutral-line rounded bg-neutral-canvas p-4 space-y-4">
                <dl className="divide-y divide-neutral-line">
                  {offeredQty || offeredPrice || offeredDays ? (
                    <div className="flex items-baseline justify-between gap-4 py-3">
                      <dt className="text-base text-neutral-muted">{strings.theyAskedLabel}</dt>
                      <dd className="text-base font-medium text-neutral-ink text-right tabular-nums">
                        {[
                          offeredQty,
                          offeredPrice ? formatOptionalRupees(offeredPrice) : null,
                          offeredDays ? `${offeredDays} ${strings.deadlineLabel}` : null,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </dd>
                    </div>
                  ) : null}

                  {capacitySummary ? (
                    <div className="flex items-baseline justify-between gap-4 py-3">
                      <dt className="text-base text-neutral-muted">{strings.loomCapacityLabel}</dt>
                      <dd className="text-base font-medium text-neutral-ink text-right">
                        {capacitySummary}
                      </dd>
                    </div>
                  ) : null}

                  {costFloor !== null ? (
                    <div className="flex items-baseline justify-between gap-4 py-3">
                      <dt className="text-base text-neutral-muted">{strings.bulkFloorLabel}</dt>
                      <dd className="text-base font-semibold text-neutral-ink tabular-nums">
                        {formatOptionalRupees(costFloor)}
                      </dd>
                    </div>
                  ) : null}

                  {qtyText || primaryPrice !== null || daysText ? (
                    <div className="flex items-baseline justify-between gap-4 py-3">
                      <dt className="text-base text-neutral-muted">{strings.suggestedReplyLabel}</dt>
                      <dd className="text-base font-semibold text-neutral-ink text-right tabular-nums">
                        {[
                          qtyText,
                          primaryPrice !== null ? formatOptionalRupees(primaryPrice) : null,
                          daysText ? `${daysText} ${strings.deadlineLabel}` : null,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </dd>
                    </div>
                  ) : null}
                </dl>

                {proposal.spoken_summary ? (
                  <p className="text-base text-neutral-body pt-2 border-t border-neutral-line">
                    {proposal.spoken_summary}
                  </p>
                ) : null}
              </div>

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

            <section aria-label="Approval decision" className="space-y-3">
              {isPending ? (
                <HaanNaButtons
                  lang={htmlLang}
                  disabled={submitting}
                  onHaan={() => void handleDecision("HAAN")}
                  onNa={() => void handleDecision("NA")}
                  labels={{
                    haan: strings.haan,
                    na: strings.na,
                    haanSub: strings.haanSub,
                    naSub: strings.naSub,
                  }}
                  className="!grid-cols-1"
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
        ) : (
          /* A4: Price / default proposal */
          <>
            <div className="space-y-6">
              <section aria-label="Proposal summary" className="flex items-center gap-3.5">
                <div className="w-14 h-14 rounded border border-neutral-line bg-neutral-surface shrink-0 overflow-hidden flex items-center justify-center text-neutral-muted">
                  {piecePhotoUrl ? (
                    <img
                      src={piecePhotoUrl}
                      alt={piece?.title ?? strings.untitledPiece}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <ImageIcon size={22} strokeWidth={1.75} aria-hidden="true" />
                  )}
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-medium text-neutral-muted">
                    {formatProposalTitle(proposal, strings)}
                  </p>
                  <h1 className="text-[24px] font-semibold text-neutral-ink leading-tight truncate">
                    {piece?.title ?? strings.untitledPiece}
                  </h1>
                  {qtyText ? (
                    <p className="text-sm text-neutral-muted tabular-nums">
                      {strings.qtyLabel}: {qtyText}
                    </p>
                  ) : null}
                </div>
              </section>

              <div className="space-y-5">
                {primaryPrice !== null ? (
                  <div className="space-y-1">
                    <p className="text-sm font-medium text-neutral-muted">
                      {strings.suggestedPrice}
                    </p>
                    <p className="text-[56px] font-semibold text-neutral-ink leading-none tracking-tight tabular-nums">
                      {formatOptionalRupees(primaryPrice)}
                    </p>
                  </div>
                ) : null}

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

                <div className="bg-neutral-surface border border-neutral-line rounded p-4 text-lg text-neutral-ink">
                  {proposal.spoken_summary}
                </div>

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
                    haanSub: strings.haanSub,
                    naSub: strings.naSub,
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
