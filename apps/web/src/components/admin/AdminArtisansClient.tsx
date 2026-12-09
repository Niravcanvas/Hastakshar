"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { listAdminArtisans, type AdminArtisan } from "@/lib/api/admin";
import {
  AdminEmptyState,
  AdminFilterTabs,
  AdminSearchInput,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

type ArtisanFilter = "all" | "onboarded" | "onboarding" | "fixtures_hidden";

const FILTERS: readonly { id: ArtisanFilter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "onboarded", label: "Onboarded" },
  { id: "onboarding", label: "Onboarding" },
  { id: "fixtures_hidden", label: "Fixtures hidden" },
];

function formatJoined(iso?: string): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" }).format(d);
}

export function AdminArtisansClient() {
  const hasToken = useAdminAuthRedirect("/admin/artisans");
  const [artisans, setArtisans] = useState<AdminArtisan[]>([]);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");
  const [filter, setFilter] = useState<ArtisanFilter>("all");
  const [search, setSearch] = useState("");

  const hideFixtures = filter === "fixtures_hidden";

  const fetchArtisans = useCallback(async () => {
    try {
      const res = await listAdminArtisans({ hide_fixtures: hideFixtures });
      setArtisans(res.items);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load artisans.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, [hideFixtures]);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchArtisans();
    });
    return () => {
      active = false;
    };
  }, [fetchArtisans, hasToken]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return artisans.filter((a) => {
      if (filter === "onboarded" && !a.onboarded) return false;
      if (filter === "onboarding" && a.onboarded) return false;
      if (filter === "fixtures_hidden" && a.is_fixture) return false;
      if (!q) return true;
      const hay = [a.name_en, a.name_native, a.craft, a.cluster, a.village]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }, [artisans, filter, search]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Artisans</h1>
          <p className="text-sm text-neutral-muted">Phone numbers are masked.</p>
        </div>

        <AdminSearchInput
          placeholder="Name, craft or cluster"
          value={search}
          onChange={setSearch}
        />
      </div>

      <AdminStateGate
        hasToken={hasToken}
        nextPath="/admin/artisans"
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Artisans directory is not available yet."
        loadingMessage="Loading artisans…"
        onRetry={() => {
          setStatus("loading");
          void fetchArtisans();
        }}
      >
        <div className="space-y-4">
          <AdminFilterTabs
            label="Filter artisans"
            options={FILTERS}
            value={filter}
            onChange={setFilter}
          />

          {filtered.length === 0 ? (
            <AdminEmptyState
              message={
                artisans.length === 0 ? "No artisans registered yet." : "No artisans match this filter."
              }
            />
          ) : (
            <div
              tabIndex={0}
              role="region"
              aria-labelledby="artisans-table-caption"
              className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
            >
              <table className="w-full text-left border-collapse text-sm">
                <caption id="artisans-table-caption" className="visually-hidden">
                  Registered artisans with masked phone numbers, language, craft, cluster, looms, and piece counts
                </caption>
                <thead>
                  <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
                    <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
                      Name
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
                      Phone
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
                      Language
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
                      Craft
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium whitespace-nowrap">
                      Cluster
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium text-right whitespace-nowrap">
                      Looms
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium text-right whitespace-nowrap">
                      Pieces
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium text-right whitespace-nowrap">
                      Published
                    </th>
                    <th scope="col" className="py-3 px-4 font-medium text-right whitespace-nowrap">
                      Joined
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-line">
                  {filtered.map((artisan) => (
                    <tr key={artisan.id} className="hover:bg-neutral-surface">
                      <th scope="row" className="py-3 px-4 font-medium text-neutral-ink whitespace-nowrap">
                        <Link
                          href={`/admin/artisans/${encodeURIComponent(artisan.id)}`}
                          className="hover:underline text-neutral-ink"
                        >
                          {artisan.name_en || artisan.name_native || artisan.id}
                        </Link>
                      </th>
                      <td className="py-3 px-4 text-neutral-muted tabular-nums whitespace-nowrap">
                        {artisan.phone_masked || "—"}
                      </td>
                      <td className="py-3 px-4 text-neutral-body whitespace-nowrap">
                        {artisan.locale}
                      </td>
                      <td className="py-3 px-4 text-neutral-body whitespace-nowrap">
                        {artisan.craft || "—"}
                      </td>
                      <td className="py-3 px-4 text-neutral-body whitespace-nowrap">
                        {artisan.cluster || "—"}
                      </td>
                      <td className="py-3 px-4 text-right text-neutral-body tabular-nums">
                        {artisan.looms ?? "—"}
                      </td>
                      <td className="py-3 px-4 text-right text-neutral-ink tabular-nums">
                        {artisan.pieces_count ?? "—"}
                      </td>
                      <td className="py-3 px-4 text-right text-neutral-ink tabular-nums">
                        {artisan.published_count ?? "—"}
                      </td>
                      <td className="py-3 px-4 text-right text-neutral-muted whitespace-nowrap">
                        {formatJoined(artisan.created_at)}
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
