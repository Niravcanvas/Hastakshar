import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const webDir = path.resolve(__dirname, "..");
const publicDir = path.join(webDir, "public");
const manifestPath = path.join(webDir, "src", "lib", "asset-manifest.json");

function walkFiles(dir, prefix = "") {
  const entries = readdirSync(dir, { withFileTypes: true }).sort((a, b) =>
    a.name.localeCompare(b.name),
  );
  const files = [];
  for (const entry of entries) {
    if (entry.name.startsWith(".")) continue;
    const rel = prefix ? `${prefix}/${entry.name}` : entry.name;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      files.push(...walkFiles(full, rel));
    } else if (entry.isFile()) {
      files.push({ rel, full });
    }
  }
  return files;
}

function hashedKey(relPath, hash8) {
  const ext = path.extname(relPath);
  if (!ext) return `${relPath}.${hash8}`;
  const stem = relPath.slice(0, -ext.length);
  return `${stem}.${hash8}${ext}`;
}

export function buildManifest() {
  const manifest = {};
  for (const { rel, full } of walkFiles(publicDir)) {
    // A service worker must be served from the app's own origin, never the CDN.
    if (rel === "sw.js") continue;
    const hash8 = createHash("sha256").update(readFileSync(full)).digest("hex").slice(0, 8);
    manifest[`/${rel}`] = hashedKey(rel, hash8);
  }
  return manifest;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const manifest = buildManifest();
  writeFileSync(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`, "utf8");
  console.log(`Wrote ${Object.keys(manifest).length} entries to ${manifestPath}`);
}
