from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg


def list_filtered(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    craft: str | None = None,
    material: str | None = None,
    size: str | None = None,
    include_fixtures: bool = False,
) -> list[dict[str, Any]]:
    """Return comparable listings filtered by craft, material, and optional size."""
    clauses: list[str] = ["1=1"]
    params: list[Any] = []

    if not include_fixtures:
        clauses.append("is_fixture = FALSE")
    if craft:
        clauses.append("LOWER(craft) = LOWER(%s)")
        params.append(craft)
    if material:
        clauses.append("LOWER(material) = LOWER(%s)")
        params.append(material)
    if size:
        clauses.append("LOWER(size) = LOWER(%s)")
        params.append(size)

    stmt = (
        "SELECT id, craft, material, size, price_inr, source, source_url, observed_at, created_at "
        "FROM comparables WHERE "
        + " AND ".join(clauses)
        + " ORDER BY observed_at DESC NULLS LAST, created_at DESC"
    )
    return conn.execute(stmt, tuple(params)).fetchall()


def insert_row(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    craft: str,
    material: str,
    size: str | None,
    price_inr: Decimal,
    source: str,
    source_url: str | None,
    observed_at: date,
    imported_by: UUID | None,
    is_fixture: bool = False,
) -> dict[str, Any]:
    """Insert a validated comparable market row."""
    if isinstance(price_inr, float):
        raise TypeError("price_inr must be Decimal, not float")
    row = conn.execute(
        """
        INSERT INTO comparables (
            craft,
            material,
            size,
            price_inr,
            source,
            source_url,
            observed_at,
            imported_by,
            is_fixture
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            craft,
            material,
            size,
            price_inr,
            source,
            source_url,
            observed_at,
            imported_by,
            is_fixture,
        ),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to insert comparable.")
    return row
