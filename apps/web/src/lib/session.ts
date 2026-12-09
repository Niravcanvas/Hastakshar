export const SESSION_STORAGE_KEY = "hastakshar.session";

interface StoredSession {
  token: string;
  expiresAt?: string;
}

type SessionListener = () => void;
type UnauthorizedHandler = (targetPath: string) => void;

let memorySession: StoredSession | null = null;
const listeners = new Set<SessionListener>();
let unauthorizedHandler: UnauthorizedHandler | null = null;

function notifyListeners(): void {
  for (const listener of listeners) {
    listener();
  }
}

function isExpired(expiresAt?: string): boolean {
  if (!expiresAt) return false;
  const ms = Date.parse(expiresAt);
  if (Number.isNaN(ms)) return false;
  return ms <= Date.now();
}

function readFromStorage(): StoredSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed === "object" && parsed !== null) {
      const record = parsed as Record<string, unknown>;
      if (typeof record.token === "string" && record.token.length > 0) {
        const candidate: StoredSession = {
          token: record.token,
          expiresAt: typeof record.expiresAt === "string" ? record.expiresAt : undefined,
        };
        if (isExpired(candidate.expiresAt)) {
          window.localStorage.removeItem(SESSION_STORAGE_KEY);
          return null;
        }
        return candidate;
      }
    }
    return null;
  } catch {
    return null;
  }
}

export function getSessionToken(): string | null {
  if (memorySession) {
    if (isExpired(memorySession.expiresAt)) {
      clearSession();
      return null;
    }
    return memorySession.token;
  }

  const stored = readFromStorage();
  if (stored) {
    memorySession = stored;
    return stored.token;
  }

  return null;
}

export function setSessionToken(token: string, expiresAt?: string): void {
  memorySession = { token, expiresAt };
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(memorySession));
    } catch {
      // Ignore storage quota / privacy mode failures; in-memory token remains active.
    }
  }
  notifyListeners();
}

export function clearSession(): void {
  memorySession = null;
  if (typeof window !== "undefined") {
    try {
      window.localStorage.removeItem(SESSION_STORAGE_KEY);
    } catch {
      // Ignore storage failures.
    }
  }
  notifyListeners();
}

export function hasSession(): boolean {
  return getSessionToken() !== null;
}

export function subscribeSession(listener: SessionListener): () => void {
  listeners.add(listener);
  if (typeof window !== "undefined") {
    const onStorage = (event: StorageEvent) => {
      if (event.key === SESSION_STORAGE_KEY) {
        memorySession = readFromStorage();
        listener();
      }
    };
    window.addEventListener("storage", onStorage);
    return () => {
      listeners.delete(listener);
      window.removeEventListener("storage", onStorage);
    };
  }
  return () => {
    listeners.delete(listener);
  };
}

export function setUnauthorizedRedirectHandler(handler: UnauthorizedHandler | null): void {
  unauthorizedHandler = handler;
}

export function redirectToSignIn(targetPath = "/signin"): void {
  if (unauthorizedHandler) {
    unauthorizedHandler(targetPath);
    return;
  }
  if (typeof window !== "undefined" && !window.location.pathname.startsWith("/signin")) {
    try {
      window.location.assign(targetPath);
    } catch {
      // jsdom does not implement full navigation.
    }
  }
}

export function resetSessionForTests(): void {
  memorySession = null;
  unauthorizedHandler = null;
  listeners.clear();
}
