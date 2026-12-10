import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { StatusPill } from "@/components/StatusPill";
import { ArtisanSessionProvider } from "@/components/artisan/ArtisanSessionContext";
import { OrderDetailScreen } from "@/components/artisan/OrderDetailScreen";
import { ProfileHelpScreen } from "@/components/artisan/ProfileHelpScreen";
import { ProfileWorkScreen } from "@/components/artisan/ProfileWorkScreen";
import { SalesScreen } from "@/components/artisan/SalesScreen";
import { SignInScreen } from "@/components/auth/SignInScreen";
import { ALL_LANGUAGE_OPTIONS, getChromeStrings, LOCALE_STORAGE_KEY } from "@/lib/i18n";
import { setSessionToken } from "@/lib/session";

const TEST_ARTISAN = {
  id: "art-1",
  phone_masked: "+91******3210",
  name_native: "Lakshmi",
  name_en: "Lakshmi",
  locale: "en-IN",
  village: "Pochampally",
  cluster: "Yadadri",
  cluster_native: null,
  craft: "Ikat",
  looms: 2,
  days_per_piece_default: 5,
  wage_rate_inr_hr: "75",
  onboarded: true,
};

describe("Artisan UI screens & guardrails", () => {
  beforeEach(() => {
    setSessionToken("valid-token");
  });

  it("renders StatusPill as plain text with icon (no pill border or background classes)", () => {
    const { container } = render(<StatusPill status="haan" label="Verified" />);
    const el = container.firstElementChild;
    expect(el?.textContent).toContain("Verified");
    expect(el?.className).not.toContain("border");
    expect(el?.className).not.toContain("bg-status-haan-tint");
    expect(el?.className).not.toContain("rounded");
  });

  it("shows LanguagePicker first on /signin when no language is stored, then transitions to phone entry", async () => {
    render(<SignInScreen />);

    const tamilBtn = await screen.findByRole("button", { name: /தமிழ்/i });
    fireEvent.click(tamilBtn);
    fireEvent.click(tamilBtn);

    expect(localStorage.getItem(LOCALE_STORAGE_KEY)).toBe("ta-IN");
    expect(await screen.findByLabelText("தொலைபேசி எண்")).toBeTruthy();
  });

  it("skips LanguagePicker on /signin when a language is already stored", async () => {
    localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    render(<SignInScreen />);

    expect(await screen.findByLabelText("Phone number")).toBeTruthy();
  });

  it("saves profile work fields via PATCH /me", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.endsWith("/api/v1/me") && method === "GET") {
        return new Response(JSON.stringify(TEST_ARTISAN), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.endsWith("/api/v1/me") && method === "PATCH") {
        const patch = JSON.parse(String(init?.body ?? "{}")) as Record<string, unknown>;
        return new Response(JSON.stringify({ ...TEST_ARTISAN, ...patch }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response("{}", { status: 404 });
    });

    render(
      <ArtisanSessionProvider>
        <ProfileWorkScreen />
      </ArtisanSessionProvider>
    );

    const loomsInput = (await screen.findByLabelText("Workstations / Looms")) as HTMLInputElement;
    expect(loomsInput.value).toBe("2");
    fireEvent.change(loomsInput, { target: { value: "3" } });

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Save" }));
    });

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          ([u, init]) => String(u).endsWith("/api/v1/me") && init?.method === "PATCH"
        )
      ).toBe(true);
    });
    expect(await screen.findByText("Saved.")).toBeTruthy();
  });

  it("hides listen buttons on static help cards where no audio exists", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(TEST_ARTISAN), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );

    render(
      <ArtisanSessionProvider>
        <ProfileHelpScreen />
      </ArtisanSessionProvider>
    );

    expect(await screen.findByText("How do I add a new piece?")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /listen/i })).toBeNull();
  });

  it("shows honest unavailable state on OrderDetailScreen when /orders returns 501", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      if (url.endsWith("/api/v1/me")) {
        return new Response(JSON.stringify(TEST_ARTISAN), {
          status: 200,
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
        <OrderDetailScreen orderId="ord-1" />
      </ArtisanSessionProvider>
    );

    expect(await screen.findByText("Orders are not available yet.")).toBeTruthy();
  });

  it("provides localized strings for every supported locale", () => {
    const titles = new Set(ALL_LANGUAGE_OPTIONS.map((opt) => getChromeStrings(opt.code).chooseLangTitle));
    expect(titles.size).toBe(ALL_LANGUAGE_OPTIONS.length);
  });

  it("routes SalesScreen order acceptance through request-acceptance and HAAN proposal, never /advance", async () => {
    const order = {
      id: "ord-pending-1",
      piece_id: "piece-1",
      buyer: "Rhea (+919811112233)",
      amount_inr: "3200",
      channel: "storefront",
      status: "PENDING",
      piece_title: "Ikat Stole",
      created_at: "2026-12-10T10:00:00Z",
    };
    const proposal = {
      id: "prop-accept-1",
      kind: "order_accept",
      spoken_summary: "New order for Ikat Stole at 3200 rupees. Accept this order? Yes or no?",
      payload: { order_id: "ord-pending-1", piece_id: "piece-1", amount_inr: "3200" },
      payload_hash: "abc123",
      status: "pending",
      expires_at: "2026-12-11T10:00:00Z",
    };

    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/api/v1/me")) {
        return new Response(JSON.stringify(TEST_ARTISAN), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.endsWith("/api/v1/orders") && method === "GET") {
        return new Response(JSON.stringify({ items: [order], next_cursor: null }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.endsWith("/api/v1/inquiries") && method === "GET") {
        return new Response(JSON.stringify({ items: [], next_cursor: null }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.endsWith("/api/v1/proposals/pending")) {
        return new Response(JSON.stringify({ error: { code: "not_found", message: "none" } }), {
          status: 404,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.endsWith("/api/v1/orders/ord-pending-1/request-acceptance") && method === "POST") {
        return new Response(JSON.stringify(proposal), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.endsWith("/api/v1/turn") && method === "POST") {
        order.status = "ACCEPTED";
        return new Response(
          JSON.stringify({
            turn_id: "t-1",
            transcript: null,
            reply: { text_native: "Accepted", text_en: "Accepted", audio_url: null, lang: "en-IN" },
            proposal: null,
            piece: null,
            needs: null,
            degraded: [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response("{}", { status: 404 });
    });

    render(
      <ArtisanSessionProvider>
        <SalesScreen />
      </ArtisanSessionProvider>
    );

    const acceptBtn = await screen.findByRole("button", { name: "Accept order" });
    fireEvent.click(acceptBtn);

    expect(await screen.findByText(proposal.spoken_summary)).toBeTruthy();
    const haanBtn = screen.getByRole("button", { name: /Haan/i });
    fireEvent.click(haanBtn);

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(([u]) => String(u).endsWith("/api/v1/turn"))
      ).toBe(true);
    });
    expect(
      fetchMock.mock.calls.some(([u]) => String(u).includes("/advance"))
    ).toBe(false);
  });
});
