import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import manifest from "../asset-manifest.json";
import { assetUrl } from "../assets";

const PUBLIC_DIR = path.resolve(__dirname, "../../../public");

function collectPublicFiles(dir: string, prefix = ""): Array<{ rel: string; full: string }> {
  const entries = readdirSync(dir, { withFileTypes: true }).sort((a, b) =>
    a.name.localeCompare(b.name),
  );
  const out: Array<{ rel: string; full: string }> = [];
  for (const entry of entries) {
    if (entry.name === ".DS_Store") continue;
    const rel = prefix ? `${prefix}/${entry.name}` : entry.name;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      out.push(...collectPublicFiles(full, rel));
    } else if (entry.isFile()) {
      out.push({ rel, full });
    }
  }
  return out;
}

function expectedHashedKey(relPath: string, filePath: string): string {
  const hash8 = createHash("sha256").update(readFileSync(filePath)).digest("hex").slice(0, 8);
  const ext = path.extname(relPath);
  if (!ext) return `${relPath}.${hash8}`;
  const stem = relPath.slice(0, -ext.length);
  return `${stem}.${hash8}${ext}`;
}

describe("assetUrl", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("returns the path unchanged when NEXT_PUBLIC_ASSET_BASE_URL is unset", () => {
    vi.stubEnv("NEXT_PUBLIC_ASSET_BASE_URL", "");
    expect(assetUrl("/videos/weaving-loom.mp4")).toBe("/videos/weaving-loom.mp4");
  });

  it("returns base + hashed key when NEXT_PUBLIC_ASSET_BASE_URL is set", () => {
    vi.stubEnv("NEXT_PUBLIC_ASSET_BASE_URL", "https://assets.hastakshar.test/");
    expect(assetUrl("/videos/weaving-loom.mp4")).toBe(
      `https://assets.hastakshar.test/${manifest["/videos/weaving-loom.mp4"]}`,
    );
  });

  it("returns unknown paths unchanged even when NEXT_PUBLIC_ASSET_BASE_URL is set", () => {
    vi.stubEnv("NEXT_PUBLIC_ASSET_BASE_URL", "https://assets.hastakshar.test");
    expect(assetUrl("/does-not-exist.png")).toBe("/does-not-exist.png");
  });
});

describe("asset-manifest.json", () => {
  it("matches every file in apps/web/public with current sha256 hashes", () => {
    const expected: Record<string, string> = {};
    for (const { rel, full } of collectPublicFiles(PUBLIC_DIR)) {
      // The service worker is served by the app itself, never by the CDN.
      if (rel === "sw.js") continue;
      expected[`/${rel}`] = expectedHashedKey(rel, full);
    }
    expect(manifest).toEqual(expected);
  });
});
