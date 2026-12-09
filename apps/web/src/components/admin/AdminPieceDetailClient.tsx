"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { getAdminPiece, type AdminPieceDetail } from "@/lib/api/admin";
import { formatOptionalRupees, formatRupees } from "@/lib/format";
import { cn } from "@/lib/utils";
import {
  AdminEmptyState,
  AdminKeyValueList,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

export function AdminPieceDetailClient({ id }: { id: string }) {
  const hasToken = useAdminAuthRedirect(`/admin/pieces/${id}`);
  const [piece, setPiece] = useState<AdminPieceDetail | null>(null);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");

  const fetchDetail = useCallback(async () => {
    try {
      const data = await getAdminPiece(id);
      setPiece(data);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load piece details.");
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

  const title = piece?.title || "Piece";
  const subtitleParts = [piece?.artisan_name, piece?.stage, "read only"].filter(Boolean);

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <div className="text-[13px] text-neutral-muted">
          <Link href="/admin/pieces" className="hover:underline">
            Pieces
          </Link>
        </div>
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">{title}</h1>
        <p className="text-sm text-neutral-muted">{subtitleParts.join(" · ")}</p>
      </header>

      <AdminStateGate
        hasToken={hasToken}
        nextPath={`/admin/pieces/${id}`}
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Piece detail is not available yet."
        loadingMessage="Loading piece…"
        onRetry={() => {
          setStatus("loading");
          void fetchDetail();
        }}
      >
        {piece ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
            <div className="space-y-8">
              <section aria-labelledby="claims-heading" className="space-y-3">
                <h2 id="claims-heading" className="text-base font-semibold text-neutral-ink">
                  Claims and evidence
                </h2>
                {piece.claims.length === 0 ? (
                  <AdminEmptyState message="No claims recorded yet." />
                ) : (
                  <AdminKeyValueList
                    rows={piece.claims.map((c) => ({
                      label: c.attribute,
                      value: `${c.value} · ${
                        c.evidence_label ||
                        (c.evidence.length > 0 ? c.evidence.join(", ") : "no evidence, not listed")
                      }`,
                    }))}
                  />
                )}
              </section>

              <section aria-labelledby="story-heading" className="space-y-3">
                <h2 id="story-heading" className="text-base font-semibold text-neutral-ink">
                  Story
                </h2>
                <AdminKeyValueList
                  rows={[
                    { label: "Native", value: piece.story_native || "—" },
                    { label: "English", value: piece.story_en || "—" },
                    {
                      label: "Craft terms",
                      value: piece.craft_terms.length > 0 ? piece.craft_terms.join(", ") : "—",
                    },
                  ]}
                />
              </section>

              <section aria-labelledby="photos-heading" className="space-y-3">
                <h2 id="photos-heading" className="text-base font-semibold text-neutral-ink">
                  Photos
                </h2>
                <AdminKeyValueList
                  rows={[
                    {
                      label: "Count",
                      value: String(piece.photos_count ?? piece.photos.length),
                    },
                    {
                      label: "Hashes",
                      value:
                        piece.photos.length > 0
                          ? piece.photos.map((p) => p.sha256.slice(0, 12)).join(", ")
                          : "—",
                    },
                  ]}
                />
              </section>
            </div>

            <div className="space-y-8">
              <section aria-labelledby="price-code-heading" className="space-y-3">
                <h2 id="price-code-heading" className="text-base font-semibold text-neutral-ink">
                  Price, computed in code
                </h2>
                <AdminKeyValueList
                  rows={[
                    { label: "Material", value: formatOptionalRupees(piece.material_inr) },
                    {
                      label: "Labour",
                      value: piece.labour_detail || formatOptionalRupees(piece.labour_inr),
                    },
                    { label: "Overheads", value: formatOptionalRupees(piece.overheads_inr) },
                    { label: "Cost floor", value: formatOptionalRupees(piece.cost_floor_inr) },
                    {
                      label: "Market band",
                      value: piece.market_band
                        ? `${formatRupees(piece.market_band.min)} – ${formatRupees(
                            piece.market_band.p90
                          )}, ${piece.market_band.n} listings`
                        : "—",
                    },
                    { label: "Price", value: formatOptionalRupees(piece.price_inr) },
                  ]}
                />
              </section>

              <section aria-labelledby="proposal-history-heading" className="space-y-3">
                <h2
                  id="proposal-history-heading"
                  className="text-base font-semibold text-neutral-ink"
                >
                  Proposal history
                </h2>
                {piece.proposal_history.length === 0 ? (
                  <AdminEmptyState message="No proposals yet." />
                ) : (
                  <div className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto">
                    <table className="w-full text-left border-collapse text-sm">
                      <thead>
                        <tr className="border-b border-neutral-line text-[13px] text-neutral-muted">
                          <th scope="col" className="py-2.5 px-4 font-medium">
                            Time
                          </th>
                          <th scope="col" className="py-2.5 px-4 font-medium">
                            Terms
                          </th>
                          <th scope="col" className="py-2.5 px-4 font-medium text-right">
                            Answer
                          </th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-neutral-line">
                        {piece.proposal_history.map((item, idx) => {
                          const upper = item.answer.toUpperCase();
                          const isHaan = upper === "HAAN";
                          const isNa = upper === "NA";
                          return (
                            <tr key={item.id ?? idx}>
                              <td className="py-2.5 px-4 text-neutral-muted tabular-nums whitespace-nowrap">
                                {item.time}
                              </td>
                              <td className="py-2.5 px-4 text-neutral-ink">{item.terms}</td>
                              <td
                                className={cn(
                                  "py-2.5 px-4 text-right font-medium",
                                  isHaan
                                    ? "text-status-haan"
                                    : isNa
                                      ? "text-status-na"
                                      : "text-neutral-body"
                                )}
                              >
                                {isHaan ? "Haan" : isNa ? "Na" : item.answer}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              <section aria-labelledby="provenance-heading" className="space-y-3">
                <h2 id="provenance-heading" className="text-base font-semibold text-neutral-ink">
                  Provenance
                </h2>
                <AdminKeyValueList
                  rows={[
                    {
                      label: "Record",
                      value: piece.provenance_record?.signed
                        ? piece.provenance_record.summary ||
                          `Signed (${piece.provenance_record.key_id ?? "key"})`
                        : "Not signed until published",
                    },
                  ]}
                />
              </section>
            </div>
          </div>
        ) : null}
      </AdminStateGate>
    </div>
  );
}
