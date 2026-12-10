import type { NextConfig } from "next";

function extractOrigin(raw?: string): string | undefined {
  if (!raw) return undefined;
  try {
    return new URL(raw).origin;
  } catch {
    return undefined;
  }
}

function buildAssetRemotePatterns(
  raw?: string,
): NonNullable<NextConfig["images"]>["remotePatterns"] {
  if (!raw) return [];
  try {
    const parsed = new URL(raw);
    const protocol = parsed.protocol.replace(":", "");
    if (protocol !== "http" && protocol !== "https") return [];
    return [
      {
        protocol,
        hostname: parsed.hostname,
        ...(parsed.port ? { port: parsed.port } : {}),
      },
    ];
  } catch {
    return [];
  }
}

const isDev = process.env.NODE_ENV === "development";
const apiOrigin = extractOrigin(process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000");
const storageOrigin = extractOrigin(process.env.NEXT_PUBLIC_STORAGE_ORIGIN);
const assetBaseRaw = process.env.NEXT_PUBLIC_ASSET_BASE_URL;
const assetOrigin = extractOrigin(assetBaseRaw);
const devOrigins = isDev ? ["http://localhost:8000", "http://localhost:9000"] : [];

function uniqueSources(sources: Array<string | undefined>): string {
  return Array.from(new Set(sources.filter((item): item is string => Boolean(item)))).join(" ");
}

const mediaSources = uniqueSources([
  "'self'",
  "blob:",
  "data:",
  assetOrigin,
  storageOrigin,
  apiOrigin,
  "https:",
  ...devOrigins,
]);

function buildCsp({ allowRazorpay }: { allowRazorpay: boolean }): string {
  const scriptSrc = uniqueSources([
    "'self'",
    "'unsafe-inline'",
    isDev ? "'unsafe-eval'" : undefined,
    allowRazorpay ? "https://checkout.razorpay.com" : undefined,
  ]);
  const connectSrc = uniqueSources([
    "'self'",
    apiOrigin,
    storageOrigin,
    ...devOrigins,
    allowRazorpay ? "https://api.razorpay.com" : undefined,
    allowRazorpay ? "https://checkout.razorpay.com" : undefined,
  ]);
  const directives = [
    "default-src 'self'",
    `script-src ${scriptSrc}`,
    "style-src 'self' 'unsafe-inline'",
    `img-src ${mediaSources}`,
    `media-src ${mediaSources}`,
    "font-src 'self' data:",
    `connect-src ${connectSrc}`,
    ...(allowRazorpay
      ? ["frame-src 'self' https://api.razorpay.com https://checkout.razorpay.com"]
      : []),
    "object-src 'none'",
    "base-uri 'self'",
    "frame-ancestors 'self'",
  ];
  return directives.join("; ");
}

const securityHeaders = [
  { key: "X-DNS-Prefetch-Control", value: "on" },
  { key: "X-Frame-Options", value: "SAMEORIGIN" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "microphone=(self), camera=(self), geolocation=()" },
  {
    key: "Content-Security-Policy",
    value: buildCsp({ allowRazorpay: false }),
  },
];

const PUBLIC_PAGE_CACHE = "public, max-age=0, s-maxage=3600, stale-while-revalidate=86400";
const PUBLIC_ASSET_CACHE = "public, max-age=3600, s-maxage=86400, stale-while-revalidate=604800";
const PRIVATE_NO_STORE = "private, no-store";

const PUBLIC_MARKETING_ROUTES = [
  "/",
  "/about",
  "/journal",
  "/journal/:path*",
  "/privacy",
  "/terms",
  "/security",
  "/cookies",
];

const PUBLIC_ASSET_ROUTES = [
  "/brand/:path*",
  "/icons/:path*",
  "/illustrations/:path*",
  "/photos/:path*",
  "/videos/:path*",
];

const PRIVATE_APP_ROUTES = [
  "/pieces",
  "/pieces/:path*",
  "/profile",
  "/profile/:path*",
  "/sales",
  "/sales/:path*",
  "/talk",
  "/talk/:path*",
  "/admin",
  "/admin/:path*",
  "/signin",
  "/onboarding",
  "/shop/:id/checkout",
];

// Server-rendered from published data, so the edge copy is kept short.
const PUBLIC_LIVE_CACHE = "public, max-age=0, s-maxage=60, stale-while-revalidate=300";

const PUBLIC_LIVE_ROUTES = ["/shop", "/shop/:id", "/story/:id", "/inquiry", "/verify"];

const nextConfig: NextConfig = {
  output: "standalone",
  images: {
    remotePatterns: buildAssetRemotePatterns(assetBaseRaw),
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: securityHeaders,
      },
      {
        source: "/sw.js",
        headers: [{ key: "Cache-Control", value: "no-cache" }],
      },
      {
        source: "/shop/:id/checkout",
        headers: [
          {
            key: "Content-Security-Policy",
            value: buildCsp({ allowRazorpay: true }),
          },
        ],
      },
      ...PUBLIC_MARKETING_ROUTES.map((source) => ({
        source,
        headers: [{ key: "Cache-Control", value: PUBLIC_PAGE_CACHE }],
      })),
      ...PUBLIC_ASSET_ROUTES.map((source) => ({
        source,
        headers: [{ key: "Cache-Control", value: PUBLIC_ASSET_CACHE }],
      })),
      ...PUBLIC_LIVE_ROUTES.map((source) => ({
        source,
        headers: [{ key: "Cache-Control", value: PUBLIC_LIVE_CACHE }],
      })),
      ...PRIVATE_APP_ROUTES.map((source) => ({
        source,
        headers: [{ key: "Cache-Control", value: PRIVATE_NO_STORE }],
      })),
    ];
  },
};

export default nextConfig;
