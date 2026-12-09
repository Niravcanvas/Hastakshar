from typing import Any
from uuid import UUID

import psycopg

_FIELD_ASSIGNMENTS: dict[str, str] = {
    "name_native": "name_native = %s",
    "name_en": "name_en = %s",
    "locale": "locale = %s",
    "village": "village = %s",
    "cluster": "cluster = %s",
    "cluster_native": "cluster_native = %s",
    "craft": "craft = %s",
    "looms": "looms = %s",
    "days_per_piece_default": "days_per_piece_default = %s",
    "wage_rate_inr_hr": "wage_rate_inr_hr = %s",
}


def get(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
) -> dict[str, Any] | None:
    """Fetch a single artisan row by artisan_id."""
    return conn.execute(
        """
        SELECT *
        FROM artisans
        WHERE id = %s
        """,
        (artisan_id,),
    ).fetchone()


def get_by_phone(
    conn: psycopg.Connection[dict[str, Any]],
    phone: str,
) -> dict[str, Any] | None:
    """Fetch an artisan row by E.164 phone number."""
    return conn.execute(
        """
        SELECT *
        FROM artisans
        WHERE phone = %s
        """,
        (phone,),
    ).fetchone()


def create_if_absent(
    conn: psycopg.Connection[dict[str, Any]],
    phone: str,
) -> tuple[dict[str, Any], bool]:
    """Insert an artisan by phone on first verify, returning (row, is_new)."""
    inserted = conn.execute(
        """
        INSERT INTO artisans (phone)
        VALUES (%s)
        ON CONFLICT (phone) DO NOTHING
        RETURNING *
        """,
        (phone,),
    ).fetchone()
    if inserted is not None:
        return inserted, True

    existing = get_by_phone(conn, phone)
    if existing is None:
        raise RuntimeError("Failed to create or fetch artisan by phone.")
    return existing, False


def update_profile(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    /,
    **fields: Any,
) -> dict[str, Any] | None:
    """Update allowlisted profile fields for a single artisan."""
    for key in fields:
        if key not in _FIELD_ASSIGNMENTS:
            raise ValueError(f"Field {key!r} is not allowed in update_profile")

    if not fields:
        return get(conn, artisan_id)

    assignments = [_FIELD_ASSIGNMENTS[key] for key in fields]
    assignments.append("updated_at = now()")
    params: list[Any] = list(fields.values())
    params.append(artisan_id)

    stmt = "UPDATE artisans SET " + ", ".join(assignments) + " WHERE id = %s RETURNING *"
    return conn.execute(stmt, tuple(params)).fetchone()
