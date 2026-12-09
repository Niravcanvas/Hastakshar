import { describe, expect, it, vi } from "vitest";
import { z } from "zod";
import { ApiError, createIdempotencyKey, parseRetryAfter, request } from "@/lib/api/client";
import {
  getSessionToken,
  SESSION_STORAGE_KEY,
  setSessionToken,
  setUnauthorizedRedirectHandler,
} from "@/lib/session";

describe("API client", () => {
  it("parses standard API.md error envelope into ApiError", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: {
            code: "proposal_pending",
            message: "A proposal is already awaiting decision",
            details: { proposal_id: "prop-1" },
          },
        }),
        {
          status: 409,
          headers: { "Content-Type": "application/json" },
        }
      )
    );

    await expect(request("/turn", { method: "POST", body: { text: "hello" } })).rejects.toMatchObject(
      {
        name: "ApiError",
        status: 409,
        code: "proposal_pending",
        message: "A proposal is already awaiting decision",
        details: { proposal_id: "prop-1" },
      }
    );
  });

  it("parses Retry-After header (seconds and HTTP-date) on 429 rate_limited", async () => {
    expect(parseRetryAfter("42")).toBe(42);
    const futureDate = new Date(Date.now() + 15_000).toUTCString();
    const parsedDateDelta = parseRetryAfter(futureDate, Date.now());
    expect(parsedDateDelta).toBeGreaterThanOrEqual(14);
    expect(parsedDateDelta).toBeLessThanOrEqual(16);

    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: { code: "rate_limited", message: "Too many requests" },
        }),
        {
          status: 429,
          headers: {
            "Content-Type": "application/json",
            "Retry-After": "18",
          },
        }
      )
    );

    try {
      await request("/auth/otp/request", { method: "POST", auth: false, body: { phone: "+919876543210" } });
      expect.fail("Expected request to throw ApiError");
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
      const apiErr = err as ApiError;
      expect(apiErr.status).toBe(429);
      expect(apiErr.code).toBe("rate_limited");
      expect(apiErr.retryAfterSeconds).toBe(18);
      expect(apiErr.isRateLimited).toBe(true);
    }
  });

  it("clears memory + localStorage session and routes to /signin on 401 without touching sessionStorage", async () => {
    const sessionStorageGetSpy = vi.spyOn(Storage.prototype, "getItem");
    setSessionToken("secret-token-123");
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toContain("secret-token-123");

    const redirectSpy = vi.fn();
    setUnauthorizedRedirectHandler(redirectSpy);

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: { code: "unauthenticated", message: "Session expired" },
        }),
        {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }
      )
    );

    const idemKey = createIdempotencyKey();
    await expect(
      request("/me", { method: "GET", idempotencyKey: idemKey })
    ).rejects.toMatchObject({
      status: 401,
      code: "unauthenticated",
    });

    expect(getSessionToken()).toBeNull();
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull();
    expect(redirectSpy).toHaveBeenCalledWith("/signin");

    const init = fetchSpy.mock.calls[0]?.[1];
    const sentHeaders = new Headers(init?.headers);
    expect(sentHeaders.get("Authorization")).toBe("Bearer secret-token-123");
    expect(sentHeaders.get("Idempotency-Key")).toBe(idemKey);

    // Ensure sessionStorage itself has zero keys written.
    expect(window.sessionStorage.length).toBe(0);
    expect(sessionStorageGetSpy).not.toHaveBeenCalledWith("token");
  });

  it("throws invalid_response ApiError when Zod validation fails", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ wrong: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );

    await expect(
      request("/healthz", {
        prefix: "root",
        auth: false,
        schema: z.object({ status: z.string() }),
      })
    ).rejects.toMatchObject({
      code: "invalid_response",
    });
  });
});
