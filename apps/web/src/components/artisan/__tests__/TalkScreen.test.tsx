import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ArtisanChrome } from "@/components/artisan/ArtisanChrome";
import { ArtisanSessionProvider } from "@/components/artisan/ArtisanSessionContext";
import { TalkScreen } from "@/components/artisan/TalkScreen";
import { setSessionToken } from "@/lib/session";

class MockMediaRecorder {
  static instances: MockMediaRecorder[] = [];
  static isTypeSupported = vi.fn((type: string) => type === "audio/webm;codecs=opus");

  readonly mimeType: string;
  state: "inactive" | "recording" = "inactive";
  ondataavailable: ((event: BlobEvent) => void) | null = null;
  onstop: (() => void) | null = null;
  onerror: ((event: Event) => void) | null = null;

  constructor(_stream: MediaStream, options?: MediaRecorderOptions) {
    this.mimeType = options?.mimeType ?? "audio/webm";
    MockMediaRecorder.instances.push(this);
  }

  start = vi.fn(() => {
    this.state = "recording";
  });

  stop = vi.fn(() => {
    if (this.state === "inactive") return;
    this.state = "inactive";
    this.ondataavailable?.({
      data: new Blob(["recorded-opus"], { type: this.mimeType }),
    } as BlobEvent);
    this.onstop?.();
  });
}

function setupMediaMocks() {
  MockMediaRecorder.instances = [];
  const trackStop = vi.fn();
  const fakeStream = {
    getTracks: () => [{ stop: trackStop }],
  } as unknown as MediaStream;

  Object.defineProperty(globalThis, "MediaRecorder", {
    configurable: true,
    writable: true,
    value: MockMediaRecorder,
  });
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    writable: true,
    value: {
      getUserMedia: vi.fn().mockResolvedValue(fakeStream),
    },
  });

  const speakSpy = vi.fn();
  const cancelSpy = vi.fn();
  Object.defineProperty(window, "speechSynthesis", {
    configurable: true,
    writable: true,
    value: {
      speak: speakSpy,
      cancel: cancelSpy,
    },
  });
  Object.defineProperty(globalThis, "SpeechSynthesisUtterance", {
    configurable: true,
    writable: true,
    value: class FakeUtterance {
      text: string;
      lang = "";
      onstart: (() => void) | null = null;
      onend: (() => void) | null = null;
      onerror: (() => void) | null = null;
      constructor(text: string) {
        this.text = text;
      }
    },
  });

  return { speakSpy, trackStop };
}

function renderTalkWithShell() {
  return render(
    <ArtisanSessionProvider>
      <ArtisanChrome>
        <TalkScreen />
      </ArtisanChrome>
    </ArtisanSessionProvider>
  );
}

describe("TalkScreen state machine & onboarding gate", () => {
  beforeEach(() => {
    setSessionToken("valid-session-token");
    Object.defineProperty(navigator, "onLine", {
      configurable: true,
      writable: true,
      value: true,
    });
  });

  it("shows language chooser when not onboarded, calls PATCH /me {locale}, then records audio, speaks tts_fallback, and approves proposal", async () => {
    const { speakSpy, trackStop } = setupMediaMocks();

    let currentArtisan = {
      id: "art-1",
      phone_masked: "+91******3210",
      name_native: null,
      name_en: null,
      locale: "hi-IN",
      village: null,
      cluster: null,
      cluster_native: null,
      craft: null,
      looms: null,
      days_per_piece_default: null,
      wage_rate_inr_hr: null,
      onboarded: false,
    };

    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.endsWith("/api/v1/me") && method === "GET") {
        return new Response(JSON.stringify(currentArtisan), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }

      if (url.endsWith("/api/v1/me") && method === "PATCH") {
        const patch = JSON.parse(String(init?.body ?? "{}")) as { locale?: string };
        currentArtisan = { ...currentArtisan, locale: patch.locale ?? currentArtisan.locale };
        return new Response(JSON.stringify(currentArtisan), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }

      if (url.endsWith("/api/v1/proposals/pending") && method === "GET") {
        return new Response(JSON.stringify({ error: { code: "not_found", message: "none" } }), {
          status: 404,
          headers: { "Content-Type": "application/json" },
        });
      }

      if (url.endsWith("/api/v1/turn") && method === "POST") {
        if (init?.body instanceof FormData) {
          expect(init.body.get("channel")).toBe("pwa");
          expect(init.body.get("audio")).toBeTruthy();
          return new Response(
            JSON.stringify({
              turn_id: "turn-1",
              transcript: { text_native: "किंमत २००० ठेवा", lang: "mr-IN", confidence: 0.94 },
              reply: {
                text_native: "किंमत ₹२,००० सुचवली आहे. हो की नाही?",
                text_en: "Suggested price is ₹2,000. Yes or no?",
                audio_url: null,
                lang: "mr-IN",
              },
              proposal: {
                id: "prop-42",
                kind: "price",
                spoken_summary: "किंमत ₹२,०००. हो की नाही?",
                payload: { price_inr: "2000", cost_floor_inr: "1400" },
                payload_hash: "abcdef123456",
                status: "pending",
                expires_at: "2026-12-10T00:00:00Z",
              },
              piece: null,
              needs: null,
              degraded: ["tts_fallback"],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }

        const jsonBody = JSON.parse(String(init?.body ?? "{}")) as {
          channel: string;
          proposal_id?: string;
          decision?: string;
        };
        expect(jsonBody).toEqual({
          channel: "button",
          proposal_id: "prop-42",
          decision: "HAAN",
        });
        return new Response(
          JSON.stringify({
            turn_id: "turn-2",
            transcript: null,
            reply: {
              text_native: "मंजूर झाले.",
              text_en: "Approved.",
              audio_url: null,
              lang: "mr-IN",
            },
            proposal: null,
            piece: null,
            needs: null,
            degraded: ["tts_fallback"],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }

      return new Response(JSON.stringify({ error: { code: "not_found", message: "not found" } }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      });
    });

    renderTalkWithShell();

    // Onboarding gate shows language chooser first
    const marathiBtn = await screen.findByRole("button", { name: /मराठी/i });
    fireEvent.click(marathiBtn);
    fireEvent.click(marathiBtn); // tap again confirms

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          ([u, init]) => String(u).endsWith("/api/v1/me") && init?.method === "PATCH"
        )
      ).toBe(true);
    });

    // Chrome now renders in Marathi ("बोला" for Speak)
    const speakBtn = await screen.findByRole("button", { name: "बोला" });
    await act(async () => {
      fireEvent.click(speakBtn);
    });

    expect(MockMediaRecorder.instances).toHaveLength(1);
    const stopBtn = await screen.findByRole("button", { name: "थांबवा" });

    await act(async () => {
      fireEvent.click(stopBtn);
    });

    expect(trackStop).toHaveBeenCalled();

    // Renders transcript, reply, speaks via speechSynthesis, and renders ProposalCard
    expect(await screen.findByText("किंमत २००० ठेवा")).toBeTruthy();
    expect(await screen.findByText("किंमत ₹२,००० सुचवली आहे. हो की नाही?")).toBeTruthy();
    expect(speakSpy).toHaveBeenCalled();
    expect(await screen.findByText("किंमत ₹२,०००. हो की नाही?")).toBeTruthy();

    // Tap Haan button ("हो" in Marathi)
    const haanBtn = await screen.findByRole("button", { name: "हो" });
    await act(async () => {
      fireEvent.click(haanBtn);
    });

    expect(await screen.findByText("मंजूर झाले.")).toBeTruthy();
  });

  it("auto-stops recording at 25 seconds and queues offline turns with live queue pill", async () => {
    setupMediaMocks();

    const onboardedArtisan = {
      id: "art-2",
      phone_masked: "+91******1111",
      name_native: "Test Artisan",
      name_en: "Test Artisan",
      locale: "en-IN",
      village: "Village",
      cluster: "Cluster",
      cluster_native: null,
      craft: "Ikat",
      looms: 1,
      days_per_piece_default: 4,
      wage_rate_inr_hr: "100",
      onboarded: true,
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.endsWith("/api/v1/me") && method === "GET") {
        return new Response(JSON.stringify(onboardedArtisan), {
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
      if (url.endsWith("/api/v1/turn")) {
        return new Response(
          JSON.stringify({
            turn_id: "turn-25s",
            transcript: { text_native: "auto stopped clip", lang: "en-IN", confidence: 0.9 },
            reply: {
              text_native: "Got your 25 second clip.",
              text_en: "Got your 25 second clip.",
              audio_url: null,
              lang: "en-IN",
            },
            proposal: null,
            piece: null,
            needs: null,
            degraded: ["tts_fallback"],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response("{}", { status: 404 });
    });

    renderTalkWithShell();
    const speakBtn = await screen.findByRole("button", { name: "Speak" });

    vi.useFakeTimers();
    await act(async () => {
      fireEvent.click(speakBtn);
    });
    expect(MockMediaRecorder.instances).toHaveLength(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(25_000);
    });
    vi.useRealTimers();

    expect(MockMediaRecorder.instances[0].stop).toHaveBeenCalled();
    expect(await screen.findByText("Got your 25 second clip.")).toBeTruthy();

    // Now test offline queueing & live "Saved on phone · will send" pill
    Object.defineProperty(navigator, "onLine", {
      configurable: true,
      writable: true,
      value: false,
    });
    act(() => {
      window.dispatchEvent(new Event("offline"));
    });

    const typeBtn = screen.getByRole("button", { name: "Type" });
    fireEvent.click(typeBtn);
    const input = screen.getByLabelText("Type a message");
    fireEvent.change(input, { target: { value: "Offline voice fallback text" } });

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Send" }));
    });

    expect(await screen.findByText("Saved on phone · will send (1)")).toBeTruthy();
  });
});
