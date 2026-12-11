from datetime import datetime
from typing import Any
from uuid import UUID

import psycopg


def claim_inbound_message(
    conn: psycopg.Connection[dict[str, Any]],
    message_id: str,
    *,
    artisan_id: UUID | None = None,
) -> bool:
    """Atomically claim an inbound WhatsApp message_id; return False on redelivery."""
    clean_id = message_id.strip()
    if not clean_id:
        raise ValueError("message_id must not be empty")
    row = conn.execute(
        """
        INSERT INTO whatsapp_inbound_messages (message_id, artisan_id)
        VALUES (%s, %s)
        ON CONFLICT (message_id) DO NOTHING
        RETURNING message_id
        """,
        (clean_id, artisan_id),
    ).fetchone()
    return row is not None


def release_inbound_message(
    conn: psycopg.Connection[dict[str, Any]],
    message_id: str,
) -> None:
    """Release an inbound message claim so a failed turn can be retried by Meta."""
    clean_id = message_id.strip()
    if not clean_id:
        return
    conn.execute(
        """
        DELETE FROM whatsapp_inbound_messages
        WHERE message_id = %s
        """,
        (clean_id,),
    )


def is_proposal_delivered(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    proposal_id: UUID,
    payload_hash: str,
    *,
    sent_at: datetime | None,
) -> bool:
    """Return True only when this exact proposal reached the chat before the reply was sent."""
    if sent_at is None:
        return False
    row = conn.execute(
        """
        SELECT 1
        FROM whatsapp_proposal_deliveries
        WHERE artisan_id = %s AND proposal_id = %s AND payload_hash = %s
            AND delivered_at <= %s
        LIMIT 1
        """,
        (artisan_id, proposal_id, payload_hash, sent_at),
    ).fetchone()
    return row is not None


def record_proposal_delivery(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    proposal_id: UUID,
    payload_hash: str,
    wa_message_id: str | None = None,
) -> dict[str, Any]:
    """Record that an exact proposal id and payload_hash was delivered to WhatsApp."""
    row = conn.execute(
        """
        INSERT INTO whatsapp_proposal_deliveries (
            artisan_id,
            proposal_id,
            payload_hash,
            wa_message_id
        )
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (artisan_id, proposal_id, payload_hash) DO UPDATE
            SET wa_message_id = COALESCE(
                EXCLUDED.wa_message_id,
                whatsapp_proposal_deliveries.wa_message_id
            )
        RETURNING *
        """,
        (artisan_id, proposal_id, payload_hash, wa_message_id),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to record WhatsApp proposal delivery.")
    return row
