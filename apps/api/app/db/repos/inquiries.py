from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

_VALID_STATUSES = frozenset({"PENDING", "COUNTER_PROPOSED", "APPROVED", "REJECTED", "EXPIRED"})


def _to_jsonb(value: dict[str, Any] | Jsonb) -> Jsonb:
    return value if isinstance(value, Jsonb) else Jsonb(value)


def create(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    piece_id: UUID,
    buyer: str,
    qty: int,
    offered_price_inr: Decimal | float | int,
    requested_days: int,
    capacity_audit: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a bulk inquiry for an artisan's piece."""
    if qty <= 0:
        raise ValueError("qty must be positive")
    if requested_days <= 0:
        raise ValueError("requested_days must be positive")
    if offered_price_inr < 0:
        raise ValueError("offered_price_inr must be non-negative")

    audit_json = _to_jsonb(capacity_audit if capacity_audit is not None else {})
    row = conn.execute(
        """
        INSERT INTO inquiries (
            artisan_id,
            piece_id,
            buyer,
            qty,
            offered_price_inr,
            requested_days,
            capacity_audit
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            artisan_id,
            piece_id,
            buyer,
            qty,
            offered_price_inr,
            requested_days,
            audit_json,
        ),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create inquiry.")
    return row


def get(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    inquiry_id: UUID,
) -> dict[str, Any] | None:
    """Fetch a single inquiry scoped to the artisan."""
    return conn.execute(
        """
        SELECT *
        FROM inquiries
        WHERE id = %s AND artisan_id = %s
        """,
        (inquiry_id, artisan_id),
    ).fetchone()


def list_for_artisan(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """List inquiries for an artisan, optionally filtered by status."""
    if status is None:
        return conn.execute(
            """
            SELECT *
            FROM inquiries
            WHERE artisan_id = %s
            ORDER BY created_at DESC
            """,
            (artisan_id,),
        ).fetchall()

    if status not in _VALID_STATUSES:
        raise ValueError(f"Invalid inquiry status: {status!r}")

    return conn.execute(
        """
        SELECT *
        FROM inquiries
        WHERE artisan_id = %s AND status = %s
        ORDER BY created_at DESC
        """,
        (artisan_id, status),
    ).fetchall()


def set_status(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    inquiry_id: UUID,
    status: str,
) -> dict[str, Any] | None:
    """Update an inquiry's status within the allowed 0001 status set."""
    if status not in _VALID_STATUSES:
        raise ValueError(f"Invalid inquiry status: {status!r}")

    return conn.execute(
        """
        UPDATE inquiries
        SET status = %s, updated_at = now()
        WHERE id = %s AND artisan_id = %s
        RETURNING *
        """,
        (status, inquiry_id, artisan_id),
    ).fetchone()


def set_counter_offer(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    inquiry_id: UUID,
    counter_offer: dict[str, Any],
    *,
    capacity_audit: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Store a drafted counter-offer (and optional capacity audit) on an inquiry."""
    offer_json = _to_jsonb(counter_offer)
    if capacity_audit is None:
        return conn.execute(
            """
            UPDATE inquiries
            SET counter_offer = %s, updated_at = now()
            WHERE id = %s AND artisan_id = %s
            RETURNING *
            """,
            (offer_json, inquiry_id, artisan_id),
        ).fetchone()

    return conn.execute(
        """
        UPDATE inquiries
        SET counter_offer = %s, capacity_audit = %s, updated_at = now()
        WHERE id = %s AND artisan_id = %s
        RETURNING *
        """,
        (offer_json, _to_jsonb(capacity_audit), inquiry_id, artisan_id),
    ).fetchone()
