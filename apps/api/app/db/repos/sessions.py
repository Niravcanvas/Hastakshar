from typing import Any
from uuid import UUID

import psycopg

_VALID_ROLES = frozenset({"user", "assistant", "system"})


def create(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    active_piece_id: UUID | None = None,
    locale: str = "hi-IN",
    channel: str = "pwa",
) -> dict[str, Any]:
    """Create a conversation session for an artisan."""
    row = conn.execute(
        """
        INSERT INTO sessions (artisan_id, active_piece_id, locale, channel)
        VALUES (%s, %s, %s, %s)
        RETURNING *
        """,
        (artisan_id, active_piece_id, locale, channel),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create session.")
    return row


def get(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    session_id: UUID,
) -> dict[str, Any] | None:
    """Fetch a single session scoped to the artisan."""
    return conn.execute(
        """
        SELECT *
        FROM sessions
        WHERE id = %s AND artisan_id = %s
        """,
        (session_id, artisan_id),
    ).fetchone()


def get_latest_for_channel(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    channel: str,
) -> dict[str, Any] | None:
    """Fetch the most recent session for an artisan on a specific channel."""
    return conn.execute(
        """
        SELECT *
        FROM sessions
        WHERE artisan_id = %s AND channel = %s
        ORDER BY created_at DESC
        LIMIT 1
        """,
        (artisan_id, channel),
    ).fetchone()


def add_message(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    session_id: UUID,
    *,
    role: str,
    content_native: str,
    content_en: str | None = None,
    locale: str = "hi-IN",
    agent_name: str | None = None,
) -> dict[str, Any]:
    """Append a message to a session scoped to the artisan."""
    if role not in _VALID_ROLES:
        raise ValueError(f"Invalid message role: {role!r}")

    row = conn.execute(
        """
        INSERT INTO messages (
            artisan_id,
            session_id,
            role,
            content_native,
            content_en,
            locale,
            agent_name
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (artisan_id, session_id, role, content_native, content_en, locale, agent_name),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to add message.")
    return row


def recent_messages(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    session_id: UUID,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Fetch recent messages in a session scoped to the artisan."""
    if limit <= 0:
        raise ValueError("limit must be positive")

    return conn.execute(
        """
        SELECT *
        FROM messages
        WHERE artisan_id = %s AND session_id = %s
        ORDER BY created_at DESC
        LIMIT %s
        """,
        (artisan_id, session_id, limit),
    ).fetchall()
