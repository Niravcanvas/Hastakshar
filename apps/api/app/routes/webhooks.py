from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status

from app.deps import ConnFactoryDep, SettingsDep, api_error
from app.routes.checkout import confirm_verified_payment
from app.services.errors import PaymentConfigError, PaymentUnavailable
from app.services.payments import validate_razorpay_keys, verify_webhook_signature

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

_CAPTURED_EVENTS = frozenset({"payment.captured", "order.paid"})


@router.post("/whatsapp")
def webhook_placeholder() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="not implemented")


@router.post("/razorpay")
async def razorpay_webhook(
    request: Request,
    conn_factory: ConnFactoryDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    """Verify Razorpay webhook HMAC-SHA256 over raw body and confirm paid checkout once."""
    try:
        _, _, webhook_secret = validate_razorpay_keys(
            settings,
            require_checkout_keys=False,
            require_webhook_secret=True,
        )
    except (PaymentUnavailable, PaymentConfigError) as exc:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            str(exc),
        ) from exc

    signature = (request.headers.get("x-razorpay-signature") or "").strip()
    raw_body = await request.body()
    if not signature or not verify_webhook_signature(
        raw_body=raw_body,
        signature=signature,
        webhook_secret=webhook_secret,
    ):
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Invalid webhook signature",
        )

    try:
        payload_json = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Invalid JSON webhook body",
        ) from exc

    if not isinstance(payload_json, dict):
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Webhook payload must be a JSON object",
        )

    event = str(payload_json.get("event") or "").strip()
    if event not in _CAPTURED_EVENTS:
        return {"ok": True, "ignored": True, "event": event}

    event_payload = payload_json.get("payload")
    if not isinstance(event_payload, dict):
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Webhook missing payload object",
        )

    payment_entity = (event_payload.get("payment") or {}).get("entity")
    order_entity = (event_payload.get("order") or {}).get("entity")
    if not isinstance(payment_entity, dict):
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Webhook missing payment entity",
        )

    razorpay_payment_id = str(payment_entity.get("id") or "").strip()
    razorpay_order_id = str(
        payment_entity.get("order_id")
        or (order_entity.get("id") if isinstance(order_entity, dict) else "")
        or ""
    ).strip()
    if not razorpay_payment_id or not razorpay_order_id:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Webhook missing Razorpay order_id or payment_id",
        )

    payment_status = payment_entity.get("status")
    if payment_status is not None and str(payment_status).strip().lower() != "captured":
        return {"ok": True, "ignored": True, "event": event}

    raw_amount = payment_entity.get("amount")
    raw_currency = payment_entity.get("currency")
    if (
        isinstance(raw_amount, bool)
        or not isinstance(raw_amount, int)
        or not isinstance(raw_currency, str)
    ):
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Webhook missing valid integer amount or currency",
        )

    if isinstance(order_entity, dict):
        order_amount = order_entity.get("amount")
        if order_amount is not None and (
            isinstance(order_amount, bool) or order_amount != raw_amount
        ):
            raise api_error(
                status.HTTP_409_CONFLICT,
                "conflict",
                "Webhook order and payment amounts do not match",
            )
        order_currency = order_entity.get("currency")
        if order_currency is not None and (
            not isinstance(order_currency, str)
            or order_currency.strip().upper() != raw_currency.strip().upper()
        ):
            raise api_error(
                status.HTTP_409_CONFLICT,
                "conflict",
                "Webhook order and payment currencies do not match",
            )

    confirmed = confirm_verified_payment(
        conn_factory,
        razorpay_order_id=razorpay_order_id,
        razorpay_payment_id=razorpay_payment_id,
        expected_amount_paise=raw_amount,
        expected_currency=raw_currency,
    )
    return {
        "ok": True,
        "order_id": confirmed.order_id,
        "status": confirmed.status,
    }
