import { LinkButton } from "@/components/Button";
import { StateArt } from "@/components/StateArt";

export interface AdminForbiddenStateProps {
  title?: string;
  detail?: string;
  switchHref?: string;
}

export function AdminForbiddenState({
  title = "Admin access needed",
  detail = "Admin access required.",
  switchHref = "/signin?next=/admin",
}: AdminForbiddenStateProps) {
  return (
    <div className="py-10 px-4 max-w-md space-y-5">
      <div className="space-y-2">
        <h1 className="text-[28px] font-semibold text-neutral-ink leading-tight">{title}</h1>
        <p className="text-sm text-neutral-body">{detail}</p>
      </div>
      <div className="max-w-[200px]">
        <StateArt name="sitting" />
      </div>
      {switchHref ? (
        <div>
          <LinkButton href={switchHref} variant="secondary">
            Switch account
          </LinkButton>
        </div>
      ) : null}
    </div>
  );
}
