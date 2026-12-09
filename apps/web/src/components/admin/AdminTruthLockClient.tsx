"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { listAdminHeldClaims, type AdminClaimsResponse } from "@/lib/api/admin";
import { formatTimeShort } from "@/lib/format";
import {
  AdminEmptyState,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

export function AdminTruthLockClient() {
  const hasToken = useAdminAuthRedirect("/admin/truth-lock");
  const [data, setData] = useState<AdminClaimsResponse | null>(null);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");

  const fetchClaims = useCallback(async () => {
    try {
      const res = await listAdminHeldClaims();
      setData(res);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load Truth-Lock claims.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, []);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchClaims();
    });
    return () => {
      active = false;
    };
  }, [fetchClaims, hasToken]);

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Truth-Lock</h1>
        <p className="text-sm text-neutral-muted">
          Claims with no evidence. They stay off every listing until the maker supplies it.
        </p>
      </header>

      <AdminStateGate
        hasToken={hasToken}
        nextPath="/admin/truth-lock"
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Truth-Lock audit is not available yet."
        loadingMessage="Loading held claims…"
        onRetry={() => {
          setStatus("loading");
          void fetchClaims();
        }}
      >
        {data ? (
          <div className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              {[
                { label: "Pieces held", value: String(data.pieces_held ?? 0) },
                {
                  label: "Claims without evidence",
                  value: String(data.claims_without_evidence ?? data.items.length),
                },
                {
                  label: "Published with an unsupported claim",
                  value: String(data.published_with_unsupported ?? 0),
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

            {data.items.length === 0 ? (
              <AdminEmptyState message="No unsupported claims held." />
            ) : (
              <div
                tabIndex={0}
                role="region"
                aria-labelledby="truth-lock-table-caption"
                className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
              >
                <table className="w-full text-left border-collapse text-sm">
                  <caption id="truth-lock-table-caption" className="visually-hidden">
                    Claims without evidence held by Truth-Lock
                  </caption>
                  <thead>
                    <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
                      <th scope="col" className="py-3 px-4 font-medium">
                        Piece
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium">
                        Maker
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium">
                        Claim
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium">
                        Why it is held
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium text-right">
                        Since
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-line">
                    {data.items.map((row, idx) => (
                      <tr key={row.id ?? `${row.piece_id}-${idx}`} className="hover:bg-neutral-surface">
                        <th scope="row" className="py-3 px-4 font-medium text-neutral-ink">
                          <Link
                            href={`/admin/pieces/${encodeURIComponent(row.piece_id)}`}
                            className="hover:underline"
                          >
                            {row.piece_title || row.piece_id}
                          </Link>
                        </th>
                        <td className="py-3 px-4 text-neutral-body">{row.artisan_name || "—"}</td>
                        <td className="py-3 px-4 text-neutral-ink">
                          {row.attribute}: {row.value}
                        </td>
                        <td className="py-3 px-4 text-neutral-body">
                          {row.reason || "No evidence"}
                        </td>
                        <td className="py-3 px-4 text-right text-neutral-muted whitespace-nowrap">
                          {row.created_at ? formatTimeShort(row.created_at) : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        ) : null}
      </AdminStateGate>
    </div>
  );
}
