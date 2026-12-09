"use client";

import { useCallback, useEffect, useState } from "react";
import { getAdminSettings, type AdminSettingsResponse } from "@/lib/api/admin";
import {
  AdminKeyValueList,
  AdminStateGate,
  classifyAdminError,
  useAdminAuthRedirect,
  type AdminLoadStatus,
} from "./AdminUI";

export function AdminSettingsClient() {
  const hasToken = useAdminAuthRedirect("/admin/settings");
  const [settings, setSettings] = useState<AdminSettingsResponse | null>(null);
  const [status, setStatus] = useState<AdminLoadStatus>("loading");
  const [errorMsg, setErrorMsg] = useState("");

  const fetchSettings = useCallback(async () => {
    try {
      const res = await getAdminSettings();
      setSettings(res);
      setStatus("ready");
    } catch (err) {
      const classified = classifyAdminError(err, "Could not load settings.");
      setStatus(classified.status);
      setErrorMsg(classified.message);
    }
  }, []);

  useEffect(() => {
    if (!hasToken) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchSettings();
    });
    return () => {
      active = false;
    };
  }, [fetchSettings, hasToken]);

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Settings</h1>
        <p className="text-sm text-neutral-muted">
          Set on the server. Shown here so nobody has to guess.
        </p>
      </header>

      <AdminStateGate
        hasToken={hasToken}
        nextPath="/admin/settings"
        status={status}
        errorMessage={errorMsg}
        unavailableMessage="Settings endpoint is not available yet."
        loadingMessage="Loading settings…"
        onRetry={() => {
          setStatus("loading");
          void fetchSettings();
        }}
      >
        {settings ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
            <div className="space-y-8">
              <section aria-labelledby="modes-heading" className="space-y-3">
                <h2 id="modes-heading" className="text-base font-semibold text-neutral-ink">
                  Modes
                </h2>
                <AdminKeyValueList
                  rows={[
                    { label: "Environment", value: settings.environment || "—" },
                    {
                      label: "Demo OTP",
                      value:
                        settings.demo_otp === true
                          ? "On: no SMS is sent"
                          : settings.demo_otp === false
                            ? "Off"
                            : "—",
                    },
                    { label: "Payments", value: settings.payments_mode || "—" },
                    { label: "ONDC", value: settings.ondc_mode || "—" },
                  ]}
                />
              </section>

              <section aria-labelledby="rules-heading" className="space-y-3">
                <h2 id="rules-heading" className="text-base font-semibold text-neutral-ink">
                  Rules in force
                </h2>
                <AdminKeyValueList
                  rows={[
                    {
                      label: "Bulk minimum",
                      value: settings.bulk_minimum_multiplier
                        ? `cost floor × ${settings.bulk_minimum_multiplier}`
                        : "—",
                    },
                    {
                      label: "Proposal expires",
                      value: settings.proposal_ttl_hours
                        ? `${settings.proposal_ttl_hours} hours`
                        : "—",
                    },
                    {
                      label: "Longest recording",
                      value: settings.max_recording_seconds
                        ? `${settings.max_recording_seconds} s`
                        : "—",
                    },
                  ]}
                />
              </section>
            </div>

            <div className="space-y-8">
              <section aria-labelledby="admins-heading" className="space-y-3">
                <h2 id="admins-heading" className="text-base font-semibold text-neutral-ink">
                  Admins
                </h2>
                <AdminKeyValueList
                  rows={[
                    {
                      label: "Phone",
                      value:
                        settings.admin_phones_masked.length > 0
                          ? settings.admin_phones_masked.join(", ")
                          : "—",
                    },
                    { label: "Added by", value: "Server configuration" },
                  ]}
                />
              </section>

              <section aria-labelledby="demo-data-heading" className="space-y-3">
                <h2 id="demo-data-heading" className="text-base font-semibold text-neutral-ink">
                  Demo data
                </h2>
                <AdminKeyValueList
                  rows={[
                    {
                      label: "Fixture rows",
                      value: settings.fixtures_hidden ? "Hidden" : "Shown",
                    },
                  ]}
                />
              </section>
            </div>
          </div>
        ) : null}
      </AdminStateGate>
    </div>
  );
}
