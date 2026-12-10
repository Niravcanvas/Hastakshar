from __future__ import annotations

import contextlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Any
from uuid import UUID

from app.agents.base import (
    AgentResult,
    Ctx,
    Intent,
    NeedsKind,
    ProposalDraft,
    parse_utc_datetime,
    sanitize_json_value,
)
from app.agents.pehchaan import PehchaanAgent
from app.agents.prompts.bazaar import (
    BAZAAR_REPLY_SYSTEM_PROMPT,
    BAZAAR_REPLY_USER_TEMPLATE,
)
from app.agents.registry import AgentRegistry
from app.agents.spoken import numbers_in, states_amounts
from app.db.repos import approvals, pieces
from app.domain import pricing, truth_lock
from app.domain.approval import Approval as DomainApproval
from app.domain.approval import Decision, can_execute
from app.domain.approval import Proposal as DomainProposal
from app.domain.truth_lock import Claim

if TYPE_CHECKING:
    from app.services.storage import Storage

_PRE_APPROVAL_LISTING_STAGES = frozenset({"STORY_OK", "LISTING_OK", "PRICED"})
_PUBLISHABLE_ONDC_STAGES = frozenset({"APPROVED", "PUBLISHED", "SOLD"})
_CLAIM_KEYS = frozenset({"attribute", "value", "evidence"})

_MISSING_LABELS: dict[str, str] = {
    "title": "a title",
    "photo": "at least one photo",
    "story": "a story",
    "truth_lock": "verified claims with evidence (Truth-Lock)",
    "approved_price": "an approved price",
    "approved_price_above_floor": "an approved price at or above the cost floor",
}


@dataclass(frozen=True, slots=True)
class _PublishPreconditions:
    piece_id: UUID
    title: str
    story_native: str | None
    story_en: str | None
    claims: tuple[Claim, ...]
    photo_sha256: tuple[str, ...]
    price_inr: Decimal | None
    price_str: str
    missing: tuple[str, ...]
    below_floor: bool


def _field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _artisan_id(artisan: Any) -> UUID:
    raw = _field(artisan, "id")
    if raw is None:
        raise ValueError("Artisan object missing id")
    return raw if isinstance(raw, UUID) else UUID(str(raw))


def _tx(conn: Any) -> Any:
    return conn.transaction() if hasattr(conn, "transaction") else contextlib.nullcontext()


def _parse_decimal(value: Any, *, allow_zero: bool) -> Decimal | None:
    if value is None or isinstance(value, bool | float):
        return None
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if not dec.is_finite():
        return None
    if allow_zero:
        return dec if dec >= 0 else None
    return dec if dec > 0 else None


def _format_inr(dec: Decimal) -> str:
    return str(sanitize_json_value(dec))


def _parse_claims(raw_claims: Any) -> tuple[tuple[Claim, ...], bool]:
    if raw_claims is None:
        return (), False
    if isinstance(raw_claims, str | bytes) or not isinstance(raw_claims, Sequence):
        return (), True

    parsed: list[Claim] = []
    malformed = False
    for item in raw_claims:
        if not isinstance(item, Mapping):
            malformed = True
            continue
        if not set(item.keys()).issubset(_CLAIM_KEYS):
            malformed = True
            continue
        attr = item.get("attribute")
        val = item.get("value")
        if not isinstance(attr, str) or not attr.strip():
            malformed = True
            continue
        if not isinstance(val, str) or not val.strip():
            malformed = True
            continue
        raw_ev = item.get("evidence", ())
        if raw_ev is None:
            evidence: tuple[str, ...] = ()
        elif isinstance(raw_ev, str | bytes) or not isinstance(raw_ev, Sequence):
            malformed = True
            evidence = ()
        else:
            ev_items: list[str] = []
            for entry in raw_ev:
                if not isinstance(entry, str):
                    malformed = True
                else:
                    ev_items.append(entry)
            evidence = tuple(ev_items)
        parsed.append(Claim(attribute=attr.strip(), value=val.strip(), evidence=evidence))
    return tuple(parsed), malformed


def _claim_sort_key(claim: Claim) -> tuple[str, str, tuple[str, ...]]:
    return (claim.attribute, claim.value, claim.evidence)


def _parse_photos(raw_photos: Any) -> tuple[list[dict[str, str]], tuple[str, ...]]:
    if not isinstance(raw_photos, Sequence) or isinstance(raw_photos, str | bytes):
        return [], ()
    items: list[dict[str, str]] = []
    hashes: list[str] = []
    for entry in raw_photos:
        if not isinstance(entry, Mapping):
            continue
        sha = str(entry.get("sha256") or "").strip().lower()
        if not sha:
            continue
        raw_key = entry.get("key")
        if raw_key is not None and not str(raw_key).strip():
            continue
        item = {"sha256": sha}
        if raw_key is not None:
            item["key"] = str(raw_key).strip()
        items.append(item)
        hashes.append(sha)
    return items, tuple(sorted(hashes))


def _parse_payload_photo_hashes(raw_hashes: Any) -> tuple[str, ...] | None:
    if isinstance(raw_hashes, str | bytes) or not isinstance(raw_hashes, Sequence):
        return None
    cleaned: list[str] = []
    for item in raw_hashes:
        if not isinstance(item, str) or not item.strip():
            return None
        cleaned.append(item.strip().lower())
    if not cleaned:
        return None
    return tuple(sorted(cleaned))


def _evaluate_publish_preconditions(piece: Mapping[str, Any]) -> _PublishPreconditions:
    piece_id = UUID(str(piece["id"]))
    title = str(piece.get("title") or "").strip()
    story_native = str(piece.get("story_native") or "").strip() or None
    story_en = str(piece.get("story_en") or "").strip() or None
    _, photo_hashes = _parse_photos(piece.get("photos"))
    claims, malformed_claims = _parse_claims(piece.get("claims"))
    tl_result = truth_lock.check(claims)

    missing: list[str] = []
    if not title:
        missing.append("title")
    if not story_native and not story_en:
        missing.append("story")
    if not photo_hashes:
        missing.append("photo")
    if malformed_claims or not tl_result.passed:
        missing.append("truth_lock")

    price_dec = _parse_decimal(piece.get("price_inr"), allow_zero=False)
    below_floor = False
    floor_raw = piece.get("cost_floor_inr")
    if price_dec is None:
        missing.append("approved_price")
    else:
        floor_dec = _parse_decimal(floor_raw, allow_zero=True)
        if floor_dec is None or not pricing.is_above_floor(price_dec, floor_dec, bulk=False):
            below_floor = True
            missing.append("approved_price_above_floor")

    return _PublishPreconditions(
        piece_id=piece_id,
        title=title,
        story_native=story_native,
        story_en=story_en,
        claims=claims,
        photo_sha256=photo_hashes,
        price_inr=price_dec,
        price_str=_format_inr(price_dec) if price_dec is not None else "",
        missing=tuple(missing),
        below_floor=below_floor,
    )


def build_ondc_catalog_item(
    piece: Mapping[str, Any],
    artisan: Mapping[str, Any] | Any,
    *,
    provenance_key_id: str | None = None,
) -> dict[str, Any]:
    """Build a pure sandbox/mock ONDC Beckn catalog item payload without sending anything."""
    stage = str(piece.get("stage") or "")
    if stage not in _PUBLISHABLE_ONDC_STAGES:
        raise ValueError("Piece must have an approved price before building ONDC catalog item")

    pre = _evaluate_publish_preconditions(piece)
    if pre.missing or pre.price_inr is None:
        raise ValueError(
            "Piece does not satisfy ONDC catalog item guardrails: "
            + ", ".join(pre.missing or ("invalid_piece",))
        )

    photos, _ = _parse_photos(piece.get("photos"))
    short_desc = str(pre.story_en or pre.story_native or pre.title)
    long_desc = str(pre.story_en or pre.story_native or short_desc)
    craft = str(_field(artisan, "craft") or "Handmade Craft").strip() or "Handmade Craft"
    cluster = str(_field(artisan, "cluster") or "").strip()
    village = str(_field(artisan, "village") or "").strip()
    maker_name = str(
        _field(artisan, "name_en") or _field(artisan, "name_native") or "Artisan"
    ).strip()

    tags: list[dict[str, Any]] = [
        {
            "code": "origin",
            "list": [
                {"code": "country", "value": "IND"},
                *(
                    [{"code": "cluster", "value": cluster}]
                    if cluster
                    else []
                ),
                *(
                    [{"code": "village", "value": village}]
                    if village
                    else []
                ),
            ],
        },
        {
            "code": "truth_lock_claims",
            "list": [
                {"code": claim.attribute, "value": claim.value}
                for claim in sorted(pre.claims, key=_claim_sort_key)
            ],
        },
        {
            "code": "maker",
            "list": [
                {"code": "artisan_id", "value": str(_artisan_id(artisan))},
                {"code": "name", "value": maker_name},
                {"code": "craft", "value": craft},
            ],
        },
    ]
    if provenance_key_id:
        tags.append(
            {
                "code": "provenance",
                "list": [
                    {"code": "verified_signature", "value": "ed25519"},
                    {"code": "key_id", "value": provenance_key_id},
                ],
            }
        )

    craft_terms = [str(t) for t in (piece.get("craft_terms") or []) if str(t).strip()]
    if craft_terms:
        tags.append(
            {
                "code": "craft_terms",
                "list": [{"code": "term", "value": term} for term in craft_terms],
            }
        )

    return {
        "mock": True,
        "sandbox": True,
        "network": "ondc-sandbox",
        "context": {
            "domain": "ONDC:RET16",
            "action": "on_search",
            "version": "1.2.0",
            "sandbox": True,
        },
        "item": {
            "id": str(pre.piece_id),
            "descriptor": {
                "name": pre.title,
                "short_desc": short_desc,
                "long_desc": long_desc,
                "images": [photo.get("key") or photo["sha256"] for photo in photos],
            },
            "price": {
                "currency": "INR",
                "value": pre.price_str,
            },
            "category_id": craft,
            "fulfillment_id": "F1",
            "location_id": cluster or village or "India",
            "tags": tags,
        },
    }


async def _compose_reply(
    ctx: Ctx,
    *,
    instruction: str,
    fallback_en: str,
    default_needs: NeedsKind | None = None,
) -> tuple[str | None, str, NeedsKind | None]:
    if ctx.llm is None:
        return None, fallback_en, default_needs or "type_instead"
    try:
        text = await ctx.llm.complete_text(
            system=BAZAAR_REPLY_SYSTEM_PROMPT,
            user=BAZAAR_REPLY_USER_TEMPLATE.format(
                locale=ctx.locale,
                instruction=instruction,
            ),
            temperature=0.3,
            max_tokens=200,
        )
        cleaned = text.strip()
        if cleaned:
            reply_en = cleaned if ctx.locale.lower().startswith("en") else fallback_en
            return cleaned, reply_en, default_needs
    except Exception:
        pass
    return None, fallback_en, default_needs or "type_instead"


def _format_missing_phrase(missing: Sequence[str]) -> str:
    labels = [_MISSING_LABELS.get(item, item) for item in missing]
    if len(labels) == 1:
        return labels[0]
    if len(labels) == 2:
        return f"{labels[0]} and {labels[1]}"
    return ", ".join(labels[:-1]) + f", and {labels[-1]}"


def _extract_latest_approval(
    conn: Any,
    artisan_id: UUID,
    proposal_id: UUID,
) -> tuple[DomainApproval | None, dict[str, Any] | None]:
    rows = approvals.list_for_proposal(conn, artisan_id, proposal_id)
    if not rows:
        return None, None
    latest = rows[-1]
    try:
        decision = Decision(str(latest["decision"]))
    except ValueError:
        return None, latest
    return DomainApproval(decision=decision, payload_hash=str(latest["payload_hash"])), latest


class BazaarAgent:
    """Specialist agent that prepares listings, proposes publish, and executes publishing."""

    name = "bazaar"

    def __init__(
        self,
        *,
        settings: Any = None,
        storage: Storage | None = None,
        pehchaan: PehchaanAgent | None = None,
    ) -> None:
        self._settings = settings
        self._storage = storage
        self._pehchaan = (
            pehchaan
            if pehchaan is not None
            else PehchaanAgent(settings=settings, storage=storage)
        )

    async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
        """Handle Intent.LISTING according to the piece's current lifecycle stage."""
        if intent is not Intent.LISTING:
            reply_native, reply_en, needs = await _compose_reply(
                ctx,
                instruction=(
                    "Tell the artisan honestly that Bazaar only handles listing and publishing."
                ),
                fallback_en="Listing requests only support preparing or publishing a piece.",
            )
            return AgentResult(reply_native=reply_native, reply_en=reply_en, needs=needs)

        if ctx.piece is None:
            reply_native, reply_en, needs = await _compose_reply(
                ctx,
                instruction=(
                    "Tell the artisan politely to select or create a piece first before "
                    "preparing a listing."
                ),
                fallback_en="Please select or create a piece first before preparing a listing.",
            )
            return AgentResult(reply_native=reply_native, reply_en=reply_en, needs=needs)

        artisan_id = _artisan_id(ctx.artisan)
        piece_id = UUID(str(ctx.piece["id"]))
        piece = pieces.get(ctx.conn, artisan_id, piece_id)
        if piece is None:
            reply_native, reply_en, needs = await _compose_reply(
                ctx,
                instruction="Tell the artisan honestly that the piece could not be found.",
                fallback_en="That piece could not be found, so no changes were made.",
            )
            return AgentResult(reply_native=reply_native, reply_en=reply_en, needs=needs)

        stage = str(piece.get("stage") or "")
        if stage in {"PUBLISHED", "SOLD"}:
            reply_native, reply_en, needs = await _compose_reply(
                ctx,
                instruction=f"Tell the artisan that this piece is already {stage.lower()}.",
                fallback_en=f"This piece is already {stage.lower()}.",
            )
            return AgentResult(reply_native=reply_native, reply_en=reply_en, needs=needs)

        if stage in {"DRAFT", "PHOTOS_OK"}:
            reply_native, reply_en, needs = await _compose_reply(
                ctx,
                instruction=(
                    "Tell the artisan politely to finish photos and the story before "
                    "preparing the listing."
                ),
                fallback_en="Please finish the photos and story before preparing the listing.",
            )
            return AgentResult(reply_native=reply_native, reply_en=reply_en, needs=needs)

        if stage in _PRE_APPROVAL_LISTING_STAGES:
            return await self._handle_pre_approval_listing(
                ctx,
                artisan_id=artisan_id,
                piece=piece,
            )

        if stage == "APPROVED":
            return await self._handle_approved_publish(ctx, piece=piece)

        reply_native, reply_en, needs = await _compose_reply(
            ctx,
            instruction="Tell the artisan honestly that this piece cannot be listed right now.",
            fallback_en="This piece cannot be listed from its current stage.",
        )
        return AgentResult(reply_native=reply_native, reply_en=reply_en, needs=needs)

    async def _handle_pre_approval_listing(
        self,
        ctx: Ctx,
        *,
        artisan_id: UUID,
        piece: Mapping[str, Any],
    ) -> AgentResult:
        piece_id = UUID(str(piece["id"]))
        claims, malformed = _parse_claims(piece.get("claims"))
        if malformed or not truth_lock.check(claims).passed:
            reply_native, reply_en, needs = await _compose_reply(
                ctx,
                instruction=(
                    "Tell the artisan honestly that the product claims lack photo, "
                    "measurement, or voice evidence, so they cannot be listed yet."
                ),
                fallback_en=(
                    "Cannot prepare the listing yet because the claims lack valid evidence "
                    "(photo, measurement, or voice)."
                ),
            )
            return AgentResult(reply_native=reply_native, reply_en=reply_en, needs=needs)

        # No new product prose here: a listing is the verified story and claims.
        title = str(piece.get("title") or "").strip()
        derived = " ".join(claim.value for claim in claims[:3])
        if not str(piece.get("story_native") or piece.get("story_en") or "").strip():
            reply_native, reply_en, needs = await _compose_reply(
                ctx,
                instruction=(
                    "Tell the artisan politely that a story is needed before preparing "
                    "the listing, and ask for it."
                ),
                fallback_en="Please add a story before preparing the listing.",
            )
            return AgentResult(reply_native=reply_native, reply_en=reply_en, needs=needs)

        reply_native, reply_en, needs = await _compose_reply(
            ctx,
            instruction=(
                f"Tell the artisan the listing for '{title or derived}' is ready and that "
                "the price comes next. State no price."
            ),
            fallback_en="Your listing is ready. Next we set the price.",
        )
        if reply_native is None:
            return AgentResult(reply_native=None, reply_en=reply_en, needs=needs)

        if str(piece["stage"]) == "STORY_OK":
            pieces.set_stage_unapproved(ctx.conn, artisan_id, piece_id, "LISTING_OK")

        updates: dict[str, Any] = {"truth_lock_passed": True}
        if not title:
            updates["title"] = derived
        return AgentResult(
            reply_native=reply_native,
            reply_en=reply_en,
            piece_updates=updates,
            metadata={"price_included": False, "truth_lock_passed": True},
        )

    async def _handle_approved_publish(
        self,
        ctx: Ctx,
        *,
        piece: Mapping[str, Any],
    ) -> AgentResult:
        pre = _evaluate_publish_preconditions(piece)
        if pre.missing:
            missing_phrase = _format_missing_phrase(pre.missing)
            verb = "is" if len(pre.missing) == 1 else "are"
            reply_native, reply_en, needs = await _compose_reply(
                ctx,
                instruction=(
                    f"Tell the artisan honestly that '{pre.title or 'this piece'}' cannot be "
                    f"published yet because {missing_phrase} {verb} missing, and ask them to "
                    "complete what is missing."
                ),
                fallback_en=f"Cannot publish yet because {missing_phrase} {verb} missing.",
            )
            return AgentResult(
                reply_native=reply_native,
                reply_en=reply_en,
                needs=needs,
                metadata={"missing": list(pre.missing)},
            )

        if ctx.llm is None:
            return AgentResult(
                reply_native=None,
                reply_en=(
                    "Language service is unavailable, so I cannot read out the publish "
                    "confirmation right now. No changes were made."
                ),
                needs="type_instead",
            )

        spoken_summary = ""
        for _attempt in range(2):
            try:
                summary_raw = await ctx.llm.complete_text(
                    system=BAZAAR_REPLY_SYSTEM_PROMPT,
                    user=BAZAAR_REPLY_USER_TEMPLATE.format(
                        locale=ctx.locale,
                        instruction=(
                            f"Ask the artisan to confirm publishing '{pre.title}' at "
                            f"{pre.price_str} rupees with a signed provenance card. "
                            "State the title and the price in digits and ask yes or no."
                        ),
                    ),
                    temperature=0.2,
                    max_tokens=200,
                )
            except Exception:
                break
            if states_amounts(summary_raw, (pre.price_str,), numbers_in(pre.title)):
                spoken_summary = summary_raw.strip()
                break
        if not spoken_summary:
            return AgentResult(
                reply_native=None,
                reply_en=(
                    "I could not read the publish confirmation out correctly. "
                    "No changes were made."
                ),
                needs="type_instead",
            )

        payload: dict[str, Any] = {
            "piece_id": str(pre.piece_id),
            "title": pre.title,
            "price_inr": pre.price_str,
            "claims": [
                {
                    "attribute": claim.attribute,
                    "value": claim.value,
                    "evidence": list(claim.evidence),
                }
                for claim in pre.claims
            ],
            "photo_sha256": list(pre.photo_sha256),
        }
        draft = ProposalDraft(
            kind="publish",
            piece_id=pre.piece_id,
            payload=payload,
            spoken_summary=spoken_summary,
        )
        reply_en = (
            spoken_summary
            if ctx.locale.lower().startswith("en")
            else (
                f"Publish '{pre.title}' at {pre.price_str} INR with verified provenance? "
                "Say yes to confirm or no to cancel."
            )
        )
        return AgentResult(
            reply_native=spoken_summary,
            reply_en=reply_en,
            proposal=draft,
        )

    async def execute_proposal(
        self,
        ctx: Ctx,
        proposal: Mapping[str, Any],
    ) -> AgentResult:
        """Execute an approved publish proposal, update stage to PUBLISHED, and sign provenance."""
        artisan_id = _artisan_id(ctx.artisan)
        if proposal.get("kind") != "publish":
            raise PermissionError("Bazaar only executes publish proposals")

        payload = proposal.get("payload")
        if not isinstance(payload, Mapping):
            raise PermissionError("Publish proposal payload must be a mapping")

        try:
            proposal_id = UUID(str(proposal["id"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise PermissionError("Publish proposal missing valid id") from exc

        latest_approval, latest_row = _extract_latest_approval(ctx.conn, artisan_id, proposal_id)
        if not can_execute(
            DomainProposal(
                status=str(proposal.get("status") or ""),
                payload_hash=str(proposal.get("payload_hash") or ""),
            ),
            latest_approval,
            payload,
        ):
            raise PermissionError("Publish proposal failed approval gate verification")

        required_keys = {"piece_id", "title", "price_inr", "claims", "photo_sha256"}
        if not required_keys.issubset(payload.keys()):
            raise PermissionError("Publish proposal payload is missing required fields")

        try:
            payload_piece_id = UUID(str(payload["piece_id"]))
        except (ValueError, TypeError) as exc:
            raise PermissionError("Publish proposal payload has invalid piece_id") from exc

        prop_piece_raw = proposal.get("piece_id")
        if prop_piece_raw is not None:
            try:
                if UUID(str(prop_piece_raw)) != payload_piece_id:
                    raise PermissionError("Publish proposal piece_id does not match payload")
            except (ValueError, TypeError) as exc:
                raise PermissionError("Publish proposal has invalid piece_id") from exc

        piece = pieces.get(ctx.conn, artisan_id, payload_piece_id)
        if piece is None:
            raise PermissionError("Piece not found for publish proposal")
        if str(piece.get("stage") or "") != "APPROVED":
            raise PermissionError("Piece must be in APPROVED stage to publish")

        pre = _evaluate_publish_preconditions(piece)
        if pre.missing or pre.below_floor or pre.price_inr is None:
            raise PermissionError(
                "Piece failed publish preconditions: "
                + ", ".join(pre.missing or ("invalid_piece",))
            )

        payload_title = str(payload.get("title") or "").strip()
        payload_price_dec = _parse_decimal(payload.get("price_inr"), allow_zero=False)
        payload_claims, payload_malformed = _parse_claims(payload.get("claims"))
        payload_hashes = _parse_payload_photo_hashes(payload.get("photo_sha256"))

        if (
            payload_title != pre.title
            or payload_price_dec is None
            or payload_price_dec != pre.price_inr
            or _format_inr(payload_price_dec) != pre.price_str
            or payload_malformed
            or not truth_lock.check(payload_claims).passed
            or sorted(payload_claims, key=_claim_sort_key)
            != sorted(pre.claims, key=_claim_sort_key)
            or payload_hashes is None
            or payload_hashes != pre.photo_sha256
        ):
            raise PermissionError("Piece state no longer matches the approved publish payload")

        approved_raw = proposal.get("decided_at") or (
            latest_row.get("created_at") if latest_row is not None else None
        )
        if approved_raw is not None:
            approved_at = parse_utc_datetime(approved_raw)
        elif ctx.clock is not None:
            approved_at = parse_utc_datetime(ctx.clock())
        else:
            approved_at = datetime.now(UTC)

        # Load and validate the Ed25519 private key before mutating piece stage.
        signing_key = self._pehchaan.load_key()

        with _tx(ctx.conn):
            published_piece = pieces.set_stage_from_approved_proposal(
                ctx.conn,
                artisan_id,
                payload_piece_id,
                proposal_id,
                "PUBLISHED",
            )
            try:
                prov_bundle = self._pehchaan.issue_provenance(
                    ctx.conn,
                    artisan_id=artisan_id,
                    piece_id=payload_piece_id,
                    title=pre.title,
                    claims=pre.claims,
                    photo_sha256=pre.photo_sha256,
                    approved_at=approved_at,
                    private_key=signing_key,
                )
            except ValueError as exc:
                raise PermissionError(f"Provenance record failed verification: {exc}") from exc

        ondc_item = build_ondc_catalog_item(
            published_piece,
            ctx.artisan,
            provenance_key_id=prov_bundle.key_id,
        )
        fallback_en = (
            f"Published '{pre.title}' at {pre.price_str} INR with verified provenance."
        )
        reply_native, reply_en, _ = await _compose_reply(
            ctx,
            instruction=(
                f"Tell the artisan warmly that '{pre.title}' is now published at "
                f"{pre.price_str} rupees with a signed provenance story card."
            ),
            fallback_en=fallback_en,
        )
        return AgentResult(
            reply_native=reply_native,
            reply_en=reply_en,
            piece_updates={},
            metadata={
                "provenance": {
                    "record": prov_bundle.record,
                    "signature": prov_bundle.signature,
                    "key_id": prov_bundle.key_id,
                },
                "qr_payload": prov_bundle.qr_payload,
                "ondc_catalog_item": ondc_item,
            },
        )


def register(
    registry: AgentRegistry,
    *,
    storage: Storage | None = None,
    settings: Any = None,
    pehchaan: PehchaanAgent | None = None,
) -> None:
    """Register Bazaar for Intent.LISTING and proposal kind 'publish'."""
    pehchaan_agent = (
        pehchaan if pehchaan is not None else PehchaanAgent(settings=settings, storage=storage)
    )
    bazaar_agent = BazaarAgent(
        settings=settings,
        storage=storage,
        pehchaan=pehchaan_agent,
    )
    registry.register(Intent.LISTING, bazaar_agent, proposal_kinds=("publish",))
