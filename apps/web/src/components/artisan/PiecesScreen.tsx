"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { BadgeCheck, ChevronRight, Clock, Mic, Package, Pencil, Plus } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import { StateArt } from "@/components/StateArt";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import {
  ApiError,
  getPendingProposal,
  getPhotoSignedUrl,
  listPieces,
  type Piece,
  type Proposal,
} from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import { cn } from "@/lib/utils";

type PieceGroupKind = "waiting" | "draft" | "approved" | "live" | "sold";

function StageIcon({ kind }: { kind: PieceGroupKind }) {
  switch (kind) {
    case "waiting":
      return <Clock size={16} strokeWidth={1.75} className="text-neutral-muted shrink-0" aria-hidden="true" />;
    case "draft":
      return <Pencil size={16} strokeWidth={1.75} className="text-neutral-muted shrink-0" aria-hidden="true" />;
    case "approved":
    case "live":
      return <BadgeCheck size={16} strokeWidth={1.75} className="text-status-haan shrink-0" aria-hidden="true" />;
    case "sold":
      return <Package size={16} strokeWidth={1.75} className="text-neutral-muted shrink-0" aria-hidden="true" />;
  }
}

export function PiecesScreen() {
  const { artisan, strings, htmlLang } = useArtisanSession();
  const [pieces, setPieces] = useState<Piece[]>([]);
  const [pendingProposal, setPendingProposal] = useState<Proposal | null>(null);
  const [thumbUrls, setThumbUrls] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [unavailable, setUnavailable] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const fetchPieces = useCallback(async () => {
    try {
      const [piecesPage, pending] = await Promise.all([
        listPieces(),
        getPendingProposal().catch(() => null),
      ]);
      setPieces(piecesPage.items);
      setPendingProposal(pending);
      setErrorMsg(null);
      setUnavailable(false);

      const urlMap: Record<string, string> = {};
      await Promise.all(
        piecesPage.items.map(async (piece) => {
          const firstPhoto = piece.photos[0];
          if (!firstPhoto) return;
          if (firstPhoto.url) {
            urlMap[piece.id] = firstPhoto.url;
            return;
          }
          try {
            const signed = await getPhotoSignedUrl(piece.id, firstPhoto.key);
            urlMap[piece.id] = signed.url;
          } catch {
            // Skip thumbnail if signed URL lookup fails.
          }
        })
      );
      setThumbUrls(urlMap);
    } catch (err) {
      if (err instanceof ApiError && err.isUnavailable) {
        setUnavailable(true);
      } else if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setLoading(false);
    }
  }, [strings.errorGeneric]);

  const loadPieces = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    setUnavailable(false);
    await fetchPieces();
  }, [fetchPieces]);

  useEffect(() => {
    if (!artisan) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchPieces();
    });
    return () => {
      active = false;
    };
  }, [artisan, fetchPieces]);

  const waitingItems = pieces.filter((p) => pendingProposal?.piece_id === p.id);
  const waitingIds = new Set(waitingItems.map((p) => p.id));

  const draftItems = pieces.filter(
    (p) =>
      !waitingIds.has(p.id) &&
      ["DRAFT", "PHOTOS_OK", "STORY_OK", "LISTING_OK", "PRICED"].includes(p.stage)
  );
  const approvedItems = pieces.filter((p) => !waitingIds.has(p.id) && p.stage === "APPROVED");
  const publishedItems = pieces.filter((p) => !waitingIds.has(p.id) && p.stage === "PUBLISHED");
  const soldItems = pieces.filter((p) => !waitingIds.has(p.id) && p.stage === "SOLD");

  const allGroups: { kind: PieceGroupKind; label: string; items: Piece[] }[] = [
    { kind: "waiting", label: strings.sectionWaiting, items: waitingItems },
    { kind: "draft", label: strings.sectionDraft, items: draftItems },
    { kind: "approved", label: strings.sectionApproved, items: approvedItems },
    { kind: "live", label: strings.sectionPublished, items: publishedItems },
    { kind: "sold", label: strings.sectionSold, items: soldItems },
  ];
  const groups = allGroups.filter((group) => group.items.length > 0);

  return (
    <div lang={htmlLang} className="space-y-6">
      <header className="flex items-center justify-between gap-3">
        <div className="space-y-1">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
            {strings.myPiecesTitle}
          </h1>
        </div>

        <Link
          href="/talk/photos"
          className="inline-flex items-center justify-center gap-1.5 min-h-[48px] min-w-[48px] px-3.5 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body text-sm font-medium transition-colors shrink-0"
        >
          <Plus size={20} strokeWidth={1.75} aria-hidden="true" />
          <span>{strings.newPieceBtn}</span>
        </Link>
      </header>

      {loading ? (
        <div className="py-10 text-center text-base text-neutral-muted" role="status">
          {strings.loading}
        </div>
      ) : unavailable ? (
        <div className="border border-neutral-line rounded bg-neutral-surface p-5 space-y-3">
          <p className="text-base font-medium text-neutral-ink">{strings.notAvailableYet}</p>
          <Button variant="secondary" onClick={() => void loadPieces()}>
            {strings.retry}
          </Button>
        </div>
      ) : errorMsg ? (
        <div className="border border-status-na/30 rounded bg-status-na-tint p-5 space-y-3 text-status-na">
          <p className="text-base font-medium">{errorMsg}</p>
          <Button variant="secondary" onClick={() => void loadPieces()}>
            {strings.retry}
          </Button>
        </div>
      ) : pieces.length === 0 ? (
        <div className="border border-neutral-line rounded bg-neutral-surface p-6 space-y-4 text-center">
          <StateArt name="unboxing" />
          <p className="text-lg text-neutral-ink">{strings.piecesEmpty}</p>
          <div className="flex flex-col sm:flex-row gap-3">
            <LinkButton href="/talk" variant="primary" fullWidth>
              <Mic size={18} strokeWidth={1.75} aria-hidden="true" />
              <span>{strings.tabTalk}</span>
            </LinkButton>
            <LinkButton href="/talk/photos" variant="secondary" fullWidth>
              <Plus size={18} strokeWidth={1.75} aria-hidden="true" />
              <span>{strings.addPhotos}</span>
            </LinkButton>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          {groups.map((group) => (
            <section key={group.kind} className="space-y-2">
              <h2 className="text-[13px] font-medium text-neutral-muted">{group.label}</h2>

              <ul className="divide-y divide-neutral-line border-y border-neutral-line">
                {group.items.map((piece) => {
                  const title = piece.title || strings.untitledPiece;
                  const thumbUrl = thumbUrls[piece.id];
                  const href =
                    group.kind === "waiting" && pendingProposal
                      ? `/talk/proposal?id=${encodeURIComponent(pendingProposal.id)}`
                      : `/pieces/${encodeURIComponent(piece.id)}`;
                  const priceStr = piece.price_inr
                    ? ` · ${formatOptionalRupees(piece.price_inr)}`
                    : "";

                  return (
                    <li key={piece.id}>
                      <Link
                        href={href}
                        className="flex items-center gap-3 py-3.5 min-h-[76px] -mx-4 px-4 hover:bg-neutral-surface transition-colors"
                      >
                        <div className="w-14 h-14 rounded border border-neutral-line bg-neutral-surface shrink-0 overflow-hidden flex items-center justify-center">
                          {thumbUrl ? (
                            <img
                              src={thumbUrl}
                              alt={title}
                              className="w-full h-full object-cover"
                            />
                          ) : (
                            <span
                              aria-hidden="true"
                              className="text-base font-semibold text-neutral-muted select-none"
                            >
                              {title.charAt(0).toUpperCase()}
                            </span>
                          )}
                        </div>

                        <div className="min-w-0 flex-1 space-y-1">
                          <span className="block text-[17px] font-medium text-neutral-ink leading-snug truncate">
                            {title}
                          </span>
                          <span
                            className={cn(
                              "inline-flex items-center gap-1.5 text-sm tabular-nums",
                              group.kind === "live"
                                ? "text-status-haan font-medium"
                                : "text-neutral-muted"
                            )}
                          >
                            <StageIcon kind={group.kind} />
                            <span>
                              {group.kind === "waiting"
                                ? strings.waitingAnswer
                                : `${piece.stage}${priceStr}`}
                            </span>
                          </span>
                        </div>

                        <ChevronRight
                          size={20}
                          strokeWidth={1.75}
                          className="shrink-0 text-neutral-muted"
                          aria-hidden="true"
                        />
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
