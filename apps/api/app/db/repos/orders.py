from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg

_ORDER_STATUSES = frozenset({"PENDING", "ACCEPTED", "DISPATCHED", "DELIVERED", "DECLINED"})
_NEXT_STATUS: dict[str, str] = {
    "PENDING": "ACCEPTED",
    "ACCEPTED": "DISPATCHED",
    "DISPATCHED": "DELIVERED",
}


def create(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    piece_id: UUID,
    buyer: str,
    amount_inr: Decimal | int,
    channel: str = "storefront",
    razorpay_order_id: str | None = None,
    razorpay_payment_id: str | None = None,
) -> dict[str, Any]:
    """Create a new PENDING order for an artisan's piece."""
    if isinstance(amount_inr, float):
        raise TypeError("amount_inr must be Decimal or int, not float")
    if amount_inr < 0:
        raise ValueError("amount_inr must be non-negative")

    row = conn.execute(
        """
        INSERT INTO orders (
            artisan_id,
            piece_id,
            buyer,
            amount_inr,
            channel,
            razorpay_order_id,
            razorpay_payment_id
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            artisan_id,
            piece_id,
            buyer,
            amount_inr,
            channel,
            razorpay_order_id,
            razorpay_payment_id,
        ),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create order.")
    return row


def has_paid_checkout(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    piece_id: UUID,
) -> bool:
    """Return True if the artisan's piece already has a paid Razorpay order."""
    row = conn.execute(
        """
        SELECT id
        FROM orders
        WHERE artisan_id = %s
          AND piece_id = %s
          AND razorpay_order_id IS NOT NULL
          AND status <> 'DECLINED'
        LIMIT 1
        """,
        (artisan_id, piece_id),
    ).fetchone()
    return row is not None


def get(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    order_id: UUID,
) -> dict[str, Any] | None:
    """Fetch a single order scoped to the artisan."""
    return conn.execute(
        """
        SELECT *
        FROM orders
        WHERE id = %s AND artisan_id = %s
        """,
        (order_id, artisan_id),
    ).fetchone()


def list_for_artisan(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """List orders for an artisan, optionally filtered by status."""
    if status is None:
        return conn.execute(
            """
            SELECT *
            FROM orders
            WHERE artisan_id = %s
            ORDER BY created_at DESC
            """,
            (artisan_id,),
        ).fetchall()

    if status not in _ORDER_STATUSES:
        raise ValueError(f"Invalid order status: {status!r}")

    return conn.execute(
        """
        SELECT *
        FROM orders
        WHERE artisan_id = %s AND status = %s
        ORDER BY created_at DESC
        """,
        (artisan_id, status),
    ).fetchall()


def advance(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    order_id: UUID,
    to_status: str,
) -> dict[str, Any]:
    """Advance an order by exactly one forward step after locking the row."""
    if to_status not in _ORDER_STATUSES:
        raise ValueError(f"Invalid order status: {to_status!r}")

    current_row = conn.execute(
        """
        SELECT status
        FROM orders
        WHERE id = %s AND artisan_id = %s
        FOR UPDATE
        """,
        (order_id, artisan_id),
    ).fetchone()
    if current_row is None:
        raise LookupError(f"Order {order_id} not found for artisan")

    current_status = current_row["status"]
    if _NEXT_STATUS.get(current_status) != to_status:
        raise ValueError(f"Cannot advance order from {current_status!r} to {to_status!r}")

    updated = conn.execute(
        """
        UPDATE orders
        SET status = %s, updated_at = now()
        WHERE id = %s AND artisan_id = %s AND status = %s
        RETURNING *
        """,
        (to_status, order_id, artisan_id, current_status),
    ).fetchone()
    if updated is None:
        raise LookupError(f"Order {order_id} not found for artisan")
    return updated


def decline(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    order_id: UUID,
    *,
    reason: str | None = None,
    razorpay_refund_id: str | None = None,
    refunded_at: datetime | None = None,
) -> dict[str, Any]:
    """Decline a PENDING order and record any Razorpay refund metadata."""
    current_row = conn.execute(
        """
        SELECT status
        FROM orders
        WHERE id = %s AND artisan_id = %s
        FOR UPDATE
        """,
        (order_id, artisan_id),
    ).fetchone()
    if current_row is None:
        raise LookupError(f"Order {order_id} not found for artisan")

    current_status = current_row["status"]
    if current_status != "PENDING":
        raise ValueError(f"Cannot decline order in status {current_status!r}")

    updated = conn.execute(
        """
        UPDATE orders
        SET status = 'DECLINED',
            decline_reason = %s,
            razorpay_refund_id = %s,
            refunded_at = %s,
            updated_at = now()
        WHERE id = %s AND artisan_id = %s AND status = 'PENDING'
        RETURNING *
        """,
        (reason, razorpay_refund_id, refunded_at, order_id, artisan_id),
    ).fetchone()
    if updated is None:
        raise LookupError(f"Order {order_id} not found for artisan")
    return updated
