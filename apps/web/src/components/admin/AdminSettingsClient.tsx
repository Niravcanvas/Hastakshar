"use client";

import { useEffect, useId, useState } from "react";
import { Check, CircleAlert, Upload } from "lucide-react";
import { Button } from "@/components/Button";
import { StatusPill } from "@/components/StatusPill";
import {
  ApiError,
  createIdempotencyKey,
  getReadyz,
  importComparables,
  type ComparablesImportResponse,
} from "@/lib/api";

export function AdminSettingsClient() {
  const fileInputId = useId();
  const [readyStatus, setReadyStatus] = useState<"checking" | "ok" | "unavailable">("checking");
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ComparablesImportResponse | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  useEffect(() => {
    void getReadyz()
      .then(() => setReadyStatus("ok"))
      .catch(() => setReadyStatus("unavailable"));
  }, []);

  async function handleImport(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!csvFile || importing) return;

    setImporting(true);
    setImportError(null);
    setImportResult(null);
    try {
      const res = await importComparables(csvFile, createIdempotencyKey());
      setImportResult(res);
    } catch (err) {
      if (err instanceof ApiError) {
        setImportError(err.isUnavailable ? "Comparables import is not available yet." : err.message);
      } else {
        setImportError("Import failed.");
      }
    } finally {
      setImporting(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="border border-neutral-line rounded bg-neutral-canvas p-5 flex items-center justify-between gap-4">
        <div className="space-y-1">
          <h2 className="text-base font-semibold text-neutral-ink">API readiness</h2>
          <p className="text-sm text-neutral-body">
            Live check of database, Redis, and object storage via <span className="font-mono">/readyz</span>.
          </p>
        </div>
        <StatusPill
          status={readyStatus === "ok" ? "haan" : readyStatus === "checking" ? "waiting" : "na"}
          label={
            readyStatus === "ok"
              ? "Ready"
              : readyStatus === "checking"
                ? "Checking"
                : "Unavailable"
          }
        />
      </section>

      <section className="border border-neutral-line rounded bg-neutral-canvas p-5 space-y-4">
        <div className="space-y-1">
          <h2 className="text-base font-semibold text-neutral-ink">Import market comparables</h2>
          <p className="text-sm text-neutral-body">
            Upload CSV (<span className="font-mono">craft, material, size, price_inr, source, source_url, observed_at</span>) validated row by row.
          </p>
        </div>

        <form onSubmit={(e) => void handleImport(e)} className="flex flex-col sm:flex-row sm:items-end gap-3">
          <div className="flex-1 space-y-1">
            <label htmlFor={fileInputId} className="block text-sm font-medium text-neutral-ink">
              Comparables CSV file
            </label>
            <input
              id={fileInputId}
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] ?? null)}
              className="block w-full text-sm text-neutral-body file:mr-3 file:py-2 file:px-3 file:rounded file:border file:border-neutral-line-strong file:bg-neutral-surface file:text-sm file:font-medium file:text-neutral-ink"
            />
          </div>
          <Button type="submit" variant="primary" disabled={!csvFile || importing}>
            <Upload size={18} strokeWidth={1.75} aria-hidden="true" />
            <span>{importing ? "Importing…" : "Import CSV"}</span>
          </Button>
        </form>

        {importResult ? (
          <div
            role="status"
            className="rounded border border-status-haan/30 bg-status-haan-tint p-3 text-sm text-neutral-ink space-y-1"
          >
            <p className="font-semibold text-status-haan inline-flex items-center gap-1.5">
              <Check size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>
                Imported {importResult.imported} rows ({importResult.rejected.length} rejected)
              </span>
            </p>
          </div>
        ) : null}

        {importError ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded border border-status-na/30 bg-status-na-tint p-3 text-sm text-status-na font-medium"
          >
            <CircleAlert size={16} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
            <span>{importError}</span>
          </div>
        ) : null}
      </section>
    </div>
  );
}
