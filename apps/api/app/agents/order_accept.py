from __future__ import annotations

import contextlib
import importlib
from collections.abc import Callable, Mapping
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

import psycopg.errors

from app.agents.base import (
    PROPOSAL_TTL,
    AgentResult,
    Ctx,
    Intent,
    parse_utc_datetime,
    sanitize_json_value,
)
from app.agents.registry import AgentRegistry
from app.db.repos import approvals, orders, pieces, proposals
from app.domain.approval import Approval as DomainApproval
from app.domain.approval import Decision, can_execute, payload_hash
from app.domain.approval import Proposal as DomainProposal

_ORDER_ACCEPT_SUMMARIES: dict[str, str] = {
    "hi": "{piece} का {amount_inr} रुपये का नया ऑर्डर आया है। इसे स्वीकार करें? हाँ या ना?",
    "mr": "{piece} साठी {amount_inr} रुपयांची नवीन ऑर्डर आली आहे. ही ऑर्डर स्वीकारायची का? हो की नाही?",
    "ta": "{piece} {amount_inr} ரூபாய் புதிய ஆர்டர் வந்துள்ளது. இந்த ஆர்டரை ஏற்கலாமா? ஆம் அல்லது இல்லை?",
    "bn": "{piece}-এর জন্য {amount_inr} টাকার নতুন অর্ডার এসেছে। এই অর্ডার গ্রহণ করবেন? হ্যাঁ না কি না?",
    "te": "{piece} కోసం {amount_inr} రూపాయల కొత్త ఆర్డర్ వచ్చింది. ఈ ఆర్డర్‌ను అంగీకరించాలా? అవునా కాదా?",
    "gu": "{piece} માટે {amount_inr} રૂપિયાનો નવો ઓર્ડર આવ્યો છે. આ ઓર્ડર સ્વીકારવો છે? હા કે ના?",
    "en": "New order for {piece} at {amount_inr} rupees. Accept this order? Yes or no?",
}

_DEFAULT_PIECE_LABELS: dict[str, str] = {
    "hi": "यह उत्पाद",
    "mr": "हे उत्पादन",
    "ta": "இந்தப் பொருள்",
    "bn": "এই পণ্যটি",
    "te": "ఈ వస్తువు",
    "gu": "આ વસ્તુ",
    "en": "this piece",
}

_ACCEPT_CONFIRMED_REPLIES: dict[str, str] = {
    "hi": "{amount_inr} रुपये का ऑर्डर स्वीकार हो गया है। उत्पाद अब बिका हुआ चिह्नित है।",
    "mr": "{amount_inr} रुपयांची ऑर्डर स्वीकारली आहे. उत्पादन आता विकलेले म्हणून नोंदवले आहे.",
    "ta": "{amount_inr} ரூபாய் ஆர்டர் ஏற்கப்பட்டது. பொருள் விற்கப்பட்டதாக குறிக்கப்பட்டது.",
    "bn": "{amount_inr} টাকার অর্ডার গ্রহণ করা হয়েছে। পণ্যটি এখন বিক্রীত হিসেবে চিহ্নিত।",
    "te": "{amount_inr} రూపాయల ఆర్డర్ అంగీకరించబడింది. వస్తువు అమ్ముడైనట్లు గుర్తించబడింది.",
    "gu": "{amount_inr} રૂપિયાનો ઓર્ડર સ્વીકારાયો છે. વસ્તુ હવે વેચાયેલી તરીકે નોંધાઈ છે.",
    "en": "Order accepted for {amount_inr} rupees. The piece is now marked sold.",
}


def _lang_key(locale: str | None) -> str:
    raw = str(locale or "").strip().lower()
    if not raw:
        return "en"
    prefix = raw.split("-", 1)[0].split("_", 1)[0]
    return prefix if prefix in _ORDER_ACCEPT_SUMMARIES else "en"


def _format_decimal_str(value: Any) -> str:
    if isinstance(value, bool | float):
        raise ValueError("Amount must not be bool or float")
    dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    if not dec.is_finite() or dec <= 0:
        raise ValueError("Order amount must be finite and positive")
    rendered = str(sanitize_json_value(dec))
    return rendered


def build_order_accept_payload(
    *,
    order_id: UUID,
    piece_id: UUID,
    amount_inr: Decimal | int | str,
) -> dict[str, str]:
    """Build the canonical payload for an order_accept proposal."""
    return {
        "order_id": str(order_id),
        "piece_id": str(piece_id),
        "amount_inr": _format_decimal_str(amount_inr),
    }


def build_order_accept_spoken_summary(
    locale: str | None,
    *,
    amount_inr: Decimal | int | str,
    piece_title: str | None,
) -> str:
    """Build a deterministic read-aloud order-acceptance summary in the artisan's language."""
    lang = _lang_key(locale)
    amount_str = _format_decimal_str(amount_inr)
    clean_title = str(piece_title or "").strip() or _DEFAULT_PIECE_LABELS[lang]
    return _ORDER_ACCEPT_SUMMARIES[lang].format(piece=clean_title, amount_inr=amount_str)


def _is_unique_violation(exc: Exception) -> bool:
    try:
        pg_errors = importlib.import_module("psycopg.errors")
        unique_cls = getattr(pg_errors, "UniqueViolation", None)
        if unique_cls is not None and isinstance(exc, unique_cls):
            return True
    except ImportError:
        pass
    return exc.__class__.__name__ == "UniqueViolation"


def _tx(conn: Any) -> Any:
    return conn.transaction() if hasattr(conn, "transaction") else contextlib.nullcontext()


def create_order_accept_proposal(
    conn: Any,
    artisan_id: UUID,
    *,
    order_id: UUID,
    piece_id: UUID,
    amount_inr: Decimal | int | str,
    piece_title: str | None,
    locale: str | None,
    clock: Callable[[], datetime] | None = None,
) -> tuple[dict[str, Any] | None, bool]:
    """Create or return an active pending order_accept proposal for the order.

    Returns (proposal_row, conflict_other_pending). When another pending proposal exists,
    returns (None, True) without modifying the existing pending proposal.
    """
    pending = proposals.get_pending(conn, artisan_id)
    if pending is not None and clock is not None:
        if parse_utc_datetime(clock()) >= parse_utc_datetime(pending["created_at"]) + PROPOSAL_TTL:
            proposals.mark_decided(conn, artisan_id, pending["id"], "expired")
            pending = None

    if pending is not None:
        pending_payload = pending.get("payload")
        if (
            pending.get("kind") == "order_accept"
            and isinstance(pending_payload, Mapping)
            and str(pending_payload.get("order_id") or "") == str(order_id)
        ):
            return pending, False
        return None, True

    payload = build_order_accept_payload(
        order_id=order_id,
        piece_id=piece_id,
        amount_inr=amount_inr,
    )
    p_hash = payload_hash(payload)
    spoken_summary = build_order_accept_spoken_summary(
        locale,
        amount_inr=payload["amount_inr"],
        piece_title=piece_title,
    )
    try:
        with _tx(conn):
            created = proposals.create_pending(
                conn,
                artisan_id,
                piece_id=piece_id,
                kind="order_accept",
                payload=payload,
                payload_hash=p_hash,
                spoken_summary=spoken_summary,
            )
        return created, False
    except Exception as exc:
        if _is_unique_violation(exc):
            existing = proposals.get_pending(conn, artisan_id)
            if existing is not None:
                ex_payload = existing.get("payload")
                if (
                    existing.get("kind") == "order_accept"
                    and isinstance(ex_payload, Mapping)
                    and str(ex_payload.get("order_id") or "") == str(order_id)
                ):
                    return existing, False
            return None, True
        raise


def _field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _artisan_id(artisan: Any) -> UUID:
    raw = _field(artisan, "id")
    if raw is None:
        raise ValueError("Artisan object missing id")
    return raw if isinstance(raw, UUID) else UUID(str(raw))


class OrderAcceptExecutor:
    """Executor for approved order_accept proposals."""

    name = "order_accept"

    async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
        """Order acceptance is initiated from checkout/orders, not free-text intents."""
        _ = (ctx, intent, utterance)
        return AgentResult(
            reply_native=None,
            reply_en="Order acceptance must be requested from a pending order.",
        )

    async def execute_proposal(
        self,
        ctx: Ctx,
        proposal: Mapping[str, Any],
    ) -> AgentResult:
        """Advance a PENDING order to ACCEPTED and mark the piece SOLD after HAAN."""
        artisan_id = _artisan_id(ctx.artisan)
        prop_artisan_raw = proposal.get("artisan_id")
        if prop_artisan_raw is not None and UUID(str(prop_artisan_raw)) != artisan_id:
            raise PermissionError("Proposal artisan_id does not match context artisan")
        if proposal.get("kind") != "order_accept":
            raise PermissionError(
                f"OrderAcceptExecutor cannot execute proposal kind {proposal.get('kind')!r}"
            )

        payload = proposal.get("payload")
        if not isinstance(payload, Mapping):
            raise PermissionError("order_accept proposal payload must be a mapping")

        try:
            proposal_id = UUID(str(proposal["id"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise PermissionError("order_accept proposal missing valid id") from exc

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
            raise PermissionError("order_accept proposal failed approval gate verification")

        required_keys = {"order_id", "piece_id", "amount_inr"}
        if not required_keys.issubset(payload.keys()):
            raise PermissionError("order_accept payload is missing required fields")

        try:
            order_id = UUID(str(payload["order_id"]))
            payload_piece_id = UUID(str(payload["piece_id"]))
        except (ValueError, TypeError) as exc:
            raise PermissionError("order_accept payload has invalid UUID") from exc

        prop_piece_raw = proposal.get("piece_id")
        if prop_piece_raw is None or UUID(str(prop_piece_raw)) != payload_piece_id:
            raise PermissionError("order_accept proposal piece_id does not match payload")

        try:
            payload_amount = Decimal(_format_decimal_str(payload["amount_inr"]))
        except (InvalidOperation, ValueError) as exc:
            raise PermissionError("order_accept payload has invalid amount_inr") from exc

        order = orders.get(ctx.conn, artisan_id, order_id)
        if order is None:
            raise PermissionError("Order not found for artisan")
        if UUID(str(order["piece_id"])) != payload_piece_id:
            raise PermissionError("Order piece_id does not match proposal payload")
        if Decimal(str(order["amount_inr"])) != payload_amount:
            raise PermissionError("Order amount_inr does not match proposal payload")
        if str(order["status"]) != "PENDING":
            raise PermissionError(
                f"Order must be PENDING to accept, got {order['status']!r}"
            )

        piece = pieces.get(ctx.conn, artisan_id, payload_piece_id)
        if piece is None:
            raise PermissionError("Piece not found for artisan")
        if str(piece.get("stage") or "") != "PUBLISHED":
            raise PermissionError(
                f"Piece must be PUBLISHED to mark sold, got {piece.get('stage')!r}"
            )

        try:
            orders.advance(ctx.conn, artisan_id, order_id, "ACCEPTED")
            pieces.set_stage_from_approved_proposal(
                ctx.conn,
                artisan_id,
                payload_piece_id,
                proposal_id,
                "SOLD",
            )
        except (LookupError, ValueError, psycopg.errors.RaiseException) as exc:
            raise PermissionError(f"Order acceptance failed guarded transition: {exc}") from exc

        amount_str = _format_decimal_str(payload_amount)
        locale = str(ctx.locale or _field(ctx.artisan, "locale") or "en-IN")
        lang = _lang_key(locale)
        reply_en = _ACCEPT_CONFIRMED_REPLIES["en"].format(amount_inr=amount_str)
        reply_native = _ACCEPT_CONFIRMED_REPLIES[lang].format(amount_inr=amount_str)
        return AgentResult(
            reply_native=reply_native,
            reply_en=reply_en,
            metadata={"order_id": str(order_id), "piece_id": str(payload_piece_id)},
        )


def register(registry: AgentRegistry) -> None:
    """Register the order_accept proposal executor."""
    registry.register_proposal("order_accept", OrderAcceptExecutor())
