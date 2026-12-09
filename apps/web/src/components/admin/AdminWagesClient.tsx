"use client";

import { useCallback, useEffect, useId, useState } from "react";
import { Check, CircleAlert } from "lucide-react";
import { Button } from "@/components/Button";
import {
  ApiError,
  listAdminWages,
  upsertAdminWage,
  type AdminWageRow,
} from "@/lib/api/admin";
import { formatOptionalRupees } from "@/lib/format";
import {
  AdminEmptyState,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

export function AdminWagesClient() {
  const hasToken = useAdminAuthRedirect("/admin/wages");
  const stateId = useId();
  const rateId = useId();
  const sourceId = useId();
  const observedId = useId();

  const [wages, setWages] = useState<AdminWageRow[]>([]);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");

  const [stateName, setStateName] = useState("");
  const [rateInr, setRateInr] = useState("");
  const [source, setSource] = useState("");
  const [observedOn, setObservedOn] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  const fetchWages = useCallback(async () => {
    try {
      const res = await listAdminWages();
      setWages(res.items);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load wage table.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, []);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchWages();
    });
    return () => {
      active = false;
    };
  }, [fetchWages, hasToken]);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!stateName.trim() || !rateInr.trim() || !source.trim() || !observedOn.trim() || saving) {
      return;
    }

    setSaving(true);
    setSaveMessage(null);
    setSaveError(null);
    try {
      const updated = await upsertAdminWage({
        state: stateName.trim(),
        rate_inr_hr: rateInr.trim(),
        source: source.trim(),
        observed_on: observedOn.trim(),
      });
      setSaveMessage(`Saved rate for ${updated.state}.`);
      setStateName("");
      setRateInr("");
      setSource("");
      setObservedOn("");
      void fetchWages();
    } catch (err) {
      if (err instanceof ApiError) {
        setSaveError(err.isUnavailable ? "Saving wage rates is not available yet." : err.message);
      } else {
        setSaveError("Could not save wage rate.");
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Wage table</h1>
        <p className="text-sm text-neutral-muted">
          Minimum skilled wage per hour by state, with its source. Used when a maker has not set a wage.
        </p>
      </header>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_320px] gap-8 items-start">
        <div className="min-w-0">
          <AdminStateGate
            hasToken={hasToken}
            nextPath="/admin/wages"
            status={status}
            errorMessage={errorMsg}
            unavailableMessage="Wage table is not available yet."
            loadingMessage="Loading wage table…"
            onRetry={() => {
              setStatus("loading");
              void fetchWages();
            }}
          >
            {wages.length === 0 ? (
              <AdminEmptyState message="No state wage rates recorded yet." />
            ) : (
              <div
                tabIndex={0}
                role="region"
                aria-labelledby="wages-table-caption"
                className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
              >
                <table className="w-full text-left border-collapse text-sm">
                  <caption id="wages-table-caption" className="visually-hidden">
                    Minimum skilled wage per hour by state, source, and observed date
                  </caption>
                  <thead>
                    <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
                      <th scope="col" className="py-3 px-4 font-medium">
                        State
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium">
                        Per hour
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium">
                        Source
                      </th>
                      <th scope="col" className="py-3 px-4 font-medium text-right">
                        Observed
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-line">
                    {wages.map((row) => (
                      <tr key={row.state} className="hover:bg-neutral-surface">
                        <th scope="row" className="py-3 px-4 font-medium text-neutral-ink">
                          {row.state}
                        </th>
                        <td className="py-3 px-4 text-neutral-ink tabular-nums">
                          {formatOptionalRupees(row.rate_inr_hr)}
                        </td>
                        <td className="py-3 px-4 text-neutral-body">{row.source || "—"}</td>
                        <td className="py-3 px-4 text-right text-neutral-muted whitespace-nowrap">
                          {row.observed_on || "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </AdminStateGate>
        </div>

        {hasToken && status !== "forbidden" ? (
          <section aria-labelledby="wage-form-heading" className="space-y-4">
            <h2 id="wage-form-heading" className="visually-hidden">
              Update state wage rate
            </h2>
            <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
              <div className="space-y-1">
                <label htmlFor={stateId} className="block text-sm font-medium text-neutral-ink">
                  State
                </label>
                <input
                  id={stateId}
                  type="text"
                  required
                  value={stateName}
                  onChange={(e) => setStateName(e.target.value)}
                  placeholder="Choose a state"
                  className="w-full min-h-[44px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-sm text-neutral-ink placeholder:text-neutral-muted"
                />
              </div>

              <div className="space-y-1">
                <label htmlFor={rateId} className="block text-sm font-medium text-neutral-ink">
                  Rate per hour (₹)
                </label>
                <input
                  id={rateId}
                  type="number"
                  step="0.01"
                  min="1"
                  required
                  value={rateInr}
                  onChange={(e) => setRateInr(e.target.value)}
                  placeholder="From the notification"
                  className="w-full min-h-[44px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-sm text-neutral-ink placeholder:text-neutral-muted"
                />
              </div>

              <div className="space-y-1">
                <label htmlFor={sourceId} className="block text-sm font-medium text-neutral-ink">
                  Source
                </label>
                <input
                  id={sourceId}
                  type="text"
                  required
                  value={source}
                  onChange={(e) => setSource(e.target.value)}
                  placeholder="Notification number or link"
                  className="w-full min-h-[44px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-sm text-neutral-ink placeholder:text-neutral-muted"
                />
              </div>

              <div className="space-y-1">
                <label htmlFor={observedId} className="block text-sm font-medium text-neutral-ink">
                  Observed on
                </label>
                <input
                  id={observedId}
                  type="date"
                  required
                  value={observedOn}
                  onChange={(e) => setObservedOn(e.target.value)}
                  className="w-full min-h-[44px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-sm text-neutral-ink"
                />
              </div>

              <Button type="submit" variant="primary" disabled={saving}>
                {saving ? "Saving…" : "Save rate"}
              </Button>
            </form>

            {saveMessage ? (
              <p
                role="status"
                className="text-sm font-medium text-status-haan inline-flex items-center gap-1.5"
              >
                <Check size={16} strokeWidth={1.75} aria-hidden="true" />
                <span>{saveMessage}</span>
              </p>
            ) : null}

            {saveError ? (
              <p role="alert" className="text-sm text-status-na inline-flex items-start gap-1.5">
                <CircleAlert size={16} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
                <span>{saveError}</span>
              </p>
            ) : null}
          </section>
        ) : null}
      </div>
    </div>
  );
}
