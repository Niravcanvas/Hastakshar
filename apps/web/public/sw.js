const CACHE_VERSION = "v1";
const CACHE_NAME = `hastakshar-static-${CACHE_VERSION}`;
const OFFLINE_URL = "/offline";

const NEVER_CACHE_PREFIXES = [
  "/api/",
  "/v1/",
  "/health",
  "/_next/image",
  "/photos/",
  "/videos/",
  "/media/",
  "/talk",
  "/pieces",
  "/profile",
  "/sales",
  "/admin",
  "/signin",
  "/onboarding",
];

const MEDIA_EXTENSION_RE =
  /\.(mp3|wav|ogg|opus|webm|m4a|aac|flac|mp4|mov|avi|jpg|jpeg|png|webp|avif|heic)$/i;

function isCacheableStaticRequest(request, selfOrigin) {
  if (!request || request.method !== "GET") return false;
  if (request.headers && request.headers.has("authorization")) return false;

  const url = new URL(request.url);
  if (url.origin !== selfOrigin) return false;
  if (url.pathname === "/sw.js") return false;

  if (
    request.destination === "audio" ||
    request.destination === "video" ||
    request.destination === "document"
  ) {
    return false;
  }

  for (const prefix of NEVER_CACHE_PREFIXES) {
    if (url.pathname === prefix || url.pathname.startsWith(prefix)) {
      return false;
    }
  }

  if (url.pathname.startsWith("/_next/static/")) {
    return !MEDIA_EXTENSION_RE.test(url.pathname);
  }

  return false;
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll([OFFLINE_URL]))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key !== CACHE_NAME)
            .map((key) => caches.delete(key)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  if (isCacheableStaticRequest(request, self.location.origin)) {
    event.respondWith(
      caches.open(CACHE_NAME).then(async (cache) => {
        const cached = await cache.match(request);
        if (cached) return cached;
        const response = await fetch(request);
        if (response && response.ok && response.type === "basic") {
          await cache.put(request, response.clone());
        }
        return response;
      }),
    );
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(async () => {
        const cache = await caches.open(CACHE_NAME);
        const fallback = await cache.match(OFFLINE_URL);
        return fallback || Response.error();
      }),
    );
  }
});
