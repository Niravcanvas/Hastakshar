"use client";

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import { Button, LinkButton } from "@/components/Button";
import { ApiError, listAdminArtisans, type AdminArtisan } from "@/lib/api";
import { hasSession, setUnauthorizedRedirectHandler, subscribeSession } from "@/lib/session";

export function AdminArtisansClient() {
  const router = useRouter();
  const hasToken = useSyncExternalStore(subscribeSession, hasSession, () => false);
  const [artisans, setArtisans] = useState<AdminArtisan[]>([]);
  const [status, setStatus] = useState<
    "loading" | "ready" | "forbidden" | "unavailable" | "error"
  >("loading");
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    setUnauthorizedRedirectHandler((path) => {
      router.replace(`${path}?next=/admin/artisans`);
    });
    return () => {
      setUnauthorizedRedirectHandler(null);
    };
  }, [router]);

  const fetchArtisans = useCallback(async () => {
    try {
      const res = await listAdminArtisans();
      setArtisans(res.items);
      setStatus("ready");
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 403) {
          setStatus("forbidden");
        } else if (err.isUnavailable || err.isNetworkError) {
          setStatus("unavailable");
        } else {
          setStatus("error");
          setErrorMsg(err.message);
        }
      } else {
        setStatus("error");
        setErrorMsg("Could not load artisans.");
      }
    }
  }, []);

  const loadArtisans = useCallback(async () => {
    if (!hasToken) return;
    setStatus("loading");
    await fetchArtisans();
  }, [fetchArtisans, hasToken]);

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

  if (!hasToken) {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-6 space-y-4">
        <p className="text-sm text-neutral-body">
          Sign in with an admin phone number to view registered artisans.
        </p>
        <LinkButton href="/signin?next=/admin/artisans" variant="primary">
          Sign in
        </LinkButton>
      </div>
    );
  }

  if (status === "forbidden") {
    return (
      <div className="border border-status-na/30 rounded bg-status-na-tint p-6 text-sm text-status-na">
        Admin access required.
      </div>
    );
  }

  if (status === "loading") {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-6 text-sm text-neutral-muted" role="status">
        Loading artisans…
      </div>
    );
  }

  if (status === "unavailable") {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-6 space-y-3">
        <p className="text-sm font-medium text-neutral-ink">
          Artisans directory is not available yet.
        </p>
        <Button variant="secondary" onClick={() => void loadArtisans()}>
          Retry
        </Button>
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="border border-status-na/30 rounded bg-status-na-tint p-6 space-y-3 text-status-na">
        <p className="text-sm font-medium">{errorMsg}</p>
        <Button variant="secondary" onClick={() => void loadArtisans()}>
          Retry
        </Button>
      </div>
    );
  }

  if (artisans.length === 0) {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-6 text-sm text-neutral-muted">
        No artisans registered yet.
      </div>
    );
  }

  return (
    <div
      tabIndex={0}
      role="region"
      aria-labelledby="artisans-table-caption"
      className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
    >
      <table className="w-full text-left border-collapse text-sm">
        <caption id="artisans-table-caption" className="visually-hidden">
          Registered artisans, cluster, craft, locale, and published / total pieces count
        </caption>
        <thead>
          <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
            <th scope="col" className="py-3 px-4 font-medium">
              Artisan
            </th>
            <th scope="col" className="py-3 px-4 font-medium">
              Cluster
            </th>
            <th scope="col" className="py-3 px-4 font-medium">
              Craft
            </th>
            <th scope="col" className="py-3 px-4 font-medium">
              Language
            </th>
            <th scope="col" className="py-3 px-4 font-medium text-right">
              Published / pieces
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-neutral-line">
          {artisans.map((artisan) => (
            <tr key={artisan.id} className="hover:bg-neutral-surface">
              <th scope="row" className="py-3 px-4 font-medium text-neutral-ink">
                {artisan.name_en || artisan.name_native || artisan.id}
              </th>
              <td className="py-3 px-4 text-neutral-body">{artisan.cluster || "—"}</td>
              <td className="py-3 px-4 text-neutral-body">{artisan.craft || "—"}</td>
              <td className="py-3 px-4 text-neutral-body">{artisan.locale}</td>
              <td className="py-3 px-4 text-right font-medium text-neutral-ink tabular-nums">
                {artisan.pieces_count !== undefined
                  ? `${artisan.published_count ?? 0} / ${artisan.pieces_count}`
                  : (artisan.approved_count ?? "—")}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
