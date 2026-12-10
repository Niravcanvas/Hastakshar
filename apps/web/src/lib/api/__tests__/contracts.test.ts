import { describe, expect, it, vi } from "vitest";
import { getPhotoSignedUrl, getReadyz, postAudioTurn } from "@/lib/api/endpoints";
import {
  AdminAgentTraceResponseSchema,
  AdminApprovalSchema,
  AdminArtisanSchema,
  MarketBandResponseSchema,
  ReadyzResponseSchema,
  TurnResponseSchema,
} from "@/lib/api/schemas";

describe("API contract schemas & requests", () => {
  it("parses degraded TurnResult with null reply.text_native and PieceView without timestamps", () => {
    const parsed = TurnResponseSchema.parse({
      turn_id: "11111111-1111-1111-1111-111111111111",
      transcript: null,
      reply: {
        text_native: null,
        text_en: "Voice transcription is temporarily unavailable. Please type your message.",
        audio_url: null,
        lang: "hi-IN",
      },
      proposal: null,
      piece: {
        id: "22222222-2222-2222-2222-222222222222",
        stage: "DRAFT",
        title: null,
        attributes: {},
        claims: [],
        truth_lock_passed: false,
        photos: [{ key: "artisans/a/pieces/p/1.jpg", sha256: "a".repeat(64), bytes: 1234 }],
        story_native: null,
        story_en: null,
        craft_terms: [],
        cost_floor_inr: null,
        market_band: null,
        price_inr: null,
        created_at: null,
        updated_at: null,
      },
      needs: "type_instead",
      degraded: ["stt_fallback", "tts_fallback"],
    });

    expect(parsed.reply.text_native).toBeNull();
    expect(parsed.piece?.photos[0]?.bytes).toBe(1234);
    expect(parsed.piece?.created_at).toBeNull();
  });

  it("parses MarketBandResponse with nullable observed_at", () => {
    const parsed = MarketBandResponseSchema.parse({
      band: { min: "1200", median: "1800", p90: "2500", n: 3 },
      n: 3,
      sources: [{ source: "ondc-seed", observed_at: null }],
    });

    expect(parsed.sources[0]?.observed_at).toBeNull();
  });

  it("parses backend AdminApprovalItem, AdminArtisanItem, AdminAgentTraceResponse, and readyz", () => {
    const approval = AdminApprovalSchema.parse({
      id: "app-1",
      artisan_id: "art-1",
      artisan_name: "Meera Devi",
      phone_masked: "+91******3210",
      proposal_id: "prop-1",
      piece_id: "piece-1",
      piece_title: "Ikat Stole",
      kind: "price",
      payload: { price_inr: "2600" },
      payload_hash: "deadbeef",
      proposal_status: "approved",
      spoken_summary: "Price ₹2,600. Haan ya na?",
      decision: "HAAN",
      utterance_native: "हाँ",
      channel: "voice",
      created_at: "2026-12-09T10:00:00Z",
    });

    expect(approval.proposal_summary).toBe("Price ₹2,600. Haan ya na?");
    expect(approval.proposal_kind).toBe("price");

    const artisan = AdminArtisanSchema.parse({
      id: "art-1",
      phone_masked: "+91******3210",
      name_native: "मीरा देवी",
      name_en: "Meera Devi",
      locale: "hi-IN",
      village: "Nuapatna",
      cluster: "Cuttack",
      craft: "Ikat",
      looms: 2,
      wage_rate_inr_hr: "90",
      onboarded: true,
      is_fixture: false,
      pieces_count: 3,
      published_count: 1,
      created_at: "2026-12-09T09:00:00Z",
    });

    expect(artisan.published_count).toBe(1);
    expect(artisan.pieces_count).toBe(3);

    const trace = AdminAgentTraceResponseSchema.parse({
      items: [
        {
          id: "ev-1",
          artisan_id: "art-1",
          session_id: "sess-1",
          piece_id: null,
          agent_name: "router",
          latency_ms: 42,
          tokens: 120,
          metadata: {
            turn_id: "turn-9",
            step: "route",
            provider: "gemini",
            ok: true,
          },
          created_at: "2026-12-09T10:00:00Z",
        },
      ],
      next_cursor: null,
    });

    expect(trace.events[0]?.step).toBe("route");
    expect(trace.events[0]?.turn_id).toBe("turn-9");
    expect(trace.events[0]?.provider).toBe("gemini");
    expect(trace.events[0]?.ok).toBe(true);

    const ready = ReadyzResponseSchema.parse({
      status: "ok",
      checks: { db: "ok", redis: "ok", storage: "ok" },
    });
    expect(ready.checks.storage).toBe("ok");
  });

  it("keeps path slashes in getPhotoSignedUrl and ensures non-empty audio MIME type on /turn", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ url: "https://storage.example.com/signed", expires_in: 300 }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            turn_id: "t-1",
            transcript: null,
            reply: { text_native: "ok", text_en: "ok", audio_url: null, lang: "en-IN" },
            proposal: null,
            piece: null,
            needs: null,
            degraded: [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );

    await getPhotoSignedUrl("piece-1", "artisans/art-1/pieces/piece-1/photo.jpg");
    const photoUrlCall = String(fetchMock.mock.calls[0]?.[0]);
    expect(photoUrlCall).toContain(
      "/api/v1/pieces/piece-1/photos/artisans/art-1/pieces/piece-1/photo.jpg/url"
    );

    await postAudioTurn({ audio: new Blob(["bytes"]) });
    const formBody = fetchMock.mock.calls[1]?.[1]?.body as FormData;
    const uploadedAudio = formBody.get("audio") as File;
    expect(uploadedAudio.type).toBe("audio/webm");
  });

  it("requests /readyz at the root prefix rather than /api/v1/readyz", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({ status: "ok", checks: { db: "ok", redis: "ok", storage: "ok" } }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    await getReadyz();
    const readyzUrl = String(fetchMock.mock.calls[0]?.[0]);
    expect(readyzUrl).toMatch(/\/readyz$/);
    expect(readyzUrl).not.toContain("/api/v1/readyz");
  });
});

describe("Production CSP headers", () => {
  it("omits unsafe-eval and allows signed storage uploads and media playback", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NEXT_PUBLIC_API_URL", "https://api.hastakshar.example");
    vi.stubEnv("NEXT_PUBLIC_STORAGE_ORIGIN", "https://media.hastakshar.example");
    vi.resetModules();

    const { default: nextConfig } = await import("../../../../next.config");
    const headerRules = await nextConfig.headers!();
    const cspHeader = headerRules[0]?.headers.find((h) => h.key === "Content-Security-Policy");
    expect(cspHeader).toBeDefined();

    const csp = cspHeader!.value;
    expect(csp).not.toContain("unsafe-eval");
    expect(csp).toContain("script-src 'self' 'unsafe-inline'");
    expect(csp).toContain(
      "connect-src 'self' https://api.hastakshar.example https://media.hastakshar.example;"
    );
    expect(csp).toContain(
      "img-src 'self' blob: data: https://media.hastakshar.example https://api.hastakshar.example https:"
    );
    expect(csp).toContain(
      "media-src 'self' blob: data: https://media.hastakshar.example https://api.hastakshar.example https:"
    );
    expect(csp).not.toContain("razorpay.com");

    const checkoutRule = headerRules.find((rule) => rule.source === "/shop/:id/checkout");
    const checkoutCsp = checkoutRule?.headers.find((h) => h.key === "Content-Security-Policy")?.value;
    expect(checkoutCsp).toBeDefined();
    expect(checkoutCsp).toContain("https://checkout.razorpay.com");
    expect(checkoutCsp).toContain("https://api.razorpay.com");

    vi.unstubAllEnvs();
    vi.resetModules();
  });
});
