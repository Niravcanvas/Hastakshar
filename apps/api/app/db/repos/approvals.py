from typing import Any
from uuid import UUID

import psycopg

_VALID_DECISIONS = frozenset({"HAAN", "NA", "UNCLEAR"})
_VALID_CHANNELS = frozenset({"voice", "button", "pwa", "whatsapp"})


def append(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    proposal_id: UUID,
    payload_hash: str,
    decision: str,
    utterance_native: str | None = None,
    audio_key: str | None = None,
    channel: str = "voice",
) -> dict[str, Any]:
    """Append an immutable approval decision record for a proposal."""
    if decision not in _VALID_DECISIONS:
        raise ValueError(f"Invalid approval decision: {decision!r}")
    if channel not in _VALID_CHANNELS:
        raise ValueError(f"Invalid approval channel: {channel!r}")

    row = conn.execute(
        """
        INSERT INTO approvals (
            artisan_id,
            proposal_id,
            payload_hash,
            decision,
            utterance_native,
            audio_key,
            channel
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            artisan_id,
            proposal_id,
            payload_hash,
            decision,
            utterance_native,
            audio_key,
            channel,
        ),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to append approval.")
    return row


def list_for_proposal(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    proposal_id: UUID,
) -> list[dict[str, Any]]:
    """List approval records for a proposal scoped to the artisan."""
    return conn.execute(
        """
        SELECT *
        FROM approvals
        WHERE artisan_id = %s AND proposal_id = %s
        ORDER BY created_at ASC
        """,
        (artisan_id, proposal_id),
    ).fetchall()
