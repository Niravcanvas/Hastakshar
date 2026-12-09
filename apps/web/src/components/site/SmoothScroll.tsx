"use client";

import { useEffect } from "react";
import Lenis from "lenis";

export function SmoothScroll() {
  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;

    const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (motionQuery.matches) return;

    let lenis: Lenis | null = new Lenis({
      autoRaf: true,
      lerp: 0.16,
      wheelMultiplier: 1.2,
      anchors: { offset: -80 },
    });

    const onMotionChange = (event: MediaQueryListEvent) => {
      if (event.matches && lenis) {
        lenis.destroy();
        lenis = null;
      } else if (!event.matches && !lenis) {
        lenis = new Lenis({
          autoRaf: true,
      lerp: 0.16,
      wheelMultiplier: 1.2,
          anchors: { offset: -80 },
        });
      }
    };

    motionQuery.addEventListener("change", onMotionChange);

    return () => {
      motionQuery.removeEventListener("change", onMotionChange);
      if (lenis) {
        lenis.destroy();
        lenis = null;
      }
    };
  }, []);

  return null;
}
