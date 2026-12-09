import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import BuyerPiecePage from "@/app/(buyer)/shop/[id]/page";
import NotFound from "@/app/not-found";
import StoryPage from "@/app/story/[id]/page";
import { AdminArtisansClient } from "@/components/admin/AdminArtisansClient";
import { AdminOverviewClient } from "@/components/admin/AdminOverviewClient";
import { ApprovalsLogClient } from "@/components/admin/ApprovalsLogClient";
import { ArtisanSessionProvider } from "@/components/artisan/ArtisanSessionContext";
import { PiecesScreen } from "@/components/artisan/PiecesScreen";
import { ShopClient } from "@/components/store/ShopClient";
import { StoreProvider } from "@/components/store/StoreContext";
import type { PublicPiece } from "@/lib/api";
import { clearSession, setSessionToken } from "@/lib/session";

const ONBOARDED_ARTISAN = {
  id: "art-1",
  phone_masked: "+91******0001",
  name_native: "Maker",
  name_en: "Maker",
  locale: "en-IN",
  village: "Village",
  cluster: "Cluster",
  cluster_native: null,
  craft: "Weaving",
  looms: 1,
  days_per_piece_default: 4,
  wage_rate_inr_hr: "90",
  onboarded: true,
};

const SAMPLE_PUBLIC_PIECE: PublicPiece = {
  id: "piece-1",
  stage: "PUBLISHED",
  title: "Jamdani Stole",
  attributes: {},
  claims: [],
  truth_lock_passed: true,
  photos: [],
  story_native: null,
  story_en: null,
  craft_terms: [],
  cost_floor_inr: null,
  market_band: null,
  price_inr: "1500",
  created_at: null,
  updated_at: null,
  craft: "Jamdani",
  cluster: "Phulia",
  maker_name: "Maker",
};

function expectDecorativeArt(container: HTMLElement, file: string) {
  const imgs = container.querySelectorAll('img[src*="/illustrations/"]');
  expect(imgs).toHaveLength(1);
  const img = imgs[0];
  expect(img.getAttribute("src")).toBe(`/illustrations/${file}`);
  expect(img.getAttribute("alt")).toBe("");
  expect(img.getAttribute("aria-hidden")).toBe("true");
  expect(img.getAttribute("loading")).toBe("lazy");
  const width = Number(img.getAttribute("width"));
  const height = Number(img.getAttribute("height"));
  expect(width).toBeGreaterThan(0);
  expect(width).toBeLessThanOrEqual(240);
  expect(height).toBeGreaterThan(0);
  expect(img.className).toContain("max-w-[240px]");
  expect(img.className).toContain("mx-auto");
}

function expectNoArt(container: HTMLElement) {
  expect(container.querySelectorAll('img[src*="/illustrations/"]')).toHaveLength(0);
  expect(container.querySelectorAll("img")).toHaveLength(0);
}

function jsonResponse(body: unknown, status: number) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("State illustrations for the four specified states", () => {
  beforeEach(() => {
    setSessionToken("test-token");
  });

  describe("403 not allowed (sitting.svg)", () => {
    it("renders sitting.svg on forbidden across all three admin screens", async () => {
      vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
        const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
        if (url.includes("/api/v1/admin/")) {
          return jsonResponse({ error: { code: "forbidden", message: "Not allowlisted" } }, 403);
        }
        return jsonResponse({ error: { code: "not_found", message: "none" } }, 404);
      });

      const overview = render(<AdminOverviewClient />);
      expect(await screen.findByText("Admin access required")).toBeTruthy();
      expect(screen.getByText("This account is not in the admin phone allowlist.")).toBeTruthy();
      expect(screen.getByRole("link", { name: "Switch account" }).getAttribute("href")).toBe(
        "/signin?next=/admin"
      );
      expectDecorativeArt(overview.container, "sitting.svg");
      overview.unmount();

      const artisans = render(<AdminArtisansClient />);
      expect(await screen.findByText("Admin access required.")).toBeTruthy();
      expectDecorativeArt(artisans.container, "sitting.svg");
      artisans.unmount();

      const approvals = render(<ApprovalsLogClient />);
      expect(await screen.findByText("Admin access required.")).toBeTruthy();
      expectDecorativeArt(approvals.container, "sitting.svg");
    });

    it("renders no illustration on admin unavailable, error, or signed-out states", async () => {
      clearSession();
      const signedOut = render(<AdminOverviewClient />);
      expect(screen.getByText("Admin sign-in required")).toBeTruthy();
      expectNoArt(signedOut.container);
      signedOut.unmount();

      setSessionToken("test-token");
      vi.spyOn(globalThis, "fetch").mockImplementation(async () =>
        jsonResponse({ detail: "unavailable" }, 503)
      );

      const ovUnavailable = render(<AdminOverviewClient />);
      expect(await screen.findByText("Admin overview is not available yet.")).toBeTruthy();
      expectNoArt(ovUnavailable.container);
      ovUnavailable.unmount();

      const artUnavailable = render(<AdminArtisansClient />);
      expect(await screen.findByText("Artisans directory is not available yet.")).toBeTruthy();
      expectNoArt(artUnavailable.container);
      artUnavailable.unmount();

      vi.spyOn(globalThis, "fetch").mockImplementation(async () =>
        jsonResponse({ error: { code: "internal_error", message: "Server blew up" } }, 500)
      );

      const appError = render(<ApprovalsLogClient />);
      expect(await screen.findByText("Server blew up")).toBeTruthy();
      expectNoArt(appError.container);
    });
  });

  describe("404 page not found (clumsy.svg)", () => {
    it("renders clumsy.svg, honest copy, and a single link home on root not-found", () => {
      const { container } = render(<NotFound />);
      expect(screen.getByRole("heading", { name: "Page not found" })).toBeTruthy();
      expect(screen.getByText("This page does not exist or may have moved.")).toBeTruthy();
      const links = screen.getAllByRole("link");
      expect(links).toHaveLength(1);
      expect(links[0].getAttribute("href")).toBe("/");
      expectDecorativeArt(container, "clumsy.svg");
    });

    it("renders clumsy.svg only for 404 on shop/[id] and never for unavailable or error", async () => {
      vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
        jsonResponse({ error: { code: "not_found", message: "Piece not found" } }, 404)
      );
      const notFoundView = await BuyerPiecePage({ params: Promise.resolve({ id: "missing" }) });
      const nfRender = render(notFoundView);
      expect(screen.getByRole("heading", { name: "Piece not found" })).toBeTruthy();
      expectDecorativeArt(nfRender.container, "clumsy.svg");
      nfRender.unmount();

      vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
        jsonResponse({ detail: "unavailable" }, 503)
      );
      const unavailableView = await BuyerPiecePage({ params: Promise.resolve({ id: "missing" }) });
      const unavailRender = render(unavailableView);
      expect(screen.getByRole("heading", { name: "Listing is not available yet" })).toBeTruthy();
      expectNoArt(unavailRender.container);
      unavailRender.unmount();

      vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
        jsonResponse({ error: { code: "server_error", message: "Listing failed" } }, 500)
      );
      const errorView = await BuyerPiecePage({ params: Promise.resolve({ id: "missing" }) });
      const errRender = render(errorView);
      expect(screen.getByRole("heading", { name: "Could not load listing" })).toBeTruthy();
      expectNoArt(errRender.container);
    });

    it("renders clumsy.svg only for 404 on story/[id] and never for unavailable or error", async () => {
      vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
        jsonResponse({ error: { code: "not_found", message: "Story not found" } }, 404)
      );
      const notFoundView = await StoryPage({ params: Promise.resolve({ id: "missing" }) });
      const nfRender = render(notFoundView);
      expect(screen.getByRole("heading", { name: "Story card not found" })).toBeTruthy();
      expectDecorativeArt(nfRender.container, "clumsy.svg");
      nfRender.unmount();

      vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
        jsonResponse({ detail: "unavailable" }, 503)
      );
      const unavailableView = await StoryPage({ params: Promise.resolve({ id: "missing" }) });
      const unavailRender = render(unavailableView);
      expect(screen.getByRole("heading", { name: "Story card is not available yet" })).toBeTruthy();
      expectNoArt(unavailRender.container);
      unavailRender.unmount();

      vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
        jsonResponse({ error: { code: "server_error", message: "Story failed" } }, 500)
      );
      const errorView = await StoryPage({ params: Promise.resolve({ id: "missing" }) });
      const errRender = render(errorView);
      expect(screen.getByRole("heading", { name: "Could not load story card" })).toBeTruthy();
      expectNoArt(errRender.container);
    });
  });

  describe("Artisan has no pieces (unboxing.svg)", () => {
    it("renders unboxing.svg when empty and none on unavailable or error", async () => {
      vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
        const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
        if (url.endsWith("/api/v1/me")) return jsonResponse(ONBOARDED_ARTISAN, 200);
        if (url.includes("/api/v1/proposals/pending")) {
          return jsonResponse({ error: { code: "not_found", message: "none" } }, 404);
        }
        if (url.includes("/api/v1/pieces")) {
          return jsonResponse({ items: [], next_cursor: null }, 200);
        }
        return jsonResponse({}, 404);
      });

      const empty = render(
        <ArtisanSessionProvider>
          <PiecesScreen />
        </ArtisanSessionProvider>
      );
      expect(
        await screen.findByText("No pieces yet. Press the mic and tell me about one.")
      ).toBeTruthy();
      expectDecorativeArt(empty.container, "unboxing.svg");
      empty.unmount();

      vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
        const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
        if (url.endsWith("/api/v1/me")) return jsonResponse(ONBOARDED_ARTISAN, 200);
        if (url.includes("/api/v1/proposals/pending")) {
          return jsonResponse({ error: { code: "not_found", message: "none" } }, 404);
        }
        return jsonResponse({ detail: "not implemented" }, 501);
      });

      const unavailable = render(
        <ArtisanSessionProvider>
          <PiecesScreen />
        </ArtisanSessionProvider>
      );
      expect(await screen.findByText("Not available yet.")).toBeTruthy();
      expectNoArt(unavailable.container);
      unavailable.unmount();

      vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
        const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
        if (url.endsWith("/api/v1/me")) return jsonResponse(ONBOARDED_ARTISAN, 200);
        if (url.includes("/api/v1/proposals/pending")) {
          return jsonResponse({ error: { code: "not_found", message: "none" } }, 404);
        }
        return jsonResponse({ error: { code: "server_error", message: "Pieces failed" } }, 500);
      });

      const errored = render(
        <ArtisanSessionProvider>
          <PiecesScreen />
        </ArtisanSessionProvider>
      );
      expect(await screen.findByText("Pieces failed")).toBeTruthy();
      expectNoArt(errored.container);
    });
  });

  describe("Shop has no published pieces (plant.svg)", () => {
    it("renders plant.svg only when truly empty and none for unavailable, error, or filtered out", () => {
      const { container, rerender } = render(
        <StoreProvider>
          <ShopClient initialPieces={[]} status="ok" />
        </StoreProvider>
      );
      expect(screen.getByText("No published pieces yet.")).toBeTruthy();
      expectDecorativeArt(container, "plant.svg");

      rerender(
        <StoreProvider>
          <ShopClient initialPieces={[]} status="unavailable" />
        </StoreProvider>
      );
      expect(screen.getByText("Storefront catalog is not available yet.")).toBeTruthy();
      expectNoArt(container);

      rerender(
        <StoreProvider>
          <ShopClient initialPieces={[]} status="error" errorMessage="Database offline" />
        </StoreProvider>
      );
      expect(screen.getByText("Database offline")).toBeTruthy();
      expectNoArt(container);

      rerender(
        <StoreProvider>
          <ShopClient initialPieces={[SAMPLE_PUBLIC_PIECE]} status="ok" />
        </StoreProvider>
      );
      fireEvent.click(screen.getByLabelText("Over ₹5,000"));
      expect(screen.getByText("No pieces match these filters.")).toBeTruthy();
      expectNoArt(container);
    });
  });
});
