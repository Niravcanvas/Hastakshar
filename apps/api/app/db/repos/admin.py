"""Read-only aggregate queries for the judge admin console (cross-artisan counts only)."""

from datetime import datetime
from typing import Any
from uuid import UUID

import psycopg


def admin_overview_counts(conn: psycopg.Connection[dict[str, Any]]) -> dict[str, Any]:
    """Return aggregate cross-artisan counts for the judge console."""
    row = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM artisans) AS artisans_count,
            (SELECT COUNT(*) FROM pieces) AS pieces_count,
            (SELECT COUNT(*) FROM pieces WHERE stage = 'PUBLISHED') AS published_pieces_count,
            (SELECT COUNT(*) FROM approvals WHERE decision = 'HAAN') AS approvals_haan_count,
            (SELECT COUNT(*) FROM approvals WHERE decision = 'NA') AS approvals_na_count,
            (SELECT COUNT(*) FROM orders) AS orders_count,
            (SELECT COUNT(*) FROM inquiries) AS inquiries_count,
            (SELECT COUNT(*) FROM provenance) AS provenance_count
        """
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to read admin overview counts.")
    return row


def admin_piece_stage_counts(conn: psycopg.Connection[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return piece counts grouped by stage across all artisans."""
    return conn.execute(
        """
        SELECT stage, COUNT(*) AS count
        FROM pieces
        GROUP BY stage
        ORDER BY stage
        """
    ).fetchall()


def admin_approval_decision_counts(
    conn: psycopg.Connection[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return approval counts grouped by decision across all artisans."""
    return conn.execute(
        """
        SELECT decision, COUNT(*) AS count
        FROM approvals
        GROUP BY decision
        ORDER BY decision
        """
    ).fetchall()


def admin_order_status_counts(conn: psycopg.Connection[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return order counts grouped by status across all artisans."""
    return conn.execute(
        """
        SELECT status, COUNT(*) AS count
        FROM orders
        GROUP BY status
        ORDER BY status
        """
    ).fetchall()


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def admin_get_artisan_detail(
    conn: psycopg.Connection[dict[str, Any]],
    target_id: UUID | None = None,
) -> dict[str, Any] | None:
    """Fetch a single artisan row with aggregate counts for admin detail."""
    return conn.execute(
        """
        SELECT
            art.*,
            (SELECT COUNT(*) FROM pieces AS pc WHERE pc.artisan_id = art.id) AS pieces_count,
            (
                SELECT COUNT(*) FROM pieces AS pc
                WHERE pc.artisan_id = art.id AND pc.stage = 'PUBLISHED'
            ) AS published_count,
            (SELECT COUNT(*) FROM proposals AS pr WHERE pr.artisan_id = art.id) AS proposals_total,
            (
                SELECT COUNT(*) FROM proposals AS pr
                WHERE pr.artisan_id = art.id AND pr.status IN ('approved', 'rejected')
            ) AS proposals_answered,
            (SELECT COUNT(*) FROM orders AS ord WHERE ord.artisan_id = art.id) AS orders_count,
            (
                SELECT COUNT(*) FROM qr_scans AS qs WHERE qs.artisan_id = art.id
            ) AS card_scans_count
        FROM artisans AS art
        WHERE art.id = %s
        """,
        (target_id,),
    ).fetchone()


def admin_artisan_pieces(
    conn: psycopg.Connection[dict[str, Any]],
    target_id: UUID | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List pieces belonging to a specific artisan for admin detail."""
    return conn.execute(
        """
        SELECT id, title, stage, price_inr, updated_at
        FROM pieces
        WHERE artisan_id = %s
        ORDER BY updated_at DESC, id DESC
        LIMIT %s
        """,
        (target_id, limit),
    ).fetchall()


def admin_artisan_recent_activity(
    conn: psycopg.Connection[dict[str, Any]],
    target_id: UUID | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """List recent agent events for a specific artisan for admin detail."""
    return conn.execute(
        """
        SELECT id, agent_name, latency_ms, input_text, output_text, created_at
        FROM agent_events
        WHERE artisan_id = %s
        ORDER BY created_at DESC, id DESC
        LIMIT %s
        """,
        (target_id, limit),
    ).fetchall()


def admin_list_pieces(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    stage: str | None = None,
    q: str | None = None,
    hide_fixtures: bool = True,
    cursor_ts: datetime | None = None,
    cursor_id: UUID | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List pieces across artisans with optional stage, search, fixture, and cursor filters."""
    clauses: list[str] = ["1=1"]
    params: list[Any] = []
    if hide_fixtures:
        clauses.append("pc.is_fixture = FALSE")
        clauses.append("art.is_fixture = FALSE")
    if stage and stage.strip():
        clauses.append("pc.stage = %s")
        params.append(stage.strip())
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        clauses.append(
            "(COALESCE(pc.title, '') ILIKE %s OR COALESCE(art.name_en, '') ILIKE %s "
            "OR COALESCE(art.name_native, '') ILIKE %s OR COALESCE(art.craft, '') ILIKE %s)"
        )
        params.extend([pattern, pattern, pattern, pattern])
    if cursor_ts is not None and cursor_id is not None:
        clauses.append("(pc.updated_at, pc.id) < (%s, %s)")
        params.extend([cursor_ts, cursor_id])
    params.append(limit + 1)

    stmt = (
        "SELECT pc.id, pc.title, pc.artisan_id, pc.stage, pc.truth_lock_passed, "
        "pc.claims, pc.cost_floor_inr, pc.price_inr, pc.updated_at, "
        "art.name_en AS artisan_name_en, art.name_native AS artisan_name_native "
        "FROM pieces AS pc "
        "JOIN artisans AS art ON art.id = pc.artisan_id "
        "WHERE " + " AND ".join(clauses) + " ORDER BY pc.updated_at DESC, pc.id DESC LIMIT %s"
    )
    return conn.execute(stmt, tuple(params)).fetchall()


def admin_get_piece_detail(
    conn: psycopg.Connection[dict[str, Any]],
    piece_id: UUID | None = None,
) -> dict[str, Any] | None:
    """Fetch a single piece joined with artisan metadata for admin detail."""
    return conn.execute(
        """
        SELECT
            pc.*,
            art.name_en AS artisan_name_en,
            art.name_native AS artisan_name_native,
            art.wage_rate_inr_hr AS artisan_wage_rate_inr_hr
        FROM pieces AS pc
        JOIN artisans AS art ON art.id = pc.artisan_id
        WHERE pc.id = %s
        """,
        (piece_id,),
    ).fetchone()


def admin_piece_proposals(
    conn: psycopg.Connection[dict[str, Any]],
    piece_id: UUID | None = None,
) -> list[dict[str, Any]]:
    """Fetch proposal and approval history for a piece."""
    return conn.execute(
        """
        SELECT
            pr.id,
            pr.kind,
            pr.spoken_summary,
            pr.status,
            pr.created_at,
            pr.decided_at,
            (
                SELECT ap.decision
                FROM approvals AS ap
                WHERE ap.proposal_id = pr.id AND ap.artisan_id = pr.artisan_id
                ORDER BY ap.created_at DESC
                LIMIT 1
            ) AS latest_decision
        FROM proposals AS pr
        WHERE pr.piece_id = %s
        ORDER BY pr.created_at DESC, pr.id DESC
        """,
        (piece_id,),
    ).fetchall()


def admin_piece_latest_provenance(
    conn: psycopg.Connection[dict[str, Any]],
    piece_id: UUID | None = None,
) -> dict[str, Any] | None:
    """Fetch the latest provenance record for a piece."""
    return conn.execute(
        """
        SELECT id, piece_id, artisan_id, record, signature, key_id, created_at
        FROM provenance
        WHERE piece_id = %s
        ORDER BY created_at DESC, id DESC
        LIMIT 1
        """,
        (piece_id,),
    ).fetchone()


def admin_list_pieces_with_claims(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    hide_fixtures: bool = True,
) -> list[dict[str, Any]]:
    """Fetch pieces that have claims along with artisan metadata."""
    clauses = ["pc.claims <> '[]'::jsonb"]
    if hide_fixtures:
        clauses.append("pc.is_fixture = FALSE")
        clauses.append("art.is_fixture = FALSE")
    stmt = (
        "SELECT pc.id, pc.title, pc.artisan_id, pc.stage, pc.claims, pc.updated_at, "
        "art.name_en AS artisan_name_en, art.name_native AS artisan_name_native "
        "FROM pieces AS pc "
        "JOIN artisans AS art ON art.id = pc.artisan_id "
        "WHERE " + " AND ".join(clauses) + " ORDER BY pc.updated_at DESC, pc.id DESC"
    )
    return conn.execute(stmt).fetchall()


def admin_list_provenance(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    hide_fixtures: bool = True,
    cursor_ts: datetime | None = None,
    cursor_id: UUID | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List signed provenance records joined with piece, artisan, and QR scan count."""
    clauses: list[str] = ["1=1"]
    params: list[Any] = []
    if hide_fixtures:
        clauses.append("pc.is_fixture = FALSE")
        clauses.append("art.is_fixture = FALSE")
    if cursor_ts is not None and cursor_id is not None:
        clauses.append("(pv.created_at, pv.id) < (%s, %s)")
        params.extend([cursor_ts, cursor_id])
    params.append(limit + 1)

    stmt = (
        "SELECT pv.id, pv.piece_id, pv.artisan_id, pv.record, pv.signature, pv.key_id, "
        "pv.created_at, pc.title AS piece_title, "
        "art.name_en AS artisan_name_en, art.name_native AS artisan_name_native, "
        "(SELECT COUNT(*) FROM qr_scans AS qs WHERE qs.piece_id = pv.piece_id) AS scans "
        "FROM provenance AS pv "
        "JOIN pieces AS pc ON pc.id = pv.piece_id AND pc.artisan_id = pv.artisan_id "
        "JOIN artisans AS art ON art.id = pv.artisan_id "
        "WHERE " + " AND ".join(clauses) + " ORDER BY pv.created_at DESC, pv.id DESC LIMIT %s"
    )
    return conn.execute(stmt, tuple(params)).fetchall()


def admin_qr_scans_last_4_days(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    hide_fixtures: bool = True,
) -> list[dict[str, Any]]:
    """Return daily QR scan counts over the last 4 days."""
    return conn.execute(
        """
        SELECT DATE(qs.scanned_at AT TIME ZONE 'UTC') AS day, COUNT(*) AS count
        FROM qr_scans AS qs
        JOIN pieces AS pc ON pc.id = qs.piece_id AND pc.artisan_id = qs.artisan_id
        JOIN artisans AS art ON art.id = qs.artisan_id
        WHERE qs.scanned_at >= (CURRENT_TIMESTAMP - INTERVAL '4 days')
          AND (%s = FALSE OR (pc.is_fixture = FALSE AND art.is_fixture = FALSE))
        GROUP BY DATE(qs.scanned_at AT TIME ZONE 'UTC')
        ORDER BY day ASC
        """,
        (hide_fixtures,),
    ).fetchall()


def admin_list_orders(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    order_status: str | None = None,
    q: str | None = None,
    hide_fixtures: bool = True,
    cursor_ts: datetime | None = None,
    cursor_id: UUID | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List orders across artisans with optional status, search, fixture, and cursor filters."""
    clauses: list[str] = ["1=1"]
    params: list[Any] = []
    if hide_fixtures:
        clauses.append("pc.is_fixture = FALSE")
        clauses.append("art.is_fixture = FALSE")
    if order_status and order_status.strip():
        clauses.append("ord.status = %s")
        params.append(order_status.strip())
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        clauses.append(
            "(COALESCE(pc.title, '') ILIKE %s OR COALESCE(art.name_en, '') ILIKE %s "
            "OR COALESCE(ord.buyer, '') ILIKE %s)"
        )
        params.extend([pattern, pattern, pattern])
    if cursor_ts is not None and cursor_id is not None:
        clauses.append("(ord.created_at, ord.id) < (%s, %s)")
        params.extend([cursor_ts, cursor_id])
    params.append(limit + 1)

    stmt = (
        "SELECT ord.id, ord.piece_id, ord.artisan_id, ord.buyer, ord.amount_inr, "
        "ord.channel, ord.status, ord.created_at, ord.updated_at, "
        "pc.title AS piece_title, "
        "art.name_en AS artisan_name_en, art.name_native AS artisan_name_native "
        "FROM orders AS ord "
        "JOIN pieces AS pc ON pc.id = ord.piece_id AND pc.artisan_id = ord.artisan_id "
        "JOIN artisans AS art ON art.id = ord.artisan_id "
        "WHERE " + " AND ".join(clauses) + " ORDER BY ord.created_at DESC, ord.id DESC LIMIT %s"
    )
    return conn.execute(stmt, tuple(params)).fetchall()


def admin_list_inquiries(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    inquiry_status: str | None = None,
    hide_fixtures: bool = True,
    cursor_ts: datetime | None = None,
    cursor_id: UUID | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List bulk inquiries across artisans with capacity and counter-offer context."""
    clauses: list[str] = ["1=1"]
    params: list[Any] = []
    if hide_fixtures:
        clauses.append("pc.is_fixture = FALSE")
        clauses.append("art.is_fixture = FALSE")
    if inquiry_status and inquiry_status.strip():
        clauses.append("inq.status = %s")
        params.append(inquiry_status.strip())
    if cursor_ts is not None and cursor_id is not None:
        clauses.append("(inq.created_at, inq.id) < (%s, %s)")
        params.extend([cursor_ts, cursor_id])
    params.append(limit + 1)

    stmt = (
        "SELECT inq.id, inq.piece_id, inq.artisan_id, inq.buyer, inq.qty, "
        "inq.offered_price_inr, inq.requested_days, inq.capacity_audit, "
        "inq.counter_offer, inq.status, inq.created_at, "
        "pc.title AS piece_title, pc.cost_floor_inr, "
        "art.looms, art.days_per_piece_default "
        "FROM inquiries AS inq "
        "JOIN pieces AS pc ON pc.id = inq.piece_id AND pc.artisan_id = inq.artisan_id "
        "JOIN artisans AS art ON art.id = inq.artisan_id "
        "WHERE " + " AND ".join(clauses) + " ORDER BY inq.created_at DESC, inq.id DESC LIMIT %s"
    )
    return conn.execute(stmt, tuple(params)).fetchall()


def admin_list_comparables(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    craft: str | None = None,
    q: str | None = None,
    hide_fixtures: bool = True,
    cursor_ts: datetime | None = None,
    cursor_id: UUID | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List market comparables with optional craft, search, fixture, and cursor filters."""
    clauses: list[str] = ["1=1"]
    params: list[Any] = []
    if hide_fixtures:
        clauses.append("is_fixture = FALSE")
    if craft and craft.strip():
        clauses.append("LOWER(craft) = LOWER(%s)")
        params.append(craft.strip())
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        clauses.append(
            "(craft ILIKE %s OR material ILIKE %s OR COALESCE(size, '') ILIKE %s "
            "OR source ILIKE %s)"
        )
        params.extend([pattern, pattern, pattern, pattern])
    if cursor_ts is not None and cursor_id is not None:
        clauses.append("(created_at, id) < (%s, %s)")
        params.extend([cursor_ts, cursor_id])
    params.append(limit + 1)

    stmt = (
        "SELECT id, craft, material, size, price_inr, source, source_url, observed_at, created_at "
        "FROM comparables "
        "WHERE " + " AND ".join(clauses) + " ORDER BY created_at DESC, id DESC LIMIT %s"
    )
    return conn.execute(stmt, tuple(params)).fetchall()


def admin_comparables_coverage(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    hide_fixtures: bool = True,
) -> list[dict[str, Any]]:
    """Return comparable counts grouped by craft."""
    return conn.execute(
        """
        SELECT craft, COUNT(*) AS count
        FROM comparables
        WHERE (%s = FALSE OR is_fixture = FALSE)
        GROUP BY craft
        ORDER BY count DESC, craft ASC
        """,
        (hide_fixtures,),
    ).fetchall()


def admin_list_state_wages(conn: psycopg.Connection[dict[str, Any]]) -> list[dict[str, Any]]:
    """List all configured state minimum wage rows ordered by state."""
    return conn.execute(
        """
        SELECT state, skilled_min_wage_inr_hr, source, observed_at
        FROM state_wages
        ORDER BY state ASC
        """
    ).fetchall()
