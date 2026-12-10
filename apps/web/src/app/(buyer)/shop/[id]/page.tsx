import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, Clock, Lock } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { StateArt } from "@/components/StateArt";
import { PieceGallery } from "@/components/store/PieceGallery";
import { ApiError, getPublicPiece, type PublicPiece } from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import {
  getPublicCluster,
  getPublicCraft,
  getPublicMakerName,
  getPublicPhotoUrls,
} from "@/lib/publicPiece";
import { cn } from "@/lib/utils";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Piece listing",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function BuyerPiecePage({ params }: PageProps) {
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
                  ? "Listing is not available yet"
                  : "Could not load listing"}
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

  const title = product.title ?? "Handmade piece";
  const craft = getPublicCraft(product);
  const makerName = getPublicMakerName(product);
  const cluster = getPublicCluster(product);
  const photoUrls = getPublicPhotoUrls(product);
  const quote = product.story_en?.trim() || product.story_native?.trim() || null;

  return (
    <div lang="en" className="max-w-[1160px] mx-auto px-5 lg:px-10 py-6 lg:py-10 space-y-6">
      <nav aria-label="Breadcrumb" className="text-[13px] text-neutral-muted flex flex-wrap items-center gap-1.5">
        <Link href="/shop" className="hover:text-neutral-ink hover:underline">
          Shop
        </Link>
        <span aria-hidden="true">/</span>
        <span>{craft}</span>
        <span aria-hidden="true">/</span>
        <span className="text-neutral-ink">{title}</span>
      </nav>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 lg:gap-12 items-start">
        <PieceGallery photoUrls={photoUrls} title={title} />

        <div className="space-y-5">
          <header className="space-y-2.5">
            <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">{title}</h1>
            <p className="text-xl font-semibold text-neutral-ink tabular-nums">
              {formatOptionalRupees(product.price_inr)}
            </p>
            <p className="inline-flex items-center gap-2 text-[13px] text-neutral-body">
              {product.truth_lock_passed ? (
                <CheckCircle2 size={16} strokeWidth={1.75} className="text-status-haan shrink-0" aria-hidden="true" />
              ) : (
                <Clock size={16} strokeWidth={1.75} className="text-neutral-muted shrink-0" aria-hidden="true" />
              )}
              <span>
                {product.truth_lock_passed ? "Signed record" : "Verification pending"} · {makerName}
                {cluster ? `, ${cluster}` : ""}
              </span>
            </p>
          </header>

          {quote ? (
            <p className="text-base text-neutral-body leading-relaxed">
              &ldquo;{quote}&rdquo;
            </p>
          ) : null}

          <div className="space-y-3 pt-1">
            <LinkButton
              href={`/shop/${encodeURIComponent(product.id)}/checkout`}
              fullLoad
              variant="primary"
              fullWidth
            >
              Buy this piece
            </LinkButton>

            <LinkButton
              href={`/inquiry?piece_id=${encodeURIComponent(product.id)}`}
              variant="secondary"
              fullWidth
            >
              Ask for a bulk order
            </LinkButton>

            <p className="inline-flex items-center gap-2 text-[13px] text-neutral-muted pt-0.5">
              <Lock size={14} strokeWidth={1.75} aria-hidden="true" />
              <span>Test mode: no real money is charged</span>
            </p>
          </div>

          <section aria-label="What is verified" className="pt-2 space-y-2">
            <h2 className="text-base font-semibold text-neutral-ink">What is verified</h2>
            {product.claims.length === 0 ? (
              <p className="text-sm text-neutral-muted border-t border-neutral-line pt-3">
                No verified claims recorded yet.
              </p>
            ) : (
              <dl className="divide-y divide-neutral-line border-t border-b border-neutral-line">
                {product.claims.map((claim) => (
                  <div
                    key={`${claim.attribute}-${claim.value}`}
                    className="py-3 flex items-baseline justify-between gap-4 text-sm"
                  >
                    <dt className="text-neutral-muted shrink-0">{claim.attribute}</dt>
                    <dd className="text-neutral-ink font-medium text-right">
                      {claim.value}
                      {claim.evidence.length > 0 ? ` · ${claim.evidence.join(", ")}` : ""}
                    </dd>
                  </div>
                ))}
              </dl>
            )}
          </section>

          <div className="pt-1">
            <LinkButton
              href={`/story/${encodeURIComponent(product.id)}`}
              variant="secondary"
              fullWidth
            >
              Read the maker&apos;s story
            </LinkButton>
          </div>
        </div>
      </div>
    </div>
  );
}
