"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { listAdminOrders, type AdminOrderRow } from "@/lib/api/admin";
import { formatRupees, formatTimeShort } from "@/lib/format";
import {
  AdminEmptyState,
  AdminFilterTabs,
  AdminSearchInput,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

type OrderStatusFilter = "all" | "PENDING" | "ACCEPTED" | "DISPATCHED" | "DELIVERED";

const FILTERS: readonly { id: OrderStatusFilter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "PENDING", label: "Pending" },
  { id: "ACCEPTED", label: "Accepted" },
  { id: "DISPATCHED", label: "Dispatched" },
  { id: "DELIVERED", label: "Delivered" },
];

export function AdminOrdersClient() {
  const hasToken = useAdminAuthRedirect("/admin/orders");
  const [orders, setOrders] = useState<AdminOrderRow[]>([]);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");
  const [filter, setFilter] = useState<OrderStatusFilter>("all");
  const [search, setSearch] = useState("");

  const fetchOrders = useCallback(async () => {
    try {
      const res = await listAdminOrders({
        status: filter === "all" ? undefined : filter,
      });
      setOrders(res.items);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load orders.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, [filter]);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchOrders();
    });
    return () => {
      active = false;
    };
  }, [fetchOrders, hasToken]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return orders;
    return orders.filter((o) => {
      const hay = [o.id, o.piece_title, o.buyer_masked, o.buyer, o.artisan_name]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }, [orders, search]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Orders</h1>
          <p className="text-sm text-neutral-muted">
            Test mode. Orders only move forward; the maker accepts, not the admin.
          </p>
        </div>

        <AdminSearchInput
          placeholder="Order, piece or buyer"
          value={search}
          onChange={setSearch}
        />
      </div>

      <AdminStateGate
        hasToken={hasToken}
        nextPath="/admin/orders"
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Orders are not available yet."
        loadingMessage="Loading orders…"
        onRetry={() => {
          setStatus("loading");
          void fetchOrders();
        }}
      >
        <div className="space-y-4">
          <AdminFilterTabs
            label="Filter orders by status"
            options={FILTERS}
            value={filter}
            onChange={setFilter}
          />

          {filtered.length === 0 ? (
            <AdminEmptyState
              message={orders.length === 0 ? "No orders yet." : "No orders match this filter."}
            />
          ) : (
            <div
              tabIndex={0}
              role="region"
              aria-labelledby="orders-table-caption"
              className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
            >
              <table className="w-full text-left border-collapse text-sm">
                <caption id="orders-table-caption" className="visually-hidden">
                  Orders with piece, maker, masked buyer, amount, channel, status, and update time
                </caption>
                <thead>
                  <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
                    <th scope="col" className="py-3 px-4 font-medium">
                      Order
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium">
                      Piece
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium">
                      Maker
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium">
                      Buyer
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium text-right">
                      Amount
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium">
                      Channel
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium">
                      Status
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium text-right">
                      Updated
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-line">
                  {filtered.map((order) => (
                    <tr key={order.id} className="hover:bg-neutral-surface">
                      <th scope="row" className="py-3 px-4 font-mono text-[13px] text-neutral-ink">
                        #{order.id.slice(0, 6)}
                      </th>
                      <td className="py-3 px-4 text-neutral-ink">
                        {order.piece_id ? (
                          <Link
                            href={`/admin/pieces/${encodeURIComponent(order.piece_id)}`}
                            className="hover:underline"
                          >
                            {order.piece_title || order.piece_id}
                          </Link>
                        ) : (
                          order.piece_title || "—"
                        )}
                      </td>
                      <td className="py-3 px-4 text-neutral-body">{order.artisan_name || "—"}</td>
                      <td className="py-3 px-4 text-neutral-body">
                        {order.buyer_masked || order.buyer || "—"}
                      </td>
                      <td className="py-3 px-4 text-right text-neutral-ink tabular-nums">
                        {formatRupees(order.amount_inr)}
                      </td>
                      <td className="py-3 px-4 text-neutral-body">{order.channel}</td>
                      <td className="py-3 px-4 text-neutral-body">{order.status}</td>
                      <td className="py-3 px-4 text-right text-neutral-muted whitespace-nowrap">
                        {order.updated_at || order.created_at
                          ? formatTimeShort(order.updated_at ?? order.created_at ?? "")
                          : "—"}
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
