from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import BaseModel

from app.agents.base import AgentResult, Ctx, Intent, ProposalDraft
from app.agents.prompts.mol import (
    MOL_EXTRACT_SYSTEM_PROMPT,
    MOL_EXTRACT_USER_TEMPLATE,
    MOL_REPLY_SYSTEM_PROMPT,
    MOL_REPLY_USER_TEMPLATE,
)
from app.agents.registry import AgentRegistry
from app.agents.spoken import parse_spoken_numbers, states_amounts
from app.db.repos import approvals, artisans, comparables, pieces, proposals
from app.domain import pricing
from app.domain.approval import Approval as DomainApproval
from app.domain.approval import Decision, can_execute
from app.domain.approval import Proposal as DomainProposal

if TYPE_CHECKING:
    from app.config import Settings
    from app.services.llm import LLM
    from app.services.storage import Storage

COST_INPUT_FIELDS: tuple[str, ...] = (
    "materials_inr",
    "finishing_inr",
    "loom_hours",
    "overhead_inr",
)
_PRE_PRICED_STAGES: frozenset[str] = frozenset({"PHOTOS_OK", "STORY_OK", "LISTING_OK"})
_ALLOWED_PRICE_STAGES: frozenset[str] = _PRE_PRICED_STAGES | {"PRICED"}

_MISSING_FIELD_PROMPTS: dict[str, tuple[str, str]] = {
    "materials_inr": (
        "Ask the artisan in one short sentence how much raw materials cost in rupees "
        "for this piece.",
        "How much did the raw materials cost in rupees for this piece?",
    ),
    "finishing_inr": (
        "Ask the artisan in one short sentence how much dyeing or finishing cost in rupees "
        "(or if there was none).",
        "How much did dyeing or finishing cost in rupees for this piece?",
    ),
    "loom_hours": (
        "Ask the artisan in one short sentence how many crafting or loom hours this piece took.",
        "How many crafting hours did this piece take?",
    ),
    "overhead_inr": (
        "Ask the artisan in one short sentence how much other overhead cost in rupees "
        "(or if there was none).",
        "How much were the overhead costs in rupees for this piece?",
    ),
    "wage_rate_inr_hr": (
        "Tell the artisan no hourly wage rate is set yet and ask for their hourly wage rate "
        "in rupees.",
        "Your hourly wage rate is not set yet. How many rupees per hour should we count "
        "for your labor?",
    ),
}


class ExtractedPricing(BaseModel):
    """Structured string-only pricing inputs extracted by the LLM."""

    materials_inr: str | None = None
    finishing_inr: str | None = None
    loom_hours: str | None = None
    overhead_inr: str | None = None
    wage_rate_inr_hr: str | None = None
    desired_price_inr: str | None = None


def _field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _clean_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _artisan_id(artisan: Any) -> UUID:
    raw = _field(artisan, "id")
    if raw is None:
        raise ValueError("Artisan object missing id")
    return raw if isinstance(raw, UUID) else UUID(str(raw))


def _format_decimal(value: Decimal) -> str:
    if not value.is_finite():
        raise ValueError(f"Decimal value must be finite, got {value!r}")
    if value == 0:
        return "0"
    rendered = format(value, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered


def _parse_non_negative_decimal(raw: Any, field_name: str) -> Decimal:
    if isinstance(raw, bool | float):
        raise ValueError(f"{field_name} must not be bool or float")
    if isinstance(raw, Decimal):
        dec = raw
    elif isinstance(raw, int | str):
        text = str(raw).strip()
        if not text:
            raise ValueError(f"{field_name} must not be blank")
        try:
            dec = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(f"{field_name} is not a valid decimal") from exc
    else:
        raise ValueError(f"{field_name} has unsupported type {type(raw).__name__}")
    if not dec.is_finite() or dec < 0:
        raise ValueError(f"{field_name} must be finite and >= 0")
    return dec


def _is_negative_decimal_text(raw: str) -> bool:
    try:
        dec = Decimal(raw.strip())
    except InvalidOperation:
        return False
    return dec.is_finite() and dec < 0


def _load_existing_cost_inputs(piece: Mapping[str, Any]) -> dict[str, Decimal]:
    raw_inputs = piece.get("cost_inputs")
    if not isinstance(raw_inputs, Mapping):
        return {}
    parsed: dict[str, Decimal] = {}
    for key in COST_INPUT_FIELDS:
        if key not in raw_inputs or raw_inputs[key] is None:
            continue
        try:
            parsed[key] = _parse_non_negative_decimal(raw_inputs[key], key)
        except ValueError:
            continue
    return parsed


def _read_artisan_wage_rate(artisan: Any) -> Decimal | None:
    raw_wage = _field(artisan, "wage_rate_inr_hr")
    if raw_wage is None:
        return None
    try:
        wage = _parse_non_negative_decimal(raw_wage, "wage_rate_inr_hr")
    except ValueError:
        return None
    return wage if wage > 0 else None


def _query_comparables_band(
    conn: Any,
    artisan: Any,
    piece: Mapping[str, Any],
) -> pricing.Band | None:
    attrs = piece.get("attributes")
    attrs_map = attrs if isinstance(attrs, Mapping) else {}
    craft = _clean_str(attrs_map.get("craft")) or _clean_str(_field(artisan, "craft"))
    if craft is None:
        return None
    material = _clean_str(attrs_map.get("material")) or _clean_str(attrs_map.get("fabric"))
    size = _clean_str(attrs_map.get("size"))

    rows = comparables.list_filtered(
        conn,
        craft=craft,
        material=material,
        size=size,
        include_fixtures=False,
    )
    if not rows and size is not None:
        rows = comparables.list_filtered(
            conn,
            craft=craft,
            material=material,
            size=None,
            include_fixtures=False,
        )
    if not rows:
        return None

    prices = [
        _parse_non_negative_decimal(row["price_inr"], "comparable.price_inr")
        for row in rows
        if row.get("price_inr") is not None
    ]
    return pricing.market_band(prices)


def _serialize_band(band: pricing.Band | None) -> dict[str, Any] | None:
    if band is None:
        return None
    return {
        "min": _format_decimal(band.min),
        "median": _format_decimal(band.median),
        "p90": _format_decimal(band.p90),
        "n": band.n,
    }


def _validate_band_payload(raw_band: Any) -> dict[str, Any]:
    if raw_band is None:
        return {}
    if not isinstance(raw_band, Mapping):
        raise PermissionError("Proposal payload band must be a mapping or null")
    required = ("min", "median", "p90", "n")
    if not all(key in raw_band for key in required):
        raise PermissionError("Proposal payload band is missing required fields")
    b_min = _parse_band_decimal(raw_band["min"], "band.min")
    b_median = _parse_band_decimal(raw_band["median"], "band.median")
    b_p90 = _parse_band_decimal(raw_band["p90"], "band.p90")
    raw_n = raw_band["n"]
    if isinstance(raw_n, bool | float):
        raise PermissionError("band.n must be an integer")
    try:
        b_n = int(raw_n)
    except (TypeError, ValueError) as exc:
        raise PermissionError("band.n must be an integer") from exc
    if b_n < 1 or not (b_min <= b_median <= b_p90):
        raise PermissionError("Proposal payload band values are inconsistent")
    return {
        "min": _format_decimal(b_min),
        "median": _format_decimal(b_median),
        "p90": _format_decimal(b_p90),
        "n": b_n,
    }


def _parse_band_decimal(raw: Any, name: str) -> Decimal:
    try:
        return _parse_non_negative_decimal(raw, name)
    except ValueError as exc:
        raise PermissionError(f"Invalid {name} in proposal payload") from exc


async def _compose_native_reply(
    llm: LLM | None,
    *,
    locale: str,
    instruction: str,
) -> str | None:
    if llm is None:
        return None
    try:
        text = await llm.complete_text(
            system=MOL_REPLY_SYSTEM_PROMPT,
            user=MOL_REPLY_USER_TEMPLATE.format(locale=locale, instruction=instruction),
            temperature=0.3,
            max_tokens=200,
        )
    except Exception:
        return None
    cleaned = text.strip()
    return cleaned or None


def _llm_unavailable_result() -> AgentResult:
    return AgentResult(
        reply_native=None,
        reply_en="Pricing help is temporarily unavailable right now. No changes were made.",
        piece_updates={},
        proposal=None,
    )


def _stage_refusal_message(stage: str) -> tuple[str, str]:
    if stage == "DRAFT":
        return (
            "Tell the artisan politely that photos must be completed before pricing this piece.",
            "Please complete the photos step before pricing this piece.",
        )
    return (
        "Tell the artisan politely that this piece is already past the pricing stage, "
        "so no price change was made.",
        f"This piece is already in stage {stage}, so its price cannot be changed here.",
    )


def _build_proposal_text(
    *,
    price_str: str,
    floor_str: str,
    band: pricing.Band | None,
    band_below_floor: bool,
    custom_price: bool,
) -> tuple[str, str]:
    if band is None:
        band_inst = "State honestly that comparable market band data is unavailable."
        band_en = "Comparable market prices are unavailable."
    elif band_below_floor and not custom_price:
        band_inst = (
            f"Mention that comparable market prices ({_format_decimal(band.min)} to "
            f"{_format_decimal(band.p90)} rupees) are below the cost floor, so we will not "
            "price below cost."
        )
        band_en = (
            f"Comparable market prices ({_format_decimal(band.min)} to "
            f"{_format_decimal(band.p90)} rupees) are below your cost floor."
        )
    else:
        band_inst = (
            f"Mention that similar pieces sell for {_format_decimal(band.min)} to "
            f"{_format_decimal(band.p90)} rupees (median {_format_decimal(band.median)} rupees)."
        )
        band_en = (
            f"Similar pieces sell for {_format_decimal(band.min)} to "
            f"{_format_decimal(band.p90)} rupees."
        )

    if custom_price:
        instruction = (
            f"{band_inst} State the cost floor is {floor_str} rupees and the artisan's chosen "
            f"price is {price_str} rupees. Ask the artisan to confirm with yes or no."
        )
        reply_en = (
            f"{band_en} Your cost floor is {floor_str} rupees. "
            f"Do you confirm setting the price at {price_str} rupees?"
        )
    else:
        instruction = (
            f"{band_inst} State the cost floor is {floor_str} rupees and suggest a price of "
            f"{price_str} rupees. Ask the artisan to confirm with yes or no."
        )
        reply_en = (
            f"{band_en} Your cost floor is {floor_str} rupees. "
            f"I suggest {price_str} rupees. Confirm?"
        )
    return instruction, reply_en


class MolAgent:
    """Pricing specialist agent (cost floor, comparable band, price proposal & execution)."""

    name = "mol"

    async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
        _ = intent
        artisan_id = _artisan_id(ctx.artisan)
        locale = _clean_str(ctx.locale) or _clean_str(_field(ctx.artisan, "locale")) or "en-IN"

        if ctx.piece is None:
            inst = "Tell the artisan politely to open or select a piece before setting a price."
            fallback = "Please select or create a piece first before pricing."
            native = await _compose_native_reply(ctx.llm, locale=locale, instruction=inst)
            if ctx.llm is None or native is None:
                return _llm_unavailable_result()
            return AgentResult(
                reply_native=native,
                reply_en=native if locale.lower().startswith("en") else fallback,
            )

        piece_id = UUID(str(ctx.piece["id"]))
        piece_artisan_raw = ctx.piece.get("artisan_id")
        if piece_artisan_raw is not None and UUID(str(piece_artisan_raw)) != artisan_id:
            raise PermissionError("Piece does not belong to artisan")

        stage = str(ctx.piece.get("stage") or "")
        if stage not in _ALLOWED_PRICE_STAGES:
            inst, fallback = _stage_refusal_message(stage)
            native = await _compose_native_reply(ctx.llm, locale=locale, instruction=inst)
            if ctx.llm is None or native is None:
                return _llm_unavailable_result()
            return AgentResult(
                reply_native=native,
                reply_en=native if locale.lower().startswith("en") else fallback,
            )

        if ctx.llm is None:
            return _llm_unavailable_result()

        cost_values = _load_existing_cost_inputs(ctx.piece)
        raw_existing_cost = (
            dict(ctx.piece["cost_inputs"])
            if isinstance(ctx.piece.get("cost_inputs"), Mapping)
            else {}
        )
        wage_rate = _read_artisan_wage_rate(ctx.artisan)

        missing_before = [f for f in COST_INPUT_FIELDS if f not in cost_values]
        if missing_before:
            expected_field = missing_before[0]
        elif wage_rate is None:
            expected_field = "wage_rate_inr_hr"
        else:
            expected_field = "desired_price_inr"

        cleaned_utterance = utterance.strip()
        if cleaned_utterance:
            spoken_nums = parse_spoken_numbers(cleaned_utterance)
            utterance_for_llm = (
                f"{cleaned_utterance} [parsed_spoken_numbers: {spoken_nums}]"
                if spoken_nums
                else cleaned_utterance
            )
            known_cost_str = {k: _format_decimal(v) for k, v in cost_values.items()}
            known_wage_str = _format_decimal(wage_rate) if wage_rate is not None else "missing"
            try:
                raw_extracted = await ctx.llm.complete_json(
                    system=MOL_EXTRACT_SYSTEM_PROMPT,
                    user=MOL_EXTRACT_USER_TEMPLATE.format(
                        locale=locale,
                        known_cost_inputs=known_cost_str,
                        known_wage_rate=known_wage_str,
                        expected_field=expected_field,
                        utterance=utterance_for_llm,
                    ),
                    schema=ExtractedPricing,
                    temperature=0.0,
                    max_tokens=300,
                )
                extracted = (
                    raw_extracted
                    if isinstance(raw_extracted, ExtractedPricing)
                    else ExtractedPricing.model_validate(raw_extracted)
                )
            except Exception:
                return _llm_unavailable_result()
        else:
            extracted = ExtractedPricing()

        invalid_fields: list[str] = []
        for field_name in COST_INPUT_FIELDS:
            raw_val = getattr(extracted, field_name)
            if raw_val is None or not raw_val.strip():
                continue
            try:
                cost_values[field_name] = _parse_non_negative_decimal(raw_val, field_name)
            except ValueError:
                invalid_fields.append(field_name)

        new_wage_rate: Decimal | None = None
        if extracted.wage_rate_inr_hr is not None and extracted.wage_rate_inr_hr.strip():
            try:
                parsed_wage = _parse_non_negative_decimal(
                    extracted.wage_rate_inr_hr,
                    "wage_rate_inr_hr",
                )
                if parsed_wage <= 0:
                    invalid_fields.append("wage_rate_inr_hr")
                else:
                    new_wage_rate = parsed_wage
                    wage_rate = parsed_wage
            except ValueError:
                invalid_fields.append("wage_rate_inr_hr")

        desired_price: Decimal | None = None
        desired_price_negative = False
        if extracted.desired_price_inr is not None and extracted.desired_price_inr.strip():
            try:
                desired_price = _parse_non_negative_decimal(
                    extracted.desired_price_inr,
                    "desired_price_inr",
                )
            except ValueError:
                if _is_negative_decimal_text(extracted.desired_price_inr):
                    desired_price_negative = True
                else:
                    invalid_fields.append("desired_price_inr")

        updated_cost_inputs = {
            k: _format_decimal(cost_values[k])
            for k in COST_INPUT_FIELDS
            if k in cost_values
        }
        piece_updates = (
            {"cost_inputs": updated_cost_inputs}
            if updated_cost_inputs != raw_existing_cost
            else {}
        )

        if invalid_fields:
            bad_field = invalid_fields[0]
            if bad_field == "wage_rate_inr_hr":
                inst = (
                    "Tell the artisan politely that the hourly wage rate must be a positive "
                    "number in rupees, and ask for it again."
                )
                fallback = "Please share a positive hourly wage rate in rupees."
            else:
                inst = (
                    f"Tell the artisan politely that the number for {bad_field} must be zero "
                    "or a positive number, and ask for that value again."
                )
                fallback = f"Please share a valid non-negative number for {bad_field}."
            native = await _compose_native_reply(ctx.llm, locale=locale, instruction=inst)
            if native is None:
                return _llm_unavailable_result()
            if new_wage_rate is not None:
                artisans.update_profile(ctx.conn, artisan_id, wage_rate_inr_hr=new_wage_rate)
            return AgentResult(
                reply_native=native,
                reply_en=native if locale.lower().startswith("en") else fallback,
                piece_updates=piece_updates,
            )

        missing_after = [f for f in COST_INPUT_FIELDS if f not in cost_values]
        if missing_after:
            next_field = missing_after[0]
            ask_inst, ask_fallback = _MISSING_FIELD_PROMPTS[next_field]
            if desired_price is not None or desired_price_negative:
                ask_inst = (
                    "Tell the artisan briefly that we must first finish checking all costs "
                    "so we do not price below cost. " + ask_inst
                )
                ask_fallback = (
                    "First we need all costs to find your cost floor. " + ask_fallback
                )
            native = await _compose_native_reply(ctx.llm, locale=locale, instruction=ask_inst)
            if native is None:
                return _llm_unavailable_result()
            if new_wage_rate is not None:
                artisans.update_profile(ctx.conn, artisan_id, wage_rate_inr_hr=new_wage_rate)
            return AgentResult(
                reply_native=native,
                reply_en=native if locale.lower().startswith("en") else ask_fallback,
                piece_updates=piece_updates,
            )

        if wage_rate is None:
            ask_inst, ask_fallback = _MISSING_FIELD_PROMPTS["wage_rate_inr_hr"]
            if desired_price is not None or desired_price_negative:
                ask_inst = (
                    "Tell the artisan briefly that we need their hourly wage rate before "
                    "checking the cost floor and setting a price. " + ask_inst
                )
                ask_fallback = (
                    "We need your hourly wage rate before checking the cost floor. "
                    + ask_fallback
                )
            native = await _compose_native_reply(ctx.llm, locale=locale, instruction=ask_inst)
            if native is None:
                return _llm_unavailable_result()
            return AgentResult(
                reply_native=native,
                reply_en=native if locale.lower().startswith("en") else ask_fallback,
                piece_updates=piece_updates,
            )

        inputs = pricing.CostInputs(
            materials_inr=cost_values["materials_inr"],
            finishing_inr=cost_values["finishing_inr"],
            loom_hours=cost_values["loom_hours"],
            overhead_inr=cost_values["overhead_inr"],
        )
        floor = pricing.cost_floor(inputs, wage_rate)
        band = _query_comparables_band(ctx.conn, ctx.artisan, ctx.piece)
        suggestion = pricing.suggest_price(floor, band)
        floor_str = _format_decimal(floor)

        if desired_price_negative or (
            desired_price is not None
            and not pricing.is_above_floor(desired_price, floor, bulk=False)
        ):
            requested_str = (
                extracted.desired_price_inr.strip()
                if desired_price_negative and extracted.desired_price_inr
                else _format_decimal(desired_price)  # type: ignore[arg-type]
            )
            suggested_str = _format_decimal(suggestion.price)
            inst = (
                f"Refuse politely because {requested_str} rupees is below the cost floor of "
                f"{floor_str} rupees. Explain we never price below the cost floor of {floor_str} "
                f"rupees, and ask them to pick at least {floor_str} rupees "
                f"(suggested {suggested_str} rupees)."
            )
            fallback = (
                f"I cannot set the price at {requested_str} rupees because your cost floor is "
                f"{floor_str} rupees. Please choose at least {floor_str} rupees "
                f"(I suggest {suggested_str} rupees)."
            )
            native = await _compose_native_reply(ctx.llm, locale=locale, instruction=inst)
            if native is None:
                return _llm_unavailable_result()
            if new_wage_rate is not None:
                artisans.update_profile(ctx.conn, artisan_id, wage_rate_inr_hr=new_wage_rate)
            return AgentResult(
                reply_native=native,
                reply_en=native if locale.lower().startswith("en") else fallback,
                piece_updates=piece_updates,
                proposal=None,
                metadata={
                    "blocked": "below_floor",
                    "requested_price_inr": requested_str,
                    "cost_floor_inr": floor_str,
                },
            )

        has_story = _clean_str(ctx.piece.get("story_native")) or _clean_str(
            ctx.piece.get("story_en")
        )
        if not has_story:
            ask_inst = (
                "Tell the artisan the costs are noted, and ask them to tell the story of this "
                "piece before a price is set."
            )
            native = await _compose_native_reply(ctx.llm, locale=locale, instruction=ask_inst)
            if native is None:
                return _llm_unavailable_result()
            if new_wage_rate is not None:
                artisans.update_profile(ctx.conn, artisan_id, wage_rate_inr_hr=new_wage_rate)
            fallback = "I have noted the costs. Tell me the story, then we set a price."
            return AgentResult(
                reply_native=native,
                reply_en=native if locale.lower().startswith("en") else fallback,
                piece_updates=piece_updates,
                metadata={"blocked": "story_missing"},
            )

        custom_price = desired_price is not None
        chosen_price = desired_price if desired_price is not None else suggestion.price
        if not pricing.is_above_floor(chosen_price, floor, bulk=False):
            raise PermissionError("Computed price fell below cost floor")

        price_str = _format_decimal(chosen_price)
        wage_str = _format_decimal(wage_rate)
        band_payload = _serialize_band(band)
        inst, fallback_en = _build_proposal_text(
            price_str=price_str,
            floor_str=floor_str,
            band=band,
            band_below_floor=suggestion.band_below_floor,
            custom_price=custom_price,
        )
        band_amounts = () if band is None else (band.min, band.median, band.p90)
        spoken_summary = None
        for _attempt in range(2):
            candidate = await _compose_native_reply(ctx.llm, locale=locale, instruction=inst)
            if candidate is None:
                return _llm_unavailable_result()
            if states_amounts(candidate, (price_str, floor_str), band_amounts):
                spoken_summary = candidate
                break
        if spoken_summary is None:
            return AgentResult(
                reply_native=None,
                reply_en="I could not read the price out correctly, so nothing was changed.",
                needs="type_instead",
                metadata={"blocked": "summary_mismatch"},
            )

        payload: dict[str, Any] = {
            "piece_id": str(piece_id),
            "price_inr": price_str,
            "cost_floor_inr": floor_str,
            "wage_rate_inr_hr": wage_str,
            "cost_inputs": updated_cost_inputs,
            "band": band_payload,
        }
        draft = ProposalDraft(
            kind="price",
            piece_id=piece_id,
            payload=payload,
            spoken_summary=spoken_summary,
        )

        if new_wage_rate is not None:
            artisans.update_profile(ctx.conn, artisan_id, wage_rate_inr_hr=new_wage_rate)
        if stage in _PRE_PRICED_STAGES:
            pieces.set_stage_unapproved(ctx.conn, artisan_id, piece_id, "PRICED")

        return AgentResult(
            reply_native=spoken_summary,
            reply_en=spoken_summary if locale.lower().startswith("en") else fallback_en,
            piece_updates=piece_updates,
            proposal=draft,
        )

    async def execute_proposal(
        self,
        ctx: Ctx,
        proposal: Mapping[str, Any],
    ) -> AgentResult:
        artisan_id = _artisan_id(ctx.artisan)
        prop_artisan_raw = proposal.get("artisan_id")
        if prop_artisan_raw is not None and UUID(str(prop_artisan_raw)) != artisan_id:
            raise PermissionError("Proposal artisan_id does not match context artisan")
        if proposal.get("kind") != "price":
            raise PermissionError(f"MolAgent cannot execute proposal kind {proposal.get('kind')!r}")

        payload = proposal.get("payload")
        if not isinstance(payload, Mapping):
            raise PermissionError("Proposal payload must be a mapping")

        try:
            proposal_id = UUID(str(proposal["id"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise PermissionError("Proposal missing valid id") from exc

        approval_rows = approvals.list_for_proposal(ctx.conn, artisan_id, proposal_id)
        latest_approval = (
            DomainApproval(
                decision=Decision(str(approval_rows[-1]["decision"])),
                payload_hash=str(approval_rows[-1]["payload_hash"]),
            )
            if approval_rows
            else None
        )
        if not can_execute(
            DomainProposal(
                status=str(proposal.get("status") or ""),
                payload_hash=str(proposal.get("payload_hash") or ""),
            ),
            latest_approval,
            payload,
        ):
            raise PermissionError("Proposal failed approval gate verification")

        try:
            payload_piece_id = UUID(str(payload["piece_id"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise PermissionError("Proposal payload missing valid piece_id") from exc

        prop_piece_raw = proposal.get("piece_id")
        if prop_piece_raw is None or UUID(str(prop_piece_raw)) != payload_piece_id:
            raise PermissionError("Proposal piece_id does not match payload piece_id")

        if ctx.piece is not None:
            if UUID(str(ctx.piece["id"])) != payload_piece_id:
                raise PermissionError("Context piece does not match proposal piece_id")
            if (
                ctx.piece.get("artisan_id") is not None
                and UUID(str(ctx.piece["artisan_id"])) != artisan_id
            ):
                raise PermissionError("Context piece artisan_id does not match artisan")

        piece_row = pieces.get(ctx.conn, artisan_id, payload_piece_id)
        if piece_row is None:
            raise PermissionError("Proposal piece not found for artisan")

        db_proposal = proposals.get(ctx.conn, artisan_id, proposal_id)
        db_piece_raw = db_proposal.get("piece_id") if db_proposal is not None else None
        if (
            db_proposal is None
            or db_proposal.get("status") != "approved"
            or db_proposal.get("kind") != "price"
            or db_piece_raw is None
            or UUID(str(db_piece_raw)) != payload_piece_id
            or str(db_proposal.get("payload_hash") or "") != str(proposal.get("payload_hash") or "")
        ):
            raise PermissionError(
                "Proposal record in database does not match approved price proposal"
            )

        current_stage = str(piece_row.get("stage") or "")
        if current_stage not in _ALLOWED_PRICE_STAGES:
            raise PermissionError(
                f"Cannot execute price proposal when piece is in stage {current_stage!r}"
            )

        raw_cost_inputs = payload.get("cost_inputs")
        if not isinstance(raw_cost_inputs, Mapping) or set(raw_cost_inputs.keys()) != set(
            COST_INPUT_FIELDS
        ):
            raise PermissionError("Proposal payload cost_inputs is invalid")

        parsed_inputs: dict[str, Decimal] = {}
        try:
            for key in COST_INPUT_FIELDS:
                parsed_inputs[key] = _parse_non_negative_decimal(raw_cost_inputs[key], key)
            wage_rate = _parse_non_negative_decimal(
                payload.get("wage_rate_inr_hr"),
                "wage_rate_inr_hr",
            )
            stored_floor = _parse_non_negative_decimal(
                payload.get("cost_floor_inr"),
                "cost_floor_inr",
            )
            stored_price = _parse_non_negative_decimal(
                payload.get("price_inr"),
                "price_inr",
            )
        except ValueError as exc:
            raise PermissionError(f"Invalid numeric value in proposal payload: {exc}") from exc

        cost_inputs_obj = pricing.CostInputs(
            materials_inr=parsed_inputs["materials_inr"],
            finishing_inr=parsed_inputs["finishing_inr"],
            loom_hours=parsed_inputs["loom_hours"],
            overhead_inr=parsed_inputs["overhead_inr"],
        )
        recomputed_floor = pricing.cost_floor(cost_inputs_obj, wage_rate)
        if stored_floor != recomputed_floor:
            raise PermissionError("Stored cost_floor_inr does not match recomputed floor")
        if not pricing.is_above_floor(stored_price, recomputed_floor, bulk=False):
            raise PermissionError("Approved price cannot be below recomputed cost floor")

        market_band_to_write = _validate_band_payload(payload.get("band"))
        cost_inputs_to_write = {
            key: _format_decimal(parsed_inputs[key]) for key in COST_INPUT_FIELDS
        }

        pieces.update_fields(
            ctx.conn,
            artisan_id,
            payload_piece_id,
            cost_inputs=cost_inputs_to_write,
            cost_floor_inr=recomputed_floor,
            market_band=market_band_to_write,
            price_inr=stored_price,
        )
        pieces.set_stage_from_approved_proposal(
            ctx.conn,
            artisan_id,
            payload_piece_id,
            proposal_id,
            "APPROVED",
        )

        price_str = _format_decimal(stored_price)
        floor_str = _format_decimal(recomputed_floor)
        locale = _clean_str(ctx.locale) or _clean_str(_field(ctx.artisan, "locale")) or "en-IN"
        reply_en = (
            f"Approved price set to {price_str} rupees (cost floor {floor_str} rupees)."
        )
        reply_native = await _compose_native_reply(
            ctx.llm,
            locale=locale,
            instruction=(
                f"Confirm briefly that the price of {price_str} rupees (cost floor "
                f"{floor_str} rupees) is saved and approved."
            ),
        )
        if reply_native is None and locale.lower().startswith("en"):
            reply_native = reply_en

        is_en = bool(reply_native and locale.lower().startswith("en"))
        return AgentResult(
            reply_native=reply_native,
            reply_en=reply_native if is_en and reply_native is not None else reply_en,
        )


def register(
    registry: AgentRegistry,
    *,
    storage: Storage | None = None,
    settings: Settings | None = None,
) -> None:
    """Register the Mol pricing agent for Intent.PRICE and 'price' proposals."""
    _ = (storage, settings)
    registry.register(Intent.PRICE, MolAgent(), proposal_kinds=("price",))
