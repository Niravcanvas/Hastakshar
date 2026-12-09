from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import psycopg
import psycopg.errors
import pytest
from psycopg.rows import dict_row

from app.agents.base import Intent, ProposalPendingError, TurnInput
from app.agents.coordinator import Deps, handle_turn
from app.agents.registry import AgentRegistry
from app.db.migrate import apply_migrations
from app.db.repos import approvals, pieces, proposals
from app.domain.approval import payload_hash
from tests.agents.fakes import FakeLLM, FakePriceAgent, FakeStorage, FakeSTT, FakeTTS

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


def _create_artisan(conn: psycopg.Connection[dict[str, Any]]) -> dict[str, Any]:
    phone = f"+9198{uuid4().hex[:8]}"
    row = conn.execute(
        """
        INSERT INTO artisans (phone, name_native, name_en, locale, craft, looms)
        VALUES (%s, %s, %s, 'hi-IN', 'Handloom', 1)
        RETURNING *
        """,
        (phone, "Sita Devi", "Sita Devi"),
    ).fetchone()
    assert row is not None
    return row


async def test_db_nahi_and_haan_approval_gate_end_to_end(
    db_conn: psycopg.Connection[dict[str, Any]],
) -> None:
    artisan = _create_artisan(db_conn)
    artisan_id: UUID = artisan["id"]
    piece = pieces.create(db_conn, artisan_id, title="Jamdani Sari")
    pieces.set_stage_unapproved(db_conn, artisan_id, piece["id"], "PRICED")

    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    digest = payload_hash(payload)
    prop1 = proposals.create_pending(
        db_conn,
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=digest,
        spoken_summary="2600 rupaye theek hai?",
    )

    registry = AgentRegistry()
    registry.register(Intent.PRICE, FakePriceAgent(), proposal_kinds=("price",))
    deps = Deps(
        conn=lambda: db_conn,
        llm=FakeLLM(text_responses=["Kya badalna hai?"]),
        stt=FakeSTT(),
        tts=FakeTTS(),
        storage=FakeStorage(),
        agents=registry,
        clock=lambda: datetime.now(UTC),
    )

    res_na = await handle_turn(deps, artisan, TurnInput(piece_id=piece["id"], text="nahi"))
    assert res_na.piece is not None
    assert res_na.piece.price_inr is None
    assert res_na.piece.stage == "PRICED"
    assert proposals.get(db_conn, artisan_id, prop1["id"])["status"] == "rejected"

    prop2 = proposals.create_pending(
        db_conn,
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=digest,
        spoken_summary="2600 rupaye, haan?",
    )
    res_haan = await handle_turn(deps, artisan, TurnInput(piece_id=piece["id"], text="haan"))
    assert res_haan.piece is not None
    assert res_haan.piece.price_inr == "2600"
    assert res_haan.piece.stage == "APPROVED"
    assert proposals.get(db_conn, artisan_id, prop2["id"])["status"] == "approved"
    assert len(approvals.list_for_proposal(db_conn, artisan_id, prop2["id"])) == 1


async def test_db_tampered_hash_button_refused_and_second_pending_blocked(
    db_conn: psycopg.Connection[dict[str, Any]],
) -> None:
    artisan = _create_artisan(db_conn)
    artisan_id: UUID = artisan["id"]
    piece = pieces.create(db_conn, artisan_id, title="Ikat Dupatta")
    pieces.set_stage_unapproved(db_conn, artisan_id, piece["id"], "PRICED")

    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    prop = proposals.create_pending(
        db_conn,
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="2600?",
    )
    with pytest.raises(psycopg.errors.UniqueViolation):
        with db_conn.transaction():
            proposals.create_pending(
                db_conn,
                artisan_id,
                piece_id=piece["id"],
                kind="price",
                payload=payload,
                payload_hash=payload_hash(payload),
                spoken_summary="Duplicate",
            )

    db_conn.execute(
        "UPDATE proposals SET payload_hash = %s WHERE id = %s AND artisan_id = %s",
        ("0" * 64, prop["id"], artisan_id),
    )

    registry = AgentRegistry()
    registry.register(Intent.PRICE, FakePriceAgent(), proposal_kinds=("price",))
    deps = Deps(
        conn=lambda: db_conn,
        llm=FakeLLM(text_responses=["Hash verify nahi hua."]),
        stt=FakeSTT(),
        tts=FakeTTS(),
        storage=FakeStorage(),
        agents=registry,
        clock=lambda: datetime.now(UTC),
    )

    res = await handle_turn(
        deps,
        artisan,
        TurnInput(channel="button", proposal_id=prop["id"], decision="HAAN"),
    )
    assert res.piece is not None
    assert res.piece.price_inr is None
    assert res.piece.stage == "PRICED"
    assert proposals.get(db_conn, artisan_id, prop["id"])["status"] == "rejected"
    assert ProposalPendingError is not None
