"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import { useRouter } from "next/navigation";
import {
  ApiError,
  getMe,
  listOrders,
  updateMe,
  type Artisan,
  type TurnResponse,
} from "@/lib/api";
import { getChromeStrings, toHtmlLang, type ChromeStrings } from "@/lib/i18n";
import {
  flushTurnQueue,
  getQueueCount,
  subscribeQueueCount,
  type FlushResult,
} from "@/lib/offline/turnQueue";
import {
  getSessionToken,
  setUnauthorizedRedirectHandler,
} from "@/lib/session";

type FlushedTurnListener = (response: TurnResponse) => void;

export interface ArtisanSessionContextValue {
  artisan: Artisan | null;
  loading: boolean;
  error: ApiError | Error | null;
  strings: ChromeStrings;
  htmlLang: string;
  queueCount: number;
  pendingOrdersCount: number;
  online: boolean;
  refreshArtisan: () => Promise<Artisan | null>;
  refreshPendingOrdersCount: () => Promise<void>;
  updateLocale: (locale: string) => Promise<Artisan>;
  setArtisanState: (artisan: Artisan) => void;
  flushQueueNow: () => Promise<FlushResult>;
  subscribeFlushedTurns: (listener: FlushedTurnListener) => () => void;
}

function subscribeOnline(onChange: () => void) {
  window.addEventListener("online", onChange);
  window.addEventListener("offline", onChange);
  return () => {
    window.removeEventListener("online", onChange);
    window.removeEventListener("offline", onChange);
  };
}

const PENDING_ORDERS_REFRESH_MS = 60_000;

const ArtisanSessionContext = createContext<ArtisanSessionContextValue | null>(null);

export function ArtisanSessionProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const routerRef = useRef(router);
  const [artisan, setArtisan] = useState<Artisan | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | Error | null>(null);
  const [queueCount, setQueueCount] = useState(0);
  const [pendingOrdersCount, setPendingOrdersCount] = useState(0);
  const lastOrdersFetchRef = useRef(0);
  const ordersInFlightRef = useRef(false);
  const online = useSyncExternalStore(
    subscribeOnline,
    () => navigator.onLine,
    () => true
  );
  const flushedListenersRef = useRef(new Set<FlushedTurnListener>());

  useEffect(() => {
    routerRef.current = router;
  }, [router]);

  useEffect(() => {
    setUnauthorizedRedirectHandler((path) => {
      routerRef.current.replace(path);
    });
    return () => {
      setUnauthorizedRedirectHandler(null);
    };
  }, []);

  const fetchArtisan = useCallback(async (): Promise<Artisan | null> => {
    const token = getSessionToken();
    if (!token) {
      setLoading(false);
      routerRef.current.replace("/signin");
      return null;
    }

    try {
      const me = await getMe();
      setArtisan(me);
      setError(null);
      return me;
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        return null;
      }
      setError(err instanceof Error ? err : new Error("Failed to load profile"));
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  const refreshArtisan = useCallback(async (): Promise<Artisan | null> => {
    setLoading(true);
    setError(null);
    return fetchArtisan();
  }, [fetchArtisan]);

  const fetchPendingOrders = useCallback(async (force = false): Promise<void> => {
    if (!getSessionToken()) return;
    if (typeof navigator !== "undefined" && !navigator.onLine) return;
    if (ordersInFlightRef.current) return;
    const now = Date.now();
    if (!force && now - lastOrdersFetchRef.current < PENDING_ORDERS_REFRESH_MS) {
      return;
    }

    ordersInFlightRef.current = true;
    try {
      const res = await listOrders({ status: "PENDING" });
      lastOrdersFetchRef.current = Date.now();
      setPendingOrdersCount(res.items.length);
    } catch {
      // Fail silently when offline or unreachable.
    } finally {
      ordersInFlightRef.current = false;
    }
  }, []);

  const refreshPendingOrdersCount = useCallback(async (): Promise<void> => {
    await fetchPendingOrders(true);
  }, [fetchPendingOrders]);

  const flushQueueNow = useCallback(async (): Promise<FlushResult> => {
    if (!getSessionToken()) {
      const remaining = await getQueueCount().catch(() => 0);
      return { sent: 0, remaining, stoppedReason: "auth" };
    }
    return flushTurnQueue(undefined, {
      onItemSent: (_item, response) => {
        for (const listener of flushedListenersRef.current) {
          listener(response);
        }
      },
    });
  }, []);

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(() => {
      if (!active) return;
      if (!getSessionToken()) {
        setLoading(false);
        routerRef.current.replace("/signin");
        return;
      }
      void fetchArtisan();
    });
    return () => {
      active = false;
    };
  }, [fetchArtisan]);

  useEffect(() => {
    const unsubscribe = subscribeQueueCount((count) => {
      setQueueCount(count);
    });
    void getQueueCount().then(setQueueCount).catch(() => {});

    const handleOnline = () => {
      void flushQueueNow();
      void fetchPendingOrders(true);
    };
    const handleFocus = () => {
      void fetchPendingOrders(true);
    };
    const handleVisibilityChange = () => {
      if (document.visibilityState === "visible") {
        void fetchPendingOrders(true);
      }
    };

    let active = true;
    if (typeof window !== "undefined") {
      window.addEventListener("online", handleOnline);
      window.addEventListener("focus", handleFocus);
    }
    if (typeof document !== "undefined") {
      document.addEventListener("visibilitychange", handleVisibilityChange);
    }
    if (typeof navigator !== "undefined" && navigator.onLine && getSessionToken()) {
      void flushQueueNow();
      void Promise.resolve().then(() => {
        if (active) void fetchPendingOrders(true);
      });
    }

    const intervalId =
      typeof window !== "undefined"
        ? window.setInterval(() => {
            if (typeof document === "undefined" || document.visibilityState === "visible") {
              void fetchPendingOrders(false);
            }
          }, PENDING_ORDERS_REFRESH_MS)
        : null;

    return () => {
      active = false;
      unsubscribe();
      if (typeof window !== "undefined") {
        window.removeEventListener("online", handleOnline);
        window.removeEventListener("focus", handleFocus);
        if (intervalId !== null) {
          window.clearInterval(intervalId);
        }
      }
      if (typeof document !== "undefined") {
        document.removeEventListener("visibilitychange", handleVisibilityChange);
      }
    };
  }, [fetchPendingOrders, flushQueueNow]);

  const updateLocale = useCallback(async (locale: string): Promise<Artisan> => {
    const updated = await updateMe({ locale });
    setArtisan(updated);
    return updated;
  }, []);

  const subscribeFlushedTurns = useCallback((listener: FlushedTurnListener) => {
    flushedListenersRef.current.add(listener);
    return () => {
      flushedListenersRef.current.delete(listener);
    };
  }, []);

  const locale = artisan?.locale ?? "en-IN";
  const strings = useMemo(() => getChromeStrings(locale), [locale]);
  const htmlLang = useMemo(() => toHtmlLang(locale), [locale]);

  const value = useMemo<ArtisanSessionContextValue>(
    () => ({
      artisan,
      loading,
      error,
      strings,
      htmlLang,
      queueCount,
      pendingOrdersCount,
      online,
      refreshArtisan,
      refreshPendingOrdersCount,
      updateLocale,
      setArtisanState: setArtisan,
      flushQueueNow,
      subscribeFlushedTurns,
    }),
    [
      artisan,
      loading,
      error,
      strings,
      htmlLang,
      queueCount,
      pendingOrdersCount,
      online,
      refreshArtisan,
      refreshPendingOrdersCount,
      updateLocale,
      flushQueueNow,
      subscribeFlushedTurns,
    ]
  );

  return (
    <ArtisanSessionContext.Provider value={value}>{children}</ArtisanSessionContext.Provider>
  );
}

export function useArtisanSession(): ArtisanSessionContextValue {
  const ctx = useContext(ArtisanSessionContext);
  if (!ctx) {
    throw new Error("useArtisanSession must be used inside ArtisanSessionProvider");
  }
  return ctx;
}
