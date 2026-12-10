from __future__ import annotations

import importlib
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Header, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, field_validator

from app.db.repos import checkouts, orders, pieces
from app.deps import (
    ConnFactoryDep,
    RazorpayDep,
    RedisDep,
    SettingsDep,
    api_error,
    check_rate_limit,
    decimal_str,
    read_idempotent_json,
    resolve_client_ip,
    tx_context,
    write_idempotent_json,
)
from app.domain.approval import payload_hash
from app.domain.pricing import is_above_floor
from app.routes.story import _fetch_published_piece
from app.services.errors import PaymentConfigError, PaymentUnavailable
from app.services.payments import validate_razorpay_keys, verify_checkout_signature

router = APIRouter(prefix="/api/v1/public", tags=["public"])

_PUBLIC_CHECKOUT_RATE_LIMIT = 5
_PUBLIC_CHECKOUT_WINDOW_SECONDS = 600


def _validate_non_empty_text(value: Any, *, name: str, max_length: int = 200) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{name} cannot be blank")
    if len(cleaned) > max_length:
        raise ValueError(f"{name} must be at most {max_length} characters")
    return cleaned


def _is_unique_violation(exc: Exception) -> bool:
    try:
        pg_errors = importlib.import_module("psycopg.errors")
        unique_cls = getattr(pg_errors, "UniqueViolation", None)
        if unique_cls is not None and isinstance(exc, unique_cls):
            return True
    except ImportError:
        pass
    return exc.__class__.__name__ == "UniqueViolation"


def _fetch_checkout_for_update(
    conn: Any,
    razorpay_order_id: str,
) -> dict[str, Any] | None:
    return conn.execute(
        """
        SELECT *
        FROM checkout_orders
        WHERE razorpay_order_id = %s
        FOR UPDATE
        """,
        (razorpay_order_id,),
    ).fetchone()


class PublicCheckoutRequest(BaseModel):
    """Strict request payload for POST /api/v1/public/checkout."""

    model_config = ConfigDict(extra="forbid")

    piece_id: UUID
    buyer_name: str
    buyer_contact: str

    @field_validator("buyer_name")
    @classmethod
    def validate_buyer_name(cls, value: str) -> str:
        return _validate_non_empty_text(value, name="buyer_name")

    @field_validator("buyer_contact")
    @classmethod
    def validate_buyer_contact(cls, value: str) -> str:
        return _validate_non_empty_text(value, name="buyer_contact")


class PublicCheckoutResponse(BaseModel):
    """Response payload for POST /api/v1/public/checkout."""

    razorpay_order_id: str
    key_id: str
    amount_inr: str
    amount_paise: int
    currency: Literal["INR"] = "INR"
    mock: bool = False
    test_mode: bool = True


class PublicCheckoutVerifyRequest(BaseModel):
    """Strict request payload for POST /api/v1/public/checkout/verify."""

    model_config = ConfigDict(extra="forbid")

    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str

    @field_validator("razorpay_order_id")
    @classmethod
    def validate_order_id(cls, value: str) -> str:
        return _validate_non_empty_text(value, name="razorpay_order_id", max_length=128)

    @field_validator("razorpay_payment_id")
    @classmethod
    def validate_payment_id(cls, value: str) -> str:
        return _validate_non_empty_text(value, name="razorpay_payment_id", max_length=128)

    @field_validator("razorpay_signature")
    @classmethod
    def validate_signature(cls, value: str) -> str:
        return _validate_non_empty_text(value, name="razorpay_signature", max_length=256)


class PublicCheckoutVerifyResponse(BaseModel):
    """Response payload for verified checkout payment confirmation."""

    verified: bool
    order_id: str
    razorpay_order_id: str
    razorpay_payment_id: str
    amount_inr: str
    status: str
    test_mode: bool = True


def _piece_amount_paise(piece: dict[str, Any]) -> tuple[Decimal, int]:
    raw_price = piece.get("price_inr")
    if raw_price is None or isinstance(raw_price, bool | float):
        raise api_error(status.HTTP_409_CONFLICT, "conflict", "Piece has no valid price")
    try:
        price_dec = Decimal(str(raw_price))
    except (InvalidOperation, ValueError) as exc:
        raise api_error(status.HTTP_409_CONFLICT, "conflict", "Piece has invalid price") from exc
    if not price_dec.is_finite() or price_dec <= 0:
        raise api_error(status.HTTP_409_CONFLICT, "conflict", "Piece has no valid price")

    raw_floor = piece.get("cost_floor_inr")
    if raw_floor is not None:
        floor_dec = Decimal(str(raw_floor))
        if not is_above_floor(price_dec, floor_dec, bulk=False):
            raise api_error(
                status.HTTP_409_CONFLICT,
                "conflict",
                "Piece price is below its cost floor",
            )

    paise_dec = price_dec * Decimal("100")
    if paise_dec != paise_dec.to_integral_value():
        raise api_error(
            status.HTTP_409_CONFLICT,
            "conflict",
            "Piece price must be an exact number of paise",
        )
    amount_paise = int(paise_dec)
    if amount_paise <= 0:
        raise api_error(status.HTTP_409_CONFLICT, "conflict", "Piece has no valid price")
    return price_dec, amount_paise


def confirm_verified_payment(
    conn_factory: Any,
    *,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    expected_amount_paise: int | None = None,
    expected_currency: str | None = None,
) -> PublicCheckoutVerifyResponse:
    """Confirm a verified Razorpay payment idempotently, creating at most one PENDING order.

    No approval proposal is created here: the maker has not heard anything yet, so a
    stray "haan" must not be able to accept the order. The maker asks for it instead.
    """
    with conn_factory() as conn:
        with tx_context(conn):
            checkout = _fetch_checkout_for_update(conn, razorpay_order_id)
            if checkout is None:
                raise api_error(
                    status.HTTP_404_NOT_FOUND,
                    "not_found",
                    "Checkout order not found",
                )

            if expected_amount_paise is not None:
                if (
                    isinstance(expected_amount_paise, bool)
                    or not isinstance(expected_amount_paise, int)
                    or expected_amount_paise != int(checkout["amount_paise"])
                ):
                    raise api_error(
                        status.HTTP_409_CONFLICT,
                        "conflict",
                        "Payment amount does not match recorded checkout order",
                    )

            if expected_currency is not None:
                if (
                    not isinstance(expected_currency, str)
                    or expected_currency.strip().upper() != str(checkout["currency"]).upper()
                ):
                    raise api_error(
                        status.HTTP_409_CONFLICT,
                        "conflict",
                        "Payment currency does not match recorded checkout order",
                    )

            artisan_id = UUID(str(checkout["artisan_id"]))
            piece_id = UUID(str(checkout["piece_id"]))

            if checkout["status"] == "PAID" and checkout.get("order_id") is not None:
                existing_payment = checkout.get("razorpay_payment_id")
                if existing_payment and str(existing_payment) != razorpay_payment_id:
                    raise api_error(
                        status.HTTP_409_CONFLICT,
                        "conflict",
                        "Checkout order was already paid with a different payment",
                    )
                existing_order_id = UUID(str(checkout["order_id"]))
                order_row = orders.get(conn, artisan_id, existing_order_id)
                if order_row is None:
                    raise api_error(
                        status.HTTP_409_CONFLICT,
                        "conflict",
                        "Recorded order for checkout is missing",
                    )
                return PublicCheckoutVerifyResponse(
                    verified=True,
                    order_id=str(existing_order_id),
                    razorpay_order_id=razorpay_order_id,
                    razorpay_payment_id=str(existing_payment or razorpay_payment_id),
                    amount_inr=decimal_str(order_row["amount_inr"]) or "0",
                    status=str(order_row["status"]),
                    test_mode=True,
                )

            if orders.has_paid_checkout(conn, artisan_id, piece_id) or checkouts.has_paid_for_piece(
                conn, artisan_id, piece_id
            ):
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    "Piece already has a paid order",
                )

            piece = pieces.get(conn, artisan_id, piece_id)
            if piece is None or str(piece.get("stage") or "") != "PUBLISHED":
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    "Piece is no longer available for purchase",
                )

            amount_inr = Decimal(str(checkout["amount_inr"]))
            buyer = f"{checkout['buyer_name']} ({checkout['buyer_contact']})"
            try:
                order_row = orders.create(
                    conn,
                    artisan_id,
                    piece_id=piece_id,
                    buyer=buyer,
                    amount_inr=amount_inr,
                    channel="storefront",
                    razorpay_order_id=razorpay_order_id,
                    razorpay_payment_id=razorpay_payment_id,
                )
            except Exception as exc:
                if _is_unique_violation(exc):
                    raise api_error(
                        status.HTTP_409_CONFLICT,
                        "conflict",
                        "Payment or piece order already recorded",
                    ) from exc
                raise

            order_id = UUID(str(order_row["id"]))
            updated_checkout = checkouts.mark_paid(
                conn,
                artisan_id,
                UUID(str(checkout["id"])),
                razorpay_payment_id=razorpay_payment_id,
                order_id=order_id,
            )
            if updated_checkout is None:
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    "Checkout order state changed concurrently",
                )

            return PublicCheckoutVerifyResponse(
                verified=True,
                order_id=str(order_id),
                razorpay_order_id=razorpay_order_id,
                razorpay_payment_id=razorpay_payment_id,
                amount_inr=decimal_str(order_row["amount_inr"]) or "0",
                status=str(order_row["status"]),
                test_mode=True,
            )


@router.post(
    "/checkout",
    status_code=status.HTTP_201_CREATED,
    response_model=PublicCheckoutResponse,
)
async def create_public_checkout(
    request: Request,
    body: PublicCheckoutRequest,
    conn_factory: ConnFactoryDep,
    redis: RedisDep,
    settings: SettingsDep,
    razorpay: RazorpayDep,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> PublicCheckoutResponse | JSONResponse:
    """Create a Razorpay test-mode order for a published piece, reading amount from DB."""
    client_ip = resolve_client_ip(request, settings.trusted_proxies)
    await check_rate_limit(
        redis,
        f"rl:public:checkout:{client_ip}",
        limit=_PUBLIC_CHECKOUT_RATE_LIMIT,
        window_seconds=_PUBLIC_CHECKOUT_WINDOW_SECONDS,
    )

    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    cache_key = f"idempotency:public_checkout:{clean_key}" if clean_key else None
    req_hash = payload_hash(
        {
            "piece_id": str(body.piece_id),
            "buyer_name": body.buyer_name,
            "buyer_contact": body.buyer_contact,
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

    hide_fixtures = settings.app_env.strip().lower() == "production"
    with conn_factory() as conn:
        with tx_context(conn):
            piece = _fetch_published_piece(conn, body.piece_id, hide_fixtures=hide_fixtures)
            if piece is None:
                raise api_error(
                    status.HTTP_404_NOT_FOUND,
                    "not_found",
                    "Published piece not found",
                )
            artisan_id = UUID(str(piece["artisan_id"]))
            price_dec, amount_paise = _piece_amount_paise(piece)
            if orders.has_paid_checkout(
                conn, artisan_id, body.piece_id
            ) or checkouts.has_paid_for_piece(conn, artisan_id, body.piece_id):
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    "Piece already has a paid order",
                )

    try:
        rzp_order = await razorpay.create_order(
            amount_paise=amount_paise,
            currency="INR",
            receipt=f"piece-{body.piece_id.hex[:24]}",
            notes={"piece_id": str(body.piece_id)},
        )
    except PaymentUnavailable as exc:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            str(exc),
        ) from exc

    with conn_factory() as conn:
        with tx_context(conn):
            if orders.has_paid_checkout(
                conn, artisan_id, body.piece_id
            ) or checkouts.has_paid_for_piece(conn, artisan_id, body.piece_id):
                raise api_error(
                    status.HTTP_409_CONFLICT,
                    "conflict",
                    "Piece already has a paid order",
                )
            try:
                checkouts.create(
                    conn,
                    artisan_id,
                    piece_id=body.piece_id,
                    razorpay_order_id=rzp_order.id,
                    buyer_name=body.buyer_name,
                    buyer_contact=body.buyer_contact,
                    amount_inr=price_dec,
                    amount_paise=amount_paise,
                    currency="INR",
                )
            except Exception as exc:
                if _is_unique_violation(exc):
                    raise api_error(
                        status.HTTP_409_CONFLICT,
                        "conflict",
                        "Checkout order already exists",
                    ) from exc
                raise

    response = PublicCheckoutResponse(
        razorpay_order_id=rzp_order.id,
        key_id=rzp_order.key_id,
        amount_inr=decimal_str(price_dec) or "0",
        amount_paise=amount_paise,
        currency="INR",
        mock=False,
        test_mode=True,
    )
    if cache_key is not None:
        await write_idempotent_json(
            redis,
            cache_key,
            {"body_hash": req_hash, "response": response.model_dump(mode="json")},
        )
    return response


@router.post("/checkout/verify", response_model=PublicCheckoutVerifyResponse)
async def verify_public_checkout(
    body: PublicCheckoutVerifyRequest,
    conn_factory: ConnFactoryDep,
    settings: SettingsDep,
) -> PublicCheckoutVerifyResponse:
    """Verify Razorpay Checkout signature (HMAC-SHA256 of order_id|payment_id) and record order."""
    try:
        _, key_secret, _ = validate_razorpay_keys(settings, require_checkout_keys=True)
    except (PaymentUnavailable, PaymentConfigError) as exc:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            str(exc),
        ) from exc

    if not verify_checkout_signature(
        order_id=body.razorpay_order_id,
        payment_id=body.razorpay_payment_id,
        signature=body.razorpay_signature,
        key_secret=key_secret,
    ):
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Invalid payment signature",
        )

    return confirm_verified_payment(
        conn_factory,
        razorpay_order_id=body.razorpay_order_id,
        razorpay_payment_id=body.razorpay_payment_id,
    )
