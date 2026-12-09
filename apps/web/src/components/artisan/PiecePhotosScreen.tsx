"use client";

import { useEffect, useState } from "react";
import { Image as ImageIcon } from "lucide-react";
import { Button, LinkButton } from "@/components/Button";
import { ArtisanSubpageHeader } from "@/components/artisan/ArtisanSubpageHeader";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import { ApiError, getPhotoSignedUrl, getPiece, type Piece } from "@/lib/api";

export function PiecePhotosScreen({ pieceId }: { pieceId: string }) {
  const { artisan, strings, htmlLang } = useArtisanSession();
  const [piece, setPiece] = useState<Piece | null>(null);
  const [photoUrls, setPhotoUrls] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!artisan) return;
    let active = true;
    void getPiece(pieceId)
      .then(async (loaded) => {
        if (!active) return;
        setPiece(loaded);
        setNotFound(false);
        setErrorMsg(null);
        const urls: Record<string, string> = {};
        await Promise.all(
          loaded.photos.map(async (photo) => {
            if (photo.url) {
              urls[photo.key] = photo.url;
              return;
            }
            try {
              const signed = await getPhotoSignedUrl(loaded.id, photo.key);
              urls[photo.key] = signed.url;
            } catch {
              // Skip if signed URL fails.
            }
          })
        );
        if (active) setPhotoUrls(urls);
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
  const slotLabels = [
    strings.photoFullSlot,
    strings.photoEdgeSlot,
    strings.photoCloseSlot,
    strings.photoMoreSlot,
  ];

  return (
    <div lang={htmlLang}>
      <ArtisanSubpageHeader
        backHref={`/pieces/${encodedId}`}
        backLabel={strings.back}
        title={strings.photosLabel}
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
          <ul className="grid grid-cols-2 gap-3" aria-label={strings.photosLabel}>
            {Array.from({ length: Math.max(4, piece.photos.length) }).map((_, index) => {
              const photo = piece.photos[index];
              const url = photo ? photoUrls[photo.key] : undefined;
              const slotLabel = slotLabels[index] ?? `${strings.photosLabel} ${index + 1}`;
              return (
                <li
                  key={photo ? photo.key : `slot-${index}`}
                  className="aspect-square rounded border border-neutral-line bg-neutral-surface overflow-hidden flex flex-col items-center justify-center gap-1.5 text-neutral-muted"
                >
                  {url ? (
                    <img
                      src={url}
                      alt={`${piece.title ?? strings.untitledPiece} · ${slotLabel}`}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <>
                      <ImageIcon size={24} strokeWidth={1.5} aria-hidden="true" />
                      <span className="text-sm">{slotLabel}</span>
                    </>
                  )}
                </li>
              );
            })}
          </ul>

          <LinkButton
            href={`/talk/photos?piece=${encodedId}`}
            variant="primary"
            fullWidth
            className="min-h-[56px]"
          >
            {strings.takePhotosBtn}
          </LinkButton>
        </div>
      )}
    </div>
  );
}
