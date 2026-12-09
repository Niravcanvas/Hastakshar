"use client";

import { useEffect, useState } from "react";
import { Button, LinkButton } from "@/components/Button";
import { ArtisanSubpageHeader } from "@/components/artisan/ArtisanSubpageHeader";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { ApiError, getPiece, type Piece } from "@/lib/api";

export function PieceStoryScreen({ pieceId }: { pieceId: string }) {
  const { artisan, strings, htmlLang } = useArtisanSession();
  const [piece, setPiece] = useState<Piece | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!artisan) return;
    let active = true;
    void getPiece(pieceId)
      .then((loaded) => {
        if (!active) return;
        setPiece(loaded);
        setNotFound(false);
        setErrorMsg(null);
      })
      .catch((err) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 404) {
          setNotFound(true);
        } else if (err instanceof ApiError) {
          setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
        } else {
          setErrorMsg(strings.errorGeneric);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [artisan, pieceId, strings.errorGeneric, strings.notAvailableYet]);

  const encodedId = encodeURIComponent(pieceId);

  return (
    <div lang={htmlLang}>
      <ArtisanSubpageHeader
        backHref={`/pieces/${encodedId}`}
        backLabel={strings.back}
        title={strings.storyLabel}
      />

      {loading ? (
        <div className="py-10 text-center text-base text-neutral-muted" role="status">
          {strings.loading}
        </div>
      ) : notFound ? (
        <div className="border border-neutral-line rounded bg-neutral-surface p-5">
          <p className="text-base font-medium text-neutral-ink">{strings.pieceNotFound}</p>
        </div>
      ) : errorMsg || !piece ? (
        <div className="border border-status-na/30 rounded bg-status-na-tint p-5 space-y-3 text-status-na">
          <p className="text-base font-medium">{errorMsg ?? strings.errorGeneric}</p>
          <Button variant="secondary" onClick={() => window.location.reload()}>
            {strings.retry}
          </Button>
        </div>
      ) : (
        <div className="space-y-6">
          {piece.story_native || piece.story_en ? (
            <div className="space-y-3">
              {piece.story_native ? (
                <p className="text-xl font-medium text-neutral-ink leading-relaxed">
                  {piece.story_native}
                </p>
              ) : null}
              {piece.story_en && piece.story_en !== piece.story_native ? (
                <p lang="en" className="text-base text-neutral-muted leading-relaxed">
                  {piece.story_en}
                </p>
              ) : null}
            </div>
          ) : (
            <div className="border border-neutral-line rounded bg-neutral-surface p-5">
              <p className="text-base text-neutral-muted">{strings.noStoryYet}</p>
            </div>
          )}

          <LinkButton
            href={`/talk?piece=${encodedId}`}
            variant="primary"
            fullWidth
            className="min-h-[56px]"
          >
            {strings.speakAgain}
          </LinkButton>
        </div>
      )}
    </div>
  );
}
