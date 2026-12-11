from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg


def create(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    piece_id: UUID,
    razorpay_order_id: str,
    buyer_name: str,
    buyer_contact: str,
    amount_inr: Decimal,
    amount_paise: int,
    currency: str = "INR",
) -> dict[str, Any]:
    """Record a CREATED Razorpay test-mode checkout order scoped to an artisan."""
    if isinstance(amount_inr, float):
        raise TypeError("amount_inr must be Decimal, not float")
    if amount_inr <= 0 or amount_paise <= 0:
        raise ValueError("Checkout amount must be positive")

    row = conn.execute(
        """
        INSERT INTO checkout_orders (
            artisan_id,
            piece_id,
            razorpay_order_id,
            buyer_name,
            buyer_contact,
            amount_inr,
            amount_paise,
            currency
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            artisan_id,
            piece_id,
            razorpay_order_id,
            buyer_name,
            buyer_contact,
            amount_inr,
            amount_paise,
            currency,
        ),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create checkout order.")
    return row


def has_paid_for_piece(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    piece_id: UUID,
) -> bool:
    """Return True if this piece already has a PAID checkout order for this artisan."""
    row = conn.execute(
        """
        SELECT id
        FROM checkout_orders
        WHERE artisan_id = %s AND piece_id = %s AND status = 'PAID'
        LIMIT 1
        """,
        (artisan_id, piece_id),
    ).fetchone()
    return row is not None


def mark_paid(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    checkout_id: UUID,
    *,
    razorpay_payment_id: str,
    order_id: UUID,
) -> dict[str, Any] | None:
    """Mark a CREATED checkout order as PAID and link its created PENDING order."""
    return conn.execute(
        """
        UPDATE checkout_orders
        SET status = 'PAID',
            razorpay_payment_id = %s,
            order_id = %s,
            paid_at = now(),
            updated_at = now()
        WHERE id = %s AND artisan_id = %s AND status = 'CREATED'
        RETURNING *
        """,
        (razorpay_payment_id, order_id, checkout_id, artisan_id),
    ).fetchone()


def mark_refunded(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    order_id: UUID,
) -> dict[str, Any] | None:
    """Mark a PAID checkout order as REFUNDED when its linked order is declined."""
    return conn.execute(
        """
        UPDATE checkout_orders
        SET status = 'REFUNDED',
            updated_at = now()
        WHERE order_id = %s AND artisan_id = %s AND status = 'PAID'
        RETURNING *
        """,
        (order_id, artisan_id),
    ).fetchone()
