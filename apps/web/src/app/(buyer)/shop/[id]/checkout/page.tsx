import type { Metadata } from "next";
import { ArrowLeft } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { StateArt } from "@/components/StateArt";
import { CheckoutForm } from "@/components/store/CheckoutForm";
import { ApiError, getPublicPiece, type PublicPiece } from "@/lib/api";
import { cn } from "@/lib/utils";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Checkout (Test mode)",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function CheckoutPage({ params }: PageProps) {
  const { id } = await params;

  let product: PublicPiece | null = null;
  let errorKind: "not_found" | "unavailable" | "error" | null = null;
  let errorMsg = "";

  try {
    product = await getPublicPiece(id, { cache: "no-store" });
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      errorKind = "not_found";
    } else if (err instanceof ApiError && (err.isUnavailable || err.isNetworkError)) {
      errorKind = "unavailable";
    } else {
      errorKind = "error";
      errorMsg = err instanceof Error ? err.message : "Could not load piece.";
    }
  }

  if (!product) {
    return (
      <div lang="en" className="max-w-3xl mx-auto px-5 lg:px-10 py-10 space-y-6">
        <LinkButton href="/shop" variant="secondary">
          <ArrowLeft size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Back to shop</span>
        </LinkButton>

        <div
          className={cn(
            "border border-neutral-line rounded bg-neutral-surface p-6",
            errorKind === "not_found" ? "space-y-4 text-center" : "space-y-2"
          )}
        >
          {errorKind === "not_found" ? <StateArt name="clumsy" /> : null}
          <div className="space-y-2">
            <h1 className="text-xl font-semibold text-neutral-ink">
              {errorKind === "not_found"
                ? "Piece not found"
                : errorKind === "unavailable"
                  ? "Checkout is not available yet"
                  : "Could not load piece"}
            </h1>
            <p className="text-sm text-neutral-muted">
              {errorKind === "not_found"
                ? "This piece may have been unpublished or does not exist."
                : errorKind === "unavailable"
                  ? "The storefront service is not responding yet."
                  : errorMsg}
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div lang="en">
      <CheckoutForm product={product} />
    </div>
  );
}
