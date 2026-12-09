import type { ThreadName } from "@/components/CraftTag";
import type { PublicMaker, PublicPiece } from "@/lib/api";

const THREADS: readonly ThreadName[] = ["indigo", "lac", "rose", "turmeric", "neem"];

export function threadForCraft(craft: string): ThreadName {
  const lower = craft.toLowerCase();
  if (lower.includes("ikat")) return "indigo";
  if (lower.includes("kantha")) return "neem";
  if (lower.includes("jamdani")) return "turmeric";
  if (lower.includes("bandhani")) return "rose";
  if (lower.includes("patola")) return "lac";
  let sum = 0;
  for (let i = 0; i < lower.length; i += 1) {
    sum = (sum + lower.charCodeAt(i)) % THREADS.length;
  }
  return THREADS[sum] ?? "indigo";
}

export function getPublicMakerName(piece: PublicPiece, maker?: PublicMaker | null): string {
  const m = maker ?? piece.maker;
  return (
    m?.name_en ||
    m?.name_native ||
    m?.name ||
    piece.maker_name ||
    "Artisan"
  );
}

export function getPublicCluster(piece: PublicPiece, maker?: PublicMaker | null): string {
  const m = maker ?? piece.maker;
  return (
    piece.cluster ||
    m?.cluster ||
    m?.village ||
    ""
  );
}

export function getPublicCraft(piece: PublicPiece, maker?: PublicMaker | null): string {
  const m = maker ?? piece.maker;
  const attrCraft = typeof piece.attributes.craft === "string" ? piece.attributes.craft : null;
  return attrCraft || piece.craft || m?.craft || piece.craft_terms[0] || "Handloom";
}

export function getPublicPhotoUrl(piece: PublicPiece): string | null {
  return piece.photo_urls?.[0] ?? piece.photos[0]?.url ?? null;
}
