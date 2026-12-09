import { LinkButton } from "@/components/Button";
import { StateArt } from "@/components/StateArt";

export interface AdminForbiddenStateProps {
  title?: string;
  detail?: string;
  switchHref?: string;
}

export function AdminForbiddenState({
  title,
  detail,
  switchHref,
}: AdminForbiddenStateProps) {
  return (
    <div className="border border-status-na/30 rounded bg-status-na-tint p-6 space-y-4 text-center text-status-na">
      <StateArt name="sitting" />
      <div className="space-y-3">
        {title ? <h2 className="text-lg font-semibold">{title}</h2> : null}
        <p className="text-sm">{detail ?? "Admin access required."}</p>
        {switchHref ? (
          <div>
            <LinkButton href={switchHref} variant="secondary">
              Switch account
            </LinkButton>
          </div>
        ) : null}
      </div>
    </div>
  );
}
