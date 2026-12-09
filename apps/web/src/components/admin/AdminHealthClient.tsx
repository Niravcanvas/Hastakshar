"use client";

import { useEffect, useState } from "react";
import { getReadyz, type ReadyzResponse } from "@/lib/api/admin";
import { formatTimeShort } from "@/lib/format";
import { AdminKeyValueList } from "./AdminUI";

const SERVICES = [
  { key: "db", altKey: "database", label: "Database", usedFor: "Everything" },
  { key: "redis", altKey: "redis", label: "Redis", usedFor: "Sessions, rate limits" },
  { key: "storage", altKey: "storage", label: "Storage", usedFor: "Photos and audio" },
  { key: "groq", altKey: "groq", label: "Groq", usedFor: "Understanding and wording" },
  { key: "sarvam", altKey: "sarvam", label: "Sarvam", usedFor: "Speech in and out" },
  { key: "razorpay", altKey: "razorpay", label: "Razorpay", usedFor: "Test payments" },
] as const;

export function AdminHealthClient() {
  const [readyz, setReadyz] = useState<ReadyzResponse | null>(null);
  const [checkedAt, setCheckedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    void getReadyz()
      .then((res) => {
        if (!active) return;
        setReadyz(res);
        setCheckedAt(formatTimeShort(new Date().toISOString()));
      })
      .catch(() => {
        if (!active) return;
        setReadyz(null);
        setCheckedAt(formatTimeShort(new Date().toISOString()));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-8">
      <header className="space-y-1">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Health</h1>
        <p className="text-sm text-neutral-muted">What the server can reach right now.</p>
      </header>

      <div
        tabIndex={0}
        role="region"
        aria-label="Service readiness"
        className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
      >
        <table className="w-full text-left border-collapse text-sm">
          <thead>
            <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
              <th scope="col" className="py-3 px-4 font-medium">
                Service
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                Used for
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                State
              </th>
              <th scope="col" className="py-3 px-4 font-medium text-right">
                Last checked
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-line">
            {SERVICES.map((svc) => {
              const rawState =
                readyz?.checks?.[svc.key] ?? readyz?.checks?.[svc.altKey] ?? null;
              const stateLabel = loading
                ? "Checking…"
                : rawState
                  ? rawState
                  : "—";
              return (
                <tr key={svc.key}>
                  <th scope="row" className="py-3 px-4 font-medium text-neutral-ink">
                    {svc.label}
                  </th>
                  <td className="py-3 px-4 text-neutral-body">{svc.usedFor}</td>
                  <td className="py-3 px-4 text-neutral-body">{stateLabel}</td>
                  <td className="py-3 px-4 text-right text-neutral-muted tabular-nums">
                    {rawState && checkedAt ? checkedAt : "—"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-start">
        <section aria-labelledby="fallbacks-heading" className="space-y-3">
          <h2 id="fallbacks-heading" className="text-base font-semibold text-neutral-ink">
            Fallbacks, last 24 h
          </h2>
          <AdminKeyValueList
            rows={[
              { label: "Speech to text on backup", value: "—" },
              { label: "Replies sent as text only", value: "—" },
            ]}
          />
        </section>

        <section aria-labelledby="rate-limits-heading" className="space-y-3">
          <h2 id="rate-limits-heading" className="text-base font-semibold text-neutral-ink">
            Rate limits hit
          </h2>
          <AdminKeyValueList
            rows={[
              { label: "OTP requests", value: "—" },
              { label: "Public forms", value: "—" },
            ]}
          />
        </section>
      </div>
    </div>
  );
}
