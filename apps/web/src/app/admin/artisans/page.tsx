import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { DEMO_ARTISANS } from "@/components/admin/demoAdminData";

export const metadata: Metadata = {
  title: "Artisans",
};

export default function AdminArtisansPage() {
  return (
    <div lang="en" className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">Artisans</h1>
            <span className="inline-flex items-center px-2.5 py-1 rounded border border-neutral-line bg-neutral-sunken text-[13px] font-medium text-neutral-muted">
              Demo data
            </span>
          </div>
          <p className="text-sm text-neutral-muted">
            Sample makers across demo clusters · scoped by artisan_id in the API
          </p>
        </div>

        <Link
          href="/admin"
          className="inline-flex items-center gap-1.5 min-h-[44px] px-3.5 rounded border border-neutral-line-strong bg-neutral-canvas text-sm font-medium text-neutral-ink hover:border-neutral-ink"
        >
          <ArrowLeft size={16} strokeWidth={1.75} aria-hidden="true" />
          <span>Back to overview</span>
        </Link>
      </div>

      <div
        tabIndex={0}
        role="region"
        aria-labelledby="artisans-table-caption"
        className="border border-neutral-line rounded bg-neutral-canvas overflow-x-auto"
      >
        <table className="w-full text-left border-collapse text-sm">
          <caption id="artisans-table-caption" className="visually-hidden">
            Demo artisans, cluster, craft, spoken language, and approved proposals count
          </caption>
          <thead>
            <tr className="border-b border-neutral-line bg-neutral-surface text-[13px] text-neutral-muted">
              <th scope="col" className="py-3 px-4 font-medium">
                Artisan
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                Cluster
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                Craft
              </th>
              <th scope="col" className="py-3 px-4 font-medium">
                Language
              </th>
              <th scope="col" className="py-3 px-4 font-medium text-right">
                Approved proposals
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-line">
            {DEMO_ARTISANS.map((artisan) => (
              <tr key={artisan.id} className="hover:bg-neutral-surface">
                <th scope="row" className="py-3 px-4 font-medium text-neutral-ink">
                  {artisan.name}
                </th>
                <td className="py-3 px-4 text-neutral-body">{artisan.cluster}</td>
                <td className="py-3 px-4 text-neutral-body">{artisan.craft}</td>
                <td className="py-3 px-4 text-neutral-body">{artisan.language}</td>
                <td className="py-3 px-4 text-right font-medium text-neutral-ink tabular-nums">
                  {artisan.approvedCount}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
