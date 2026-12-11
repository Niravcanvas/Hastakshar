from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from app.domain.approval import payload_hash as compute_payload_hash

_VALID_KINDS = frozenset({"price", "publish", "counter_offer", "order_accept", "deadline"})
_DECIDED_STATUSES = frozenset({"approved", "rejected", "expired"})


def create_pending(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    piece_id: UUID | None = None,
    inquiry_id: UUID | None = None,
    kind: str,
    payload: dict[str, Any],
    payload_hash: str,
    spoken_summary: str,
) -> dict[str, Any]:
    """Insert a pending proposal, letting unique-pending violations propagate."""
    if kind not in _VALID_KINDS:
        raise ValueError(f"Invalid proposal kind: {kind!r}")
    if compute_payload_hash(payload) != payload_hash:
        raise ValueError("payload_hash does not match payload")

    json_payload = payload if isinstance(payload, Jsonb) else Jsonb(payload)
    row = conn.execute(
        """
        INSERT INTO proposals (
            artisan_id,
            piece_id,
            inquiry_id,
            kind,
            payload,
            payload_hash,
            spoken_summary,
            status
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending')
        RETURNING *
        """,
        (
            artisan_id,
            piece_id,
            inquiry_id,
            kind,
            json_payload,
            payload_hash,
            spoken_summary,
        ),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create proposal.")
    return row


def get_pending(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
) -> dict[str, Any] | None:
    """Fetch the artisan's single active pending proposal, if any."""
    return conn.execute(
        """
        SELECT *
        FROM proposals
        WHERE artisan_id = %s AND status = 'pending'
        """,
        (artisan_id,),
    ).fetchone()


def get(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    proposal_id: UUID,
) -> dict[str, Any] | None:
    """Fetch a single proposal scoped to the artisan."""
    return conn.execute(
        """
        SELECT *
        FROM proposals
        WHERE id = %s AND artisan_id = %s
        """,
        (proposal_id, artisan_id),
    ).fetchone()


def find_approved_order_accept(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    order_id: UUID,
) -> dict[str, Any] | None:
    """Fetch the latest HAAN-approved order_accept proposal naming order_id."""
    return conn.execute(
        """
        SELECT p.*
        FROM proposals AS p
        WHERE p.artisan_id = %s
          AND p.kind = 'order_accept'
          AND p.status = 'approved'
          AND p.payload->>'order_id' = %s
          AND EXISTS (
              SELECT 1
              FROM approvals AS a
              WHERE a.proposal_id = p.id
                AND a.artisan_id = p.artisan_id
                AND a.decision = 'HAAN'
                AND a.payload_hash = p.payload_hash
          )
        ORDER BY p.decided_at DESC NULLS LAST, p.created_at DESC
        LIMIT 1
        """,
        (artisan_id, str(order_id)),
    ).fetchone()


def find_approved_counter_offer(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    inquiry_id: UUID,
) -> dict[str, Any] | None:
    """Fetch the latest HAAN-approved counter_offer proposal naming inquiry_id."""
    return conn.execute(
        """
        SELECT p.*
        FROM proposals AS p
        WHERE p.artisan_id = %s
          AND p.kind = 'counter_offer'
          AND p.status = 'approved'
          AND p.payload->>'inquiry_id' = %s
          AND EXISTS (
              SELECT 1
              FROM approvals AS a
              WHERE a.proposal_id = p.id
                AND a.artisan_id = p.artisan_id
                AND a.decision = 'HAAN'
                AND a.payload_hash = p.payload_hash
          )
        ORDER BY p.decided_at DESC NULLS LAST, p.created_at DESC
        LIMIT 1
        """,
        (artisan_id, str(inquiry_id)),
    ).fetchone()


def mark_decided(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    proposal_id: UUID,
    status: str,
) -> dict[str, Any]:
    """Transition a pending proposal to approved, rejected, or expired."""
    if status not in _DECIDED_STATUSES:
        raise ValueError(f"Invalid decided status: {status!r}")

    row = conn.execute(
        """
        UPDATE proposals
        SET status = %s, decided_at = now()
        WHERE id = %s AND artisan_id = %s AND status = 'pending'
          AND (
              %s <> 'approved'
              OR EXISTS (
                  SELECT 1
                  FROM approvals AS a
                  WHERE a.proposal_id = proposals.id
                    AND a.artisan_id = proposals.artisan_id
                    AND a.decision = 'HAAN'
                    AND a.payload_hash = proposals.payload_hash
              )
          )
        RETURNING *
        """,
        (status, proposal_id, artisan_id, status),
    ).fetchone()
    if row is None:
        raise LookupError(f"Pending proposal {proposal_id} not found for artisan")
    return row
