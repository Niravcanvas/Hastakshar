"use client";

import { useCallback, useEffect, useId, useMemo, useState } from "react";
import { Check, CircleAlert } from "lucide-react";
import { Button } from "@/components/Button";
import {
  ApiError,
  createIdempotencyKey,
  importComparables,
  listAdminComparables,
  type AdminComparablesResponse,
  type ComparablesImportResponse,
} from "@/lib/api/admin";
import { formatRupees, formatTimeShort } from "@/lib/format";
import {
  AdminEmptyState,
  AdminFilterTabs,
  AdminKeyValueList,
  AdminSearchInput,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

export function AdminComparablesClient() {
  const hasToken = useAdminAuthRedirect("/admin/comparables");
  const fileInputId = useId();
  const [data, setData] = useState<AdminComparablesResponse | null>(null);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");
  const [craftFilter, setCraftFilter] = useState("all");
  const [search, setSearch] = useState("");

  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ComparablesImportResponse | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  const fetchComparables = useCallback(async () => {
    try {
      const res = await listAdminComparables({
        craft: craftFilter === "all" ? undefined : craftFilter,
      });
      setData(res);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load comparables.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, [craftFilter]);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchComparables();
    });
    return () => {
      active = false;
    };
  }, [fetchComparables, hasToken]);

  async function handleImport(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!csvFile || importing) return;

    setImporting(true);
    setImportError(null);
    setImportResult(null);
    try {
      const res = await importComparables(csvFile, createIdempotencyKey());
      setImportResult(res);
      setCsvFile(null);
      void fetchComparables();
    } catch (err) {
      if (err instanceof ApiError) {
        setImportError(
          err.isUnavailable ? "Comparables import is not available yet." : err.message
        );
      } else {
        setImportError("Import failed.");
      }
    } finally {
      setImporting(false);
    }
  }

  const craftTabs = useMemo(() => {
    const crafts = new Set<string>();
    for (const c of data?.coverage ?? []) crafts.add(c.craft);
    for (const item of data?.items ?? []) crafts.add(item.craft);
    return [
      { id: "all", label: "All" },
      ...Array.from(crafts).map((c) => ({ id: c, label: c })),
    ];
  }, [data]);

  const filteredItems = useMemo(() => {
    const items = data?.items ?? [];
    const q = search.trim().toLowerCase();
    return items.filter((item) => {
      if (craftFilter !== "all" && item.craft !== craftFilter) return false;
      if (!q) return true;
      const hay = [item.craft, item.material, item.source].filter(Boolean).join(" ").toLowerCase();
      return hay.includes(q);
    });
  }, [data, craftFilter, search]);

  const importPanel = (
    <aside className="space-y-8">
      {data?.coverage && data.coverage.length > 0 ? (
        <section aria-labelledby="coverage-heading" className="space-y-3">
          <h2 id="coverage-heading" className="text-base font-semibold text-neutral-ink">
            Coverage
          </h2>
          <AdminKeyValueList
            rows={data.coverage.map((c) => ({
              label: c.craft,
              value: c.count > 0 ? `${c.count} listings` : "None: no band shown",
            }))}
          />
        </section>
      ) : null}

      <section aria-labelledby="import-csv-heading" className="space-y-3">
        <h2 id="import-csv-heading" className="text-base font-semibold text-neutral-ink">
          Import a CSV
        </h2>
        <p className="text-[13px] text-neutral-muted">
          craft, material, size, price_inr, source, source_url, observed_at
        </p>

        <form onSubmit={(e) => void handleImport(e)} className="space-y-3">
          <div>
            <label htmlFor={fileInputId} className="visually-hidden">
              Comparables CSV file
            </label>
            <input
              id={fileInputId}
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] ?? null)}
              className="block w-full text-sm text-neutral-body file:mr-3 file:min-h-[44px] file:px-4 file:rounded file:border file:border-neutral-line-strong file:bg-neutral-canvas file:text-sm file:font-medium file:text-neutral-ink hover:file:bg-neutral-surface"
            />
          </div>
          <Button type="submit" variant="primary" disabled={!csvFile || importing}>
            {importing ? "Importing…" : "Import CSV"}
          </Button>
        </form>

        {importResult ? (
          <div
            role="status"
            className="rounded border border-status-haan/30 bg-status-haan-tint p-3 text-sm text-neutral-ink space-y-1"
          >
            <p className="font-medium text-status-haan inline-flex items-center gap-1.5">
              <Check size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>Imported {importResult.imported} rows</span>
            </p>
            {importResult.rejected.length > 0 ? (
              <ul className="text-[13px] text-status-na list-disc pl-5">
                {importResult.rejected.map((rej) => (
                  <li key={`${rej.row}-${rej.reason}`}>
                    Row {rej.row}: {rej.reason}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}

        {importError ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded border border-status-na/30 bg-status-na-tint p-3 text-sm text-status-na"
          >
            <CircleAlert size={16} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
            <span>{importError}</span>
          </div>
        ) : null}
      </section>

      <section aria-labelledby="last-import-heading" className="space-y-3">
        <h2 id="last-import-heading" className="text-base font-semibold text-neutral-ink">
          Last import
        </h2>
        <AdminKeyValueList
          rows={[
            {
              label: "Imported",
              value: importResult ? `${importResult.imported} rows` : "0 rows",
            },
            {
              label: "Rejected",
              value: importResult
                ? `${importResult.rejected.length} rows, with reasons`
                : "0 rows, with reasons",
            },
          ]}
        />
      </section>
    </aside>
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
            Comparable prices
          </h1>
          <p className="text-sm text-neutral-muted">
            Real listings only, each with its source and date. The market band comes from these rows.
          </p>
        </div>

        <AdminSearchInput
          placeholder="Craft, material or source"
          value={search}
          onChange={setSearch}
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_320px] gap-8 items-start">
        <div className="min-w-0">
          <AdminStateGate
            hasToken={hasToken}
            nextPath="/admin/comparables"
            status={status}
            errorMessage={errorMsg}
            unavailableMessage="Comparables list is not available yet. You can still import a CSV."
            loadingMessage="Loading comparables…"
            onRetry={() => {
              setStatus("loading");
              void fetchComparables();
            }}
          >
            <div className="space-y-4">
              <AdminFilterTabs
                label="Filter comparables by craft"
                options={craftTabs}
                value={craftFilter}
                onChange={setCraftFilter}
              />

              {filteredItems.length === 0 ? (
                <AdminEmptyState message="No comparable listings yet." />
              ) : (
                <div
                  tabIndex={0}
                  role="region"
                  aria-labelledby="comparables-table-caption"
                  className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
                >
                  <table className="w-full text-left border-collapse text-sm">
                    <caption id="comparables-table-caption" className="visually-hidden">
                      Comparable market listings with craft, material, size, price, source, and observed date
                    </caption>
                    <thead>
                      <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
                        <th scope="col" className="py-3 px-4 font-medium">
                          Craft
                        </th>
                        <th scope="col" className="py-3 px-4 font-medium">
                          Material
                        </th>
                        <th scope="col" className="py-3 px-4 font-medium">
                          Size
                        </th>
                        <th scope="col" className="py-3 px-4 font-medium text-right">
                          Price
                        </th>
                        <th scope="col" className="py-3 px-4 font-medium">
                          Source
                        </th>
                        <th scope="col" className="py-3 px-4 font-medium text-right">
                          Seen on
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-line">
                      {filteredItems.map((row, idx) => (
                        <tr key={row.id ?? idx} className="hover:bg-neutral-surface">
                          <th scope="row" className="py-3 px-4 font-medium text-neutral-ink">
                            {row.craft}
                          </th>
                          <td className="py-3 px-4 text-neutral-body">{row.material || "—"}</td>
                          <td className="py-3 px-4 text-neutral-body">{row.size || "—"}</td>
                          <td className="py-3 px-4 text-right text-neutral-ink tabular-nums">
                            {formatRupees(row.price_inr)}
                          </td>
                          <td className="py-3 px-4 text-neutral-body">{row.source}</td>
                          <td className="py-3 px-4 text-right text-neutral-muted whitespace-nowrap">
                            {row.observed_at ? formatTimeShort(row.observed_at) : "—"}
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

        {hasToken && status !== "forbidden" ? importPanel : null}
      </div>
    </div>
  );
}
