"use client";

import { useCallback, useEffect, useState } from "react";
import { CircleAlert } from "lucide-react";
import { Button } from "@/components/Button";
import { HaanNaButtons } from "@/components/HaanNaButtons";
import { ArtisanSubpageHeader } from "@/components/artisan/ArtisanSubpageHeader";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import {
  ApiError,
  createIdempotencyKey,
  getInquiry,
  getPendingProposal,
  postButtonDecision,
  type Inquiry,
  type Proposal,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";

function pickStringOrNumber(obj: Record<string, unknown>, ...keys: string[]): string | null {
  for (const key of keys) {
    const val = obj[key];
    if (typeof val === "string" && val.trim()) return val;
    if (typeof val === "number") return String(val);
  }
  return null;
}

export function InquiryDetailScreen({ inquiryId }: { inquiryId: string }) {
  const { artisan, strings, htmlLang } = useArtisanSession();
  const [inquiry, setInquiry] = useState<Inquiry | null>(null);
  const [pendingProposal, setPendingProposal] = useState<Proposal | null>(null);
  const [loading, setLoading] = useState(true);
  const [unavailable, setUnavailable] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const fetchInquiry = useCallback(async () => {
    try {
      const [loaded, pending] = await Promise.all([
        getInquiry(inquiryId),
        getPendingProposal().catch(() => null),
      ]);
      setInquiry(loaded);
      setPendingProposal(pending?.inquiry_id === loaded.id ? pending : null);
      setUnavailable(false);
      setErrorMsg(null);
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
  }, [inquiryId, strings.errorGeneric]);

  const loadInquiry = useCallback(async () => {
    setLoading(true);
    setUnavailable(false);
    setErrorMsg(null);
    await fetchInquiry();
  }, [fetchInquiry]);

  useEffect(() => {
    if (!artisan) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchInquiry();
    });
    return () => {
      active = false;
    };
  }, [artisan, fetchInquiry]);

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
      await loadInquiry();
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

  const audit = inquiry?.capacity_audit ?? {};
  const counter = inquiry?.counter_offer ?? {};
  const canMakeQty = pickStringOrNumber(audit, "can_make_qty", "max_qty_in_window");
  const neededDays = pickStringOrNumber(audit, "needed_days", "days_required");
  const costFloor = pickStringOrNumber(audit, "cost_floor_inr");
  const bulkFloor = pickStringOrNumber(audit, "bulk_floor_inr");
  const counterQty = counter ? pickStringOrNumber(counter, "qty") : null;
  const counterPrice = counter ? pickStringOrNumber(counter, "unit_price_inr", "price_inr") : null;
  const counterDays = counter ? pickStringOrNumber(counter, "days", "requested_days") : null;

  return (
    <div lang={htmlLang}>
      <ArtisanSubpageHeader
        backHref="/sales"
        backLabel={strings.back}
        title={strings.bulkOrderTitle}
      />

      {loading ? (
        <div className="py-10 text-center text-base text-neutral-muted" role="status">
          {strings.loading}
        </div>
      ) : unavailable ? (
        <div className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-3">
          <p className="text-base font-medium text-neutral-ink">{strings.inquiriesUnavailable}</p>
          <Button variant="secondary" onClick={() => void loadInquiry()}>
            {strings.retry}
          </Button>
        </div>
      ) : errorMsg && !inquiry ? (
        <div className="border border-status-na/30 rounded bg-status-na-tint p-5 space-y-3 text-status-na">
          <p className="text-base font-medium">{errorMsg}</p>
          <Button variant="secondary" onClick={() => void loadInquiry()}>
            {strings.retry}
          </Button>
        </div>
      ) : !inquiry ? (
        <div className="border border-neutral-line rounded bg-neutral-surface p-5">
          <p className="text-base font-medium text-neutral-ink">{strings.inquiryNotFound}</p>
        </div>
      ) : (
        <div className="space-y-6">
          <dl className="divide-y divide-neutral-line border-b border-neutral-line">
            <div className="flex items-baseline justify-between gap-4 py-3.5">
              <dt className="text-base text-neutral-muted">{strings.requestedLabel}</dt>
              <dd className="text-base font-medium text-neutral-ink text-right tabular-nums">
                {inquiry.qty} · {formatOptionalRupees(inquiry.offered_price_inr)} ·{" "}
                {inquiry.requested_days} {strings.deadlineLabel}
              </dd>
            </div>

            {canMakeQty ? (
              <div className="flex items-baseline justify-between gap-4 py-3.5">
                <dt className="text-base text-neutral-muted">{strings.canMakeInDaysLabel}</dt>
                <dd className="text-base font-semibold text-neutral-ink tabular-nums">
                  {canMakeQty}
                </dd>
              </div>
            ) : null}

            {neededDays ? (
              <div className="flex items-baseline justify-between gap-4 py-3.5">
                <dt className="text-base text-neutral-muted">{strings.daysNeededLabel}</dt>
                <dd className="text-base font-semibold text-neutral-ink tabular-nums">
                  {neededDays}
                </dd>
              </div>
            ) : null}

            {costFloor ? (
              <div className="flex items-baseline justify-between gap-4 py-3.5">
                <dt className="text-base text-neutral-muted">{strings.costFloor}</dt>
                <dd className="text-base font-semibold text-neutral-ink tabular-nums">
                  {formatOptionalRupees(costFloor)}
                </dd>
              </div>
            ) : null}

            {bulkFloor ? (
              <div className="flex items-baseline justify-between gap-4 py-3.5">
                <dt className="text-base text-neutral-muted">{strings.bulkFloorLabel}</dt>
                <dd className="text-base font-semibold text-neutral-ink tabular-nums">
                  {formatOptionalRupees(bulkFloor)}
                </dd>
              </div>
            ) : null}

            {counterQty || counterPrice || counterDays ? (
              <div className="flex items-baseline justify-between gap-4 py-3.5">
                <dt className="text-base text-neutral-muted">{strings.suggestedReplyLabel}</dt>
                <dd className="text-base font-semibold text-neutral-ink text-right tabular-nums">
                  {[
                    counterQty,
                    counterPrice ? formatOptionalRupees(counterPrice) : null,
                    counterDays ? `${counterDays} ${strings.deadlineLabel}` : null,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </dd>
              </div>
            ) : null}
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

          {pendingProposal ? (
            <div className="space-y-3">
              <p className="text-base text-neutral-body">{pendingProposal.spoken_summary}</p>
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
          ) : null}
        </div>
      )}
    </div>
  );
}
