"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";
import { cn } from "@/lib/utils";

export interface AmbientVideoProps {
  src: string;
  poster: string;
  ariaLabel: string;
  width?: number;
  height?: number;
  className?: string;
}

export function AmbientVideo({
  src,
  poster,
  ariaLabel,
  width = 1920,
  height = 1080,
  className,
}: AmbientVideoProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const userPausedRef = useRef(false);
  const reducedMotionRef = useRef(false);
  const isIntersectingRef = useRef(false);
  const [isPlaying, setIsPlaying] = useState(false);

  const attemptPlay = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;

    try {
      const result = video.play();
      if (result && typeof result.then === "function") {
        result
          .then(() => {
            setIsPlaying(true);
          })
          .catch(() => {
            setIsPlaying(false);
          });
      } else {
        setIsPlaying(true);
      }
    } catch {
      setIsPlaying(false);
    }
  }, []);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    const motionQuery =
      typeof window !== "undefined" && typeof window.matchMedia === "function"
        ? window.matchMedia("(prefers-reduced-motion: reduce)")
        : null;

    reducedMotionRef.current = motionQuery ? motionQuery.matches : false;

    const handleMotionChange = (event: MediaQueryListEvent) => {
      reducedMotionRef.current = event.matches;
      if (event.matches) {
        if (!video.paused) {
          video.pause();
        }
        setIsPlaying(false);
      } else if (isIntersectingRef.current && !userPausedRef.current) {
        attemptPlay();
      }
    };

    motionQuery?.addEventListener("change", handleMotionChange);

    if (typeof IntersectionObserver === "undefined") {
      return () => {
        motionQuery?.removeEventListener("change", handleMotionChange);
      };
    }

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          isIntersectingRef.current = entry.isIntersecting;
          if (entry.isIntersecting) {
            if (!reducedMotionRef.current && !userPausedRef.current) {
              attemptPlay();
            }
          } else {
            if (!video.paused) {
              video.pause();
            }
            setIsPlaying(false);
          }
        }
      },
      { rootMargin: "200px 0px" }
    );

    observer.observe(video);

    return () => {
      observer.disconnect();
      motionQuery?.removeEventListener("change", handleMotionChange);
    };
  }, [attemptPlay]);

  const handleToggle = () => {
    const video = videoRef.current;
    if (!video) return;

    if (isPlaying) {
      userPausedRef.current = true;
      video.pause();
      setIsPlaying(false);
    } else {
      userPausedRef.current = false;
      attemptPlay();
    }
  };

  return (
    <div className="relative h-full w-full overflow-clip">
      <video
        ref={videoRef}
        src={src}
        poster={poster}
        width={width}
        height={height}
        muted
        loop
        playsInline
        preload="none"
        aria-label={ariaLabel}
        className={cn("h-full w-full object-cover", className)}
      />
      <button
        type="button"
        onClick={handleToggle}
        aria-label={isPlaying ? "Pause video" : "Play video"}
        className="absolute bottom-3 right-3 z-10 inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded border border-neutral-line-strong bg-neutral-canvas/90 text-neutral-ink transition-colors duration-150 hover:bg-neutral-canvas"
      >
        {isPlaying ? (
          <Pause className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
        ) : (
          <Play className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
        )}
      </button>
    </div>
  );
}
