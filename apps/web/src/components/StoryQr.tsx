"use client";

import { useMemo, useSyncExternalStore } from "react";
import qrcode from "qrcode-generator";

const QUIET_ZONE = 4;

function subscribe(): () => void {
  return () => {};
}

/** A scannable QR code that opens the public story page of a piece. */
export function StoryQr({
  pieceId,
  label,
  className,
}: {
  pieceId: string;
  label: string;
  className?: string;
}) {
  // The address is only known in the browser.
  const origin = useSyncExternalStore(
    subscribe,
    () => window.location.origin,
    () => ""
  );

  const code = useMemo(() => {
    if (!origin) return null;
    const qr = qrcode(0, "M");
    qr.addData(`${origin}/story/${encodeURIComponent(pieceId)}`);
    qr.make();
    const count = qr.getModuleCount();
    let path = "";
    for (let row = 0; row < count; row += 1) {
      for (let col = 0; col < count; col += 1) {
        if (qr.isDark(row, col)) path += `M${col + QUIET_ZONE} ${row + QUIET_ZONE}h1v1h-1z`;
      }
    }
    return { path, size: count + QUIET_ZONE * 2 };
  }, [origin, pieceId]);

  if (!code) return null;

  return (
    <svg
      role="img"
      aria-label={label}
      viewBox={`0 0 ${code.size} ${code.size}`}
      shapeRendering="crispEdges"
      className={className}
    >
      <rect width={code.size} height={code.size} fill="#ffffff" />
      <path d={code.path} fill="#000000" />
    </svg>
  );
}
