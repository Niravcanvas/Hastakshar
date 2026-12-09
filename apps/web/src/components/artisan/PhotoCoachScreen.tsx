"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Aperture, BadgeCheck, Camera, Check, CircleAlert, Scan, Upload, X } from "lucide-react";
import { useArtisanSession } from "@/components/artisan/ArtisanSessionContext";
import {
  ApiError,
  createPiece,
  getPhotoSignedUrl,
  getPiece,
  type Piece,
} from "@/lib/api";
import { ALLOWED_PHOTO_TYPES, MAX_PHOTO_BYTES, uploadPiecePhoto } from "@/lib/media/photos";

interface PhotoThumb {
  key: string;
  url: string;
  isLocal?: boolean;
}

export function PhotoCoachScreen() {
  const searchParams = useSearchParams();
  const initialPieceId = searchParams.get("piece");
  const { strings, htmlLang } = useArtisanSession();

  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const localUrlsRef = useRef<string[]>([]);

  const [pieceId, setPieceId] = useState<string | null>(initialPieceId);
  const [piece, setPiece] = useState<Piece | null>(null);
  const [thumbs, setThumbs] = useState<PhotoThumb[]>([]);
  const [cameraReady, setCameraReady] = useState(false);
  const [cameraFailed, setCameraFailed] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadSignedThumbs = useCallback(async (targetPiece: Piece) => {
    const resolved: PhotoThumb[] = [];
    for (const photo of targetPiece.photos) {
      if (photo.url) {
        resolved.push({ key: photo.key, url: photo.url });
        continue;
      }
      try {
        const signed = await getPhotoSignedUrl(targetPiece.id, photo.key);
        resolved.push({ key: photo.key, url: signed.url });
      } catch {
        // Keep any existing local preview if signed GET is temporarily unavailable.
      }
    }
    if (resolved.length > 0) {
      setThumbs((prev) => {
        const map = new Map(prev.map((item) => [item.key, item]));
        for (const item of resolved) {
          map.set(item.key, item);
        }
        return Array.from(map.values());
      });
    }
  }, []);

  useEffect(() => {
    if (!initialPieceId) return;
    let cancelled = false;
    void getPiece(initialPieceId)
      .then((loaded) => {
        if (cancelled) return;
        setPiece(loaded);
        void loadSignedThumbs(loaded);
      })
      .catch((err) => {
        if (!cancelled && err instanceof ApiError) {
          setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [initialPieceId, loadSignedThumbs, strings.notAvailableYet]);

  useEffect(() => {
    let cancelled = false;

    async function startCamera() {
      if (
        typeof navigator === "undefined" ||
        !navigator.mediaDevices?.getUserMedia
      ) {
        setCameraFailed(true);
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "environment" },
          audio: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
        setCameraReady(true);
      } catch {
        if (!cancelled) {
          setCameraFailed(true);
        }
      }
    }

    void startCamera();

    return () => {
      cancelled = true;
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }
      for (const url of localUrlsRef.current) {
        URL.revokeObjectURL(url);
      }
      localUrlsRef.current = [];
    };
  }, []);

  async function handleUploadBlob(blob: Blob) {
    if (uploading) return;
    setErrorMsg(null);

    if (blob.size > MAX_PHOTO_BYTES) {
      setErrorMsg("Photo exceeds 8 MiB.");
      return;
    }
    if (blob.type && !ALLOWED_PHOTO_TYPES.has(blob.type)) {
      setErrorMsg("Use JPEG, PNG, or WebP.");
      return;
    }

    const previewUrl =
      typeof URL.createObjectURL === "function" ? URL.createObjectURL(blob) : "";
    if (previewUrl) {
      localUrlsRef.current.push(previewUrl);
    }

    setUploading(true);
    try {
      let targetId = pieceId;
      if (!targetId) {
        const created = await createPiece();
        targetId = created.id;
        setPieceId(targetId);
      }

      const updatedPiece = await uploadPiecePhoto(targetId, blob);
      setPiece(updatedPiece);

      const latestPhoto = updatedPiece.photos[updatedPiece.photos.length - 1];
      if (latestPhoto && previewUrl) {
        setThumbs((prev) => [...prev, { key: latestPhoto.key, url: previewUrl, isLocal: true }]);
      }
      await loadSignedThumbs(updatedPiece);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.isUnavailable ? strings.notAvailableYet : err.message);
      } else if (err instanceof Error) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(strings.errorGeneric);
      }
    } finally {
      setUploading(false);
    }
  }

  function handleShutter() {
    const video = videoRef.current;
    if (!video || !cameraReady) {
      fileInputRef.current?.click();
      return;
    }

    const width = video.videoWidth || 1080;
    const height = video.videoHeight || 1080;
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      fileInputRef.current?.click();
      return;
    }
    ctx.drawImage(video, 0, 0, width, height);
    canvas.toBlob(
      (blob) => {
        if (blob) {
          void handleUploadBlob(blob);
        }
      },
      "image/jpeg",
      0.9
    );
  }

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (file) {
      void handleUploadBlob(file);
    }
  }

  const backHref = pieceId ? `/talk?piece=${encodeURIComponent(pieceId)}` : "/talk";
  const photoCount = piece?.photos.length ?? thumbs.length;

  return (
    <div lang={htmlLang} className="min-h-dvh bg-neutral-ink text-neutral-canvas flex flex-col">
      <a href="#main-content" className="skip-link visually-hidden">
        {strings.skipToContent}
      </a>

      <div className="flex-1 w-full max-w-md mx-auto px-4 py-4 pt-safe pb-safe flex flex-col justify-between gap-4">
        <header className="flex items-center justify-between gap-2">
          <Link
            href={backHref}
            className="inline-flex items-center justify-center gap-1 min-h-[48px] min-w-[48px] px-2.5 rounded border border-neutral-canvas/25 text-neutral-canvas hover:bg-neutral-canvas/10 transition-colors focus-visible:outline-neutral-canvas"
          >
            <X size={20} strokeWidth={1.75} aria-hidden="true" />
            <span className="text-[13px] font-medium">{strings.close}</span>
          </Link>

          <span className="text-base font-medium text-neutral-canvas tabular-nums">
            {strings.photosLabel}: {photoCount}
          </span>

          {piece?.truth_lock_passed ? (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-neutral-canvas/25 bg-neutral-canvas/10 text-[13px] font-medium text-neutral-canvas">
              <Check size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>{strings.truthLockVerified}</span>
            </span>
          ) : (
            <span className="w-12" aria-hidden="true" />
          )}
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 flex flex-col justify-center gap-4 outline-none"
        >
          <h1 className="visually-hidden">{strings.darpanTitle}</h1>

          <div className="relative aspect-square w-full max-w-[280px] mx-auto border-2 border-dashed border-neutral-canvas/80 rounded bg-neutral-canvas/5 overflow-hidden flex flex-col items-center justify-center text-center">
            {cameraReady ? (
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className="w-full h-full object-cover"
              />
            ) : (
              <div className="p-4 flex flex-col items-center gap-2">
                <Scan size={40} strokeWidth={1.5} className="text-neutral-canvas/90" aria-hidden="true" />
                <span className="text-sm text-neutral-canvas/85">
                  {cameraFailed ? strings.cameraUnavailable : strings.loading}
                </span>
              </div>
            )}
          </div>

          {thumbs.length > 0 ? (
            <ul aria-label={strings.photosLabel} className="flex items-center gap-2 overflow-x-auto py-1">
              {thumbs.map((thumb, idx) => (
                <li key={thumb.key} className="shrink-0">
                  <img
                    src={thumb.url}
                    alt={`${strings.photosLabel} ${idx + 1}`}
                    className="w-16 h-16 object-cover rounded border border-neutral-canvas/40 bg-neutral-canvas/10"
                  />
                </li>
              ))}
            </ul>
          ) : null}

          <section
            aria-label={strings.darpanTitle}
            className="bg-neutral-canvas text-neutral-ink border border-neutral-line rounded p-4 space-y-2.5"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-sm font-medium text-neutral-muted">
                <Aperture size={16} strokeWidth={1.75} aria-hidden="true" />
                <span>{strings.darpanTitle}</span>
              </span>
            </div>

            {piece && piece.claims.length > 0 ? (
              <ul className="space-y-1.5 text-sm text-neutral-body">
                {piece.claims.map((claim) => (
                  <li key={`${claim.attribute}-${claim.value}`} className="flex items-start gap-2">
                    <BadgeCheck
                      size={16}
                      strokeWidth={1.75}
                      className="shrink-0 mt-0.5 text-status-haan"
                      aria-hidden="true"
                    />
                    <span>
                      {claim.attribute}: {claim.value}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-base text-neutral-body">
                {photoCount === 0 ? strings.noPhotosYet : `${strings.photosLabel}: ${photoCount}`}
              </p>
            )}

            {errorMsg ? (
              <div
                role="alert"
                className="flex items-start gap-2 p-2.5 rounded border border-status-na/30 bg-status-na-tint text-status-na text-sm font-medium"
              >
                <CircleAlert size={16} strokeWidth={1.75} className="shrink-0 mt-0.5" aria-hidden="true" />
                <span>{errorMsg}</span>
              </div>
            ) : null}
          </section>
        </main>

        <footer className="pb-2 flex items-center justify-center gap-6">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            capture="environment"
            onChange={handleFileChange}
            className="visually-hidden"
            aria-label={strings.uploadFromDevice}
          />

          <button
            type="button"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="min-h-[48px] px-4 py-2 rounded border border-neutral-canvas/35 text-sm font-medium text-neutral-canvas hover:bg-neutral-canvas/10 inline-flex items-center gap-2 disabled:opacity-50"
          >
            <Upload size={18} strokeWidth={1.75} aria-hidden="true" />
            <span>{strings.uploadFromDevice}</span>
          </button>

          <button
            type="button"
            aria-label={strings.takePhoto}
            disabled={uploading}
            onClick={handleShutter}
            className="w-20 h-20 rounded-full p-1 border-2 border-neutral-canvas flex items-center justify-center hover:opacity-90 active:scale-[0.98] transition-transform focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-neutral-canvas disabled:opacity-50"
          >
            {uploading ? (
              <Camera size={24} strokeWidth={1.75} className="text-neutral-canvas" aria-hidden="true" />
            ) : (
              <span className="w-full h-full rounded-full bg-neutral-canvas block" aria-hidden="true" />
            )}
          </button>
        </footer>
      </div>
    </div>
  );
}
