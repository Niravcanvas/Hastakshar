import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AdminHealthClient } from "@/components/admin/AdminHealthClient";
import { AdminNav } from "@/components/admin/AdminNav";
import { AdminPiecesClient } from "@/components/admin/AdminPiecesClient";
import { AdminSettingsClient } from "@/components/admin/AdminSettingsClient";
import { AdminTruthLockClient } from "@/components/admin/AdminTruthLockClient";
import { AdminWagesClient } from "@/components/admin/AdminWagesClient";
import { ApprovalsLogClient } from "@/components/admin/ApprovalsLogClient";
import { setSessionToken } from "@/lib/session";

describe("Admin console", () => {
  beforeEach(() => {
    setSessionToken("admin-test-token");
  });

  it("renders grouped sidebar with all admin routes", () => {
    render(<AdminNav />);

    for (const label of [
      "Dashboard",
      "Artisans",
      "Pieces",
      "Truth-Lock",
      "Provenance",
      "Orders",
      "Bulk requests",
      "Comparables",
      "Wage table",
      "Approvals log",
      "Agent trace",
      "Health",
      "Settings",
    ]) {
      expect(screen.getByRole("link", { name: label })).toBeTruthy();
    }
  });

  it("renders honest 403 forbidden state when API returns 403", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ error: { code: "forbidden", message: "Admin only" } }), {
        status: 403,
        headers: { "Content-Type": "application/json" },
      })
    );

    render(<AdminPiecesClient />);
    expect(await screen.findByText("Admin access needed")).toBeTruthy();
    expect(screen.getByText("Admin access required.")).toBeTruthy();
  });

  it("renders honest unavailable states for unimplemented admin endpoints", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Not implemented" }), {
        status: 501,
        headers: { "Content-Type": "application/json" },
      })
    );

    render(<AdminTruthLockClient />);
    expect(await screen.findByText("Truth-Lock audit is not available yet.")).toBeTruthy();

    render(<AdminWagesClient />);
    expect(await screen.findByText("Wage table is not available yet.")).toBeTruthy();

    render(<AdminSettingsClient />);
    expect(await screen.findByText("Settings endpoint is not available yet.")).toBeTruthy();
  });

  it("renders service readiness from /readyz on Health", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({ status: "ok", checks: { db: "ok", redis: "ok", storage: "ok" } }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    render(<AdminHealthClient />);
    expect(await screen.findByText("Database")).toBeTruthy();
    expect(screen.getAllByText("ok").length).toBe(3);
  });

  it("renders approval detail panel with read out and hash match", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          items: [
            {
              id: "ap-1",
              proposal_id: "prop-1",
              artisan_id: "art-1",
              artisan_name: "Maker One",
              piece_title: "Ikat dupatta",
              kind: "price",
              payload: { price_inr: "2800" },
              payload_hash: "b83d90abcdef",
              proposal_status: "approved",
              spoken_summary: "Price 2800. Haan ya na?",
              decision: "HAAN",
              utterance_native: "Haan",
              channel: "voice",
              created_at: "2026-12-10T10:44:00Z",
            },
          ],
          next_cursor: null,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    render(<ApprovalsLogClient />);
    expect(await screen.findByText("Read out")).toBeTruthy();
    expect(screen.getByText("b83d90ab… matches")).toBeTruthy();
  });
});
