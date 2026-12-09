import manifest from "./asset-manifest.json";

const ASSET_MANIFEST: Record<string, string> = manifest;

function normalizeBaseUrl(raw: string | undefined): string {
  if (!raw) return "";
  return raw.trim().replace(/\/+$/, "");
}

export function assetUrl(path: string): string {
  const base = normalizeBaseUrl(process.env.NEXT_PUBLIC_ASSET_BASE_URL);
  if (!base) return path;
  const hashedKey = ASSET_MANIFEST[path];
  if (!hashedKey) return path;
  return `${base}/${hashedKey}`;
}
