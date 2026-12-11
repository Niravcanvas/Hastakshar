from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Query, Request, status
from fastapi.responses import PlainTextResponse

from app.agents.base import (
    PieceNotFoundError,
    ProposalConflictError,
    ProposalNotFoundError,
    ProposalPendingError,
    TurnInput,
    TurnResult,
    TurnValidationError,
    UpstreamUnavailableError,
)
from app.agents.coordinator import handle_turn, open_conn
from app.db.repos import artisans, sessions, whatsapp
from app.deps import (
    ConnFactoryDep,
    CurrentArtisan,
    RedisDep,
    SettingsDep,
    WhatsAppDep,
    api_error,
    compute_onboarded,
    tx_context,
)
from app.routes.checkout import confirm_verified_payment
from app.routes.turn import TurnDeps
from app.services.errors import (
    PaymentConfigError,
    PaymentUnavailable,
    WhatsAppMediaError,
    WhatsAppUnavailable,
)
from app.services.payments import validate_razorpay_keys, verify_webhook_signature
from app.services.whatsapp import UNKNOWN_SENDER_REPLY, normalize_whatsapp_phone

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

_CAPTURED_EVENTS = frozenset({"payment.captured", "order.paid"})
_UNKNOWN_SENDER_REPLY_LIMIT = 1
_UNKNOWN_SENDER_REPLY_WINDOW_SECONDS = 600
_WHATSAPP_TURN_MAX_ATTEMPTS = 2
_WHATSAPP_RETRY_DELAY_SECONDS = 0.05


async def _run_turn_with_retry(
    turn_deps: TurnDeps,
    artisan_model: CurrentArtisan,
    turn_input: TurnInput,
) -> TurnResult:
    for attempt in range(1, _WHATSAPP_TURN_MAX_ATTEMPTS + 1):
        try:
            return await handle_turn(turn_deps, artisan_model, turn_input)
        except UpstreamUnavailableError:
            if attempt >= _WHATSAPP_TURN_MAX_ATTEMPTS:
                raise
            await asyncio.sleep(_WHATSAPP_RETRY_DELAY_SECONDS * attempt)
    raise AssertionError("unreachable")


async def _send_whatsapp_text_with_retry(
    wa_client: Any,
    *,
    to_phone: str,
    body: str,
) -> str | None:
    for attempt in range(1, _WHATSAPP_TURN_MAX_ATTEMPTS + 1):
        try:
            return await wa_client.send_text(to_phone=to_phone, body=body)
        except WhatsAppUnavailable:
            if attempt >= _WHATSAPP_TURN_MAX_ATTEMPTS:
                raise
            await asyncio.sleep(_WHATSAPP_RETRY_DELAY_SECONDS * attempt)
    raise AssertionError("unreachable")


def _release_inbound_claim(conn_factory: Any, message_id: str) -> None:
    with open_conn(conn_factory) as conn:
        with tx_context(conn):
            whatsapp.release_inbound_message(conn, message_id)


def _extract_inbound_messages(payload: dict[str, Any]) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    entries = payload.get("entry")
    if not isinstance(entries, list):
        return messages
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        changes = entry.get("changes")
        if not isinstance(changes, list):
            continue
        for change in changes:
            if not isinstance(change, dict):
                continue
            field = change.get("field")
            if field is not None and field != "messages":
                continue
            value = change.get("value")
            if not isinstance(value, dict):
                continue
            raw_messages = value.get("messages")
            if not isinstance(raw_messages, list):
                continue
            for item in raw_messages:
                if isinstance(item, dict):
                    messages.append(item)
    return messages


def _sent_at(message: dict[str, Any]) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(message["timestamp"]), UTC)
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return None


async def _allow_unknown_sender_reply(redis_client: Any, phone: str) -> bool:
    """Rate-limit unknown-sender replies using a hashed phone key (fail closed)."""
    if redis_client is None:
        return False
    phone_digest = hashlib.sha256(phone.encode("utf-8")).hexdigest()
    key = f"rl:wa:unknown:{phone_digest}"
    try:
        count = int(await redis_client.incr(key))
        if count == 1:
            await redis_client.expire(key, _UNKNOWN_SENDER_REPLY_WINDOW_SECONDS)
        return count <= _UNKNOWN_SENDER_REPLY_LIMIT
    except Exception:
        return False


def _format_whatsapp_reply(result: TurnResult) -> str:
    reply_text = (result.reply.text_native or result.reply.text_en or "").strip()
    proposal = result.proposal
    if proposal is not None:
        summary = proposal.spoken_summary.strip()
        if summary and summary not in reply_text:
            reply_text = f"{reply_text}\n\n{summary}" if reply_text else summary
    return reply_text


@router.get("/whatsapp")
def whatsapp_webhook_verify(
    wa_client: WhatsAppDep,
    mode: Annotated[str | None, Query(alias="hub.mode")] = None,
    verify_token: Annotated[str | None, Query(alias="hub.verify_token")] = None,
    challenge: Annotated[str | None, Query(alias="hub.challenge")] = None,
) -> PlainTextResponse:
    """Verify Meta WhatsApp Cloud API GET webhook subscription handshake."""
    if not wa_client.verify_challenge(mode=mode, token=verify_token):
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "forbidden",
            "WhatsApp webhook verification failed",
        )
    if challenge is None or not challenge.strip():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Missing hub.challenge",
        )
    return PlainTextResponse(content=challenge, status_code=status.HTTP_200_OK)


@router.post("/whatsapp")
async def whatsapp_webhook(
    request: Request,
    wa_client: WhatsAppDep,
    conn_factory: ConnFactoryDep,
    redis_client: RedisDep,
    settings: SettingsDep,
    turn_deps: TurnDeps,
) -> dict[str, Any]:
    """Handle inbound Meta WhatsApp Cloud API messages through the coordinator turn pipeline."""
    raw_body = await request.body()
    signature = request.headers.get("x-hub-signature-256")
    if not wa_client.verify_signature(raw_body=raw_body, signature_header=signature):
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "forbidden",
            "Invalid WhatsApp webhook signature",
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Invalid JSON webhook body",
        ) from exc

    if not isinstance(payload, dict):
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "bad_request",
            "Webhook payload must be a JSON object",
        )

    inbound_messages = _extract_inbound_messages(payload)
    if not inbound_messages:
        return {"ok": True, "processed": 0, "duplicates": 0, "ignored": 0, "rate_limited": 0}

    processed = 0
    duplicates = 0
    ignored = 0
    rate_limited = 0
    max_audio_bytes = int(getattr(settings, "max_audio_bytes", 2 * 1024 * 1024))

    for msg in inbound_messages:
        message_id = str(msg.get("id") or "").strip()
        phone = normalize_whatsapp_phone(
            msg.get("from") if isinstance(msg.get("from"), str) else None
        )
        if not message_id or phone is None:
            ignored += 1
            continue

        artisan_row: dict[str, Any] | None = None
        latest_session: dict[str, Any] | None = None
        with open_conn(conn_factory) as conn:
            with tx_context(conn):
                artisan_row = artisans.get_by_phone(conn, phone)
                is_onboarded = artisan_row is not None and compute_onboarded(artisan_row)
                claimed_artisan_id: UUID | None = (
                    artisan_row["id"] if artisan_row is not None else None
                )
                claimed = whatsapp.claim_inbound_message(
                    conn,
                    message_id,
                    artisan_id=claimed_artisan_id,
                )
                if not claimed:
                    duplicates += 1
                    continue
                if is_onboarded and artisan_row is not None:
                    latest_session = sessions.get_latest_for_channel(
                        conn,
                        artisan_row["id"],
                        "whatsapp",
                    )

        if not is_onboarded or artisan_row is None:
            if await _allow_unknown_sender_reply(redis_client, phone):
                try:
                    await wa_client.send_text(to_phone=phone, body=UNKNOWN_SENDER_REPLY)
                except WhatsAppUnavailable as exc:
                    raise api_error(
                        status.HTTP_503_SERVICE_UNAVAILABLE,
                        "upstream_unavailable",
                        str(exc),
                    ) from exc
                processed += 1
            else:
                rate_limited += 1
            continue

        artisan_model = CurrentArtisan.model_validate(artisan_row)
        session_id = (
            latest_session["id"]
            if latest_session is not None and isinstance(latest_session.get("id"), UUID)
            else (
                UUID(str(latest_session["id"]))
                if latest_session is not None and latest_session.get("id") is not None
                else None
            )
        )

        msg_type = str(msg.get("type") or "").strip().lower()
        turn_input: TurnInput
        if msg_type == "text":
            text_obj = msg.get("text")
            body = str(text_obj.get("body") or "").strip() if isinstance(text_obj, dict) else ""
            if not body:
                ignored += 1
                continue
            turn_input = TurnInput(
                session_id=session_id, text=body, channel="whatsapp", sent_at=_sent_at(msg)
            )
        elif msg_type in {"audio", "voice"}:
            raw_media = msg.get(msg_type)
            media_obj = raw_media if isinstance(raw_media, dict) else msg.get("audio")
            media_id = (
                str(media_obj.get("id") or "").strip() if isinstance(media_obj, dict) else ""
            )
            if not media_id:
                ignored += 1
                continue
            try:
                audio_bytes, audio_mime = await wa_client.download_media(
                    media_id,
                    max_bytes=max_audio_bytes,
                )
            except WhatsAppMediaError as exc:
                raise api_error(
                    status.HTTP_422_UNPROCESSABLE_ENTITY,
                    "validation_error",
                    str(exc),
                ) from exc
            turn_input = TurnInput(
                session_id=session_id,
                audio=audio_bytes,
                audio_content_type=audio_mime,
                channel="whatsapp",
                sent_at=_sent_at(msg),
            )
        else:
            ignored += 1
            continue

        try:
            result = await _run_turn_with_retry(turn_deps, artisan_model, turn_input)
        except TurnValidationError as exc:
            raise api_error(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "validation_error", str(exc)
            ) from exc
        except (PieceNotFoundError, ProposalNotFoundError) as exc:
            raise api_error(status.HTTP_404_NOT_FOUND, "not_found", str(exc)) from exc
        except ProposalPendingError as exc:
            raise api_error(status.HTTP_409_CONFLICT, "proposal_pending", str(exc)) from exc
        except ProposalConflictError as exc:
            raise api_error(status.HTTP_409_CONFLICT, "conflict", str(exc)) from exc
        except UpstreamUnavailableError as exc:
            _release_inbound_claim(conn_factory, message_id)
            raise api_error(
                status.HTTP_503_SERVICE_UNAVAILABLE, "upstream_unavailable", str(exc)
            ) from exc

        outbound_text = _format_whatsapp_reply(result)
        sent_msg_id: str | None = None
        if outbound_text:
            try:
                sent_msg_id = await _send_whatsapp_text_with_retry(
                    wa_client, to_phone=phone, body=outbound_text
                )
            except WhatsAppUnavailable as exc:
                _release_inbound_claim(conn_factory, message_id)
                raise api_error(
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                    "upstream_unavailable",
                    str(exc),
                ) from exc

            if result.proposal is not None and result.proposal.status == "pending":
                with open_conn(conn_factory) as conn:
                    with tx_context(conn):
                        whatsapp.record_proposal_delivery(
                            conn,
                            artisan_model.id,
                            proposal_id=result.proposal.id,
                            payload_hash=result.proposal.payload_hash,
                            wa_message_id=sent_msg_id,
                        )

        processed += 1

    return {
        "ok": True,
        "processed": processed,
        "duplicates": duplicates,
        "ignored": ignored,
        "rate_limited": rate_limited,
    }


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
