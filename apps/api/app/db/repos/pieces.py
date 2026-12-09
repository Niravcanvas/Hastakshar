from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

_UNAPPROVED_STAGES = frozenset({"DRAFT", "PHOTOS_OK", "STORY_OK", "LISTING_OK", "PRICED"})
_APPROVED_STAGES = frozenset({"APPROVED", "PUBLISHED", "SOLD"})
_ALL_STAGES = _UNAPPROVED_STAGES | _APPROVED_STAGES
_KIND_FOR_STAGE = {"APPROVED": "price", "PUBLISHED": "publish", "SOLD": "order_accept"}

_JSONB_FIELDS = frozenset({"attributes", "claims", "photos", "cost_inputs", "market_band"})

_FIELD_ASSIGNMENTS: dict[str, str] = {
    "title": "title = %s",
    "attributes": "attributes = %s",
    "claims": "claims = %s",
    "photos": "photos = %s",
    "story_native": "story_native = %s",
    "story_en": "story_en = %s",
    "craft_terms": "craft_terms = %s",
    "cost_inputs": "cost_inputs = %s",
    "cost_floor_inr": "cost_floor_inr = %s",
    "market_band": "market_band = %s",
    "price_inr": "price_inr = %s",
    "truth_lock_passed": "truth_lock_passed = %s",
}


def _to_jsonb(value: Any) -> Any:
    if value is None or isinstance(value, Jsonb):
        return value
    return Jsonb(value)


def create(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    title: str | None = None,
) -> dict[str, Any]:
    """Insert a new DRAFT piece for an artisan."""
    row = conn.execute(
        """
        INSERT INTO pieces (artisan_id, title)
        VALUES (%s, %s)
        RETURNING *
        """,
        (artisan_id, title),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create piece.")
    return row


def get(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    piece_id: UUID,
) -> dict[str, Any] | None:
    """Fetch a single piece scoped to the artisan."""
    return conn.execute(
        """
        SELECT *
        FROM pieces
        WHERE id = %s AND artisan_id = %s
        """,
        (piece_id, artisan_id),
    ).fetchone()


def list_for_artisan(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    *,
    stage: str | None = None,
) -> list[dict[str, Any]]:
    """List all pieces for an artisan, optionally filtered by stage."""
    if stage is None:
        return conn.execute(
            """
            SELECT *
            FROM pieces
            WHERE artisan_id = %s
            ORDER BY created_at DESC
            """,
            (artisan_id,),
        ).fetchall()

    if stage not in _ALL_STAGES:
        raise ValueError(f"Invalid piece stage: {stage!r}")

    return conn.execute(
        """
        SELECT *
        FROM pieces
        WHERE artisan_id = %s AND stage = %s
        ORDER BY created_at DESC
        """,
        (artisan_id, stage),
    ).fetchall()


def update_fields(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    piece_id: UUID,
    /,
    **fields: Any,
) -> dict[str, Any] | None:
    """Update allowlisted mutable fields on a piece scoped to the artisan."""
    for key in fields:
        if key not in _FIELD_ASSIGNMENTS:
            raise ValueError(f"Field {key!r} is not allowed in update_fields")

    if not fields:
        return get(conn, artisan_id, piece_id)

    assignments = [_FIELD_ASSIGNMENTS[key] for key in fields]
    assignments.append("updated_at = now()")
    params: list[Any] = [
        _to_jsonb(value) if key in _JSONB_FIELDS else value
        for key, value in fields.items()
    ]
    params.extend([piece_id, artisan_id])

    query = (
        "UPDATE pieces SET "
        + ", ".join(assignments)
        + " WHERE id = %s AND artisan_id = %s RETURNING *"
    )
    return conn.execute(query, tuple(params)).fetchone()


def set_stage_unapproved(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    piece_id: UUID,
    stage: str,
) -> dict[str, Any] | None:
    """Move a piece to a pre-approval stage."""
    if stage not in _UNAPPROVED_STAGES:
        raise ValueError(f"Stage {stage!r} is not permitted in set_stage_unapproved")

    return conn.execute(
        """
        UPDATE pieces
        SET stage = %s, updated_at = now()
        WHERE id = %s AND artisan_id = %s
        RETURNING *
        """,
        (stage, piece_id, artisan_id),
    ).fetchone()


def set_stage_from_approved_proposal(
    conn: psycopg.Connection[dict[str, Any]],
    artisan_id: UUID,
    piece_id: UUID,
    proposal_id: UUID,
    stage: str,
) -> dict[str, Any]:
    """Advance a piece to APPROVED, PUBLISHED, or SOLD only with a HAAN-approved proposal."""
    if stage not in _APPROVED_STAGES:
        raise ValueError(f"Stage {stage!r} is not permitted in set_stage_from_approved_proposal")

    row = conn.execute(
        """
        UPDATE pieces
        SET stage = %s, updated_at = now()
        FROM proposals AS p
        WHERE pieces.id = %s
          AND pieces.artisan_id = %s
          AND p.id = %s
          AND p.artisan_id = %s
          AND p.piece_id = pieces.id
          AND p.kind = %s
          AND p.status = 'approved'
          AND EXISTS (
              SELECT 1
              FROM approvals AS a
              WHERE a.proposal_id = p.id
                AND a.artisan_id = %s
                AND a.decision = 'HAAN'
                AND a.payload_hash = p.payload_hash
          )
        RETURNING pieces.*
        """,
        (stage, piece_id, artisan_id, proposal_id, artisan_id, _KIND_FOR_STAGE[stage], artisan_id),
    ).fetchone()
    if row is None:
        raise PermissionError(
            "Stage transition requires an approved proposal with a matching HAAN approval record"
        )
    return row
