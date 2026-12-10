export const SESSION_STORAGE_KEY = "hastakshar.session";
export const SESSION_COOKIE_NAME = "hastakshar_session";
const DEFAULT_COOKIE_MAX_AGE_SECONDS = 30 * 24 * 60 * 60;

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

function parseStoredRecord(raw: string | null): StoredSession | null {
  if (!raw) return null;
  try {
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed === "object" && parsed !== null) {
      const record = parsed as Record<string, unknown>;
      if (typeof record.token === "string" && record.token.length > 0) {
        const candidate: StoredSession = {
          token: record.token,
          expiresAt: typeof record.expiresAt === "string" ? record.expiresAt : undefined,
        };
        if (!isExpired(candidate.expiresAt)) {
          return candidate;
        }
      }
    }
    return null;
  } catch {
    return null;
  }
}

function writeCookie(session: StoredSession): void {
  if (typeof document === "undefined") return;
  try {
    let maxAge = DEFAULT_COOKIE_MAX_AGE_SECONDS;
    if (session.expiresAt) {
      const remaining = Math.floor((Date.parse(session.expiresAt) - Date.now()) / 1000);
      if (Number.isFinite(remaining) && remaining > 0) {
        maxAge = remaining;
      }
    }
    const secure =
      typeof window !== "undefined" && window.location?.protocol === "https:" ? "; Secure" : "";
    const value = encodeURIComponent(JSON.stringify(session));
    document.cookie = `${SESSION_COOKIE_NAME}=${value}; Path=/; Max-Age=${maxAge}; SameSite=Lax${secure}`;
  } catch {
    // Ignore cookie write failures.
  }
}

function readFromCookie(): StoredSession | null {
  if (typeof document === "undefined") return null;
  try {
    const cookies = document.cookie ? document.cookie.split(";") : [];
    const prefix = `${SESSION_COOKIE_NAME}=`;
    for (const part of cookies) {
      const trimmed = part.trim();
      if (trimmed.startsWith(prefix)) {
        const decoded = decodeURIComponent(trimmed.slice(prefix.length));
        const parsed = parseStoredRecord(decoded);
        if (parsed) return parsed;
      }
    }
    return null;
  } catch {
    return null;
  }
}

function clearCookie(): void {
  if (typeof document === "undefined") return;
  try {
    const secure =
      typeof window !== "undefined" && window.location?.protocol === "https:" ? "; Secure" : "";
    document.cookie = `${SESSION_COOKIE_NAME}=; Path=/; Max-Age=0; SameSite=Lax${secure}`;
  } catch {
    // Ignore cookie clear failures.
  }
}

function readFromStorage(): StoredSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(SESSION_STORAGE_KEY);
    const fromLs = parseStoredRecord(raw);
    if (fromLs) {
      return fromLs;
    }
    if (raw) {
      window.localStorage.removeItem(SESSION_STORAGE_KEY);
    }
  } catch {
    // Fall through to cookie lookup.
  }
  const fromCookie = readFromCookie();
  if (fromCookie) {
    try {
      window.localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(fromCookie));
    } catch {
      // Ignore storage quota / privacy mode failures.
    }
    return fromCookie;
  }
  return null;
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
    writeCookie(memorySession);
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
    clearCookie();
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
