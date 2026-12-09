import type { Metadata } from "next";
import Link from "next/link";
import { BadgeCheck, ChevronRight, Clock, Package, Pencil, Plus } from "lucide-react";
import { DemoDataPill } from "@/components/artisan/DemoDataPill";
import { cn } from "@/lib/utils";

export const metadata: Metadata = {
  title: "Pieces",
};

type PieceStatusKind = "waiting" | "draft" | "live" | "sold";

interface PieceRow {
  id: string;
  name: string;
  thumbLabel: string;
  statusKind: PieceStatusKind;
  statusText: string;
  href: string;
}

interface PieceGroup {
  sectionLabel: string;
  items: readonly PieceRow[];
}

const PIECE_GROUPS: readonly PieceGroup[] = [
  {
    sectionLabel: "आपके जवाब का इंतज़ार",
    items: [
      {
        id: "ikat-dupatta-01",
        name: "इकत दुपट्टा",
        thumbLabel: "इकत",
        statusKind: "waiting",
        statusText: "कीमत · हाँ या ना?",
        href: "/talk/proposal",
      },
    ],
  },
  {
    sectionLabel: "ड्राफ़्ट",
    items: [
      {
        id: "jamdani-saree-02",
        name: "जामदानी साड़ी",
        thumbLabel: "जामदानी",
        statusKind: "draft",
        statusText: "फ़ोटो चाहिए",
        href: "/talk/photos",
      },
    ],
  },
  {
    sectionLabel: "बिक्री पर",
    items: [
      {
        id: "kantha-stole-03",
        name: "कांथा स्टोल",
        thumbLabel: "कांथा",
        statusKind: "live",
        statusText: "लाइव · ₹3,200",
        href: "/pieces/kantha-stole-03",
      },
    ],
  },
  {
    sectionLabel: "बिक गए",
    items: [
      {
        id: "bandhani-dupatta-04",
        name: "बांधनी दुपट्टा",
        thumbLabel: "बांधनी",
        statusKind: "sold",
        statusText: "भेज दिया",
        href: "/pieces/bandhani-dupatta-04",
      },
    ],
  },
];

function StatusIcon({ kind }: { kind: PieceStatusKind }) {
  switch (kind) {
    case "waiting":
      return (
        <Clock
          size={16}
          strokeWidth={1.75}
          className="text-neutral-muted shrink-0"
          aria-hidden="true"
        />
      );
    case "draft":
      return (
        <Pencil
          size={16}
          strokeWidth={1.75}
          className="text-neutral-muted shrink-0"
          aria-hidden="true"
        />
      );
    case "live":
      return (
        <BadgeCheck
          size={16}
          strokeWidth={1.75}
          className="text-status-haan shrink-0"
          aria-hidden="true"
        />
      );
    case "sold":
      return (
        <Package
          size={16}
          strokeWidth={1.75}
          className="text-neutral-muted shrink-0"
          aria-hidden="true"
        />
      );
  }
}

export default function PiecesPage() {
  return (
    <div className="space-y-6">
      <header className="flex items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="text-[13px] font-medium text-neutral-muted">My pieces</span>
            <DemoDataPill />
          </div>
          <h1
            lang="hi"
            className="text-[28px] font-semibold text-neutral-ink leading-tight"
          >
            मेरे टुकड़े
          </h1>
        </div>

        <Link
          href="/talk/photos"
          className="inline-flex items-center justify-center gap-1.5 min-h-[48px] min-w-[48px] px-3.5 rounded bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body text-sm font-medium transition-colors shrink-0"
        >
          <Plus size={20} strokeWidth={1.75} aria-hidden="true" />
          <span lang="hi">नया</span>
        </Link>
      </header>

      <div className="space-y-6">
        {PIECE_GROUPS.map((group) => (
          <section key={group.sectionLabel} className="space-y-2">
            <h2
              lang="hi"
              className="text-[13px] font-medium text-neutral-muted"
            >
              {group.sectionLabel}
            </h2>

            <ul className="divide-y divide-neutral-line border-y border-neutral-line">
              {group.items.map((item) => (
                <li key={item.id}>
                  <Link
                    href={item.href}
                    className="flex items-center gap-3 py-3.5 min-h-[76px] -mx-4 px-4 hover:bg-neutral-surface transition-colors"
                  >
                    <div
                      aria-hidden="true"
                      className="w-14 h-14 rounded border border-neutral-line bg-neutral-surface shrink-0 flex items-center justify-center"
                    >
                      <span lang="hi" className="text-xs font-medium text-neutral-muted">
                        {item.thumbLabel}
                      </span>
                    </div>

                    <div className="min-w-0 flex-1 space-y-1">
                      <span
                        lang="hi"
                        className="block text-[17px] font-medium text-neutral-ink leading-snug"
                      >
                        {item.name}
                      </span>
                      <span
                        className={cn(
                          "inline-flex items-center gap-1.5 text-sm tabular-nums",
                          item.statusKind === "live"
                            ? "text-status-haan font-medium"
                            : "text-neutral-muted"
                        )}
                      >
                        <StatusIcon kind={item.statusKind} />
                        <span lang="hi">{item.statusText}</span>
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
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
