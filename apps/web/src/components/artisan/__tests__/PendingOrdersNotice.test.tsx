import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ArtisanChrome } from "@/components/artisan/ArtisanChrome";
import { ArtisanSessionProvider } from "@/components/artisan/ArtisanSessionContext";
import { TalkScreen } from "@/components/artisan/TalkScreen";
import { ALL_LANGUAGE_OPTIONS, formatNewOrderNotice, getChromeStrings } from "@/lib/i18n";
import { setSessionToken } from "@/lib/session";

const ONBOARDED_ARTISAN = {
  id: "art-1",
  phone_masked: "+91******3210",
  name_native: "Asha Devi",
  name_en: "Asha Devi",
  locale: "en-IN",
  village: "Sujani",
  cluster: "Bhagalpur",
  cluster_native: null,
  craft: "Tussar silk",
  looms: 1,
  days_per_piece_default: 4,
  wage_rate_inr_hr: "120",
  onboarded: true,
};

function makePendingOrder(id: string) {
  return {
    id,
    piece_id: "piece-1",
    buyer: "Meera",
    amount_inr: "2500.00",
    channel: "storefront",
    status: "PENDING",
    piece_title: "Tussar Stole",
    created_at: "2026-12-10T10:00:00Z",
  };
}

function renderTalkShell() {
  return render(
    <ArtisanSessionProvider>
      <ArtisanChrome>
        <TalkScreen />
      </ArtisanChrome>
    </ArtisanSessionProvider>
  );
}

describe("Pending orders notice and Sales badge", () => {
  beforeEach(() => {
    setSessionToken("valid-session-token");
    Object.defineProperty(navigator, "onLine", {
      configurable: true,
      writable: true,
      value: true,
    });
    Object.defineProperty(document, "visibilityState", {
      configurable: true,
      writable: true,
      value: "visible",
    });
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("shows accessible Sales badge and TalkScreen notice linking to /sales when PENDING orders exist", async () => {
    let orders = [makePendingOrder("ord-1")];
    let pendingOrdersCalls = 0;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      if (url.endsWith("/api/v1/me")) {
        return new Response(JSON.stringify(ONBOARDED_ARTISAN), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/orders?status=PENDING")) {
        pendingOrdersCalls += 1;
        return new Response(JSON.stringify({ items: orders, next_cursor: null }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/pieces")) {
        return new Response(JSON.stringify({ items: [], next_cursor: null }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response("Not found", { status: 404 });
    });

    renderTalkShell();

    const talkNotice = await screen.findByRole("link", { name: "You have 1 new order" });
    expect(talkNotice.getAttribute("href")).toBe("/sales");

    const salesNavLink = screen.getByRole("link", { name: /Sales.*You have 1 new order/i });
    expect(salesNavLink.getAttribute("href")).toBe("/sales");
    expect(salesNavLink.textContent).toContain("1");
    expect(pendingOrdersCalls).toBe(1);

    // Regaining focus refreshes and updates to plural notice
    orders = [makePendingOrder("ord-1"), makePendingOrder("ord-2")];
    await act(async () => {
      fireEvent(window, new Event("focus"));
    });

    await screen.findByRole("link", { name: "You have 2 new orders" });
    expect(screen.getByRole("link", { name: /Sales.*You have 2 new orders/i })).toBeTruthy();
  });

  it("refreshes on online event, polls at most every 60s while visible, and fails silently when offline", async () => {
    vi.useFakeTimers();
    let pendingCalls = 0;
    let shouldFail = false;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      if (url.endsWith("/api/v1/me")) {
        return new Response(JSON.stringify(ONBOARDED_ARTISAN), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/orders?status=PENDING")) {
        pendingCalls += 1;
        if (shouldFail) {
          return new Response("Network error", { status: 503 });
        }
        return new Response(JSON.stringify({ items: [], next_cursor: null }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/pieces")) {
        return new Response(JSON.stringify({ items: [], next_cursor: null }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response("Not found", { status: 404 });
    });

    renderTalkShell();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(pendingCalls).toBe(1);
    expect(screen.queryByRole("link", { name: /new order/i })).toBeNull();

    // Before 60s, no periodic poll occurs
    await act(async () => {
      await vi.advanceTimersByTimeAsync(59_000);
    });
    expect(pendingCalls).toBe(1);

    // At 60s while visible, one poll occurs
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2_000);
    });
    expect(pendingCalls).toBe(2);

    // While hidden, 60s interval does not poll
    Object.defineProperty(document, "visibilityState", {
      configurable: true,
      writable: true,
      value: "hidden",
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000);
    });
    expect(pendingCalls).toBe(2);

    // Offline fails silently without showing error banner
    Object.defineProperty(document, "visibilityState", {
      configurable: true,
      writable: true,
      value: "visible",
    });
    shouldFail = true;
    await act(async () => {
      fireEvent(window, new Event("online"));
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(pendingCalls).toBe(3);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("provides localized singular and plural new-order notices for all 7 supported locales", () => {
    for (const locale of ALL_LANGUAGE_OPTIONS) {
      const strings = getChromeStrings(locale.code);
      const single = formatNewOrderNotice(strings, 1);
      const plural = formatNewOrderNotice(strings, 3);
      expect(single).toContain("1");
      expect(plural).toContain("3");
      expect(plural).not.toContain("{count}");
    }
  });
});
