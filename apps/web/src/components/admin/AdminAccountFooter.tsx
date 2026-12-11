"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogOut, User } from "lucide-react";
import { getMe, logout, type Artisan } from "@/lib/api";
import { clearTurnQueue } from "@/lib/offline/turnQueue";
import { clearSession, hasSession, subscribeSession } from "@/lib/session";

interface AdminAccountFooterProps {
  variant?: "sidebar" | "header";
  onNavigate?: () => void;
}

const getServerSnapshot = () => false;

export function AdminAccountFooter({
  variant = "sidebar",
  onNavigate,
}: AdminAccountFooterProps) {
  const router = useRouter();
  const hasToken = useSyncExternalStore(subscribeSession, hasSession, getServerSnapshot);
  const [account, setAccount] = useState<Artisan | null>(null);
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    if (!hasToken) return;

    let cancelled = false;
    getMe()
      .then((me) => {
        if (!cancelled) setAccount(me);
      })
      .catch(() => {
        // Ignore; admin console pages handle 401/403 states directly.
      });

    return () => {
      cancelled = true;
    };
  }, [hasToken]);

  async function handleSignOut() {
    if (signingOut) return;
    setSigningOut(true);
    try {
      await Promise.allSettled([logout(), clearTurnQueue()]);
    } finally {
      clearSession();
      onNavigate?.();
      router.replace("/signin");
    }
  }

  const displayName = account?.name_en || account?.name_native || null;

  if (variant === "header") {
    if (!hasToken) {
      return (
        <Link
          href="/signin"
          className="inline-flex items-center gap-1.5 min-h-[40px] px-2.5 rounded text-[13px] font-medium text-neutral-ink hover:bg-neutral-surface"
        >
          <User size={15} strokeWidth={1.75} aria-hidden="true" />
          <span>Sign in</span>
        </Link>
      );
    }

    return (
      <div className="flex items-center gap-1">
        <Link
          href="/profile"
          onClick={onNavigate}
          aria-label="Profile"
          className="inline-flex items-center gap-1.5 min-h-[40px] px-2.5 rounded text-[13px] font-medium text-neutral-body hover:text-neutral-ink hover:bg-neutral-surface"
        >
          <User size={15} strokeWidth={1.75} aria-hidden="true" />
          <span>{displayName ?? "Profile"}</span>
        </Link>
        <button
          type="button"
          onClick={() => void handleSignOut()}
          disabled={signingOut}
          aria-label="Sign out"
          className="inline-flex items-center gap-1.5 min-h-[40px] px-2.5 rounded border border-neutral-line-strong text-[13px] font-medium text-neutral-ink hover:bg-neutral-surface disabled:opacity-50"
        >
          <LogOut size={14} strokeWidth={1.75} aria-hidden="true" />
          <span>{signingOut ? "Signing out…" : "Sign out"}</span>
        </button>
      </div>
    );
  }

  if (!hasToken) {
    return (
      <div className="border-t border-neutral-line px-4 py-3">
        <Link
          href="/signin"
          onClick={onNavigate}
          className="flex items-center justify-center gap-2 min-h-[40px] px-3 rounded border border-neutral-line-strong text-sm font-medium text-neutral-ink hover:bg-neutral-canvas"
        >
          <User size={16} strokeWidth={1.75} aria-hidden="true" />
          <span>Sign in</span>
        </Link>
      </div>
    );
  }

  return (
    <div className="border-t border-neutral-line px-4 py-3 space-y-2.5">
      <Link
        href="/profile"
        onClick={onNavigate}
        className="flex items-center gap-2.5 px-2 py-1.5 rounded hover:bg-neutral-canvas transition-colors group"
      >
        <span className="inline-flex items-center justify-center w-8 h-8 rounded-full bg-neutral-sunken text-neutral-ink shrink-0">
          <User size={16} strokeWidth={1.75} aria-hidden="true" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-medium text-neutral-ink group-hover:underline">
            {displayName ?? "Admin"}
          </span>
          <span className="block truncate text-[12px] text-neutral-muted">
            {account?.phone_masked ?? "View profile"}
          </span>
        </span>
      </Link>

      <button
        type="button"
        onClick={() => void handleSignOut()}
        disabled={signingOut}
        className="w-full inline-flex items-center justify-center gap-2 min-h-[38px] px-3 rounded border border-neutral-line-strong bg-neutral-canvas text-sm font-medium text-neutral-ink hover:bg-neutral-sunken disabled:opacity-50"
      >
        <LogOut size={15} strokeWidth={1.75} aria-hidden="true" />
        <span>{signingOut ? "Signing out…" : "Sign out"}</span>
      </button>
    </div>
  );
}
