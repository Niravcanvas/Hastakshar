from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb


def append(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    agent_name: str,
    *,
    session_id: UUID | None = None,
    piece_id: UUID | None = None,
    latency_ms: int | None = None,
    tokens: int | None = None,
    input_text: str | None = None,
    output_text: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append an agent execution event scoped to the artisan."""
    if latency_ms is not None and latency_ms < 0:
        raise ValueError("latency_ms must be non-negative")
    if tokens is not None and tokens < 0:
        raise ValueError("tokens must be non-negative")

    raw_meta = metadata if metadata is not None else {}
    meta_json = raw_meta if isinstance(raw_meta, Jsonb) else Jsonb(raw_meta)
    row = conn.execute(
        """
        INSERT INTO agent_events (
            artisan_id,
            session_id,
            piece_id,
            agent_name,
            latency_ms,
            tokens,
            input_text,
            output_text,
            metadata
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            artisan_id,
            session_id,
            piece_id,
            agent_name,
            latency_ms,
            tokens,
            input_text,
            output_text,
            meta_json,
        ),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to append agent event.")
    return row


def recent(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Fetch the most recent agent events for an artisan."""
    if limit <= 0:
        raise ValueError("limit must be positive")

    return conn.execute(
        """
        SELECT *
        FROM agent_events
        WHERE artisan_id = %s
        ORDER BY created_at DESC
        LIMIT %s
        """,
        (artisan_id, limit),
    ).fetchall()
