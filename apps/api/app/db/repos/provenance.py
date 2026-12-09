from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb


def append(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    piece_id: UUID,
    record: dict[str, Any],
    signature: str,
    key_id: str,
) -> dict[str, Any]:
    """Append an immutable signed provenance record for an artisan's piece."""
    record_json = record if isinstance(record, Jsonb) else Jsonb(record)
    row = conn.execute(
        """
        INSERT INTO provenance (artisan_id, piece_id, record, signature, key_id)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING *
        """,
        (artisan_id, piece_id, record_json, signature, key_id),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to append provenance record.")
    return row


def get_for_piece(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    piece_id: UUID,
) -> dict[str, Any] | None:
    """Fetch the latest provenance record for a piece scoped to the artisan."""
    return conn.execute(
        """
        SELECT *
        FROM provenance
        WHERE artisan_id = %s AND piece_id = %s
        ORDER BY created_at DESC
        LIMIT 1
        """,
        (artisan_id, piece_id),
    ).fetchone()
