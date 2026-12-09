import type { Metadata } from "next";
import { ApiError, listPublicPieces, type PublicPiece } from "@/lib/api";
import { ShopClient } from "@/components/store/ShopClient";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Shop",
};

export default async function ShopPage() {
  let pieces: PublicPiece[] = [];
  let status: "ok" | "unavailable" | "error" = "ok";
  let errorMessage: string | undefined;

  try {
    const res = await listPublicPieces({}, { cache: "no-store" });
    pieces = res.items;
  } catch (err) {
    if (err instanceof ApiError && (err.isUnavailable || err.isNetworkError)) {
      status = "unavailable";
    } else if (err instanceof ApiError) {
      status = "error";
      errorMessage = err.message;
    } else {
      status = "error";
      errorMessage = "Could not load published pieces.";
    }
  }

  return <ShopClient initialPieces={pieces} status={status} errorMessage={errorMessage} />;
}
