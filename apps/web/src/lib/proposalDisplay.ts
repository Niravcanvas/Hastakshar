import type { Piece, Proposal } from "@/lib/api";
import { formatOptionalRupees } from "@/lib/format";
import type { ChromeStrings } from "@/lib/i18n";

export function formatProposalTitle(proposal: Proposal, strings: ChromeStrings): string {
  const payload = proposal.payload;
  const priceRaw = payload.price_inr ?? payload.unit_price_inr;
  const priceText =
    typeof priceRaw === "string" || typeof priceRaw === "number"
      ? formatOptionalRupees(priceRaw)
      : null;

  switch (proposal.kind) {
    case "price":
      return priceText ? `${strings.priceLabel} · ${priceText}` : strings.priceLabel;
    case "publish":
      return priceText ? `Publish · ${priceText}` : "Publish";
    case "counter_offer":
      return priceText ? `${strings.counterOfferLabel} · ${priceText}` : strings.counterOfferLabel;
    case "order_accept":
      return strings.acceptOrder;
    case "deadline":
      return strings.deadlineLabel;
    default:
      return proposal.kind;
  }
}

export function buildProposalEvidence(
  proposal: Proposal,
  piece: Piece | null | undefined,
  strings: ChromeStrings
): string[] {
  const lines: string[] = [];
  const payload = proposal.payload;

  const costFloorRaw = payload.cost_floor_inr ?? piece?.cost_floor_inr;
  if (typeof costFloorRaw === "string" || typeof costFloorRaw === "number") {
    lines.push(`${strings.costFloor}: ${formatOptionalRupees(costFloorRaw)}`);
  }

  if (typeof payload.qty === "number") {
    lines.push(`${strings.qtyLabel}: ${payload.qty}`);
  }

  const daysRaw = payload.days ?? payload.requested_days;
  if (typeof daysRaw === "number") {
    lines.push(`${strings.deadlineLabel}: ${daysRaw}`);
  }

  if (piece?.claims && piece.claims.length > 0) {
    for (const claim of piece.claims.slice(0, 3)) {
      const source = claim.evidence[0] ? ` (${claim.evidence[0]})` : "";
      lines.push(`${claim.attribute}: ${claim.value}${source}`);
    }
  }

  lines.push(`#${proposal.payload_hash.slice(0, 8)}`);
  return lines;
}
