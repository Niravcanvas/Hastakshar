"use client";

import { useCallback, useEffect, useState } from "react";
import { listAdminInquiries, type AdminInquiryRow } from "@/lib/api/admin";
import { formatOptionalRupees, formatRupees } from "@/lib/format";
import { cn } from "@/lib/utils";
import {
  AdminEmptyState,
  AdminFilterTabs,
  AdminKeyValueList,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

type InquiryFilter = "all" | "PENDING" | "COUNTERED" | "APPROVED" | "REJECTED";

const FILTERS: readonly { id: InquiryFilter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "PENDING", label: "Pending" },
  { id: "COUNTERED", label: "Countered" },
  { id: "APPROVED", label: "Approved" },
  { id: "REJECTED", label: "Rejected" },
];

export function AdminInquiriesClient() {
  const hasToken = useAdminAuthRedirect("/admin/inquiries");
  const [items, setItems] = useState<AdminInquiryRow[]>([]);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");
  const [filter, setFilter] = useState<InquiryFilter>("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const fetchInquiries = useCallback(async () => {
    try {
      const res = await listAdminInquiries({
        status: filter === "all" ? undefined : filter,
      });
      setItems(res.items);
      setSelectedId((prev) =>
        prev && res.items.some((item) => item.id === prev) ? prev : (res.items[0]?.id ?? null)
      );
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load bulk requests.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, [filter]);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchInquiries();
    });
    return () => {
      active = false;
    };
  }, [fetchInquiries, hasToken]);

  const selected = items.find((item) => item.id === selectedId) ?? items[0] ?? null;

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Bulk requests</h1>
        <p className="text-sm text-neutral-muted">
          Capacity and floor are computed in code before the maker hears the request.
        </p>
      </header>

      <AdminStateGate
        hasToken={hasToken}
        nextPath="/admin/inquiries"
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Bulk requests are not available yet."
        loadingMessage="Loading bulk requests…"
        onRetry={() => {
          setStatus("loading");
          void fetchInquiries();
        }}
      >
        <div className="space-y-4">
          <AdminFilterTabs
            label="Filter bulk requests"
            options={FILTERS}
            value={filter}
            onChange={setFilter}
          />

          {items.length === 0 ? (
            <AdminEmptyState message="No bulk requests yet." />
          ) : (
            <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_340px] gap-8 items-start">
              <div
                tabIndex={0}
                role="region"
                aria-labelledby="inquiries-table-caption"
                className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
              >
                <table className="w-full text-left border-collapse text-sm">
                  <caption id="inquiries-table-caption" className="visually-hidden">
                    Bulk requests with buyer, piece, quantity, offered unit price, days, and status
                  </caption>
                  <thead>
                    <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
                      <th scope="col" className="py-3 px-4 font-medium">
                        Buyer
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium">
                        Piece
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium text-right">
                        Qty
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium text-right">
                        Offer each
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium text-right">
                        Days
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium">
                        Status
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-line">
                    {items.map((row) => {
                      const isSelected = selected?.id === row.id;
                      return (
                        <tr
                          key={row.id}
                          onClick={() => setSelectedId(row.id)}
                          className={cn(
                            "cursor-pointer transition-colors",
                            isSelected ? "bg-neutral-sunken" : "hover:bg-neutral-surface"
                          )}
                        >
                          <th scope="row" className="py-3 px-4 font-medium text-neutral-ink">
                            <button
                              type="button"
                              onClick={() => setSelectedId(row.id)}
                              className="text-left hover:underline focus-visible:outline-none"
                            >
                              {row.buyer_name}
                            </button>
                          </th>
                          <td className="py-3 px-4 text-neutral-body">
                            {row.piece_title || row.piece_id || "—"}
                          </td>
                          <td className="py-3 px-4 text-right text-neutral-ink tabular-nums">
                            {row.qty}
                          </td>
                          <td className="py-3 px-4 text-right text-neutral-ink tabular-nums">
                            {formatRupees(row.offered_unit_price_inr)}
                          </td>
                          <td className="py-3 px-4 text-right text-neutral-body tabular-nums">
                            {row.requested_days}
                          </td>
                          <td className="py-3 px-4 text-neutral-body">{row.status}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {selected ? (
                <aside aria-labelledby="selected-inquiry-heading" className="space-y-3">
                  <h2
                    id="selected-inquiry-heading"
                    className="text-base font-semibold text-neutral-ink"
                  >
                    Selected: {selected.buyer_name}
                  </h2>
                  <AdminKeyValueList
                    rows={[
                      {
                        label: "Asked",
                        value: `${selected.qty} · ${formatRupees(
                          selected.offered_unit_price_inr
                        )} · ${selected.requested_days} days`,
                      },
                      {
                        label: "Looms",
                        value:
                          selected.looms !== null && selected.looms !== undefined
                            ? `${selected.looms}${
                                selected.days_per_piece
                                  ? `, ${selected.days_per_piece} days per piece`
                                  : ""
                              }`
                            : "—",
                      },
                      {
                        label: `Can make in ${selected.requested_days} days`,
                        value:
                          selected.can_make_in_days !== null &&
                          selected.can_make_in_days !== undefined
                            ? String(selected.can_make_in_days)
                            : "—",
                      },
                      {
                        label: `Days needed for ${selected.qty}`,
                        value:
                          selected.days_needed_for_qty !== null &&
                          selected.days_needed_for_qty !== undefined
                            ? String(selected.days_needed_for_qty)
                            : "—",
                      },
                      {
                        label: "Cost floor",
                        value: formatOptionalRupees(selected.cost_floor_inr),
                      },
                      {
                        label: "Bulk minimum",
                        value: selected.bulk_minimum_inr
                          ? `${formatRupees(selected.bulk_minimum_inr)} (floor × 1.15)`
                          : "—",
                      },
                      {
                        label: "Counter proposed",
                        value:
                          selected.counter_qty && selected.counter_unit_price_inr
                            ? `${selected.counter_qty} · ${formatRupees(
                                selected.counter_unit_price_inr
                              )}${selected.counter_days ? ` · ${selected.counter_days} days` : ""}`
                            : "—",
                      },
                      {
                        label: "Maker's answer",
                        value: selected.maker_answer || "Waiting",
                      },
                    ]}
                  />
                </aside>
              ) : null}
            </div>
          )}
        </div>
      </AdminStateGate>
    </div>
  );
}
