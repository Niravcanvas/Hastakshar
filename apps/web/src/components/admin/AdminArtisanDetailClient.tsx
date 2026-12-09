"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { getAdminArtisan, type AdminArtisanDetail } from "@/lib/api/admin";
import { formatOptionalRupees } from "@/lib/format";
import {
  AdminEmptyState,
  AdminKeyValueList,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

export function AdminArtisanDetailClient({ id }: { id: string }) {
  const hasToken = useAdminAuthRedirect(`/admin/artisans/${id}`);
  const [artisan, setArtisan] = useState<AdminArtisanDetail | null>(null);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");

  const fetchDetail = useCallback(async () => {
    try {
      const data = await getAdminArtisan(id);
      setArtisan(data);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load artisan details.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, [id]);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchDetail();
    });
    return () => {
      active = false;
    };
  }, [fetchDetail, hasToken]);

  const title = artisan?.name_en || artisan?.name_native || "Artisan";

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <div className="text-[13px] text-neutral-muted">
          <Link href="/admin/artisans" className="hover:underline">
            Artisans
          </Link>
        </div>
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">{title}</h1>
        <p className="text-sm text-neutral-muted">
          Read only. Only the maker can change their own pieces and prices.
        </p>
      </header>

      <AdminStateGate
        hasToken={hasToken}
        nextPath={`/admin/artisans/${id}`}
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Artisan detail is not available yet."
        loadingMessage="Loading artisan…"
        onRetry={() => {
          setStatus("loading");
          void fetchDetail();
        }}
      >
        {artisan ? (
          <div className="space-y-8">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
              {[
                { label: "Pieces", value: String(artisan.pieces_count ?? artisan.pieces.length) },
                { label: "Published", value: String(artisan.published_count ?? 0) },
                {
                  label: "Proposals answered",
                  value:
                    artisan.proposals_answered !== undefined &&
                    artisan.proposals_total !== undefined
                      ? `${artisan.proposals_answered} / ${artisan.proposals_total}`
                      : "—",
                },
                {
                  label: "Orders",
                  value: artisan.orders_count !== undefined ? String(artisan.orders_count) : "—",
                },
                {
                  label: "Card scans",
                  value:
                    artisan.card_scans_count !== undefined ? String(artisan.card_scans_count) : "—",
                },
              ].map((card) => (
                <div
                  key={card.label}
                  className="border border-neutral-line rounded bg-neutral-canvas p-5 space-y-1.5"
                >
                  <div className="text-2xl font-semibold text-neutral-ink tabular-nums leading-tight">
                    {card.value}
                  </div>
                  <div className="text-[13px] text-neutral-muted">{card.label}</div>
                </div>
              ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
              <section aria-labelledby="workshop-heading" className="space-y-3">
                <h2 id="workshop-heading" className="text-base font-semibold text-neutral-ink">
                  Workshop
                </h2>
                <AdminKeyValueList
                  rows={[
                    { label: "Phone", value: artisan.phone_masked || "—" },
                    { label: "Language", value: artisan.locale },
                    {
                      label: "Village · cluster",
                      value:
                        [artisan.village, artisan.cluster].filter(Boolean).join(" · ") || "—",
                    },
                    { label: "Craft", value: artisan.craft || "—" },
                    { label: "Looms", value: artisan.looms ?? "—" },
                    { label: "Days per piece", value: artisan.days_per_piece_default ?? "—" },
                    {
                      label: "Wage per hour",
                      value: formatOptionalRupees(artisan.wage_rate_inr_hr),
                    },
                    { label: "Onboarded", value: artisan.onboarded ? "Yes" : "No" },
                  ]}
                />
              </section>

              <div className="space-y-8">
                <section aria-labelledby="recent-activity-heading" className="space-y-3">
                  <h2
                    id="recent-activity-heading"
                    className="text-base font-semibold text-neutral-ink"
                  >
                    Recent activity
                  </h2>
                  {artisan.recent_activity.length === 0 ? (
                    <AdminEmptyState message="No recent activity yet." />
                  ) : (
                    <div className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto">
                      <table className="w-full text-left border-collapse text-sm">
                        <thead>
                          <tr className="border-b border-neutral-line text-[13px] text-neutral-muted">
                            <th scope="col" className="py-2.5 px-4 font-medium">
                              Time
                            </th>
                            <th scope="col" className="py-2.5 px-4 font-medium">
                              What happened
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-neutral-line">
                          {artisan.recent_activity.map((act, idx) => (
                            <tr key={act.id ?? idx}>
                              <td className="py-2.5 px-4 text-neutral-muted tabular-nums whitespace-nowrap">
                                {act.time}
                              </td>
                              <td className="py-2.5 px-4 text-neutral-ink">{act.summary}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </section>

                <section aria-labelledby="artisan-pieces-heading" className="space-y-3">
                  <h2
                    id="artisan-pieces-heading"
                    className="text-base font-semibold text-neutral-ink"
                  >
                    Pieces
                  </h2>
                  {artisan.pieces.length === 0 ? (
                    <AdminEmptyState message="No pieces yet." />
                  ) : (
                    <div className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto">
                      <table className="w-full text-left border-collapse text-sm">
                        <thead>
                          <tr className="border-b border-neutral-line text-[13px] text-neutral-muted">
                            <th scope="col" className="py-2.5 px-4 font-medium">
                              Piece
                            </th>
                            <th scope="col" className="py-2.5 px-4 font-medium">
                              Stage
                            </th>
                            <th scope="col" className="py-2.5 px-4 font-medium text-right">
                              Price
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-neutral-line">
                          {artisan.pieces.map((p) => (
                            <tr key={p.id} className="hover:bg-neutral-surface">
                              <th scope="row" className="py-2.5 px-4 font-medium text-neutral-ink">
                                <Link
                                  href={`/admin/pieces/${encodeURIComponent(p.id)}`}
                                  className="hover:underline"
                                >
                                  {p.title || p.id}
                                </Link>
                              </th>
                              <td className="py-2.5 px-4 text-neutral-body">{p.stage}</td>
                              <td className="py-2.5 px-4 text-right text-neutral-ink tabular-nums">
                                {formatOptionalRupees(p.price_inr)}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </section>
              </div>
            </div>
          </div>
        ) : null}
      </AdminStateGate>
    </div>
  );
}
