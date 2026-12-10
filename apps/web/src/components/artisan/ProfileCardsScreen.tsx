"use client";

import { useCallback, useEffect, useState } from "react";
import { Button, LinkButton } from "@/components/Button";
import { StateArt } from "@/components/StateArt";
import { StoryQr } from "@/components/StoryQr";
import { ArtisanSubpageHeader } from "@/components/artisan/ArtisanSubpageHeader";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { ApiError, listPieces, type Piece } from "@/lib/api";

export function ProfileCardsScreen() {
  const { artisan, strings, htmlLang } = useArtisanSession();
  const [pieces, setPieces] = useState<Piece[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const fetchCards = useCallback(async () => {
    try {
      const page = await listPieces();
      setPieces(
        page.items.filter((p) => p.stage === "PUBLISHED" || p.stage === "SOLD")
      );
      setErrorMsg(null);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setLoading(false);
    }
  }, [strings.errorGeneric, strings.notAvailableYet]);

  const loadCards = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    await fetchCards();
  }, [fetchCards]);

  useEffect(() => {
    if (!artisan) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) void fetchCards();
    });
    return () => {
      active = false;
    };
  }, [artisan, fetchCards]);

  async function handleShare(piece: Piece) {
    if (typeof window === "undefined") return;
    const url = `${window.location.origin}/story/${encodeURIComponent(piece.id)}`;
    try {
      if (navigator.share) {
        await navigator.share({
          title: piece.title ?? strings.untitledPiece,
          url,
        });
        return;
      }
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(url);
        setCopiedId(piece.id);
      }
    } catch {
      // Ignore cancelled share sheet.
    }
  }

  return (
    <div lang={htmlLang}>
      <ArtisanSubpageHeader
        backHref="/profile"
        backLabel={strings.back}
        title={strings.myStoryCardsTitle}
      />

      {loading ? (
        <div className="py-10 text-center text-base text-neutral-muted" role="status">
          {strings.loading}
        </div>
      ) : errorMsg ? (
        <div className="border border-status-na/30 rounded bg-status-na-tint p-5 space-y-3 text-status-na">
          <p className="text-base font-medium">{errorMsg}</p>
          <Button variant="secondary" onClick={() => void loadCards()}>
            {strings.retry}
          </Button>
        </div>
      ) : pieces.length === 0 ? (
        <div className="py-6 text-center space-y-4">
          <StateArt name="plant" />
          <p className="text-lg text-neutral-ink">{strings.cardsEmpty}</p>
        </div>
      ) : (
        <div className="space-y-6">
          {pieces.map((piece) => (
            <section
              key={piece.id}
              className="border border-neutral-line rounded bg-neutral-canvas p-5 space-y-4 text-center"
            >
              <div className="w-36 h-36 mx-auto rounded bg-neutral-surface flex items-center justify-center">
                <StoryQr
                  pieceId={piece.id}
                  label={`${strings.cardScanHint} ${piece.title ?? strings.untitledPiece}`}
                  className="w-full h-full"
                />
              </div>

              <div className="space-y-1">
                <h2 className="text-xl font-semibold text-neutral-ink">
                  {piece.title ?? strings.untitledPiece}
                </h2>
                <p className="text-sm text-neutral-muted">{strings.cardScanHint}</p>
              </div>

              {copiedId === piece.id ? (
                <p role="status" className="text-sm font-medium text-status-haan">
                  {strings.cardLinkCopied}
                </p>
              ) : null}

              <div className="space-y-2.5">
                <Button
                  type="button"
                  variant="primary"
                  fullWidth
                  onClick={() => void handleShare(piece)}
                >
                  {strings.sendCardBtn}
                </Button>
                <LinkButton
                  href={`/story/${encodeURIComponent(piece.id)}`}
                  variant="secondary"
                  fullWidth
                >
                  {strings.openStoryBtn}
                </LinkButton>
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
