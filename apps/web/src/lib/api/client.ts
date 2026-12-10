import type { z } from "zod";
import { clearSession, getSessionToken, redirectToSignIn } from "@/lib/session";
import { ErrorEnvelopeSchema } from "./schemas";

const DEFAULT_API_URL = "http://localhost:8000";

export function getApiBaseUrl(): string {
  if (typeof window !== "undefined") {
    const host = window.location?.hostname ?? "";
    if (host && host !== "localhost" && host !== "127.0.0.1") {
      return "";
    }
  }
  const raw =
    (typeof window === "undefined"
      ? process.env.INTERNAL_API_URL ?? process.env.API_URL ?? process.env.NEXT_PUBLIC_API_URL
      : process.env.NEXT_PUBLIC_API_URL) ?? DEFAULT_API_URL;
  return raw.replace(/\/+$/, "").replace(/\/api\/v1$/, "");
}

export function buildApiUrl(path: string, prefix: "v1" | "root" = "v1"): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const base = getApiBaseUrl();
  if (prefix === "root") {
    return `${base}${normalizedPath}`;
  }
  if (normalizedPath.startsWith("/api/v1/") || normalizedPath === "/api/v1") {
    return `${base}${normalizedPath}`;
  }
  return `${base}/api/v1${normalizedPath}`;
}

export function createIdempotencyKey(): string {
  if (typeof globalThis.crypto !== "undefined") {
    if (typeof globalThis.crypto.randomUUID === "function") {
      return globalThis.crypto.randomUUID();
    }
    if (typeof globalThis.crypto.getRandomValues === "function") {
      const bytes = new Uint8Array(16);
      globalThis.crypto.getRandomValues(bytes);
      bytes[6] = (bytes[6] & 0x0f) | 0x40;
      bytes[8] = (bytes[8] & 0x3f) | 0x80;
      const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
      return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
    }
  }
  return `idem-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

export function parseRetryAfter(
  headerValue: string | null | undefined,
  nowMs: number = Date.now()
): number | undefined {
  if (!headerValue) return undefined;
  const trimmed = headerValue.trim();
  if (!trimmed) return undefined;
  if (/^\d+$/.test(trimmed)) {
    return Math.max(0, Number(trimmed));
  }
  const dateMs = Date.parse(trimmed);
  if (!Number.isNaN(dateMs)) {
    return Math.max(0, Math.ceil((dateMs - nowMs) / 1000));
  }
  return undefined;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: unknown;
  readonly retryAfterSeconds?: number;

  constructor(
    message: string,
    status: number,
    code: string = `http_${status}`,
    details?: unknown,
    retryAfterSeconds?: number
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.retryAfterSeconds = retryAfterSeconds;
  }

  get isUnavailable(): boolean {
    return (
      this.status === 404 ||
      this.status === 501 ||
      this.status === 503 ||
      this.code === "upstream_unavailable"
    );
  }

  get isNetworkError(): boolean {
    return this.status === 0;
  }

  get isRateLimited(): boolean {
    return this.status === 429 || this.code === "rate_limited";
  }
}

export interface ApiRequestOptions<T = unknown> extends Omit<RequestInit, "body"> {
  body?: unknown;
  schema?: z.ZodType<T>;
  token?: string | null;
  auth?: boolean;
  idempotencyKey?: string;
  prefix?: "v1" | "root";
  timeoutMs?: number;
  skipAuthRedirect?: boolean;
}

function parseErrorPayload(
  payload: unknown,
  status: number,
  retryAfterSeconds?: number
): ApiError {
  const parsedEnvelope = ErrorEnvelopeSchema.safeParse(payload);
  if (parsedEnvelope.success) {
    return new ApiError(
      parsedEnvelope.data.error.message,
      status,
      parsedEnvelope.data.error.code,
      parsedEnvelope.data.error.details,
      retryAfterSeconds
    );
  }

  if (typeof payload === "object" && payload !== null) {
    const obj = payload as Record<string, unknown>;
    const detail = obj.detail;
    const message =
      (typeof detail === "string" && detail) ||
      (typeof obj.message === "string" && obj.message) ||
      `Request failed with status ${status}`;
    const code = typeof obj.code === "string" ? obj.code : `http_${status}`;
    return new ApiError(message, status, code, detail ?? payload, retryAfterSeconds);
  }

  if (typeof payload === "string" && payload.trim().length > 0) {
    return new ApiError(payload.trim(), status, `http_${status}`, undefined, retryAfterSeconds);
  }

  return new ApiError(`Request failed with status ${status}`, status, `http_${status}`, undefined, retryAfterSeconds);
}

export async function request<T>(path: string, options: ApiRequestOptions<T> = {}): Promise<T> {
  const {
    body,
    schema,
    token,
    auth = true,
    idempotencyKey,
    prefix = "v1",
    timeoutMs = 15_000,
    skipAuthRedirect = false,
    headers: customHeaders,
    signal,
    ...rest
  } = options;

  const url = buildApiUrl(path, prefix);
  const headers = new Headers(customHeaders);

  const resolvedToken = token !== undefined ? token : auth ? getSessionToken() : null;
  if (resolvedToken && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${resolvedToken}`);
  }
  if (idempotencyKey && !headers.has("Idempotency-Key")) {
    headers.set("Idempotency-Key", idempotencyKey);
  }

  let serializedBody: BodyInit | undefined;
  if (body instanceof FormData || typeof body === "string" || body instanceof Blob) {
    serializedBody = body;
  } else if (body !== undefined) {
    if (!headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    serializedBody = JSON.stringify(body);
  }

  const controller = new AbortController();
  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  const onAbort = () => controller.abort();
  signal?.addEventListener("abort", onAbort, { once: true });

  let response: Response;
  try {
    response = await fetch(url, {
      ...rest,
      headers,
      body: serializedBody,
      signal: controller.signal,
    });
  } catch (err) {
    clearTimeout(timeout);
    signal?.removeEventListener("abort", onAbort);
    if (timedOut) {
      throw new ApiError("Request timed out", 0, "timeout_error", err);
    }
    throw new ApiError(
      err instanceof Error ? err.message : "Network request failed",
      0,
      "network_error",
      err
    );
  }

  clearTimeout(timeout);
  signal?.removeEventListener("abort", onAbort);

  if (response.status === 204) {
    if (schema) {
      const check = schema.safeParse(undefined);
      if (!check.success) {
        throw new ApiError("Unexpected empty 204 response", 502, "invalid_response", check.error.issues);
      }
      return check.data;
    }
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");
  const payload: unknown = isJson
    ? await response.json().catch(() => null)
    : await response.text().catch(() => "");

  if (!response.ok) {
    const retryAfterSeconds = parseRetryAfter(response.headers.get("Retry-After"));
    if (response.status === 401) {
      clearSession();
      if (!skipAuthRedirect) {
        redirectToSignIn("/signin");
      }
    }
    throw parseErrorPayload(payload, response.status, retryAfterSeconds);
  }

  if (schema) {
    const parsed = schema.safeParse(payload);
    if (!parsed.success) {
      throw new ApiError(
        "Invalid API response format",
        response.status || 502,
        "invalid_response",
        parsed.error.issues
      );
    }
    return parsed.data;
  }

  return payload as T;
}
