import os
from collections.abc import Iterator
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg.rows import dict_row

from app.db.migrate import apply_migrations
from app.db.repos import approvals, orders, pieces, proposals, provenance, sessions
from app.domain.approval import payload_hash

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL is not set",
)


@pytest.fixture(scope="module", autouse=True)
def _apply_schema_migrations() -> None:
    assert TEST_DATABASE_URL is not None
    apply_migrations(database_url=TEST_DATABASE_URL)


@pytest.fixture
def db_conn() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    assert TEST_DATABASE_URL is not None
    with psycopg.connect(TEST_DATABASE_URL, row_factory=dict_row) as conn:
        yield conn
        conn.rollback()


def _create_artisan(conn: psycopg.Connection[dict[str, Any]]) -> UUID:
    phone = f"+9199{uuid4().hex[:8]}"
    row = conn.execute(
        "INSERT INTO artisans (phone, name_en) VALUES (%s, %s) RETURNING id",
        (phone, f"Artisan {phone}"),
    ).fetchone()
    assert row is not None
    return row["id"]


def test_migrations_recorded(db_conn: psycopg.Connection[dict[str, Any]]) -> None:
    rows = db_conn.execute(
        "SELECT filename FROM schema_migrations ORDER BY filename"
    ).fetchall()
    filenames = {row["filename"] for row in rows}
    assert "0001_init.sql" in filenames
    assert "0002_integrity.sql" in filenames


def test_artisan_b_cannot_read_or_modify_artisan_a_piece(
    db_conn: psycopg.Connection[dict[str, Any]],
) -> None:
    artisan_a = _create_artisan(db_conn)
    artisan_b = _create_artisan(db_conn)

    piece_a = pieces.create(db_conn, artisan_a, title="Paithani Pallu")
    assert pieces.get(db_conn, artisan_b, piece_a["id"]) is None
    assert pieces.list_for_artisan(db_conn, artisan_b) == []
    assert (
        pieces.update_fields(db_conn, artisan_b, piece_a["id"], title="Tampered")
        is None
    )
    assert (
        pieces.set_stage_unapproved(db_conn, artisan_b, piece_a["id"], "PRICED")
        is None
    )

    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with db_conn.transaction():
            orders.create(
                db_conn,
                artisan_b,
                piece_id=piece_a["id"],
                buyer="Cross-Artisan Buyer",
                amount_inr=2000,
            )

    current = pieces.get(db_conn, artisan_a, piece_a["id"])
    assert current is not None
    assert current["title"] == "Paithani Pallu"
    assert current["stage"] == "DRAFT"


def test_orders_forward_only_and_immutable_after_delivered(
    db_conn: psycopg.Connection[dict[str, Any]],
) -> None:
    artisan_a = _create_artisan(db_conn)
    piece_a = pieces.create(db_conn, artisan_a, title="Jamdani Dupatta")
    order = orders.create(
        db_conn,
        artisan_a,
        piece_id=piece_a["id"],
        buyer="Boutique Buyer",
        amount_inr=3500,
    )
    assert order["status"] == "PENDING"

    with pytest.raises(ValueError):
        orders.advance(db_conn, artisan_a, order["id"], "DISPATCHED")

    accepted = orders.advance(db_conn, artisan_a, order["id"], "ACCEPTED")
    assert accepted["status"] == "ACCEPTED"

    with pytest.raises(ValueError):
        orders.advance(db_conn, artisan_a, order["id"], "PENDING")

    with pytest.raises(psycopg.errors.RaiseException):
        with db_conn.transaction():
            db_conn.execute(
                "UPDATE orders SET status = 'PENDING' WHERE id = %s",
                (order["id"],),
            )

    with pytest.raises(psycopg.errors.RaiseException):
        with db_conn.transaction():
            db_conn.execute("DELETE FROM orders WHERE id = %s", (order["id"],))

    with pytest.raises(psycopg.errors.RaiseException):
        with db_conn.transaction():
            db_conn.execute(
                "UPDATE orders SET amount_inr = 1 WHERE id = %s",
                (order["id"],),
            )

    dispatched = orders.advance(db_conn, artisan_a, order["id"], "DISPATCHED")
    assert dispatched["status"] == "DISPATCHED"
    delivered = orders.advance(db_conn, artisan_a, order["id"], "DELIVERED")
    assert delivered["status"] == "DELIVERED"

    with pytest.raises(psycopg.errors.RaiseException):
        with db_conn.transaction():
            db_conn.execute(
                "UPDATE orders SET updated_at = now() WHERE id = %s",
                (order["id"],),
            )


def test_approvals_and_provenance_cannot_be_mutated_or_truncated(
    db_conn: psycopg.Connection[dict[str, Any]],
) -> None:
    artisan_a = _create_artisan(db_conn)
    piece_a = pieces.create(db_conn, artisan_a, title="Ikat Stole")
    prop = proposals.create_pending(
        db_conn,
        artisan_a,
        piece_id=piece_a["id"],
        kind="price",
        payload={"price_inr": 2600},
        payload_hash=payload_hash({"price_inr": 2600}),
        spoken_summary="Price 2600, haan?",
    )
    app_row = approvals.append(
        db_conn,
        artisan_a,
        proposal_id=prop["id"],
        payload_hash=payload_hash({"price_inr": 2600}),
        decision="HAAN",
        utterance_native="haan",
        channel="voice",
    )
    provenance.append(
        db_conn,
        artisan_a,
        piece_a["id"],
        record={"piece_id": str(piece_a["id"])},
        signature="sig-1",
        key_id="k-1",
    )

    with pytest.raises(psycopg.errors.RaiseException):
        with db_conn.transaction():
            db_conn.execute(
                "UPDATE approvals SET decision = 'NA' WHERE id = %s",
                (app_row["id"],),
            )

    with pytest.raises(psycopg.errors.RaiseException):
        with db_conn.transaction():
            db_conn.execute("DELETE FROM approvals WHERE id = %s", (app_row["id"],))

    with pytest.raises(psycopg.errors.RaiseException):
        with db_conn.transaction():
            db_conn.execute("TRUNCATE approvals")

    with pytest.raises(psycopg.errors.RaiseException):
        with db_conn.transaction():
            db_conn.execute("TRUNCATE provenance")


def test_set_stage_from_approved_proposal_requires_haan_and_matching_hash(
    db_conn: psycopg.Connection[dict[str, Any]],
) -> None:
    artisan_a = _create_artisan(db_conn)
    artisan_b = _create_artisan(db_conn)
    piece_a = pieces.create(db_conn, artisan_a, title="Chanderi Sari")
    pieces.set_stage_unapproved(db_conn, artisan_a, piece_a["id"], "PRICED")

    with pytest.raises(ValueError):
        proposals.create_pending(
            db_conn,
            artisan_a,
            piece_id=piece_a["id"],
            kind="price",
            payload={"price_inr": 4500},
            payload_hash=payload_hash({"price_inr": 1}),
            spoken_summary="Price 4500, haan?",
        )

    prop = proposals.create_pending(
        db_conn,
        artisan_a,
        piece_id=piece_a["id"],
        kind="price",
        payload={"price_inr": 4500},
        payload_hash=payload_hash({"price_inr": 4500}),
        spoken_summary="Price 4500, haan?",
    )

    with pytest.raises(PermissionError):
        pieces.set_stage_from_approved_proposal(
            db_conn, artisan_a, piece_a["id"], prop["id"], "APPROVED"
        )

    with pytest.raises(LookupError):
        proposals.mark_decided(db_conn, artisan_a, prop["id"], "approved")

    approvals.append(
        db_conn,
        artisan_a,
        proposal_id=prop["id"],
        payload_hash="wrong-hash",
        decision="HAAN",
        utterance_native="haan",
    )
    with pytest.raises(PermissionError):
        pieces.set_stage_from_approved_proposal(
            db_conn, artisan_a, piece_a["id"], prop["id"], "APPROVED"
        )

    with pytest.raises(LookupError):
        proposals.mark_decided(db_conn, artisan_a, prop["id"], "approved")

    approvals.append(
        db_conn,
        artisan_a,
        proposal_id=prop["id"],
        payload_hash=payload_hash({"price_inr": 4500}),
        decision="HAAN",
        utterance_native="haan",
    )
    proposals.mark_decided(db_conn, artisan_a, prop["id"], "approved")
    with pytest.raises(PermissionError):
        pieces.set_stage_from_approved_proposal(
            db_conn, artisan_b, piece_a["id"], prop["id"], "APPROVED"
        )

    approved_piece = pieces.set_stage_from_approved_proposal(
        db_conn, artisan_a, piece_a["id"], prop["id"], "APPROVED"
    )
    assert approved_piece["stage"] == "APPROVED"


def test_session_active_piece_set_null_preserves_artisan_id(
    db_conn: psycopg.Connection[dict[str, Any]],
) -> None:
    artisan_a = _create_artisan(db_conn)
    piece_a = pieces.create(db_conn, artisan_a, title="Temp Piece")
    sess = sessions.create(db_conn, artisan_a, active_piece_id=piece_a["id"])
    assert sess["active_piece_id"] == piece_a["id"]

    db_conn.execute(
        "DELETE FROM pieces WHERE id = %s AND artisan_id = %s",
        (piece_a["id"], artisan_a),
    )
    updated_sess = sessions.get(db_conn, artisan_a, sess["id"])
    assert updated_sess is not None
    assert updated_sess["artisan_id"] == artisan_a
    assert updated_sess["active_piece_id"] is None
