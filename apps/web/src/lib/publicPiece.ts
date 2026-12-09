import type { PublicMaker, PublicPiece } from "@/lib/api";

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

export function getPublicPhotoUrls(piece: PublicPiece): string[] {
  const urls: string[] = [];
  if (piece.photo_urls) {
    for (const u of piece.photo_urls) {
      if (u && !urls.includes(u)) urls.push(u);
    }
  }
  for (const photo of piece.photos) {
    if (photo.url && !urls.includes(photo.url)) {
      urls.push(photo.url);
    }
  }
  return urls;
}
