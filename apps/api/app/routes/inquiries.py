from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, field_validator

from app.agents.base import ProposalView, sanitize_json_value
from app.db.repos import approvals, artisans, inquiries, orders, pieces, proposals
from app.deps import (
    ArtisanDep,
    ConnDep,
    ConnFactoryDep,
    RedisDep,
    SettingsDep,
    api_error,
    check_rate_limit,
    decimal_str,
    format_timestamp,
    paginate_rows,
    read_idempotent_json,
    resolve_client_ip,
    tx_context,
    write_idempotent_json,
)
from app.domain.approval import Approval as DomainApproval
from app.domain.approval import Decision, can_execute, payload_hash
from app.domain.approval import Proposal as DomainProposal
from app.domain.capacity import counter_offer as compute_counter_offer
from app.domain.capacity import days_needed, free_capacity
from app.domain.pricing import is_above_floor, min_unit_price
from app.routes.story import _fetch_published_piece

router = APIRouter(prefix="/api/v1/inquiries", tags=["inquiries"])
public_router = APIRouter(prefix="/api/v1/public", tags=["public"])

_PUBLIC_INQUIRY_RATE_LIMIT = 5
_PUBLIC_INQUIRY_WINDOW_SECONDS = 600
_MAX_DECIMAL_MONEY = Decimal("9999999999.99")
_MAX_QTY = 100_000
_MAX_REQUESTED_DAYS = 3_650


def _validate_strict_positive_int(value: Any, *, name: str, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be a positive integer")
    if value < 1 or value > maximum:
        raise ValueError(f"{name} must be between 1 and {maximum}")
    return value


def _validate_non_empty_text(value: Any, *, name: str, max_length: int = 200) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{name} cannot be blank")
    if len(cleaned) > max_length:
        raise ValueError(f"{name} must be at most {max_length} characters")
    return cleaned


class PublicInquiryCreateRequest(BaseModel):
    """Strict request payload for POST /api/v1/public/inquiries."""

    model_config = ConfigDict(extra="forbid")

    piece_id: UUID
    buyer_name: str
    buyer_contact: str
    qty: int
    offered_unit_price_inr: Decimal
    requested_days: int

    @field_validator("buyer_name")
    @classmethod
    def validate_buyer_name(cls, value: str) -> str:
        return _validate_non_empty_text(value, name="buyer_name")

    @field_validator("buyer_contact")
    @classmethod
    def validate_buyer_contact(cls, value: str) -> str:
        return _validate_non_empty_text(value, name="buyer_contact")

    @field_validator("qty", mode="before")
    @classmethod
    def validate_qty(cls, value: Any) -> int:
        return _validate_strict_positive_int(value, name="qty", maximum=_MAX_QTY)

    @field_validator("requested_days", mode="before")
    @classmethod
    def validate_requested_days(cls, value: Any) -> int:
        return _validate_strict_positive_int(
            value, name="requested_days", maximum=_MAX_REQUESTED_DAYS
        )

    @field_validator("offered_unit_price_inr", mode="before")
    @classmethod
    def validate_offered_price(cls, value: Any) -> Decimal:
        if value is None or isinstance(value, bool | float):
            raise ValueError("offered_unit_price_inr must be a decimal string or integer")
        try:
            dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("offered_unit_price_inr must be a valid decimal") from exc
        if not dec.is_finite() or dec < 0 or dec > _MAX_DECIMAL_MONEY:
            raise ValueError("offered_unit_price_inr must be finite and >= 0")
        return dec


class PublicInquiryCreateResponse(BaseModel):
    """Response payload for POST /api/v1/public/inquiries."""

    id: str
    piece_id: str
    status: str
    created_at: str


class InquiryOut(BaseModel):
    """Artisan-scoped bulk inquiry payload matching web InquirySchema."""

    id: str
    piece_id: str
    buyer: str
    qty: int
    offered_price_inr: str
    requested_days: int
    capacity_audit: dict[str, Any]
    counter_offer: dict[str, Any] | None
    status: str
    created_at: str
    updated_at: str


class InquiryListResponse(BaseModel):
    """Paginated list of inquiries."""

    items: list[InquiryOut]
    next_cursor: str | None


def _serialize_inquiry(row: dict[str, Any]) -> InquiryOut:
    raw_audit = row.get("capacity_audit")
    raw_counter = row.get("counter_offer")
    return InquiryOut(
        id=str(row["id"]),
        piece_id=str(row["piece_id"]),
        buyer=str(row["buyer"]),
        qty=int(row["qty"]),
        offered_price_inr=decimal_str(row["offered_price_inr"]) or "0",
        requested_days=int(row["requested_days"]),
        capacity_audit=sanitize_json_value(dict(raw_audit or {})),
        counter_offer=(
            sanitize_json_value(dict(raw_counter)) if isinstance(raw_counter, dict) else None
        ),
        status=str(row["status"]),
        created_at=format_timestamp(row["created_at"]),
        updated_at=format_timestamp(row.get("updated_at") or row["created_at"]),
    )


def _compute_capacity_audit(
    conn: Any,
    artisan_id: UUID,
    piece: dict[str, Any],
    *,
    qty: int,
    offered_unit_price_inr: Decimal,
    requested_days: int,
) -> dict[str, Any]:
    artisan_row = artisans.get(conn, artisan_id)
    looms = max(1, int((artisan_row or {}).get("looms") or 1))
    days_per_piece = max(1, int((artisan_row or {}).get("days_per_piece_default") or 5))
    committed = len(orders.list_for_artisan(conn, artisan_id, status="ACCEPTED"))
    can_make_qty = free_capacity(looms, days_per_piece, requested_days, committed)
    needed_days = days_needed(qty, looms, days_per_piece, committed)

    audit: dict[str, Any] = {
        "looms": looms,
        "days_per_piece": days_per_piece,
        "committed_pieces": committed,
        "can_make_qty": can_make_qty,
        "needed_days": needed_days,
    }
    summary = (
        f"Can weave {can_make_qty} in {requested_days} days "
        f"(need {needed_days} days for {qty})."
    )
    raw_floor = piece.get("cost_floor_inr")
    if raw_floor is not None:
        floor = Decimal(str(raw_floor))
        bulk_floor = min_unit_price(floor, bulk=True)
        audit["cost_floor_inr"] = decimal_str(floor) or "0"
        audit["bulk_floor_inr"] = decimal_str(bulk_floor) or "0"
        audit["below_bulk_floor"] = not is_above_floor(
            offered_unit_price_inr, floor, bulk=True
        )
        summary = f"{summary} Bulk floor ₹{audit['bulk_floor_inr']}."
    audit["summary"] = summary
    return audit


@public_router.post(
    "/inquiries",
    status_code=status.HTTP_201_CREATED,
    response_model=PublicInquiryCreateResponse,
)
async def create_public_inquiry(
    request: Request,
    body: PublicInquiryCreateRequest,
    conn_factory: ConnFactoryDep,
    redis: RedisDep,
    settings: SettingsDep,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> PublicInquiryCreateResponse | JSONResponse:
    """Create a bulk inquiry for a published piece, rate-limited by client IP."""
    client_ip = resolve_client_ip(request, settings.trusted_proxies)
    await check_rate_limit(
        redis,
        f"rl:public:inquiry:{client_ip}",
        limit=_PUBLIC_INQUIRY_RATE_LIMIT,
        window_seconds=_PUBLIC_INQUIRY_WINDOW_SECONDS,
    )

    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    cache_key = f"idempotency:public_inquiry:{clean_key}" if clean_key else None
    req_hash = payload_hash(
        {
            "piece_id": str(body.piece_id),
            "buyer_name": body.buyer_name,
            "buyer_contact": body.buyer_contact,
            "qty": body.qty,
            "offered_unit_price_inr": decimal_str(body.offered_unit_price_inr) or "0",
            "requested_days": body.requested_days,
        }
    )
    if cache_key is not None:
        cached = await read_idempotent_json(redis, cache_key)
        if cached is not None:
            if cached.get("body_hash") != req_hash:
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    "Idempotency-Key reused with different request payload",
                )
            cached_resp = cached.get("response")
            if isinstance(cached_resp, dict):
                return JSONResponse(status_code=status.HTTP_201_CREATED, content=cached_resp)

    app_env = settings.app_env.strip().lower()
    with conn_factory() as conn:
        with tx_context(conn):
            piece = _fetch_published_piece(
                conn, body.piece_id, hide_fixtures=(app_env == "production")
            )
            if piece is None:
                raise api_error(
                    status.HTTP_404_NOT_FOUND,
                    "not_found",
                    "Published piece not found",
                )

            artisan_id = UUID(str(piece["artisan_id"]))
            audit = _compute_capacity_audit(
                conn,
                artisan_id,
                piece,
                qty=body.qty,
                offered_unit_price_inr=body.offered_unit_price_inr,
                requested_days=body.requested_days,
            )
            buyer = f"{body.buyer_name} ({body.buyer_contact})"
            row = inquiries.create(
                conn,
                artisan_id,
                piece_id=body.piece_id,
                buyer=buyer,
                qty=body.qty,
                offered_price_inr=body.offered_unit_price_inr,
                requested_days=body.requested_days,
                capacity_audit=audit,
            )

    response = PublicInquiryCreateResponse(
        id=str(row["id"]),
        piece_id=str(row["piece_id"]),
        status=str(row["status"]),
        created_at=format_timestamp(row["created_at"]),
    )
    if cache_key is not None:
        await write_idempotent_json(
            redis,
            cache_key,
            {"body_hash": req_hash, "response": response.model_dump(mode="json")},
        )
    return response


@router.get("", response_model=InquiryListResponse)
def list_inquiries(
    artisan: ArtisanDep,
    conn: ConnDep,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
) -> InquiryListResponse:
    """List bulk inquiries belonging to the authenticated artisan, newest first."""
    clean_status = status_filter.strip() if status_filter and status_filter.strip() else None
    try:
        rows = inquiries.list_for_artisan(conn, artisan.id, status=clean_status)
    except ValueError as exc:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            str(exc),
        ) from exc

    page_rows, next_cursor = paginate_rows(rows, limit=limit, cursor=cursor)
    return InquiryListResponse(
        items=[_serialize_inquiry(row) for row in page_rows],
        next_cursor=next_cursor,
    )


@router.get("/{inquiry_id}", response_model=InquiryOut)
def get_inquiry(
    inquiry_id: UUID,
    artisan: ArtisanDep,
    conn: ConnDep,
) -> InquiryOut:
    """Fetch a single inquiry owned by the authenticated artisan."""
    row = inquiries.get(conn, artisan.id, inquiry_id)
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Inquiry not found")
    return _serialize_inquiry(row)


@router.post("/{inquiry_id}/counter-offer", response_model=ProposalView)
def propose_inquiry_counter_offer(
    inquiry_id: UUID,
    artisan: ArtisanDep,
    conn_factory: ConnFactoryDep,
) -> ProposalView:
    """Build a floor- and capacity-checked counter-offer proposal awaiting HAAN approval."""
    with conn_factory() as conn:
        with tx_context(conn):
            row = inquiries.get(conn, artisan.id, inquiry_id)
            if row is None:
                raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Inquiry not found")
            if str(row["status"]) not in {"PENDING", "COUNTER_PROPOSED"}:
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    f"Cannot counter-offer inquiry in status {row['status']}",
                )

            piece_id = UUID(str(row["piece_id"]))
            piece = pieces.get(conn, artisan.id, piece_id)
            if piece is None:
                raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Piece not found")

            raw_floor = piece.get("cost_floor_inr")
            floor = Decimal(str(raw_floor)) if raw_floor is not None else Decimal("0")
            artisan_row = artisans.get(conn, artisan.id)
            looms = max(1, int((artisan_row or {}).get("looms") or 1))
            days_per_piece = max(1, int((artisan_row or {}).get("days_per_piece_default") or 5))
            committed = len(orders.list_for_artisan(conn, artisan.id, status="ACCEPTED"))

            offer = compute_counter_offer(
                qty=int(row["qty"]),
                offered_unit_price=Decimal(str(row["offered_price_inr"])),
                requested_days=int(row["requested_days"]),
                floor=floor,
                looms=looms,
                days_per_piece=days_per_piece,
                committed_pieces=committed,
            )

            existing = proposals.get_pending(conn, artisan.id)
            if existing is not None:
                existing_payload = existing.get("payload") or {}
                if (
                    existing.get("kind") == "counter_offer"
                    and str(existing_payload.get("inquiry_id") or "") == str(inquiry_id)
                ):
                    return ProposalView.from_row(existing)
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "proposal_pending",
                    "Another pending proposal already exists; decide it first",
                )

            payload: dict[str, Any] = {
                "inquiry_id": str(inquiry_id),
                "piece_id": str(piece_id),
                "qty": offer.qty,
                "unit_price_inr": decimal_str(offer.unit_price) or "0",
                "days": offer.days,
                "reasons": list(offer.reasons),
                "as_asked": offer.as_asked,
            }
            if raw_floor is not None:
                payload["bulk_floor_inr"] = decimal_str(min_unit_price(floor, bulk=True)) or "0"
            p_hash = payload_hash(payload)
            spoken_summary = (
                f"Bulk counter-offer: {offer.qty} pieces at ₹{payload['unit_price_inr']} each "
                f"in {offer.days} days. Send this reply, haan?"
            )
            prop = proposals.create_pending(
                conn,
                artisan.id,
                piece_id=piece_id,
                inquiry_id=inquiry_id,
                kind="counter_offer",
                payload=payload,
                payload_hash=p_hash,
                spoken_summary=spoken_summary,
            )
            return ProposalView.from_row(prop)


@router.post("/{inquiry_id}/send-counter-offer", response_model=InquiryOut)
def send_inquiry_counter_offer(
    inquiry_id: UUID,
    artisan: ArtisanDep,
    conn_factory: ConnFactoryDep,
) -> InquiryOut:
    """Persist and send an approved counter_offer proposal for the inquiry."""
    with conn_factory() as conn:
        with tx_context(conn):
            row = inquiries.get(conn, artisan.id, inquiry_id)
            if row is None:
                raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Inquiry not found")

            approved_prop = proposals.find_approved_counter_offer(conn, artisan.id, inquiry_id)
            if approved_prop is None:
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    "Sending a counter-offer requires an approved counter_offer proposal",
                )

            payload = approved_prop.get("payload") or {}
            app_rows = approvals.list_for_proposal(conn, artisan.id, UUID(str(approved_prop["id"])))
            matching_haan = next(
                (
                    app
                    for app in app_rows
                    if app.get("decision") == Decision.HAAN.value
                    and app.get("payload_hash") == approved_prop.get("payload_hash")
                ),
                None,
            )
            if matching_haan is None or not can_execute(
                DomainProposal(
                    status=str(approved_prop["status"]),
                    payload_hash=str(approved_prop["payload_hash"]),
                ),
                DomainApproval(
                    decision=Decision.HAAN,
                    payload_hash=str(matching_haan["payload_hash"]),
                ),
                payload,
            ):
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    "Counter-offer failed HAAN approval verification",
                )

            inquiries.set_counter_offer(conn, artisan.id, inquiry_id, dict(payload))
            updated = inquiries.set_status(conn, artisan.id, inquiry_id, "COUNTER_PROPOSED")
            if updated is None:
                raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Inquiry not found")
            return _serialize_inquiry(updated)
