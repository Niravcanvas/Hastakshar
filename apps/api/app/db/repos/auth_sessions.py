from datetime import datetime
from typing import Any
from uuid import UUID

import psycopg


def create(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    token_hash: str,
    expires_at: datetime,
) -> dict[str, Any]:
    """Create a hashed bearer auth session scoped to an artisan."""
    row = conn.execute(
        """
        INSERT INTO auth_sessions (artisan_id, token_hash, expires_at)
        VALUES (%s, %s, %s)
        RETURNING *
        """,
        (artisan_id, token_hash, expires_at),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create auth session.")
    return row


def get_active_with_artisan(
    conn: psycopg.Connection[dict[str, Any]],
    token_hash: str,
) -> dict[str, Any] | None:
    """Resolve an active, non-revoked, non-expired session to its artisan row."""
    return conn.execute(
        """
        SELECT
            a.*,
            s.id AS session_id,
            s.expires_at AS session_expires_at
        FROM auth_sessions AS s
        JOIN artisans AS a ON a.id = s.artisan_id
        WHERE s.token_hash = %s
          AND s.revoked_at IS NULL
          AND s.expires_at > now()
        """,
        (token_hash,),
    ).fetchone()


def revoke(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    token_hash: str,
) -> dict[str, Any] | None:
    """Revoke an active auth session belonging to an artisan."""
    return conn.execute(
        """
        UPDATE auth_sessions
        SET revoked_at = now()
        WHERE artisan_id = %s
          AND token_hash = %s
          AND revoked_at IS NULL
        RETURNING *
        """,
        (artisan_id, token_hash),
    ).fetchone()
