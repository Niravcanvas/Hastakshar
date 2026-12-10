"use client";

import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import Link from "next/link";
import { Check, ChevronRight, CircleAlert, Handshake, ShoppingBag } from "lucide-react";
import { Button } from "@/components/Button";
import { HaanNaButtons } from "@/components/HaanNaButtons";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import {
  advanceOrder,
  ApiError,
  createIdempotencyKey,
  getPendingProposal,
  listInquiries,
  listOrders,
  postButtonDecision,
  requestOrderAcceptance,
  type Inquiry,
  type Order,
  type Proposal,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import { cn } from "@/lib/utils";

type SalesTabKey = "orders" | "inquiries";

type LoadState<T> =
  | { status: "loading" }
  | { status: "unavailable" }
  | { status: "error"; message: string }
  | { status: "ready"; items: T[] };

function stepIndexForOrder(status: string): number {
  switch (status) {
    case "ACCEPTED":
      return 1;
    case "DISPATCHED":
      return 2;
    case "DELIVERED":
      return 3;
    default:
      return 0;
  }
}

export function SalesScreen() {
  const { artisan, strings, htmlLang, refreshPendingOrdersCount } = useArtisanSession();
  const [activeTab, setActiveTab] = useState<SalesTabKey>("orders");
  const [ordersState, setOrdersState] = useState<LoadState<Order>>({ status: "loading" });
  const [inquiriesState, setInquiriesState] = useState<LoadState<Inquiry>>({ status: "loading" });
  const [pendingProposal, setPendingProposal] = useState<Proposal | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const ordersTabRef = useRef<HTMLButtonElement>(null);
  const inquiriesTabRef = useRef<HTMLButtonElement>(null);

  const fetchSales = useCallback(async () => {
    const [ordersRes, inquiriesRes, pendingRes] = await Promise.allSettled([
      listOrders(),
      listInquiries(),
      getPendingProposal().catch(() => null),
    ]);

    if (ordersRes.status === "fulfilled") {
      setOrdersState({ status: "ready", items: ordersRes.value.items });
    } else if (ordersRes.reason instanceof ApiError && ordersRes.reason.isUnavailable) {
      setOrdersState({ status: "unavailable" });
    } else if (ordersRes.reason instanceof ApiError) {
      setOrdersState({ status: "error", message: ordersRes.reason.message });
    } else {
      setOrdersState({ status: "error", message: strings.errorGeneric });
    }

    if (inquiriesRes.status === "fulfilled") {
      setInquiriesState({ status: "ready", items: inquiriesRes.value.items });
    } else if (inquiriesRes.reason instanceof ApiError && inquiriesRes.reason.isUnavailable) {
      setInquiriesState({ status: "unavailable" });
    } else if (inquiriesRes.reason instanceof ApiError) {
      setInquiriesState({ status: "error", message: inquiriesRes.reason.message });
    } else {
      setInquiriesState({ status: "error", message: strings.errorGeneric });
    }

    if (pendingRes.status === "fulfilled") {
      setPendingProposal(pendingRes.value);
    }
  }, [strings.errorGeneric]);

  const loadSales = useCallback(async () => {
    setOrdersState({ status: "loading" });
    setInquiriesState({ status: "loading" });
    setActionError(null);
    await fetchSales();
  }, [fetchSales]);

  useEffect(() => {
    if (!artisan) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchSales();
    });
    return () => {
      active = false;
    };
  }, [artisan, fetchSales]);

  function selectAndFocusTab(tab: SalesTabKey) {
    setActiveTab(tab);
    if (tab === "orders") {
      ordersTabRef.current?.focus();
    } else {
      inquiriesTabRef.current?.focus();
    }
  }

  function handleTabKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      selectAndFocusTab(activeTab === "orders" ? "inquiries" : "orders");
    } else if (event.key === "Home") {
      event.preventDefault();
      selectAndFocusTab("orders");
    } else if (event.key === "End") {
      event.preventDefault();
      selectAndFocusTab("inquiries");
    }
  }

  async function handleAdvanceOrder(
    orderId: string,
    to: "DISPATCHED" | "DELIVERED"
  ) {
    setActionError(null);
    setBusyId(orderId);
    try {
      await advanceOrder(orderId, to, createIdempotencyKey());
      await loadSales();
    } catch (err) {
      if (err instanceof ApiError) {
        setActionError(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setActionError(strings.errorGeneric);
      }
    } finally {
      setBusyId(null);
    }
  }

  async function handleRequestOrderAcceptance(orderId: string) {
    setActionError(null);
    setBusyId(orderId);
    try {
      const proposal = await requestOrderAcceptance(orderId, createIdempotencyKey());
      setPendingProposal(proposal);
    } catch (err) {
      if (err instanceof ApiError) {
        setActionError(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setActionError(strings.errorGeneric);
      }
    } finally {
      setBusyId(null);
    }
  }

  async function handleProposalDecision(proposalId: string, decision: "HAAN" | "NA") {
    setActionError(null);
    setBusyId(proposalId);
    try {
      await postButtonDecision({
        proposalId,
        decision,
        idempotencyKey: createIdempotencyKey(),
      });
      await loadSales();
      void refreshPendingOrdersCount();
    } catch (err) {
      if (err instanceof ApiError) {
        setActionError(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setActionError(strings.errorGeneric);
      }
    } finally {
      setBusyId(null);
    }
  }

  const inquiryCount = inquiriesState.status === "ready" ? inquiriesState.items.length : 0;

  return (
    <div lang={htmlLang} className="space-y-5">
      <header className="space-y-1">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          {strings.salesTitle}
        </h1>
      </header>

      <div
        role="tablist"
        aria-label={strings.salesTitle}
        className="grid grid-cols-2 border-b border-neutral-line"
      >
        <button
          ref={ordersTabRef}
          id="sales-tab-orders"
          type="button"
          role="tab"
          aria-selected={activeTab === "orders"}
          tabIndex={activeTab === "orders" ? 0 : -1}
          onClick={() => setActiveTab("orders")}
          onKeyDown={handleTabKeyDown}
          className={cn(
            "relative min-h-[48px] px-2 py-2.5 inline-flex items-center justify-center gap-2 text-base font-medium transition-colors",
            activeTab === "orders"
              ? "text-neutral-ink after:content-[''] after:absolute after:inset-x-0 after:bottom-0 after:border-b-2 after:border-neutral-ink"
              : "text-neutral-muted hover:text-neutral-ink"
          )}
        >
          <span>{strings.tabOrders}</span>
        </button>

        <button
          ref={inquiriesTabRef}
          id="sales-tab-inquiries"
          type="button"
          role="tab"
          aria-selected={activeTab === "inquiries"}
          tabIndex={activeTab === "inquiries" ? 0 : -1}
          onClick={() => setActiveTab("inquiries")}
          onKeyDown={handleTabKeyDown}
          className={cn(
            "relative min-h-[48px] px-2 py-2.5 inline-flex items-center justify-center gap-2 text-base font-medium transition-colors",
            activeTab === "inquiries"
              ? "text-neutral-ink after:content-[''] after:absolute after:inset-x-0 after:bottom-0 after:border-b-2 after:border-neutral-ink"
              : "text-neutral-muted hover:text-neutral-ink"
          )}
        >
          <span>{strings.tabInquiries}</span>
          {inquiryCount > 0 ? (
            <span className="text-sm font-semibold text-neutral-ink tabular-nums">
              ({inquiryCount})
            </span>
          ) : null}
        </button>
      </div>

      {actionError ? (
        <div
          role="alert"
          className="flex items-start gap-2 p-3 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
        >
          <CircleAlert size={18} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
          <span>{actionError}</span>
        </div>
      ) : null}

      <div role="tabpanel" aria-labelledby="sales-tab-orders" hidden={activeTab !== "orders"}>
        {ordersState.status === "loading" ? (
          <div className="py-10 text-center text-base text-neutral-muted" role="status">
            {strings.loading}
          </div>
        ) : ordersState.status === "unavailable" ? (
          <div className="py-10 px-4 border border-neutral-line rounded bg-neutral-surface text-center space-y-3">
            <ShoppingBag size={36} strokeWidth={1.5} className="mx-auto text-neutral-muted" aria-hidden="true" />
            <p className="text-lg font-medium text-neutral-ink">{strings.ordersUnavailable}</p>
            <Button variant="secondary" onClick={() => void loadSales()}>
              {strings.retry}
            </Button>
          </div>
        ) : ordersState.status === "error" ? (
          <div className="border border-status-na/30 rounded bg-status-na-tint p-5 space-y-3 text-status-na">
            <p className="text-base font-medium">{ordersState.message}</p>
            <Button variant="secondary" onClick={() => void loadSales()}>
              {strings.retry}
            </Button>
          </div>
        ) : ordersState.items.length === 0 ? (
          /* S3: No orders empty state */
          <div className="py-12 px-4 text-center space-y-2">
            <ShoppingBag size={40} strokeWidth={1.5} className="mx-auto text-neutral-muted" aria-hidden="true" />
            <p className="text-xl font-semibold text-neutral-ink pt-2">{strings.ordersEmpty}</p>
            <p className="text-base text-neutral-muted">{strings.noOrdersSubtitle}</p>
          </div>
        ) : (
          <div className="space-y-4">
            {ordersState.items.map((order) => {
              const stepCount = stepIndexForOrder(order.status);
              const steps = [
                { label: strings.stepAccepted, done: stepCount >= 1 },
                { label: strings.stepDispatched, done: stepCount >= 2 },
                { label: strings.stepDelivered, done: stepCount >= 3 },
              ];
              const matchingAcceptProposal =
                order.status === "PENDING" &&
                pendingProposal?.kind === "order_accept" &&
                Boolean(pendingProposal.spoken_summary) &&
                (pendingProposal.payload.order_id
                  ? pendingProposal.payload.order_id === order.id
                  : pendingProposal.piece_id === order.piece_id)
                  ? pendingProposal
                  : null;

              return (
                <section
                  key={order.id}
                  aria-label={order.piece_title ?? order.id}
                  className="border border-neutral-line rounded bg-neutral-canvas p-4 space-y-4"
                >
                  <Link
                    href={`/sales/orders/${encodeURIComponent(order.id)}`}
                    className="flex items-baseline justify-between gap-3 group"
                  >
                    <h2 className="text-xl font-semibold text-neutral-ink leading-snug group-hover:underline">
                      {order.piece_title ?? order.piece_id}
                    </h2>
                    <span className="inline-flex items-center gap-1 text-xl font-semibold text-neutral-ink tabular-nums shrink-0">
                      <span>{formatOptionalRupees(order.amount_inr)}</span>
                      <ChevronRight size={18} strokeWidth={1.75} className="text-neutral-muted" aria-hidden="true" />
                    </span>
                  </Link>

                  <p className="text-base text-neutral-body">
                    {strings.buyerLabel}: {order.buyer} · {order.channel}
                  </p>

                  <div className="border-t border-neutral-line pt-4">
                    <ol className="grid grid-cols-3 gap-2">
                      {steps.map((step, index) => (
                        <li
                          key={step.label}
                          className="flex flex-col items-center text-center gap-1.5"
                        >
                          <div className="flex items-center w-full">
                            <div
                              className={cn(
                                "h-px flex-1",
                                index === 0 ? "bg-transparent" : "bg-neutral-line"
                              )}
                              aria-hidden="true"
                            />
                            <span
                              className={cn(
                                "w-6 h-6 rounded-full inline-flex items-center justify-center shrink-0",
                                step.done
                                  ? "bg-neutral-ink text-neutral-canvas"
                                  : "border border-neutral-line-strong bg-neutral-canvas"
                              )}
                              aria-hidden="true"
                            >
                              {step.done ? <Check size={14} strokeWidth={2.25} /> : null}
                            </span>
                            <div
                              className={cn(
                                "h-px flex-1",
                                index === steps.length - 1 ? "bg-transparent" : "bg-neutral-line"
                              )}
                              aria-hidden="true"
                            />
                          </div>
                          <span
                            className={cn(
                              "text-sm",
                              step.done
                                ? "font-medium text-neutral-ink"
                                : "text-neutral-muted"
                            )}
                          >
                            {step.label}
                          </span>
                        </li>
                      ))}
                    </ol>
                  </div>

                  {matchingAcceptProposal ? (
                    <div className="pt-2 border-t border-neutral-line space-y-2">
                      <p className="text-sm text-neutral-body">{matchingAcceptProposal.spoken_summary}</p>
                      <HaanNaButtons
                        lang={htmlLang}
                        disabled={busyId === matchingAcceptProposal.id}
                        onHaan={() =>
                          void handleProposalDecision(matchingAcceptProposal.id, "HAAN")
                        }
                        onNa={() => void handleProposalDecision(matchingAcceptProposal.id, "NA")}
                        labels={{
                          haan: strings.haan,
                          na: strings.na,
                          haanSub: strings.haanSub,
                          naSub: strings.naSub,
                        }}
                      />
                    </div>
                  ) : order.status === "PENDING" ? (
                    <div className="pt-1 border-t border-neutral-line">
                      <Button
                        variant="primary"
                        fullWidth
                        disabled={busyId === order.id}
                        onClick={() => void handleRequestOrderAcceptance(order.id)}
                        className="mt-3"
                      >
                        <span>{strings.acceptOrder}</span>
                      </Button>
                    </div>
                  ) : order.status === "ACCEPTED" ? (
                    <div className="pt-1 border-t border-neutral-line">
                      <Button
                        variant="primary"
                        fullWidth
                        disabled={busyId === order.id}
                        onClick={() => void handleAdvanceOrder(order.id, "DISPATCHED")}
                        className="mt-3"
                      >
                        <span>{strings.markDispatched}</span>
                      </Button>
                    </div>
                  ) : order.status === "DISPATCHED" ? (
                    <div className="pt-1 border-t border-neutral-line">
                      <Button
                        variant="primary"
                        fullWidth
                        disabled={busyId === order.id}
                        onClick={() => void handleAdvanceOrder(order.id, "DELIVERED")}
                        className="mt-3"
                      >
                        <span>{strings.markDelivered}</span>
                      </Button>
                    </div>
                  ) : null}
                </section>
              );
            })}
          </div>
        )}
      </div>

      <div
        role="tabpanel"
        aria-labelledby="sales-tab-inquiries"
        hidden={activeTab !== "inquiries"}
      >
        {inquiriesState.status === "loading" ? (
          <div className="py-10 text-center text-base text-neutral-muted" role="status">
            {strings.loading}
          </div>
        ) : inquiriesState.status === "unavailable" ? (
          <div className="py-10 px-4 border border-neutral-line rounded bg-neutral-surface text-center space-y-3">
            <Handshake size={36} strokeWidth={1.5} className="mx-auto text-neutral-muted" aria-hidden="true" />
            <p className="text-lg font-medium text-neutral-ink">{strings.inquiriesUnavailable}</p>
            <Button variant="secondary" onClick={() => void loadSales()}>
              {strings.retry}
            </Button>
          </div>
        ) : inquiriesState.status === "error" ? (
          <div className="border border-status-na/30 rounded bg-status-na-tint p-5 space-y-3 text-status-na">
            <p className="text-base font-medium">{inquiriesState.message}</p>
            <Button variant="secondary" onClick={() => void loadSales()}>
              {strings.retry}
            </Button>
          </div>
        ) : inquiriesState.items.length === 0 ? (
          <div className="py-12 px-4 text-center space-y-2">
            <Handshake size={40} strokeWidth={1.5} className="mx-auto text-neutral-muted" aria-hidden="true" />
            <p className="text-xl font-semibold text-neutral-ink pt-2">{strings.inquiriesEmpty}</p>
            <p className="text-base text-neutral-muted">{strings.noInquiriesSubtitle}</p>
          </div>
        ) : (
          <div className="space-y-4">
            {inquiriesState.items.map((inquiry) => {
              const matchingProposal =
                pendingProposal?.inquiry_id === inquiry.id ? pendingProposal : null;
              const auditSummary =
                typeof inquiry.capacity_audit.summary === "string"
                  ? inquiry.capacity_audit.summary
                  : null;

              return (
                <section
                  key={inquiry.id}
                  aria-label={inquiry.buyer}
                  className="border border-neutral-line rounded bg-neutral-canvas p-4 space-y-4"
                >
                  <div className="flex items-center justify-between gap-2 text-sm font-medium text-neutral-muted">
                    <span className="inline-flex items-center gap-2">
                      <Handshake size={18} strokeWidth={1.75} aria-hidden="true" />
                      <span>{strings.saudaLabel}</span>
                    </span>
                    <span>{inquiry.status}</span>
                  </div>

                  <Link
                    href={`/sales/requests/${encodeURIComponent(inquiry.id)}`}
                    className="flex items-center justify-between gap-2 group"
                  >
                    <h2 className="text-lg font-medium text-neutral-ink leading-snug tabular-nums group-hover:underline">
                      {inquiry.buyer}: {inquiry.qty} · {formatOptionalRupees(inquiry.offered_price_inr)} ·{" "}
                      {inquiry.requested_days} {strings.deadlineLabel}
                    </h2>
                    <ChevronRight size={18} strokeWidth={1.75} className="text-neutral-muted shrink-0" aria-hidden="true" />
                  </Link>

                  {auditSummary ? (
                    <div className="flex items-start gap-2.5 p-3 rounded border border-neutral-line bg-neutral-canvas text-base text-neutral-body">
                      <CircleAlert
                        size={18}
                        strokeWidth={1.75}
                        className="shrink-0 mt-0.5 text-neutral-ink"
                        aria-hidden="true"
                      />
                      <p>{auditSummary}</p>
                    </div>
                  ) : null}

                  {matchingProposal ? (
                    <div className="space-y-3">
                      <div className="p-4 rounded border border-neutral-line bg-neutral-surface">
                        <p className="text-base font-medium text-neutral-ink">
                          {matchingProposal.spoken_summary}
                        </p>
                      </div>
                      <HaanNaButtons
                        lang={htmlLang}
                        disabled={busyId === matchingProposal.id}
                        onHaan={() => void handleProposalDecision(matchingProposal.id, "HAAN")}
                        onNa={() => void handleProposalDecision(matchingProposal.id, "NA")}
                        labels={{
                          haan: strings.haan,
                          na: strings.na,
                          haanSub: strings.haanSub,
                          naSub: strings.naSub,
                        }}
                        className="[&>button]:min-h-[56px]"
                      />
                    </div>
                  ) : null}
                </section>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
