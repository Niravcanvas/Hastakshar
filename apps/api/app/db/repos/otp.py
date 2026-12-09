from datetime import datetime
from typing import Any
from uuid import UUID

import psycopg


def create_challenge(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    phone: str,
    code_hash: str,
    expires_at: datetime,
    challenge_id: UUID | None = None,
) -> dict[str, Any]:
    """Create a new OTP challenge row."""
    if challenge_id is None:
        row = conn.execute(
            """
            INSERT INTO otp_challenges (phone, code_hash, expires_at)
            VALUES (%s, %s, %s)
            RETURNING *
            """,
            (phone, code_hash, expires_at),
        ).fetchone()
    else:
        row = conn.execute(
            """
            INSERT INTO otp_challenges (id, phone, code_hash, expires_at)
            VALUES (%s, %s, %s, %s)
            RETURNING *
            """,
            (challenge_id, phone, code_hash, expires_at),
        ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create OTP challenge.")
    return row


def get_challenge(
    conn: psycopg.Connection[dict[str, Any]],
    challenge_id: UUID,
) -> dict[str, Any] | None:
    """Fetch an OTP challenge by ID."""
    return conn.execute(
        """
        SELECT *
        FROM otp_challenges
        WHERE id = %s
        """,
        (challenge_id,),
    ).fetchone()


def increment_attempts(
    conn: psycopg.Connection[dict[str, Any]],
    challenge_id: UUID,
) -> dict[str, Any] | None:
    """Increment failed attempt counter on an unconsumed OTP challenge."""
    return conn.execute(
        """
        UPDATE otp_challenges
        SET attempts = attempts + 1
        WHERE id = %s AND consumed_at IS NULL
        RETURNING *
        """,
        (challenge_id,),
    ).fetchone()


def consume_challenge(
    conn: psycopg.Connection[dict[str, Any]],
    challenge_id: UUID,
    code_hash: str,
    *,
    max_attempts: int = 5,
) -> dict[str, Any] | None:
    """Atomically mark an OTP challenge consumed when unexpired and code matches."""
    return conn.execute(
        """
        UPDATE otp_challenges
        SET consumed_at = now(), attempts = attempts + 1
        WHERE id = %s
          AND consumed_at IS NULL
          AND expires_at > now()
          AND attempts < %s
          AND code_hash = %s
        RETURNING *
        """,
        (challenge_id, max_attempts, code_hash),
    ).fetchone()
