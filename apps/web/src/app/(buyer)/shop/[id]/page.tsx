import type { Metadata } from "next";
import { ArrowLeft, BadgeCheck, MapPin, ShieldCheck } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { StateArt } from "@/components/StateArt";
import { StatusPill } from "@/components/StatusPill";
import { PieceBuyPanel } from "@/components/store/PieceBuyPanel";
import { StoryVoiceBox } from "@/components/store/StoryVoiceBox";
import { ApiError, getPublicPiece, type PublicPiece } from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import {
  getPublicCluster,
  getPublicCraft,
  getPublicMakerName,
  getPublicPhotoUrl,
  threadForCraft,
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
      <div lang="en" className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-10 py-10 space-y-6">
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
  const photoUrl = getPublicPhotoUrl(product);
  const materialNote =
    typeof product.attributes.material === "string" ? product.attributes.material : null;

  return (
    <div lang="en" className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-10 py-8 lg:py-10 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <LinkButton href="/shop" variant="secondary">
          <ArrowLeft size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>Back to shop</span>
        </LinkButton>
        <span className="inline-flex items-center px-2.5 py-1 rounded border border-neutral-line bg-neutral-sunken text-[13px] font-medium text-neutral-muted">
          Test mode checkout
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-start">
        <div className="aspect-square rounded border border-neutral-line bg-neutral-surface overflow-hidden flex flex-col items-center justify-center text-center">
          {photoUrl ? (
            <img src={photoUrl} alt={title} className="w-full h-full object-cover" />
          ) : (
            <div className="p-8 flex flex-col items-center">
              <span className="text-5xl font-medium text-neutral-muted select-none" aria-hidden="true">
                {title.charAt(0).toUpperCase()}
              </span>
              <span className="mt-3 text-sm text-neutral-muted">No photo available</span>
            </div>
          )}
        </div>

        <div className="space-y-6">
          <header className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <CraftTag label={craft.toLowerCase()} thread={threadForCraft(craft)} />
              <StatusPill
                status={product.truth_lock_passed ? "haan" : "waiting"}
                label={product.truth_lock_passed ? "Verified handmade" : "Verification pending"}
              />
            </div>
            <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">{title}</h1>
            <p className="inline-flex items-center gap-1.5 text-base text-neutral-muted">
              <MapPin size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>
                <strong className="text-neutral-ink font-medium">{makerName}</strong>
                {cluster ? ` · ${cluster}` : ""}
              </span>
            </p>
            <p className="text-2xl font-semibold text-neutral-ink tabular-nums">
              {formatOptionalRupees(product.price_inr)}
            </p>
            {materialNote ? <p className="text-sm text-neutral-body">{materialNote}</p> : null}
          </header>

          <StoryVoiceBox
            headline="In the maker's own words"
            storyText={product.story_native ?? product.story_en}
            storyLang={product.maker?.locale ?? "en-IN"}
            makerName={makerName}
          />

          <section aria-label="Verified evidence" className="border-y border-neutral-line py-4 space-y-2.5">
            <h2 className="text-base font-semibold text-neutral-ink inline-flex items-center gap-2">
              <ShieldCheck size={18} strokeWidth={1.75} className="text-status-haan" aria-hidden="true" />
              <span>Truth-Lock evidence</span>
            </h2>
            {product.claims.length === 0 ? (
              <p className="text-sm text-neutral-muted">No verified claims recorded yet.</p>
            ) : (
              <ul className="space-y-2 text-sm text-neutral-body">
                {product.claims.map((claim) => (
                  <li key={`${claim.attribute}-${claim.value}`} className="flex items-start gap-2">
                    <BadgeCheck
                      size={18}
                      strokeWidth={1.75}
                      className="shrink-0 mt-0.5 text-status-haan"
                      aria-hidden="true"
                    />
                    <span>
                      {claim.attribute}: {claim.value}
                      {claim.evidence.length > 0 ? ` (${claim.evidence.join(", ")})` : ""}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <PieceBuyPanel product={product} />
        </div>
      </div>
    </div>
  );
}
