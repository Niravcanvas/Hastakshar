"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { listAdminApprovals, type AdminApproval } from "@/lib/api/admin";
import { formatTimeShort } from "@/lib/format";
import { ApprovalsTable, mapApprovalDecision } from "./ApprovalsTable";
import {
  AdminFilterTabs,
  AdminKeyValueList,
  AdminSearchInput,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

type FilterOption = "all" | "haan" | "na" | "unclear" | "voice" | "button";

const FILTERS: readonly { id: FilterOption; label: string }[] = [
  { id: "all", label: "All" },
  { id: "haan", label: "Haan" },
  { id: "na", label: "Na" },
  { id: "unclear", label: "Unclear" },
  { id: "voice", label: "Voice" },
  { id: "button", label: "Button" },
];

function formatTerms(row: AdminApproval): string {
  const parts: string[] = [];
  if (row.payload) {
    for (const [key, val] of Object.entries(row.payload)) {
      parts.push(`${key} ${String(val)}`);
    }
  }
  if (row.piece_title) {
    parts.push(`piece ${row.piece_title}`);
  }
  return parts.join(" · ") || row.kind || row.proposal_id;
}

export function ApprovalsLogClient() {
  const hasToken = useAdminAuthRedirect("/admin/approvals");
  const [filter, setFilter] = useState<FilterOption>("all");
  const [search, setSearch] = useState("");
  const [items, setItems] = useState<AdminApproval[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");

  const fetchApprovals = useCallback(async () => {
    try {
      const res = await listAdminApprovals({ limit: 100 });
      setItems(res.items);
      setSelectedId((prev) =>
        prev && res.items.some((item) => item.id === prev) ? prev : (res.items[0]?.id ?? null)
      );
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load approvals log.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, []);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchApprovals();
    });
    return () => {
      active = false;
    };
  }, [fetchApprovals, hasToken]);

  const rows = useMemo(() => {
    const q = search.trim().toLowerCase();
    return items.filter((row) => {
      if (filter === "haan" && mapApprovalDecision(row.decision) !== "haan") return false;
      if (filter === "na" && mapApprovalDecision(row.decision) !== "na") return false;
      if (filter === "unclear" && mapApprovalDecision(row.decision) !== "waiting") return false;
      if (filter === "voice" && row.channel.toLowerCase() !== "voice") return false;
      if (filter === "button" && row.channel.toLowerCase() !== "button") return false;
      if (!q) return true;
      const hay = [row.artisan_name, row.artisan_id, row.payload_hash, row.piece_title]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }, [filter, items, search]);

  const selected = rows.find((r) => r.id === selectedId) ?? rows[0] ?? null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
            Approvals log
          </h1>
          <p className="text-sm text-neutral-muted">
            Append only. Every haan, na and unclear reply, with the hash of the terms that were read out.
          </p>
        </div>

        <AdminSearchInput placeholder="Maker or hash" value={search} onChange={setSearch} />
      </div>

      <AdminStateGate
        hasToken={hasToken}
        nextPath="/admin/approvals"
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Approvals log is not available yet."
        loadingMessage="Loading approvals log…"
        onRetry={() => {
          setStatus("loading");
          void fetchApprovals();
        }}
      >
        <div className="space-y-4">
          <AdminFilterTabs
            label="Filter approvals by decision or channel"
            options={FILTERS}
            value={filter}
            onChange={setFilter}
          />

          <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_340px] gap-8 items-start">
            <ApprovalsTable
              rows={rows}
              selectedId={selected?.id ?? null}
              onSelect={(row) => setSelectedId(row.id)}
            />

            {selected ? (
              <aside aria-labelledby="selected-approval-heading" className="space-y-3">
                <h2
                  id="selected-approval-heading"
                  className="text-base font-semibold text-neutral-ink"
                >
                  Selected: {formatTimeShort(selected.created_at)}
                </h2>
                <AdminKeyValueList
                  rows={[
                    {
                      label: "Read out",
                      value: selected.spoken_summary || "—",
                    },
                    {
                      label: "Maker said",
                      value: (
                        <span lang={selected.utterance_lang ?? undefined}>
                          {selected.utterance_native || selected.decision}
                        </span>
                      ),
                    },
                    {
                      label: "Terms",
                      value: formatTerms(selected),
                    },
                    {
                      label: "Hash read out",
                      value: (
                        <span className="font-mono text-[13px]">
                          {selected.payload_hash.slice(0, 8)}…
                        </span>
                      ),
                    },
                    {
                      label: "Hash executed",
                      value:
                        selected.proposal_status?.toLowerCase() === "approved"
                          ? `${selected.payload_hash.slice(0, 8)}… matches`
                          : "—",
                    },
                    {
                      label: "Channel",
                      value: selected.channel,
                    },
                  ]}
                />
              </aside>
            ) : null}
          </div>
        </div>
      </AdminStateGate>
    </div>
  );
}
