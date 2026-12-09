import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AdminArtisansClient } from "@/components/admin/AdminArtisansClient";
import { AdminOverviewClient } from "@/components/admin/AdminOverviewClient";
import { ApprovalsLogClient } from "@/components/admin/ApprovalsLogClient";
import { ArtisanSessionProvider } from "@/components/artisan/ArtisanSessionContext";
import { PiecesScreen } from "@/components/artisan/PiecesScreen";
import { SalesScreen } from "@/components/artisan/SalesScreen";
import { ShopClient } from "@/components/store/ShopClient";
import { StoreProvider } from "@/components/store/StoreContext";
import { setSessionToken } from "@/lib/session";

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

function mockEmptyApiResponses() {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;

    if (url.endsWith("/api/v1/me")) {
      return new Response(JSON.stringify(ONBOARDED_ARTISAN), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    if (url.includes("/api/v1/proposals/pending")) {
      return new Response(JSON.stringify({ error: { code: "not_found", message: "none" } }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      });
    }
    if (url.includes("/api/v1/pieces") || url.includes("/api/v1/orders") || url.includes("/api/v1/inquiries") || url.includes("/api/v1/admin/approvals") || url.includes("/api/v1/admin/artisans")) {
      return new Response(JSON.stringify({ items: [], next_cursor: null }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    if (url.includes("/api/v1/admin/overview")) {
      return new Response(
        JSON.stringify({
          proposals_total: 0,
          proposals_approved_before_execution: 0,
          executions_without_matching_haan: 0,
          below_floor_blocked: 0,
          median_reply_ms: null,
          fixtures_hidden: false,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }
    if (url.includes("/api/v1/admin/agent-trace")) {
      return new Response(JSON.stringify({ turn_id: null, events: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    return new Response(JSON.stringify({ error: { code: "not_found", message: "not found" } }), {
      status: 404,
      headers: { "Content-Type": "application/json" },
    });
  });
}

describe("Empty-state rendering across all list screens", () => {
  beforeEach(() => {
    setSessionToken("test-token");
  });

  it("renders honest empty state for PiecesScreen", async () => {
    mockEmptyApiResponses();
    render(
      <ArtisanSessionProvider>
        <PiecesScreen />
      </ArtisanSessionProvider>
    );

    expect(
      await screen.findByText("No pieces yet. Press the mic and tell me about one.")
    ).toBeTruthy();
  });

  it("renders honest empty state for SalesScreen orders and inquiries", async () => {
    mockEmptyApiResponses();
    render(
      <ArtisanSessionProvider>
        <SalesScreen />
      </ArtisanSessionProvider>
    );

    expect(await screen.findByText("No orders yet.")).toBeTruthy();
    expect(await screen.findByText("No bulk inquiries yet.")).toBeTruthy();
  });

  it("renders honest unavailable state for SalesScreen when endpoints return 501", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      if (url.endsWith("/api/v1/me")) {
        return new Response(JSON.stringify(ONBOARDED_ARTISAN), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/proposals/pending")) {
        return new Response(JSON.stringify({ error: { code: "not_found", message: "none" } }), {
          status: 404,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ detail: "not implemented" }), {
        status: 501,
        headers: { "Content-Type": "application/json" },
      });
    });

    render(
      <ArtisanSessionProvider>
        <SalesScreen />
      </ArtisanSessionProvider>
    );

    expect(await screen.findByText("Orders are not available yet.")).toBeTruthy();
    expect(await screen.findByText("Bulk inquiries are not available yet.")).toBeTruthy();
  });

  it("renders honest empty and unavailable states for ShopClient", () => {
    const { rerender } = render(
      <StoreProvider>
        <ShopClient initialPieces={[]} status="ok" />
      </StoreProvider>
    );
    expect(screen.getByText("No published pieces yet.")).toBeTruthy();

    rerender(
      <StoreProvider>
        <ShopClient initialPieces={[]} status="unavailable" />
      </StoreProvider>
    );
    expect(screen.getByText("Storefront catalog is not available yet.")).toBeTruthy();
  });

  it("renders honest empty states for AdminOverviewClient, ApprovalsLogClient, and AdminArtisansClient", async () => {
    mockEmptyApiResponses();
    render(<AdminOverviewClient />);
    expect(await screen.findByText("No approval records yet.")).toBeTruthy();
    expect(await screen.findByText("No agent trace events yet.")).toBeTruthy();

    render(<ApprovalsLogClient />);
    await waitFor(() => {
      expect(screen.getAllByText("No approval records yet.").length).toBeGreaterThanOrEqual(2);
    });

    render(<AdminArtisansClient />);
    expect(await screen.findByText("No artisans registered yet.")).toBeTruthy();
  });
});
