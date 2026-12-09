import type { NextConfig } from "next";

function extractOrigin(raw?: string): string | undefined {
  if (!raw) return undefined;
  try {
    return new URL(raw).origin;
  } catch {
    return undefined;
  }
}

const isDev = process.env.NODE_ENV === "development";
const apiOrigin = extractOrigin(process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000");
const storageOrigin = extractOrigin(process.env.NEXT_PUBLIC_STORAGE_ORIGIN);
const devOrigins = isDev ? ["http://localhost:8000", "http://localhost:9000"] : [];

function uniqueSources(sources: Array<string | undefined>): string {
  return Array.from(new Set(sources.filter((item): item is string => Boolean(item)))).join(" ");
}

const mediaSources = uniqueSources([
  "'self'",
  "blob:",
  "data:",
  storageOrigin,
  apiOrigin,
  "https:",
  ...devOrigins,
]);

const connectSources = uniqueSources([
  "'self'",
  apiOrigin,
  storageOrigin,
  ...devOrigins,
]);

const securityHeaders = [
  { key: "X-DNS-Prefetch-Control", value: "on" },
  { key: "X-Frame-Options", value: "SAMEORIGIN" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "microphone=(self), camera=(self), geolocation=()" },
  {
    key: "Content-Security-Policy",
    value: [
      "default-src 'self'",
      `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
      "style-src 'self' 'unsafe-inline'",
      `img-src ${mediaSources}`,
      `media-src ${mediaSources}`,
      "font-src 'self' data:",
      `connect-src ${connectSources}`,
      "object-src 'none'",
      "base-uri 'self'",
      "frame-ancestors 'self'",
    ].join("; "),
  },
];

const nextConfig: NextConfig = {
  output: "standalone",
  images: {
    remotePatterns: [],
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: securityHeaders,
      },
    ];
  },
};

export default nextConfig;
