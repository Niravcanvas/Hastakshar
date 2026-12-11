from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg.errors
from fastapi import APIRouter, Header, Query, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, field_validator

from app.agents.base import ProposalView
from app.agents.order_accept import create_order_accept_proposal
from app.db.repos import approvals, checkouts, orders, pieces, proposals
from app.deps import (
    ArtisanDep,
    ClockDep,
    ConnDep,
    ConnFactoryDep,
    RazorpayDep,
    RedisDep,
    api_error,
    decimal_str,
    format_timestamp,
    paginate_rows,
    read_idempotent_json,
    tx_context,
    write_idempotent_json,
)
from app.domain.approval import Approval as DomainApproval
from app.domain.approval import Decision, can_execute, payload_hash
from app.domain.approval import Proposal as DomainProposal
from app.services.errors import PaymentConfigError, PaymentUnavailable

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])

_NEXT_ORDER_STATUS: dict[str, str] = {
    "PENDING": "ACCEPTED",
    "ACCEPTED": "DISPATCHED",
    "DISPATCHED": "DELIVERED",
}


class OrderOut(BaseModel):
    """Artisan-scoped order payload matching web OrderSchema."""

    id: str
    piece_id: str
    buyer: str
    amount_inr: str
    channel: str
    status: str
    piece_title: str | None
    razorpay_refund_id: str | None = None
    refunded_at: str | None = None
    decline_reason: str | None = None
    created_at: str
    updated_at: str


class OrderListResponse(BaseModel):
    """Paginated list of orders."""

    items: list[OrderOut]
    next_cursor: str | None


class AdvanceOrderRequest(BaseModel):
    """Request body for POST /api/v1/orders/{id}/advance."""

    model_config = ConfigDict(extra="forbid")

    to: Literal["PENDING", "ACCEPTED", "DISPATCHED", "DELIVERED"]


class DeclineOrderRequest(BaseModel):
    """Request body for POST /api/v1/orders/{id}/decline."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = None

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > 300:
            raise ValueError("reason must be at most 300 characters")
        return cleaned


def _serialize_order(row: dict[str, Any], *, piece_title: str | None) -> OrderOut:
    refunded_at = row.get("refunded_at")
    return OrderOut(
        id=str(row["id"]),
        piece_id=str(row["piece_id"]),
        buyer=str(row["buyer"]),
        amount_inr=decimal_str(row["amount_inr"]) or "0",
        channel=str(row["channel"]),
        status=str(row["status"]),
        piece_title=piece_title,
        razorpay_refund_id=(
            str(row["razorpay_refund_id"]) if row.get("razorpay_refund_id") else None
        ),
        refunded_at=format_timestamp(refunded_at) if refunded_at is not None else None,
        decline_reason=str(row["decline_reason"]) if row.get("decline_reason") else None,
        created_at=format_timestamp(row["created_at"]),
        updated_at=format_timestamp(row.get("updated_at") or row["created_at"]),
    )


def _require_order_accept_approval(
    conn: Any,
    artisan_id: UUID,
    order: dict[str, Any],
) -> None:
    order_id = UUID(str(order["id"]))
    prop = proposals.find_approved_order_accept(conn, artisan_id, order_id)
    if prop is None:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "conflict",
            "Order acceptance requires an approved order_accept proposal",
        )

    payload = prop.get("payload")
    if not isinstance(payload, dict) or str(payload.get("order_id") or "") != str(order_id):
        raise api_error(
            status.HTTP_409_CONFLICT,
            "conflict",
            "Approved order_accept proposal does not name this order",
        )

    prop_piece_id = prop.get("piece_id")
    if prop_piece_id is not None and UUID(str(prop_piece_id)) != UUID(str(order["piece_id"])):
        raise api_error(
            status.HTTP_409_CONFLICT,
            "conflict",
            "Approved order_accept proposal references a different piece",
        )

    app_rows = approvals.list_for_proposal(conn, artisan_id, UUID(str(prop["id"])))
    matching_haan = next(
        (
            app
            for app in app_rows
            if app.get("decision") == Decision.HAAN.value
            and app.get("payload_hash") == prop.get("payload_hash")
        ),
        None,
    )
    if matching_haan is None or not can_execute(
        DomainProposal(
            status=str(prop["status"]),
            payload_hash=str(prop["payload_hash"]),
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
            "Order acceptance failed HAAN approval verification",
        )


@router.get("", response_model=OrderListResponse)
def list_orders(
    artisan: ArtisanDep,
    conn: ConnDep,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
) -> OrderListResponse:
    """List orders belonging to the authenticated artisan, newest first."""
    clean_status = status_filter.strip() if status_filter and status_filter.strip() else None
    try:
        rows = orders.list_for_artisan(conn, artisan.id, status=clean_status)
    except ValueError as exc:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            str(exc),
        ) from exc

    page_rows, next_cursor = paginate_rows(rows, limit=limit, cursor=cursor)
    titles_by_piece: dict[str, str | None] = {}
    if page_rows:
        for piece_row in pieces.list_for_artisan(conn, artisan.id):
            titles_by_piece[str(piece_row["id"])] = piece_row.get("title")

    return OrderListResponse(
        items=[
            _serialize_order(row, piece_title=titles_by_piece.get(str(row["piece_id"])))
            for row in page_rows
        ],
        next_cursor=next_cursor,
    )


@router.post("/{order_id}/advance", response_model=OrderOut)
async def advance_order(
    order_id: UUID,
    body: AdvanceOrderRequest,
    artisan: ArtisanDep,
    conn_factory: ConnFactoryDep,
    redis: RedisDep,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> OrderOut | JSONResponse:
    """Advance an artisan's order by one forward step, gating acceptance on HAAN approval."""
    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    cache_key = (
        f"idempotency:order_advance:{artisan.id}:{order_id}:{clean_key}" if clean_key else None
    )
    req_hash = payload_hash({"order_id": str(order_id), "to": body.to})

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
                return JSONResponse(status_code=status.HTTP_200_OK, content=cached_resp)

    with conn_factory() as conn:
        with tx_context(conn):
            order = orders.get(conn, artisan.id, order_id)
            if order is None:
                raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Order not found")

            current_status = str(order["status"])
            if _NEXT_ORDER_STATUS.get(current_status) != body.to:
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    f"Cannot advance order from {current_status} to {body.to}",
                )

            if body.to == "ACCEPTED":
                _require_order_accept_approval(conn, artisan.id, order)

            try:
                updated = orders.advance(conn, artisan.id, order_id, body.to)
            except LookupError as exc:
                raise api_error(
                    status.HTTP_404_NOT_FOUND,
                    "not_found",
                    "Order not found",
                ) from exc
            except (ValueError, psycopg.errors.RaiseException) as exc:
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    str(exc),
                ) from exc

            piece = pieces.get(conn, artisan.id, UUID(str(updated["piece_id"])))
            piece_title = piece.get("title") if piece is not None else None

    response = _serialize_order(updated, piece_title=piece_title)
    if cache_key is not None:
        await write_idempotent_json(
            redis,
            cache_key,
            {"body_hash": req_hash, "response": response.model_dump(mode="json")},
        )
    return response


@router.post("/{order_id}/request-acceptance", response_model=ProposalView)
def request_order_acceptance(
    order_id: UUID,
    artisan: ArtisanDep,
    conn_factory: ConnFactoryDep,
    clock: ClockDep,
) -> ProposalView:
    """Create or return the pending order_accept proposal for an artisan's PENDING order."""
    with conn_factory() as conn:
        with tx_context(conn):
            order = orders.get(conn, artisan.id, order_id)
            if order is None:
                raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Order not found")
            if str(order["status"]) != "PENDING":
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    f"Order is already {order['status']}",
                )

            piece_id = UUID(str(order["piece_id"]))
            piece = pieces.get(conn, artisan.id, piece_id)
            piece_title = piece.get("title") if piece is not None else None

            prop_row, conflict_other = create_order_accept_proposal(
                conn,
                artisan.id,
                order_id=order_id,
                piece_id=piece_id,
                amount_inr=order["amount_inr"],
                piece_title=piece_title,
                locale=artisan.locale,
                clock=clock,
            )
            if conflict_other or prop_row is None:
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "proposal_pending",
                    "Another pending proposal already exists; decide it first",
                )
            return ProposalView.from_row(prop_row)


@router.post("/{order_id}/decline", response_model=OrderOut)
async def decline_order(
    order_id: UUID,
    artisan: ArtisanDep,
    conn_factory: ConnFactoryDep,
    clock: ClockDep,
    razorpay: RazorpayDep,
    redis: RedisDep,
    body: DeclineOrderRequest | None = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> OrderOut | JSONResponse:
    """Decline a PENDING order and automatically refund any captured Razorpay payment."""
    reason = body.reason if body is not None else None
    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    cache_key = (
        f"idempotency:order_decline:{artisan.id}:{order_id}:{clean_key}" if clean_key else None
    )
    req_hash = payload_hash({"order_id": str(order_id), "reason": reason})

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
                return JSONResponse(status_code=status.HTTP_200_OK, content=cached_resp)

    with conn_factory() as conn:
        order = orders.get(conn, artisan.id, order_id)
        if order is None:
            raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Order not found")
        if str(order["status"]) != "PENDING":
            raise api_error(
                status.HTTP_409_CONFLICT,
                "conflict",
                f"Cannot decline order in status {order['status']}",
            )
        payment_id = str(order.get("razorpay_payment_id") or "").strip() or None
        amount_paise = int((Decimal(str(order["amount_inr"])) * Decimal("100")).to_integral_value())

    refund_id: str | None = None
    refunded_at = None
    if payment_id is not None and amount_paise > 0:
        try:
            refund = await razorpay.refund_payment(
                payment_id=payment_id,
                amount_paise=amount_paise,
                notes={"order_id": str(order_id), "reason": reason or "artisan_declined"},
            )
        except (PaymentUnavailable, PaymentConfigError) as exc:
            raise api_error(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "upstream_unavailable",
                str(exc),
            ) from exc
        refund_id = refund.id
        refunded_at = clock()

    with conn_factory() as conn:
        with tx_context(conn):
            try:
                updated = orders.decline(
                    conn,
                    artisan.id,
                    order_id,
                    reason=reason,
                    razorpay_refund_id=refund_id,
                    refunded_at=refunded_at,
                )
            except LookupError as exc:
                raise api_error(
                    status.HTTP_404_NOT_FOUND,
                    "not_found",
                    "Order not found",
                ) from exc
            except (ValueError, psycopg.errors.RaiseException) as exc:
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    str(exc),
                ) from exc

            if refund_id is not None:
                checkouts.mark_refunded(conn, artisan.id, order_id)

            piece = pieces.get(conn, artisan.id, UUID(str(updated["piece_id"])))
            piece_title = piece.get("title") if piece is not None else None

    response = _serialize_order(updated, piece_title=piece_title)
    if cache_key is not None:
        await write_idempotent_json(
            redis,
            cache_key,
            {"body_hash": req_hash, "response": response.model_dump(mode="json")},
        )
    return response
