"use client";

import { useCallback, useEffect, useState } from "react";
import { CircleAlert, Image as ImageIcon } from "lucide-react";
import { Button } from "@/components/Button";
import { HaanNaButtons } from "@/components/HaanNaButtons";
import { ArtisanSubpageHeader } from "@/components/artisan/ArtisanSubpageHeader";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import {
  advanceOrder,
  ApiError,
  createIdempotencyKey,
  getPendingProposal,
  getPhotoSignedUrl,
  getPiece,
  listOrders,
  postButtonDecision,
  requestOrderAcceptance,
  type Order,
  type Proposal,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";

export function OrderDetailScreen({ orderId }: { orderId: string }) {
  const { artisan, strings, htmlLang, refreshPendingOrdersCount } = useArtisanSession();
  const [order, setOrder] = useState<Order | null>(null);
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [pendingProposal, setPendingProposal] = useState<Proposal | null>(null);
  const [loading, setLoading] = useState(true);
  const [unavailable, setUnavailable] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const fetchOrder = useCallback(async () => {
    try {
      const [ordersPage, pending] = await Promise.all([
        listOrders(),
        getPendingProposal().catch(() => null),
      ]);
      const found = ordersPage.items.find((o) => o.id === orderId) ?? null;
      setOrder(found);
      setPendingProposal(pending);
      setUnavailable(false);
      setErrorMsg(null);

      if (found?.piece_id) {
        const piece = await getPiece(found.piece_id).catch(() => null);
        const firstPhoto = piece?.photos?.[0];
        if (piece && firstPhoto) {
          if (firstPhoto.url) {
            setPhotoUrl(firstPhoto.url);
          } else {
            const signed = await getPhotoSignedUrl(piece.id, firstPhoto.key).catch(() => null);
            if (signed) setPhotoUrl(signed.url);
          }
        }
      }
    } catch (err) {
      if (err instanceof ApiError && err.isUnavailable) {
        setUnavailable(true);
      } else if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setLoading(false);
    }
  }, [orderId, strings.errorGeneric]);

  const loadOrder = useCallback(async () => {
    setLoading(true);
    setUnavailable(false);
    setErrorMsg(null);
    await fetchOrder();
  }, [fetchOrder]);

  useEffect(() => {
    if (!artisan) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchOrder();
    });
    return () => {
      active = false;
    };
  }, [artisan, fetchOrder]);

  async function handleRequestAcceptance() {
    if (!order || submitting) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const proposal = await requestOrderAcceptance(order.id, createIdempotencyKey());
      setPendingProposal(proposal);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleProposalDecision(decision: "HAAN" | "NA") {
    if (!pendingProposal || submitting) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      await postButtonDecision({
        proposalId: pendingProposal.id,
        decision,
        idempotencyKey: createIdempotencyKey(),
      });
      await loadOrder();
      void refreshPendingOrdersCount();
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleAdvance(to: "DISPATCHED" | "DELIVERED") {
    if (!order || submitting) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      await advanceOrder(order.id, to, createIdempotencyKey());
      await loadOrder();
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setSubmitting(false);
    }
  }

  const matchingAcceptProposal =
    order &&
    order.status === "PENDING" &&
    pendingProposal?.kind === "order_accept" &&
    Boolean(pendingProposal.spoken_summary) &&
                (pendingProposal.payload.order_id
                  ? pendingProposal.payload.order_id === order.id
                  : pendingProposal.piece_id === order.piece_id)
      ? pendingProposal
      : null;

  return (
    <div lang={htmlLang}>
      <ArtisanSubpageHeader
        backHref="/sales"
        backLabel={strings.back}
        title={strings.orderTitle}
      />

      {loading ? (
        <div className="py-10 text-center text-base text-neutral-muted" role="status">
          {strings.loading}
        </div>
      ) : unavailable ? (
        <div className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-3">
          <p className="text-base font-medium text-neutral-ink">{strings.ordersUnavailable}</p>
          <Button variant="secondary" onClick={() => void loadOrder()}>
            {strings.retry}
          </Button>
        </div>
      ) : errorMsg && !order ? (
        <div className="border border-status-na/30 rounded bg-status-na-tint p-5 space-y-3 text-status-na">
          <p className="text-base font-medium">{errorMsg}</p>
          <Button variant="secondary" onClick={() => void loadOrder()}>
            {strings.retry}
          </Button>
        </div>
      ) : !order ? (
        <div className="border border-neutral-line rounded bg-neutral-surface p-5">
          <p className="text-base font-medium text-neutral-ink">{strings.orderNotFound}</p>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="aspect-[16/10] w-full rounded border border-neutral-line bg-neutral-surface overflow-hidden flex flex-col items-center justify-center gap-1.5 text-neutral-muted">
            {photoUrl ? (
              <img
                src={photoUrl}
                alt={order.piece_title ?? strings.orderTitle}
                className="w-full h-full object-cover"
              />
            ) : (
              <>
                <ImageIcon size={32} strokeWidth={1.5} aria-hidden="true" />
                <span className="text-sm">{strings.yourPhotoLabel}</span>
              </>
            )}
          </div>

          <h2 className="text-[24px] font-semibold text-neutral-ink leading-tight tabular-nums">
            {order.piece_title ?? order.piece_id} · {formatOptionalRupees(order.amount_inr)}
          </h2>

          <dl className="divide-y divide-neutral-line border-y border-neutral-line">
            <div className="flex items-baseline justify-between gap-4 py-3.5">
              <dt className="text-base text-neutral-muted">{strings.buyerLabel}</dt>
              <dd className="text-base font-medium text-neutral-ink text-right">{order.buyer}</dd>
            </div>
            <div className="flex items-baseline justify-between gap-4 py-3.5">
              <dt className="text-base text-neutral-muted">{strings.statusLabel}</dt>
              <dd className="text-base font-medium text-neutral-ink text-right">{order.status}</dd>
            </div>
            <div className="flex items-baseline justify-between gap-4 py-3.5">
              <dt className="text-base text-neutral-muted">{strings.paymentLabel}</dt>
              <dd className="text-base font-medium text-neutral-ink text-right">{order.channel}</dd>
            </div>
          </dl>

          {errorMsg ? (
            <div
              role="alert"
              className="flex items-start gap-2 p-3 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
            >
              <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
              <span>{errorMsg}</span>
            </div>
          ) : null}

          {matchingAcceptProposal ? (
            <div className="space-y-3">
              <p className="text-lg font-medium text-neutral-ink">
                {matchingAcceptProposal.spoken_summary}
              </p>
              <HaanNaButtons
                lang={htmlLang}
                disabled={submitting}
                onHaan={() => void handleProposalDecision("HAAN")}
                onNa={() => void handleProposalDecision("NA")}
                labels={{
                  haan: strings.haan,
                  na: strings.na,
                  haanSub: strings.haanSub,
                  naSub: strings.naSub,
                }}
                className="!grid-cols-1"
              />
            </div>
          ) : order.status === "PENDING" ? (
            <Button
              variant="primary"
              fullWidth
              disabled={submitting}
              onClick={() => void handleRequestAcceptance()}
              className="min-h-[56px]"
            >
              {strings.acceptOrder}
            </Button>
          ) : order.status === "ACCEPTED" ? (
            <Button
              variant="primary"
              fullWidth
              disabled={submitting}
              onClick={() => void handleAdvance("DISPATCHED")}
              className="min-h-[56px]"
            >
              {strings.markDispatched}
            </Button>
          ) : order.status === "DISPATCHED" ? (
            <Button
              variant="primary"
              fullWidth
              disabled={submitting}
              onClick={() => void handleAdvance("DELIVERED")}
              className="min-h-[56px]"
            >
              {strings.markDelivered}
            </Button>
          ) : null}
        </div>
      )}
    </div>
  );
}
