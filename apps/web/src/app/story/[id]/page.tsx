import type { Metadata } from "next";
import Link from "next/link";
import { BadgeCheck, CircleAlert, FileCheck, MapPin, Package, ShieldCheck } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { LinkButton } from "@/components/Button";
import { CraftTag } from "@/components/CraftTag";
import { StateArt } from "@/components/StateArt";
import { StoryVoiceBox } from "@/components/store/StoryVoiceBox";
import { ApiError, getPublicStory, type PublicStoryResponse } from "@/lib/api";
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
  title: "Story card",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

export default async function StoryPage({ params }: PageProps) {
  const { id } = await params;

  let story: PublicStoryResponse | null = null;
  let errorKind: "not_found" | "unavailable" | "error" | null = null;
  let errorMsg = "";

  try {
    story = await getPublicStory(id, { cache: "no-store" });
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      errorKind = "not_found";
    } else if (err instanceof ApiError && (err.isUnavailable || err.isNetworkError)) {
      errorKind = "unavailable";
    } else {
      errorKind = "error";
      errorMsg = err instanceof Error ? err.message : "Could not load story card.";
    }
  }

  if (!story) {
    return (
      <div lang="en" className="min-h-dvh bg-neutral-canvas text-neutral-body flex flex-col">
        <div className="w-full max-w-[390px] mx-auto flex-1 flex flex-col sm:border-x sm:border-neutral-line bg-neutral-canvas">
          <header className="border-b border-neutral-line bg-neutral-canvas px-4 min-h-[56px] flex items-center justify-between gap-3 pt-safe">
            <Link
              href="/shop"
              className="inline-flex items-center gap-2 min-h-[44px] text-neutral-ink font-semibold text-base tracking-tight"
            >
              <BrandMark size={20} />
              <span>hastakshar</span>
            </Link>
          </header>
          <main
            id="main-content"
            className={cn(
              "flex-1 p-5 flex flex-col justify-center space-y-4",
              errorKind === "not_found" && "text-center"
            )}
          >
            {errorKind === "not_found" ? <StateArt name="clumsy" /> : null}
            <h1 className="text-xl font-semibold text-neutral-ink">
              {errorKind === "not_found"
                ? "Story card not found"
                : errorKind === "unavailable"
                  ? "Story card is not available yet"
                  : "Could not load story card"}
            </h1>
            <p className="text-sm text-neutral-muted">
              {errorKind === "not_found"
                ? "No published provenance record exists for this ID."
                : errorKind === "unavailable"
                  ? "The provenance service is not responding yet."
                  : errorMsg}
            </p>
            <LinkButton href="/shop" variant="secondary" fullWidth>
              Back to storefront
            </LinkButton>
          </main>
        </div>
      </div>
    );
  }

  const { piece, maker, provenance } = story;
  const title = piece.title ?? "Handmade piece";
  const makerName = getPublicMakerName(piece, maker);
  const cluster = getPublicCluster(piece, maker);
  const craft = getPublicCraft(piece, maker);
  const photoUrl = getPublicPhotoUrl(piece);
  const isVerified = provenance.verified === true;

  return (
    <div lang="en" className="min-h-dvh bg-neutral-canvas text-neutral-body flex flex-col">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to story content
      </a>

      <div className="w-full max-w-[390px] mx-auto flex-1 flex flex-col sm:border-x sm:border-neutral-line bg-neutral-canvas">
        <header className="border-b border-neutral-line bg-neutral-canvas px-4 min-h-[56px] flex items-center justify-between gap-3 pt-safe">
          <Link
            href="/shop"
            className="inline-flex items-center gap-2 min-h-[44px] text-neutral-ink font-semibold text-base tracking-tight"
          >
            <BrandMark size={20} />
            <span>hastakshar</span>
          </Link>
          <span className="text-[13px] font-medium text-neutral-muted">Provenance</span>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 flex flex-col outline-none">
          <div className="w-full h-[240px] bg-neutral-surface border-b border-neutral-line overflow-hidden flex flex-col items-center justify-center text-center">
            {photoUrl ? (
              <img src={photoUrl} alt={title} className="w-full h-full object-cover" />
            ) : (
              <div className="px-4 flex flex-col items-center">
                <span className="text-4xl font-medium text-neutral-muted select-none" aria-hidden="true">
                  {title.charAt(0).toUpperCase()}
                </span>
                <span className="mt-2 text-[13px] text-neutral-muted">{craft}</span>
              </div>
            )}
          </div>

          <div className="p-4 space-y-5 flex-1 flex flex-col">
            <header className="space-y-1.5">
              <h1 className="text-[26px] font-semibold text-neutral-ink leading-tight">{title}</h1>
              <p className="inline-flex items-center gap-1.5 text-sm text-neutral-muted">
                <MapPin size={16} strokeWidth={1.75} className="shrink-0" aria-hidden="true" />
                <span>{cluster ? `${makerName} · ${cluster}` : makerName}</span>
              </p>
            </header>

            <StoryVoiceBox
              headline="Hear the maker's story"
              storyText={piece.story_native ?? piece.story_en}
              storyLang={maker.locale ?? "en-IN"}
              makerName={makerName}
            />

            <div className="flex flex-wrap items-center gap-2">
              <CraftTag label={craft.toLowerCase()} thread={threadForCraft(craft)} />
              {piece.craft_terms.slice(0, 2).map((term) => (
                <CraftTag key={term} label={term} thread="neem" />
              ))}
            </div>

            <section
              id="verified"
              aria-label="Provenance verification"
              className="border-y border-neutral-line py-4 space-y-2.5"
            >
              <h2 className="visually-hidden">Verification status</h2>
              <ul className="space-y-2.5 text-sm">
                <li className="flex items-start gap-2.5">
                  {isVerified ? (
                    <>
                      <BadgeCheck
                        size={18}
                        strokeWidth={1.75}
                        className="shrink-0 mt-0.5 text-status-haan"
                        aria-hidden="true"
                      />
                      <span className="font-medium text-status-haan">Verified handmade</span>
                    </>
                  ) : (
                    <>
                      <CircleAlert
                        size={18}
                        strokeWidth={1.75}
                        className="shrink-0 mt-0.5 text-status-na"
                        aria-hidden="true"
                      />
                      <span className="font-medium text-status-na">Not verified</span>
                    </>
                  )}
                </li>
                <li className="flex items-start gap-2.5">
                  <ShieldCheck
                    size={18}
                    strokeWidth={1.75}
                    className="shrink-0 mt-0.5 text-neutral-ink"
                    aria-hidden="true"
                  />
                  <span className="text-neutral-ink">
                    {isVerified ? "Signature valid" : "Signature invalid"} · key{" "}
                    <span className="font-mono">{provenance.key_id}</span>
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <FileCheck
                    size={18}
                    strokeWidth={1.75}
                    className="shrink-0 mt-0.5 text-neutral-ink"
                    aria-hidden="true"
                  />
                  <span className="text-neutral-body">
                    {piece.truth_lock_passed
                      ? "Every claim traces to photos or spoken words"
                      : "Truth-Lock evidence incomplete"}
                  </span>
                </li>
              </ul>
            </section>

            <div className="mt-auto pt-1 space-y-2.5 pb-safe">
              <Link
                href={`/shop/${encodeURIComponent(piece.id)}`}
                className="inline-flex items-center justify-center gap-2 w-full min-h-[56px] px-5 py-3 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body text-base font-medium tabular-nums transition-colors duration-150"
              >
                <span>Buy · {formatOptionalRupees(piece.price_inr)}</span>
              </Link>

              <LinkButton
                href={`/inquiry?piece_id=${encodeURIComponent(piece.id)}`}
                variant="secondary"
                fullWidth
              >
                <Package size={18} strokeWidth={1.75} aria-hidden="true" />
                <span>Send a bulk inquiry</span>
              </LinkButton>
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
