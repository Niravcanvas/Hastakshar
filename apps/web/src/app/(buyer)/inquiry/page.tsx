import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { CraftTag } from "@/components/CraftTag";
import { StatusPill } from "@/components/StatusPill";
import { InquiryForm } from "@/components/store/InquiryForm";
import { listPublicPieces, type PublicPiece } from "@/lib/api";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Bulk inquiry",
};

interface InquiryPageProps {
  searchParams: Promise<{ piece_id?: string }>;
}

export default async function InquiryPage({ searchParams }: InquiryPageProps) {
  const { piece_id } = await searchParams;
  let availablePieces: PublicPiece[] = [];
  try {
    const res = await listPublicPieces({}, { cache: "no-store" });
    availablePieces = res.items;
  } catch {
    availablePieces = [];
  }

  return (
    <div lang="en" className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-10 py-8 lg:py-10 space-y-8">
      <div>
        <Link
          href="/shop"
          className="inline-flex items-center gap-1.5 min-h-[44px] text-sm font-medium text-neutral-body hover:text-neutral-ink"
        >
          <ArrowLeft size={16} strokeWidth={1.75} aria-hidden="true" />
          <span>Back to shop</span>
        </Link>
      </div>

      <header className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <CraftTag label="Saudā · Bulk protection" thread="indigo" />
          <StatusPill status="waiting" label="Artisan approval required" />
        </div>
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
          Request a bulk weaving order
        </h1>
        <p className="text-base text-neutral-body">
          Inquiries are checked against the artisan&apos;s loom capacity and cost floor before any
          terms are accepted.
        </p>
      </header>

      <InquiryForm initialPieceId={piece_id ?? ""} availablePieces={availablePieces} />
    </div>
  );
}
