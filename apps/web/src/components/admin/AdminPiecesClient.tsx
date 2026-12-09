"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { listAdminPieces, type AdminPieceRow } from "@/lib/api/admin";
import { formatOptionalRupees, formatTimeShort } from "@/lib/format";
import {
  AdminEmptyState,
  AdminFilterTabs,
  AdminSearchInput,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

type StageFilter =
  | "all"
  | "DRAFT"
  | "PHOTOS_OK"
  | "STORY_OK"
  | "PRICED"
  | "APPROVED"
  | "PUBLISHED"
  | "SOLD";

const STAGE_FILTERS: readonly { id: StageFilter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "DRAFT", label: "Draft" },
  { id: "PHOTOS_OK", label: "Photos" },
  { id: "STORY_OK", label: "Story" },
  { id: "PRICED", label: "Priced" },
  { id: "APPROVED", label: "Approved" },
  { id: "PUBLISHED", label: "Published" },
  { id: "SOLD", label: "Sold" },
];

function truthLockText(row: AdminPieceRow): string {
  if (row.truth_lock_status) return row.truth_lock_status;
  if (row.truth_lock_passed === true) return "Passed";
  if (row.truth_lock_passed === false) return "Held";
  return "Not checked";
}

export function AdminPiecesClient() {
  const hasToken = useAdminAuthRedirect("/admin/pieces");
  const [pieces, setPieces] = useState<AdminPieceRow[]>([]);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");
  const [stage, setStage] = useState<StageFilter>("all");
  const [search, setSearch] = useState("");

  const fetchPieces = useCallback(async () => {
    try {
      const res = await listAdminPieces({
        stage: stage === "all" ? undefined : stage,
      });
      setPieces(res.items);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load pieces.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, [stage]);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchPieces();
    });
    return () => {
      active = false;
    };
  }, [fetchPieces, hasToken]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return pieces;
    return pieces.filter((p) => {
      const hay = [p.title, p.artisan_name, p.id].filter(Boolean).join(" ").toLowerCase();
      return hay.includes(q);
    });
  }, [pieces, search]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Pieces</h1>
          <p className="text-sm text-neutral-muted">Every piece and where it is.</p>
        </div>

        <AdminSearchInput placeholder="Title or maker" value={search} onChange={setSearch} />
      </div>

      <AdminStateGate
        hasToken={hasToken}
        nextPath="/admin/pieces"
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Pieces list is not available yet."
        loadingMessage="Loading pieces…"
        onRetry={() => {
          setStatus("loading");
          void fetchPieces();
        }}
      >
        <div className="space-y-4">
          <AdminFilterTabs
            label="Filter pieces by stage"
            options={STAGE_FILTERS}
            value={stage}
            onChange={setStage}
          />

          {filtered.length === 0 ? (
            <AdminEmptyState
              message={pieces.length === 0 ? "No pieces yet." : "No pieces match this filter."}
            />
          ) : (
            <div
              tabIndex={0}
              role="region"
              aria-labelledby="pieces-table-caption"
              className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
            >
              <table className="w-full text-left border-collapse text-sm">
                <caption id="pieces-table-caption" className="visually-hidden">
                  Pieces with maker, stage, Truth-Lock status, cost floor, price, and last updated time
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
                      Stage
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium">
                      Truth-Lock
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium text-right">
                      Cost floor
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium text-right">
                      Price
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium text-right">
                      Updated
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-line">
                  {filtered.map((piece) => (
                    <tr key={piece.id} className="hover:bg-neutral-surface">
                      <th scope="row" className="py-3 px-4 font-medium text-neutral-ink">
                        <Link
                          href={`/admin/pieces/${encodeURIComponent(piece.id)}`}
                          className="hover:underline"
                        >
                          {piece.title || piece.id}
                        </Link>
                      </th>
                      <td className="py-3 px-4 text-neutral-body">
                        {piece.artisan_id ? (
                          <Link
                            href={`/admin/artisans/${encodeURIComponent(piece.artisan_id)}`}
                            className="hover:underline"
                          >
                            {piece.artisan_name || piece.artisan_id}
                          </Link>
                        ) : (
                          piece.artisan_name || "—"
                        )}
                      </td>
                      <td className="py-3 px-4 text-neutral-body">{piece.stage}</td>
                      <td className="py-3 px-4 text-neutral-body">{truthLockText(piece)}</td>
                      <td className="py-3 px-4 text-right text-neutral-body tabular-nums">
                        {formatOptionalRupees(piece.cost_floor_inr)}
                      </td>
                      <td className="py-3 px-4 text-right text-neutral-ink tabular-nums">
                        {formatOptionalRupees(piece.price_inr)}
                      </td>
                      <td className="py-3 px-4 text-right text-neutral-muted whitespace-nowrap">
                        {piece.updated_at ? formatTimeShort(piece.updated_at) : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </AdminStateGate>
    </div>
  );
}
