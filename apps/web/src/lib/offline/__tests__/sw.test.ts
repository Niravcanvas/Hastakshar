import { readFileSync } from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { describe, expect, it, vi } from "vitest";

const SW_PATH = path.resolve(process.cwd(), "public/sw.js");
const ORIGIN = "https://hastakshar.example";

interface MockRequest {
  url: string;
  method: string;
  mode: string;
  destination: string;
  headers: Headers;
}

function makeRequest(
  urlPath: string,
  opts: Partial<Omit<MockRequest, "url" | "headers">> & { headers?: Record<string, string> } = {},
): MockRequest {
  const url = urlPath.startsWith("http") ? urlPath : `${ORIGIN}${urlPath}`;
  return {
    url,
    method: opts.method ?? "GET",
    mode: opts.mode ?? "cors",
    destination: opts.destination ?? "",
    headers: new Headers(opts.headers),
  };
}

function makeResponse(body: string, init: { status?: number; type?: ResponseType } = {}) {
  const status = init.status ?? 200;
  const type = init.type ?? "basic";
  return {
    ok: status >= 200 && status < 300,
    status,
    type,
    body,
    clone() {
      return makeResponse(body, { status, type });
    },
  };
}

function loadServiceWorker(fetchImpl: ReturnType<typeof vi.fn>) {
  const cacheStore = new Map<string, Map<string, ReturnType<typeof makeResponse>>>();
  const listeners = new Map<string, (event: unknown) => void>();

  const cachesMock = {
    async open(name: string) {
      let bucket = cacheStore.get(name);
      if (!bucket) {
        bucket = new Map();
        cacheStore.set(name, bucket);
      }
      return {
        async addAll(urls: string[]) {
          for (const u of urls) {
            const fullUrl = u.startsWith("http") ? u : `${ORIGIN}${u}`;
            bucket!.set(fullUrl, makeResponse(`cached:${u}`));
          }
        },
        async match(req: string | MockRequest) {
          const raw = typeof req === "string" ? req : req.url;
          const fullUrl = raw.startsWith("http") ? raw : `${ORIGIN}${raw}`;
          return bucket!.get(fullUrl);
        },
        async put(req: string | MockRequest, res: ReturnType<typeof makeResponse>) {
          const raw = typeof req === "string" ? req : req.url;
          const fullUrl = raw.startsWith("http") ? raw : `${ORIGIN}${raw}`;
          bucket!.set(fullUrl, res);
        },
      };
    },
    async keys() {
      return Array.from(cacheStore.keys());
    },
    async delete(name: string) {
      return cacheStore.delete(name);
    },
  };

  const skipWaiting = vi.fn(async () => {});
  const claim = vi.fn(async () => {});

  const selfMock = {
    location: { origin: ORIGIN },
    skipWaiting,
    clients: { claim },
    addEventListener(type: string, handler: (event: unknown) => void) {
      listeners.set(type, handler);
    },
  };

  const context = vm.createContext({
    self: selfMock,
    caches: cachesMock,
    fetch: fetchImpl,
    URL,
    Response: {
      error: () => makeResponse("error", { status: 0, type: "error" }),
    },
  });

  const code = readFileSync(SW_PATH, "utf8");
  vm.runInContext(code, context);

  async function dispatchLifecycle(type: "install" | "activate") {
    const promises: Promise<unknown>[] = [];
    const handler = listeners.get(type);
    expect(handler).toBeDefined();
    handler!({
      waitUntil(p: Promise<unknown>) {
        promises.push(p);
      },
    });
    await Promise.all(promises);
  }

  async function dispatchFetch(request: MockRequest) {
    let responsePromise: Promise<unknown> | undefined;
    const handler = listeners.get("fetch");
    expect(handler).toBeDefined();
    handler!({
      request,
      respondWith(p: Promise<unknown>) {
        responsePromise = Promise.resolve(p);
      },
    });
    if (!responsePromise) return { intercepted: false as const, response: undefined };
    return { intercepted: true as const, response: await responsePromise };
  }

  return {
    cacheStore,
    skipWaiting,
    claim,
    dispatchLifecycle,
    dispatchFetch,
  };
}

describe("service worker caching rules (public/sw.js)", () => {
  it("precaches /offline on install and deletes old cache versions on activate", async () => {
    const fetchMock = vi.fn();
    const sw = loadServiceWorker(fetchMock);
    sw.cacheStore.set("hastakshar-static-v0", new Map());
    sw.cacheStore.set("legacy-cache", new Map());

    await sw.dispatchLifecycle("install");
    expect(sw.skipWaiting).toHaveBeenCalledTimes(1);
    expect(sw.cacheStore.get("hastakshar-static-v1")?.has(`${ORIGIN}/offline`)).toBe(true);

    await sw.dispatchLifecycle("activate");
    expect(sw.claim).toHaveBeenCalledTimes(1);
    expect(sw.cacheStore.has("hastakshar-static-v0")).toBe(false);
    expect(sw.cacheStore.has("legacy-cache")).toBe(false);
    expect(sw.cacheStore.has("hastakshar-static-v1")).toBe(true);
  });

  it("caches hashed /_next/static/ assets and serves them cache-first", async () => {
    const fetchMock = vi.fn(async () => makeResponse("chunk-js"));
    const sw = loadServiceWorker(fetchMock);
    await sw.dispatchLifecycle("install");

    const req = makeRequest("/_next/static/chunks/app-abc123.js");
    const first = await sw.dispatchFetch(req);
    expect(first.intercepted).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    const second = await sw.dispatchFetch(req);
    expect(second.intercepted).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect((second.response as { body: string }).body).toBe("chunk-js");
  });

  it("never caches API responses, non-GET requests, or /sw.js", async () => {
    const fetchMock = vi.fn(async () => makeResponse("api-ok"));
    const sw = loadServiceWorker(fetchMock);
    await sw.dispatchLifecycle("install");

    const paths = [
      makeRequest("/api/v1/turns"),
      makeRequest("/v1/pieces"),
      makeRequest("https://api.hastakshar.example/v1/turns"),
      makeRequest("/api/v1/turns", { method: "POST" }),
      makeRequest("/sw.js"),
      makeRequest("/_next/static/chunks/app-abc123.js", {
        headers: { authorization: "Bearer secret" },
      }),
    ];

    for (const req of paths) {
      const result = await sw.dispatchFetch(req);
      expect(result.intercepted).toBe(false);
    }
    expect(sw.cacheStore.get("hastakshar-static-v1")?.size).toBe(1); // only /offline
  });

  it("never caches audio or artisan photos", async () => {
    const fetchMock = vi.fn(async () => makeResponse("media"));
    const sw = loadServiceWorker(fetchMock);
    await sw.dispatchLifecycle("install");

    const mediaRequests = [
      makeRequest("/media/voice-note.opus", { destination: "audio" }),
      makeRequest("/_next/static/chunks/clip.mp3", { destination: "audio" }),
      makeRequest("/_next/image?url=%2Fphotos%2Fartisan.jpg"),
      makeRequest("/photos/artisan-1.jpg", { destination: "image" }),
      makeRequest("https://storage.example/artisan-photo.jpg", { destination: "image" }),
      makeRequest("/_next/static/chunks/photo.jpg"),
    ];

    for (const req of mediaRequests) {
      const result = await sw.dispatchFetch(req);
      expect(result.intercepted).toBe(false);
    }
    expect(sw.cacheStore.get("hastakshar-static-v1")?.size).toBe(1);
  });

  it("never caches authenticated pages and falls back to /offline when navigation is offline", async () => {
    const fetchMock = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    const sw = loadServiceWorker(fetchMock);
    await sw.dispatchLifecycle("install");

    for (const route of ["/talk", "/pieces", "/profile", "/sales", "/admin", "/onboarding"]) {
      const result = await sw.dispatchFetch(
        makeRequest(route, { mode: "navigate", destination: "document" }),
      );
      expect(result.intercepted).toBe(true);
      expect((result.response as { body: string }).body).toBe("cached:/offline");
      expect(sw.cacheStore.get("hastakshar-static-v1")?.has(`${ORIGIN}${route}`)).toBe(false);
    }
  });
});
