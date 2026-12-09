"use client";

import { useEffect, useState } from "react";
import { ApiError, getProvenanceKey, type ProvenanceKeyResponse } from "@/lib/api";

type KeyState =
  | { status: "loading" }
  | { status: "ready"; data: ProvenanceKeyResponse }
  | { status: "unavailable"; message: string };

export function VerifyKeyCard() {
  const [state, setState] = useState<KeyState>({ status: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    getProvenanceKey({ signal: controller.signal })
      .then((data) => {
        setState({ status: "ready", data });
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        if (err instanceof ApiError) {
          setState({
            status: "unavailable",
            message: err.isUnavailable
              ? "Public key is not available yet."
              : "Could not load public key.",
          });
          return;
        }
        setState({ status: "unavailable", message: "Public key is not available yet." });
      });

    return () => controller.abort();
  }, []);

  return (
    <section
      aria-label="Provenance public key"
      className="rounded border border-neutral-line bg-neutral-surface p-5 space-y-2"
    >
      <div className="text-[13px] font-medium text-neutral-muted">Public key</div>

      {state.status === "loading" && (
        <p className="text-sm text-neutral-muted">Loading from /public/provenance/key…</p>
      )}

      {state.status === "unavailable" && (
        <p className="text-sm text-neutral-body">{state.message}</p>
      )}

      {state.status === "ready" && (
        <div className="space-y-2">
          <div className="text-sm font-medium text-neutral-ink font-mono break-all">
            {state.data.key_id}
          </div>
          <p className="text-xs text-neutral-muted font-mono break-all">
            {state.data.public_key}
          </p>
          <p className="text-xs text-neutral-muted">Loaded from /public/provenance/key</p>
        </div>
      )}
    </section>
  );
}
