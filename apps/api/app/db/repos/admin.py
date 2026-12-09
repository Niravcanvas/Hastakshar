"""Read-only aggregate queries for the judge admin console (cross-artisan counts only)."""

from typing import Any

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
