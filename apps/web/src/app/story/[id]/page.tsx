import type { Metadata } from "next";
import { CircleAlert, Image as ImageIcon, Package, ShieldCheck } from "lucide-react";
import { LinkButton } from "@/components/Button";
import { StateArt } from "@/components/StateArt";
import { StoreProvider } from "@/components/store/StoreContext";
import { StoreFooter } from "@/components/store/StoreFooter";
import { StoreHeader } from "@/components/store/StoreHeader";
import { ApiError, getPublicStory, type PublicStoryResponse } from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import {
  getPublicCluster,
  getPublicCraft,
  getPublicMakerName,
  getPublicPhotoUrl,
} from "@/lib/publicPiece";
import { cn } from "@/lib/utils";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Story card",
};

interface PageProps {
  params: Promise<{ id: string }>;
}

function getApprovedOnLabel(record: Record<string, unknown>): string {
  const raw = typeof record.approved_at === "string" ? record.approved_at : "";
  const date = new Date(raw);
  if (!raw || Number.isNaN(date.getTime())) return "Not recorded";
  return date.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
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
      <StoreProvider>
        <div lang="en" className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
          <StoreHeader />
          <main
            id="main-content"
            tabIndex={-1}
            className="flex-1 outline-none max-w-md mx-auto w-full px-5 py-16 flex flex-col justify-center space-y-4"
          >
            <div
              className={cn(
                "border border-neutral-line rounded bg-neutral-surface p-6 space-y-3",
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
            </div>
          </main>
          <StoreFooter />
        </div>
      </StoreProvider>
    );
  }

  const { piece, maker, provenance } = story;
  const title = piece.title ?? "Handmade piece";
  const makerName = getPublicMakerName(piece, maker);
  const cluster = getPublicCluster(piece, maker);
  const craft = getPublicCraft(piece, maker);
  const photoUrl = getPublicPhotoUrl(piece);
  const isVerified = provenance.verified === true;
  const approvedOn = getApprovedOnLabel(provenance.record);

  return (
    <StoreProvider>
      <div lang="en" className="min-h-dvh flex flex-col bg-neutral-canvas text-neutral-body">
        <a href="#main-content" className="skip-link visually-hidden">
          Skip to story content
        </a>

        <StoreHeader />

        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 outline-none w-full max-w-[600px] mx-auto px-5 py-6 lg:py-12 space-y-6"
        >
          {!isVerified ? (
            <div
              role="alert"
              className="rounded border border-status-na/30 bg-status-na-tint p-4 space-y-1.5"
            >
              <p className="inline-flex items-center gap-2 text-sm font-medium text-neutral-ink">
                <CircleAlert
                  size={18}
                  strokeWidth={1.75}
                  className="text-status-na shrink-0"
                  aria-hidden="true"
                />
                <span>Signature could not be verified</span>
              </p>
              <p className="text-sm text-neutral-body">
                Do not rely on this record. It may have been changed, or signed with a key we no
                longer publish.
              </p>
            </div>
          ) : null}

          <div className="aspect-[4/3] w-full rounded bg-neutral-sunken overflow-hidden flex flex-col items-center justify-center text-center">
            {photoUrl ? (
              <img src={photoUrl} alt={title} className="w-full h-full object-cover" />
            ) : (
              <div className="p-8 flex flex-col items-center gap-2">
                <ImageIcon
                  size={28}
                  strokeWidth={1.5}
                  className="text-neutral-muted/70"
                  aria-hidden="true"
                />
                <span className="text-sm text-neutral-muted">Maker&apos;s own photo</span>
              </div>
            )}
          </div>

          <header className="space-y-1.5">
            <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">{title}</h1>
            <p className="text-sm text-neutral-muted">
              {cluster ? `${makerName} · ${cluster}` : makerName}
            </p>
          </header>

          {piece.story_native ? (
            <p
              lang={maker.locale ?? "hi-IN"}
              className="text-base text-neutral-ink leading-relaxed"
            >
              {piece.story_native}
            </p>
          ) : null}

          {piece.story_en ? (
            <p className="text-sm text-neutral-body leading-relaxed">{piece.story_en}</p>
          ) : null}

          {!piece.story_native && !piece.story_en ? (
            <p className="text-sm text-neutral-muted">
              {[craft, ...piece.craft_terms.slice(0, 2)].join(" · ")}
            </p>
          ) : null}

          <section
            id="verified"
            aria-label="Provenance verification"
            className="rounded border border-neutral-line bg-neutral-canvas p-4 space-y-3"
          >
            <h2 className="visually-hidden">Verification status</h2>
            <p className="inline-flex items-center gap-2 text-[13px] font-medium text-neutral-ink">
              {isVerified ? (
                <>
                  <ShieldCheck
                    size={16}
                    strokeWidth={1.75}
                    className="text-status-haan shrink-0"
                    aria-hidden="true"
                  />
                  <span>Signature checked: this record has not been altered</span>
                </>
              ) : (
                <>
                  <CircleAlert
                    size={16}
                    strokeWidth={1.75}
                    className="text-status-na shrink-0"
                    aria-hidden="true"
                  />
                  <span>Signature could not be verified</span>
                </>
              )}
            </p>

            <dl className="divide-y divide-neutral-line border-t border-neutral-line text-sm">
              <div className="py-2.5 flex items-baseline justify-between gap-4">
                <dt className="text-neutral-muted shrink-0">Maker approved on</dt>
                <dd className="font-medium text-neutral-ink text-right tabular-nums">{approvedOn}</dd>
              </div>
              <div className="py-2.5 flex items-baseline justify-between gap-4">
                <dt className="text-neutral-muted shrink-0">Key id</dt>
                <dd className="font-mono text-xs text-neutral-ink text-right break-all">
                  {provenance.key_id}
                </dd>
              </div>
              <div className="py-2.5 flex items-baseline justify-between gap-4">
                <dt className="text-neutral-muted shrink-0">Record</dt>
                <dd className="font-medium text-neutral-ink text-right">
                  piece, maker, claims, photo hashes
                </dd>
              </div>
            </dl>

            <p className="text-xs text-neutral-muted">
              This is Hastakshar&apos;s signature, not a government certification.
            </p>
          </section>

          <div className="md:hidden space-y-2.5 pt-1">
            {piece.stage === "SOLD" ? (
              <p className="text-base font-medium text-neutral-ink text-center">
                This piece has been sold.
              </p>
            ) : (
              <LinkButton
                href={`/shop/${encodeURIComponent(piece.id)}/checkout`}
                fullLoad
                variant="primary"
                fullWidth
                className="tabular-nums"
              >
                Buy · {formatOptionalRupees(piece.price_inr)}
              </LinkButton>
            )}

            <LinkButton
              href={`/inquiry?piece_id=${encodeURIComponent(piece.id)}`}
              variant="secondary"
              fullWidth
            >
              <Package size={18} strokeWidth={1.75} aria-hidden="true" />
              <span>Send a bulk inquiry</span>
            </LinkButton>
          </div>
        </main>

        <StoreFooter />
      </div>
    </StoreProvider>
  );
}
