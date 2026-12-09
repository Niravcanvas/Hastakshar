"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { getAdminProvenance, type AdminProvenanceResponse } from "@/lib/api/admin";
import { formatTimeShort } from "@/lib/format";
import {
  AdminBarList,
  AdminEmptyState,
  AdminKeyValueList,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

export function AdminProvenanceClient() {
  const hasToken = useAdminAuthRedirect("/admin/provenance");
  const [data, setData] = useState<AdminProvenanceResponse | null>(null);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");

  const fetchProvenance = useCallback(async () => {
    try {
      const res = await getAdminProvenance();
      setData(res);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load provenance records.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, []);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchProvenance();
    });
    return () => {
      active = false;
    };
  }, [fetchProvenance, hasToken]);

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Provenance</h1>
        <p className="text-sm text-neutral-muted">
          Signed records and how often their cards are scanned.
        </p>
      </header>

      <AdminStateGate
        hasToken={hasToken}
        nextPath="/admin/provenance"
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Provenance log is not available yet."
        loadingMessage="Loading provenance…"
        onRetry={() => {
          setStatus("loading");
          void fetchProvenance();
        }}
      >
        {data ? (
          <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_320px] gap-8 items-start">
            <div>
              {data.items.length === 0 ? (
                <AdminEmptyState message="No signed provenance records yet." />
              ) : (
                <div
                  tabIndex={0}
                  role="region"
                  aria-labelledby="provenance-table-caption"
                  className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
                >
                  <table className="w-full text-left border-collapse text-sm">
                    <caption id="provenance-table-caption" className="visually-hidden">
                      Signed provenance records and card scan counts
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
                          Signed
                        </th>
                        <th scope="col" className="py-3 px-4 font-medium">
                          Key id
                        </th>
                        <th scope="col" className="py-3 px-4 font-medium">
                          Check
                        </th>
                        <th scope="col" className="py-3 px-4 font-medium text-right">
                          Scans
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-line">
                      {data.items.map((row) => (
                        <tr key={row.piece_id} className="hover:bg-neutral-surface">
                          <th scope="row" className="py-3 px-4 font-medium text-neutral-ink">
                            <Link
                              href={`/admin/pieces/${encodeURIComponent(row.piece_id)}`}
                              className="hover:underline"
                            >
                              {row.piece_title || row.piece_id}
                            </Link>
                          </th>
                          <td className="py-3 px-4 text-neutral-body">{row.artisan_name || "—"}</td>
                          <td className="py-3 px-4 text-neutral-muted whitespace-nowrap">
                            {row.signed_at ? formatTimeShort(row.signed_at) : "—"}
                          </td>
                          <td className="py-3 px-4 font-mono text-[13px] text-neutral-body">
                            {row.key_id}
                          </td>
                          <td className="py-3 px-4 text-neutral-body">{row.check_status}</td>
                          <td className="py-3 px-4 text-right text-neutral-ink tabular-nums">
                            {row.scans ?? "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="space-y-8">
              <section aria-labelledby="signing-key-heading" className="space-y-3">
                <h2 id="signing-key-heading" className="text-base font-semibold text-neutral-ink">
                  Signing key
                </h2>
                <AdminKeyValueList
                  rows={[
                    {
                      label: "Active key id",
                      value: data.signing_key?.active_key_id || "—",
                    },
                    {
                      label: "Algorithm",
                      value: data.signing_key?.algorithm || "—",
                    },
                    {
                      label: "Public key",
                      value: data.signing_key?.public_key_path || "/public/provenance/key",
                    },
                    { label: "Private key", value: "Server only, never shown" },
                  ]}
                />
              </section>

              <section aria-labelledby="scans-heading" className="space-y-3">
                <h2 id="scans-heading" className="text-base font-semibold text-neutral-ink">
                  Scans, last 4 days
                </h2>
                {data.scans_last_4_days.length > 0 ? (
                  <AdminBarList
                    items={data.scans_last_4_days.map((s) => ({
                      label: s.day,
                      value: s.count,
                      valueLabel: String(s.count),
                    }))}
                  />
                ) : (
                  <p className="text-sm text-neutral-muted">Nothing records scans yet.</p>
                )}
              </section>
            </div>
          </div>
        ) : null}
      </AdminStateGate>
    </div>
  );
}
