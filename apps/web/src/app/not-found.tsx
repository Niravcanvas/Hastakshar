import type { Metadata } from "next";
import { LinkButton } from "@/components/Button";
import { PublicSiteShell } from "@/components/site/PublicSiteShell";
import { StateArt } from "@/components/StateArt";

export const metadata: Metadata = {
  title: "This page is not here",
};

export default function NotFound() {
  return (
    <PublicSiteShell>
      <div className="max-w-[680px] mx-auto px-5 lg:px-8 py-16 lg:py-24 text-center space-y-6">
        <StateArt name="clumsy" />
        <div className="space-y-2">
          <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">
            This page is not here
          </h1>
          <p className="text-base text-neutral-body">
            The piece may have been removed, or the link is wrong.
          </p>
        </div>
        <div>
          <LinkButton href="/shop" variant="primary">
            Go to the shop
          </LinkButton>
        </div>
      </div>
    </PublicSiteShell>
  );
}
