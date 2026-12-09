"use client";

import { useEffect, useId, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import { Button, LinkButton } from "@/components/Button";
import { StateArt } from "@/components/StateArt";
import { ApiError } from "@/lib/api";
import { hasSession, setUnauthorizedRedirectHandler, subscribeSession } from "@/lib/session";
import { cn } from "@/lib/utils";
import { AdminForbiddenState } from "./AdminForbiddenState";

export type AdminLoadStatus = "loading" | "ready" | "forbidden" | "unavailable" | "error";

export function classifyAdminError(err: unknown, fallbackMessage: string): {
  status: Exclude<AdminLoadStatus, "loading" | "ready">;
  message: string;
} {
  if (err instanceof ApiError) {
    if (err.status === 403) {
      return { status: "forbidden", message: err.message };
    }
    if (err.isUnavailable || err.isNetworkError) {
      return { status: "unavailable", message: err.message };
    }
    return { status: "error", message: err.message };
  }
  return { status: "error", message: fallbackMessage };
}

export function useAdminAuthRedirect(nextPath: string): boolean {
  const router = useRouter();
  const hasToken = useSyncExternalStore(subscribeSession, hasSession, () => false);

  useEffect(() => {
    setUnauthorizedRedirectHandler((path) => {
      router.replace(`${path}?next=${encodeURIComponent(nextPath)}`);
    });
    return () => {
      setUnauthorizedRedirectHandler(null);
    };
  }, [nextPath, router]);

  return hasToken;
}

export function AdminSignInPrompt({ nextPath }: { nextPath: string }) {
  return (
    <div className="border border-neutral-line rounded bg-neutral-surface p-6 space-y-4 max-w-lg">
      <h2 className="text-lg font-semibold text-neutral-ink">Admin sign-in required</h2>
      <p className="text-sm text-neutral-body">
        Sign in with an allowlisted admin phone number to view this page.
      </p>
      <LinkButton href={`/signin?next=${encodeURIComponent(nextPath)}`} variant="primary">
        Sign in
      </LinkButton>
    </div>
  );
}

export function AdminStateGate({
  hasToken,
  nextPath,
  status,
  errorMessage,
  unavailableMessage = "Not available yet.",
  loadingMessage = "Loading…",
  forbiddenTitle,
  forbiddenDetail,
  onRetry,
  children,
}: {
  hasToken: boolean;
  nextPath: string;
  status: AdminLoadStatus;
  errorMessage?: string;
  unavailableMessage?: string;
  loadingMessage?: string;
  forbiddenTitle?: string;
  forbiddenDetail?: string;
  onRetry?: () => void;
  children: React.ReactNode;
}) {
  if (!hasToken) {
    return <AdminSignInPrompt nextPath={nextPath} />;
  }

  if (status === "forbidden") {
    return (
      <AdminForbiddenState
        title={forbiddenTitle}
        detail={forbiddenDetail}
        switchHref={`/signin?next=${nextPath}`}
      />
    );
  }

  if (status === "loading") {
    return (
      <div
        className="border border-neutral-line rounded bg-neutral-surface p-6 text-sm text-neutral-muted"
        role="status"
      >
        {loadingMessage}
      </div>
    );
  }

  if (status === "unavailable") {
    return (
      <div className="border border-neutral-line rounded bg-neutral-surface p-6 space-y-3">
        <p className="text-sm font-medium text-neutral-ink">{unavailableMessage}</p>
        {onRetry ? (
          <Button variant="secondary" onClick={onRetry}>
            Retry
          </Button>
        ) : null}
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="border border-status-na/30 rounded bg-status-na-tint p-6 space-y-3 text-status-na">
        <p className="text-sm font-medium">{errorMessage || "Something went wrong."}</p>
        {onRetry ? (
          <Button variant="secondary" onClick={onRetry}>
            Retry
          </Button>
        ) : null}
      </div>
    );
  }

  return <>{children}</>;
}

export function AdminEmptyState({
  message,
  showArt = false,
}: {
  message: string;
  showArt?: boolean;
}) {
  return (
    <div className="border border-neutral-line rounded bg-neutral-surface p-6 space-y-4">
      {showArt ? (
        <div className="max-w-[180px] mx-auto">
          <StateArt name="unboxing" />
        </div>
      ) : null}
      <p className={cn("text-sm text-neutral-muted", showArt && "text-center")}>{message}</p>
    </div>
  );
}

export function AdminFilterTabs<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly { id: T; label: string }[];
  value: T;
  onChange: (next: T) => void;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="flex flex-wrap items-center gap-6 border-b border-neutral-line"
    >
      {options.map((opt) => {
        const active = value === opt.id;
        return (
          <button
            key={opt.id}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(opt.id)}
            className={cn(
              "min-h-[44px] py-2 text-sm transition-colors border-b-2 -mb-px",
              active
                ? "border-neutral-ink text-neutral-ink font-medium"
                : "border-transparent text-neutral-muted hover:text-neutral-ink"
            )}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}

export function AdminSearchInput({
  label = "Search",
  placeholder,
  value,
  onChange,
}: {
  label?: string;
  placeholder: string;
  value: string;
  onChange: (value: string) => void;
}) {
  const inputId = useId();
  return (
    <div className="w-full sm:w-72 space-y-1">
      <label htmlFor={inputId} className="block text-[13px] font-medium text-neutral-ink">
        {label}
      </label>
      <input
        id={inputId}
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full min-h-[44px] px-3 py-2 rounded border border-neutral-line-strong bg-neutral-canvas text-sm text-neutral-ink placeholder:text-neutral-muted"
      />
    </div>
  );
}

export function AdminBarList({
  items,
}: {
  items: { label: string; valueLabel: string; value: number }[];
}) {
  const maxVal = Math.max(...items.map((item) => item.value), 1);

  return (
    <div className="space-y-3">
      {items.map((item) => {
        const pct = item.value <= 0 ? 0 : Math.max(4, Math.round((item.value / maxVal) * 100));
        return (
          <div
            key={item.label}
            className="grid grid-cols-[120px_1fr_auto] sm:grid-cols-[140px_1fr_auto] items-center gap-3 text-sm"
          >
            <span className="text-neutral-body truncate">{item.label}</span>
            <div aria-hidden="true" className="h-2.5 w-full overflow-hidden">
              {pct > 0 ? (
                <div
                  className="h-full rounded-[2px] bg-thread-indigo-solid"
                  style={{ width: `${pct}%` }}
                />
              ) : null}
            </div>
            <span className="text-neutral-muted tabular-nums text-[13px] whitespace-nowrap">
              {item.valueLabel}
            </span>
          </div>
        );
      })}
    </div>
  );
}

export function AdminKeyValueList({
  rows,
}: {
  rows: { label: string; value: React.ReactNode }[];
}) {
  return (
    <dl className="divide-y divide-neutral-line border-t border-b border-neutral-line text-sm">
      {rows.map((row) => (
        <div key={row.label} className="py-2.5 grid grid-cols-[140px_1fr] gap-4 items-baseline">
          <dt className="text-neutral-muted">{row.label}</dt>
          <dd className="text-neutral-ink break-words">{row.value}</dd>
        </div>
      ))}
    </dl>
  );
}
