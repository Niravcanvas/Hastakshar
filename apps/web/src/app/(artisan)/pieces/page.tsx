import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Layers } from "lucide-react";
import { CraftTag, type ThreadName } from "@/components/CraftTag";
import { MicButton } from "@/components/MicButton";
import { StatusPill, type ApprovalStatus } from "@/components/StatusPill";
import { formatRupees } from "@/lib/format";

export const metadata: Metadata = {
  title: "Pieces",
};

interface SamplePiece {
  id: string;
  title: string;
  craft: string;
  thread: ThreadName;
  status: ApprovalStatus;
  statusLabel: string;
  priceInr: number;
  floorInr: number;
}

const SAMPLE_PIECES: SamplePiece[] = [
  {
    id: "ikat-dupatta-01",
    title: "Indigo Double-Ikat Cotton Dupatta",
    craft: "Sambalpuri Ikat",
    thread: "lac",
    status: "waiting",
    statusLabel: "Waiting",
    priceInr: 2600,
    floorInr: 1450,
  },
  {
    id: "jamdani-stole-02",
    title: "Handspun Muslin Jamdani Stole",
    craft: "Dhakai Jamdani",
    thread: "turmeric",
    status: "haan",
    statusLabel: "Haan · Published",
    priceInr: 4200,
    floorInr: 2500,
  },
  {
    id: "tussar-saree-03",
    title: "Unbleached Tussar Temple Border Saree",
    craft: "Tussar Weave",
    thread: "lac",
    status: "na",
    statusLabel: "Na · Price held",
    priceInr: 7800,
    floorInr: 5400,
  },
];

export default function PiecesPage() {
  return (
    <div lang="en" className="space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-sm text-neutral-muted">
            <Layers size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>Your catalogue</span>
          </div>
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Pieces</h1>
        </div>
        <MicButton label="Add piece" />
      </header>

      <ul className="space-y-3" aria-label="Craft pieces">
        {SAMPLE_PIECES.map((piece) => (
          <li key={piece.id}>
            <Link
              href={`/pieces/${piece.id}`}
              className="block rounded border border-neutral-line bg-neutral-canvas hover:border-neutral-line-strong p-4 space-y-3 min-h-[48px] transition-colors"
            >
              <div className="flex items-center justify-between gap-2">
                <CraftTag label={piece.craft} thread={piece.thread} />
                <StatusPill status={piece.status} label={piece.statusLabel} />
              </div>

              <h2 className="text-xl font-semibold text-neutral-ink leading-snug">{piece.title}</h2>

              <div className="flex items-center justify-between gap-3 pt-1 border-t border-neutral-line text-base">
                <div className="tabular-nums">
                  <span className="font-semibold text-neutral-ink">
                    {formatRupees(piece.priceInr)}
                  </span>
                  <span className="text-sm text-neutral-muted ml-2">
                    Floor {formatRupees(piece.floorInr)}
                  </span>
                </div>
                <span className="inline-flex items-center gap-1 text-sm font-medium text-thread-indigo-ink">
                  <span>Open</span>
                  <ArrowRight size={16} strokeWidth={1.75} aria-hidden="true" />
                </span>
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
