from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.agents.base import Ctx, Intent, ProposalExecutor, TurnInput
from app.agents.coordinator import Deps, handle_turn
from app.agents.mol import MolAgent, register
from app.agents.registry import AgentRegistry
from app.db.repos import approvals, pieces, proposals
from app.deps import CurrentArtisan
from app.domain.approval import payload_hash
from tests.agents.fakes import (
    FakeLLM,
    FakeLLMInvalidOutput,
    FakeLLMUnavailable,
    FakeStorage,
    FakeSTT,
    FakeTTS,
)
from tests.fakes import FakeConn, InMemoryDB, seed_artisan_with_session


def _seed_artisan_and_piece(
    db: InMemoryDB,
    *,
    locale: str = "mr-IN",
    craft: str | None = "Ikat",
    wage_rate_inr_hr: Decimal | None = Decimal("75"),
    stage: str = "PHOTOS_OK",
    attributes: dict[str, Any] | None = None,
    cost_inputs: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    artisan, _ = seed_artisan_with_session(
        db,
        phone=f"+9198{uuid4().hex[:8]}",
        locale=locale,
        craft=craft,
    )
    artisan["wage_rate_inr_hr"] = wage_rate_inr_hr
    piece = pieces.create(FakeConn(db), artisan["id"], title="Handwoven Dupatta")
    piece_row = db.pieces[piece["id"]]
    piece_row["stage"] = stage
    piece_row["story_en"] = "Woven by hand on our family loom."
    if attributes is not None:
        piece_row["attributes"] = dict(attributes)
    if cost_inputs is not None:
        piece_row["cost_inputs"] = dict(cost_inputs)
    return artisan, dict(piece_row)


def _ctx(
    conn: FakeConn,
    artisan: dict[str, Any],
    piece: dict[str, Any] | None,
    llm: FakeLLM | None,
    *,
    locale: str | None = None,
) -> Ctx:
    return Ctx(
        conn=conn,
        artisan=artisan,
        piece=piece,
        llm=llm,
        locale=locale or str(artisan["locale"]),
    )


def _seed_approved_price_proposal(
    conn: FakeConn,
    artisan_id: UUID,
    piece_id: UUID,
    payload: dict[str, Any],
    *,
    decision: str = "HAAN",
    status: str = "approved",
    stored_hash: str | None = None,
    approval_hash: str | None = None,
    kind: str = "price",
) -> dict[str, Any]:
    digest = payload_hash(payload)
    prop = proposals.create_pending(
        conn,
        artisan_id,
        piece_id=piece_id,
        kind=kind,
        payload=payload,
        payload_hash=digest,
        spoken_summary="2600 rupees, floor 1900 rupees.",
    )
    if stored_hash is not None:
        conn.db.proposals[prop["id"]]["payload_hash"] = stored_hash
    if decision:
        approvals.append(
            conn,
            artisan_id,
            proposal_id=prop["id"],
            payload_hash=approval_hash or digest,
            decision=decision,
            utterance_native="haan",
            channel="voice",
        )
    if status != "pending":
        conn.db.proposals[prop["id"]]["status"] = status
    return dict(conn.db.proposals[prop["id"]])


def test_register_binds_price_intent_and_executor() -> None:
    registry = AgentRegistry()
    register(registry, storage=FakeStorage(), settings=object())  # type: ignore[arg-type]
    agent = registry.get_for_intent(Intent.PRICE)
    executor = registry.get_for_proposal("price")
    assert isinstance(agent, MolAgent)
    assert executor is agent
    assert isinstance(agent, ProposalExecutor)

    reg_minimal = AgentRegistry()
    register(reg_minimal)
    assert isinstance(reg_minimal.get_for_intent(Intent.PRICE), MolAgent)


async def test_collects_cost_inputs_one_by_one_and_never_defaults_missing_to_zero() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    artisan, piece = _seed_artisan_and_piece(db, locale="mr-IN")
    agent = MolAgent()

    # Turn 1: utterance gives no numbers -> asks only for materials_inr, writes nothing.
    llm1 = FakeLLM(
        json_responses=[{}],
        text_responses=["Kaccha maal kiti rupayancha lagla?"],
    )
    res1 = await agent.handle(_ctx(conn, artisan, piece, llm1), Intent.PRICE, "kimmat tharav")
    assert res1.proposal is None
    assert res1.piece_updates == {}
    assert db.pieces[piece["id"]]["stage"] == "PHOTOS_OK"
    assert "materials" in res1.reply_en.lower()
    assert res1.reply_native == "Kaccha maal kiti rupayancha lagla?"
    assert "mr-IN" in llm1.json_calls[0]["user"]
    assert "materials_inr" in llm1.json_calls[0]["user"]

    # Turn 2: materials_inr = "600" -> stored as string, asks only for finishing_inr.
    llm2 = FakeLLM(
        json_responses=[{"materials_inr": "600"}],
        text_responses=["Rangai ani finishing cha kharch kiti zala?"],
    )
    res2 = await agent.handle(_ctx(conn, artisan, piece, llm2), Intent.PRICE, "saheshe rupaye")
    assert res2.proposal is None
    assert res2.piece_updates == {"cost_inputs": {"materials_inr": "600"}}
    assert "finishing" in res2.reply_en.lower()
    assert "loom" not in res2.reply_en.lower()
    assert "overhead" not in res2.reply_en.lower()
    pieces.update_fields(conn, artisan["id"], piece["id"], **res2.piece_updates)

    # Turn 3: finishing_inr = "150" -> asks only for loom_hours.
    llm3 = FakeLLM(
        json_responses=[{"finishing_inr": "150"}],
        text_responses=["Kiti taas vinakam kele?"],
    )
    res3 = await agent.handle(
        _ctx(conn, artisan, dict(db.pieces[piece["id"]]), llm3),
        Intent.PRICE,
        "150",
    )
    assert res3.proposal is None
    assert res3.piece_updates == {"cost_inputs": {"materials_inr": "600", "finishing_inr": "150"}}
    assert "crafting hours" in res3.reply_en.lower()
    pieces.update_fields(conn, artisan["id"], piece["id"], **res3.piece_updates)

    # Turn 4: loom_hours = "14" -> asks only for overhead_inr.
    llm4 = FakeLLM(
        json_responses=[{"loom_hours": "14"}],
        text_responses=["Itar kharch kiti zala?"],
    )
    res4 = await agent.handle(
        _ctx(conn, artisan, dict(db.pieces[piece["id"]]), llm4),
        Intent.PRICE,
        "14 taas",
    )
    assert res4.proposal is None
    assert res4.piece_updates == {
        "cost_inputs": {
            "materials_inr": "600",
            "finishing_inr": "150",
            "loom_hours": "14",
        }
    }
    assert "overhead" in res4.reply_en.lower()
    pieces.update_fields(conn, artisan["id"], piece["id"], **res4.piece_updates)

    # Turn 5: artisan says "no overhead" -> "0", floor=1800, band unavailable -> 2250.
    llm5 = FakeLLM(
        json_responses=[{"overhead_inr": "0"}],
        text_responses=[
            "Tulnaatmak bajar bhav uplabdh nahi. Tumchi kimmat maryada 1800 rupaye aahe; "
            "2250 rupaye thevuyat ka?"
        ],
    )
    res5 = await agent.handle(
        _ctx(conn, artisan, dict(db.pieces[piece["id"]]), llm5),
        Intent.PRICE,
        "kahich nahi",
    )
    assert res5.piece_updates == {
        "cost_inputs": {
            "materials_inr": "600",
            "finishing_inr": "150",
            "loom_hours": "14",
            "overhead_inr": "0",
        }
    }
    assert "stage" not in res5.piece_updates
    assert "price_inr" not in res5.piece_updates
    assert "cost_floor_inr" not in res5.piece_updates
    assert db.pieces[piece["id"]]["stage"] == "PRICED"
    assert res5.proposal is not None
    assert res5.proposal.kind == "price"
    assert res5.proposal.payload == {
        "piece_id": str(piece["id"]),
        "price_inr": "2250",
        "cost_floor_inr": "1800",
        "wage_rate_inr_hr": "75",
        "cost_inputs": {
            "materials_inr": "600",
            "finishing_inr": "150",
            "loom_hours": "14",
            "overhead_inr": "0",
        },
        "band": None,
    }
    assert "1800" in res5.proposal.spoken_summary
    assert "2250" in res5.proposal.spoken_summary
    assert "unavailable" in res5.reply_en.lower()


async def test_missing_wage_rate_asks_and_never_assumes_default() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    for missing_wage in (None, Decimal("0")):
        artisan, piece = _seed_artisan_and_piece(
            db,
            locale="ta-IN",
            wage_rate_inr_hr=missing_wage,
            cost_inputs={
                "materials_inr": "600",
                "finishing_inr": "150",
                "loom_hours": "14",
                "overhead_inr": "100",
            },
        )
        agent = MolAgent()
        llm1 = FakeLLM(
            json_responses=[{}],
            text_responses=["Ungal mani neram kuli evvalavu?"],
        )
        res1 = await agent.handle(_ctx(conn, artisan, piece, llm1), Intent.PRICE, "vilai sollunga")
        assert res1.proposal is None
        assert db.pieces[piece["id"]]["stage"] == "PHOTOS_OK"
        assert "wage rate" in res1.reply_en.lower()

        llm2 = FakeLLM(
            json_responses=[{"wage_rate_inr_hr": "100"}],
            text_responses=["Adippadaivilai 2250 rupai. Parindhurai vilai 2813 rupai. Sariya?"],
        )
        res2 = await agent.handle(_ctx(conn, artisan, piece, llm2), Intent.PRICE, "100 rupai")
        assert res2.proposal is not None
        assert res2.proposal.payload["wage_rate_inr_hr"] == "100"
        assert res2.proposal.payload["cost_floor_inr"] == "2250"
        assert res2.proposal.payload["price_inr"] == "2813"
        assert db.artisans[artisan["id"]]["wage_rate_inr_hr"] == Decimal("100")


async def test_real_comparables_market_band_ignores_fixtures_and_handles_band_below_floor() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    artisan, piece = _seed_artisan_and_piece(
        db,
        locale="hi-IN",
        craft="Ikat",
        wage_rate_inr_hr=Decimal("75"),
        attributes={"material": "Cotton", "size": "2.5m"},
        cost_inputs={
            "materials_inr": "600",
            "finishing_inr": "150",
            "loom_hours": "14",
            "overhead_inr": "100",
        },
    )
    # Real comparables for Ikat Cotton 2.5m + 1 fixture comparable that MUST be ignored
    db.add_comparable(
        craft="Ikat",
        material="Cotton",
        size="2.5m",
        price_inr=Decimal("2400"),
        observed_at=date(2026, 11, 1),
    )
    db.add_comparable(
        craft="Ikat",
        material="Cotton",
        size="2.5m",
        price_inr=Decimal("2600"),
        observed_at=date(2026, 11, 2),
    )
    db.add_comparable(
        craft="Ikat",
        material="Cotton",
        size="2.5m",
        price_inr=Decimal("3100"),
        observed_at=date(2026, 11, 3),
    )
    db.add_comparable(
        craft="Ikat",
        material="Cotton",
        size="2.5m",
        price_inr=Decimal("99999"),
        is_fixture=True,
    )

    agent = MolAgent()
    llm = FakeLLM(
        json_responses=[{}],
        text_responses=["Lagat 1900 rupaye hai, sujhav daam 2600 rupaye hai. Haan?"],
    )
    res = await agent.handle(_ctx(conn, artisan, piece, llm), Intent.PRICE, "daam batao")
    assert res.proposal is not None
    assert res.proposal.payload["cost_floor_inr"] == "1900"
    assert res.proposal.payload["price_inr"] == "2600"
    assert res.proposal.payload["band"] == {
        "min": "2400",
        "median": "2600",
        "p90": "3100",
        "n": 3,
    }

    # Band below floor must never price below floor.
    artisan2, piece2 = _seed_artisan_and_piece(
        db,
        locale="en-IN",
        craft="Jamdani",
        wage_rate_inr_hr=Decimal("100"),
        cost_inputs={
            "materials_inr": "1200",
            "finishing_inr": "300",
            "loom_hours": "10",
            "overhead_inr": "200",
        },  # floor = 2700
    )
    db.add_comparable(craft="Jamdani", material="Cotton", price_inr=Decimal("1800"))
    db.add_comparable(craft="Jamdani", material="Cotton", price_inr=Decimal("2000"))
    db.add_comparable(craft="Jamdani", material="Cotton", price_inr=Decimal("2200"))

    llm2 = FakeLLM(
        json_responses=[{}],
        text_responses=[
            "Market prices are 1800 to 2200 rupees, below your 2700 rupee floor. "
            "I suggest 2700 rupees. Confirm?"
        ],
    )
    res2 = await agent.handle(_ctx(conn, artisan2, piece2, llm2), Intent.PRICE, "suggest price")
    assert res2.proposal is not None
    assert res2.proposal.payload["cost_floor_inr"] == "2700"
    assert res2.proposal.payload["price_inr"] == "2700"


async def test_custom_price_accepted_above_floor_and_refused_below_floor() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    artisan, piece = _seed_artisan_and_piece(
        db,
        locale="mr-IN",
        wage_rate_inr_hr=Decimal("75"),
        cost_inputs={
            "materials_inr": "600",
            "finishing_inr": "150",
            "loom_hours": "14",
            "overhead_inr": "100",
        },  # floor = 1900
    )
    agent = MolAgent()

    # Below floor (1899) -> REFUSED, states floor, metadata blocked=below_floor, no stage change
    llm_low = FakeLLM(
        json_responses=[{"desired_price_inr": "1899"}],
        text_responses=["1899 kimmat 1900 kharch maryadepeksha kami aahe, kiman 1900 theva."],
    )
    res_low = await agent.handle(_ctx(conn, artisan, piece, llm_low), Intent.PRICE, "1899 theva")
    assert res_low.proposal is None
    assert "1900" in res_low.reply_en
    assert res_low.metadata["blocked"] == "below_floor"
    assert db.pieces[piece["id"]]["stage"] == "PHOTOS_OK"

    # Negative desired price -> REFUSED
    llm_neg = FakeLLM(
        json_responses=[{"desired_price_inr": "-50"}],
        text_responses=["Kimmat 1900 kharch maryadepeksha kami aahe."],
    )
    res_neg = await agent.handle(_ctx(conn, artisan, piece, llm_neg), Intent.PRICE, "-50")
    assert res_neg.proposal is None
    assert res_neg.metadata["blocked"] == "below_floor"

    # Equal to floor (1900) -> ACCEPTED
    llm_eq = FakeLLM(
        json_responses=[{"desired_price_inr": "1900"}],
        text_responses=["Kharch maryada 1900 aahe ani kimmat 1900 thevavi ka?"],
    )
    res_eq = await agent.handle(_ctx(conn, artisan, piece, llm_eq), Intent.PRICE, "1900 theva")
    assert res_eq.proposal is not None
    assert res_eq.proposal.payload["price_inr"] == "1900"
    assert db.pieces[piece["id"]]["stage"] == "PRICED"

    # Above floor (2950) -> ACCEPTED
    llm_hi = FakeLLM(
        json_responses=[{"desired_price_inr": "2950"}],
        text_responses=["Kharch maryada 1900 ani kimmat 2950 rupaye thevuyat ka?"],
    )
    res_hi = await agent.handle(
        _ctx(conn, artisan, dict(db.pieces[piece["id"]]), llm_hi),
        Intent.PRICE,
        "2950 theva",
    )
    assert res_hi.proposal is not None
    assert res_hi.proposal.payload["price_inr"] == "2950"


async def test_custom_price_before_cost_inputs_complete_refuses_to_propose() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    artisan, piece = _seed_artisan_and_piece(db, locale="en-IN", cost_inputs={})
    agent = MolAgent()
    llm = FakeLLM(
        json_responses=[{"desired_price_inr": "1200"}],
        text_responses=[
            "First we need all costs to check your floor. How much did materials cost?"
        ],
    )
    res = await agent.handle(_ctx(conn, artisan, piece, llm), Intent.PRICE, "sell for 1200")
    assert res.proposal is None
    assert db.pieces[piece["id"]]["stage"] == "PHOTOS_OK"
    assert "materials" in res.reply_en.lower()


async def test_stage_ordering_forward_from_story_listing_and_refuses_draft_or_approved() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    agent = MolAgent()
    full_costs = {
        "materials_inr": "600",
        "finishing_inr": "150",
        "loom_hours": "14",
        "overhead_inr": "100",
    }

    for allowed_stage in ("PHOTOS_OK", "STORY_OK", "LISTING_OK", "PRICED"):
        artisan, piece = _seed_artisan_and_piece(
            db, locale="en-IN", stage=allowed_stage, cost_inputs=full_costs
        )
        llm = FakeLLM(
            json_responses=[{}],
            text_responses=["Floor is 1900 rupees, suggest 2375 rupees. Confirm?"],
        )
        res = await agent.handle(_ctx(conn, artisan, piece, llm), Intent.PRICE, "price")
        assert res.proposal is not None
        assert db.pieces[piece["id"]]["stage"] == "PRICED"

    for blocked_stage in ("DRAFT", "APPROVED", "PUBLISHED", "SOLD"):
        artisan, piece = _seed_artisan_and_piece(
            db, locale="en-IN", stage=blocked_stage, cost_inputs=full_costs
        )
        llm = FakeLLM(text_responses=["Cannot price in this stage."])
        res = await agent.handle(_ctx(conn, artisan, piece, llm), Intent.PRICE, "price")
        assert res.proposal is None
        assert res.piece_updates == {}
        assert db.pieces[piece["id"]]["stage"] == blocked_stage


async def test_llm_none_or_failure_or_invalid_inputs_writes_nothing() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    artisan, piece = _seed_artisan_and_piece(
        db, locale="bn-IN", wage_rate_inr_hr=None, stage="STORY_OK", cost_inputs={}
    )
    agent = MolAgent()

    # LLM is None
    res_none = await agent.handle(_ctx(conn, artisan, piece, None), Intent.PRICE, "materials 600")
    assert res_none.proposal is None
    assert res_none.piece_updates == {}
    assert res_none.reply_native is None
    assert db.pieces[piece["id"]]["stage"] == "STORY_OK"

    # Extraction fails
    for err in (FakeLLMUnavailable("down"), FakeLLMInvalidOutput("bad json")):
        res_err = await agent.handle(
            _ctx(conn, artisan, piece, FakeLLM(json_responses=[err])),
            Intent.PRICE,
            "materials 600",
        )
        assert res_err.proposal is None
        assert res_err.piece_updates == {}
        assert db.pieces[piece["id"]]["stage"] == "STORY_OK"

    # Extraction succeeds, but reply complete_text fails -> MUST WRITE NOTHING!
    llm_text_fail = FakeLLM(
        json_responses=[
            {
                "materials_inr": "600",
                "finishing_inr": "150",
                "loom_hours": "14",
                "overhead_inr": "100",
                "wage_rate_inr_hr": "80",
            }
        ],
        text_responses=[FakeLLMUnavailable("reply down")],
    )
    res_text_fail = await agent.handle(
        _ctx(conn, artisan, piece, llm_text_fail), Intent.PRICE, "all costs"
    )
    assert res_text_fail.proposal is None
    assert res_text_fail.piece_updates == {}
    assert db.pieces[piece["id"]]["stage"] == "STORY_OK"
    assert db.artisans[artisan["id"]]["wage_rate_inr_hr"] is None

    # Empty complete_text -> treated as failure, writes nothing
    llm_blank = FakeLLM(
        json_responses=[{"materials_inr": "600"}],
        text_responses=["   "],
    )
    res_blank = await agent.handle(_ctx(conn, artisan, piece, llm_blank), Intent.PRICE, "600")
    assert res_blank.proposal is None
    assert res_blank.piece_updates == {}

    # Invalid negative / non-numeric extraction -> rejected, not stored
    llm_bad_val = FakeLLM(
        json_responses=[{"materials_inr": "-100"}],
        text_responses=["Kripaya dhonattok sonkhya din."],
    )
    res_bad = await agent.handle(_ctx(conn, artisan, piece, llm_bad_val), Intent.PRICE, "-100")
    assert res_bad.proposal is None
    assert res_bad.piece_updates == {}


async def test_execute_proposal_happy_paths_with_and_without_band() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    artisan, piece = _seed_artisan_and_piece(db, locale="mr-IN", stage="PRICED")
    payload = {
        "piece_id": str(piece["id"]),
        "price_inr": "2600",
        "cost_floor_inr": "1900",
        "wage_rate_inr_hr": "75",
        "cost_inputs": {
            "materials_inr": "600",
            "finishing_inr": "150",
            "loom_hours": "14",
            "overhead_inr": "100",
        },
        "band": {"min": "2400", "median": "2600", "p90": "3100", "n": 3},
    }
    prop = _seed_approved_price_proposal(conn, artisan["id"], piece["id"], payload)
    agent = MolAgent()
    res = await agent.execute_proposal(
        _ctx(conn, artisan, piece, FakeLLM(text_responses=["Kimmat 2600 manjur zali."])),
        prop,
    )
    assert res.reply_native == "Kimmat 2600 manjur zali."
    updated = db.pieces[piece["id"]]
    assert updated["stage"] == "APPROVED"
    assert updated["price_inr"] == Decimal("2600")
    assert updated["cost_floor_inr"] == Decimal("1900")
    assert updated["market_band"] == {"min": "2400", "median": "2600", "p90": "3100", "n": 3}
    assert updated["cost_inputs"] == payload["cost_inputs"]

    # band=None + llm=None still executes exact payload and writes market_band={}
    artisan2, piece2 = _seed_artisan_and_piece(db, locale="hi-IN", stage="LISTING_OK")
    payload2 = {
        "piece_id": str(piece2["id"]),
        "price_inr": "2375",
        "cost_floor_inr": "1900",
        "wage_rate_inr_hr": "75",
        "cost_inputs": payload["cost_inputs"],
        "band": None,
    }
    prop2 = _seed_approved_price_proposal(conn, artisan2["id"], piece2["id"], payload2)
    res2 = await agent.execute_proposal(_ctx(conn, artisan2, piece2, None), prop2)
    assert "2375" in res2.reply_en
    assert db.pieces[piece2["id"]]["stage"] == "APPROVED"
    assert db.pieces[piece2["id"]]["market_band"] == {}
    assert db.pieces[piece2["id"]]["price_inr"] == Decimal("2375")


async def test_execute_proposal_all_refusal_paths() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    agent = MolAgent()

    base_inputs = {
        "materials_inr": "600",
        "finishing_inr": "150",
        "loom_hours": "14",
        "overhead_inr": "100",
    }

    def _valid_payload(pid: UUID, **overrides: Any) -> dict[str, Any]:
        p: dict[str, Any] = {
            "piece_id": str(pid),
            "price_inr": "2600",
            "cost_floor_inr": "1900",
            "wage_rate_inr_hr": "75",
            "cost_inputs": dict(base_inputs),
            "band": None,
        }
        p.update(overrides)
        return p

    # 1. Missing HAAN approval / NA / UNCLEAR / non-approved status / hash mismatch
    for bad_case in ("no_approval", "na", "unclear", "pending_status", "hash_mismatch"):
        artisan, piece = _seed_artisan_and_piece(db, stage="PRICED")
        payload = _valid_payload(piece["id"])
        if bad_case == "no_approval":
            prop = _seed_approved_price_proposal(
                conn, artisan["id"], piece["id"], payload, decision=""
            )
        elif bad_case == "na":
            prop = _seed_approved_price_proposal(
                conn, artisan["id"], piece["id"], payload, decision="NA"
            )
        elif bad_case == "unclear":
            prop = _seed_approved_price_proposal(
                conn, artisan["id"], piece["id"], payload, decision="UNCLEAR"
            )
        elif bad_case == "pending_status":
            prop = _seed_approved_price_proposal(
                conn, artisan["id"], piece["id"], payload, status="pending"
            )
        else:
            prop = _seed_approved_price_proposal(
                conn, artisan["id"], piece["id"], payload, stored_hash="0" * 64
            )
        with pytest.raises(PermissionError):
            await agent.execute_proposal(_ctx(conn, artisan, piece, None), prop)
        assert db.pieces[piece["id"]]["stage"] == "PRICED"
        assert db.pieces[piece["id"]]["price_inr"] is None

    # 2. Wrong proposal kind
    artisan, piece = _seed_artisan_and_piece(db, stage="PRICED")
    prop_wrong_kind = _seed_approved_price_proposal(
        conn, artisan["id"], piece["id"], _valid_payload(piece["id"]), kind="publish"
    )
    with pytest.raises(PermissionError):
        await agent.execute_proposal(_ctx(conn, artisan, piece, None), prop_wrong_kind)

    # 3. Cross-artisan / piece mismatch (ctx.piece differs or proposal.piece_id differs)
    artisan_a, piece_a = _seed_artisan_and_piece(db, stage="PRICED")
    artisan_b, piece_b = _seed_artisan_and_piece(db, stage="PRICED")
    prop_a = _seed_approved_price_proposal(
        conn, artisan_a["id"], piece_a["id"], _valid_payload(piece_a["id"])
    )
    with pytest.raises(PermissionError):
        await agent.execute_proposal(_ctx(conn, artisan_b, piece_a, None), prop_a)
    with pytest.raises(PermissionError):
        await agent.execute_proposal(_ctx(conn, artisan_a, piece_b, None), prop_a)
    prop_piece_mismatch = _seed_approved_price_proposal(
        conn, artisan_a["id"], piece_a["id"], _valid_payload(piece_b["id"])
    )
    with pytest.raises(PermissionError):
        await agent.execute_proposal(_ctx(conn, artisan_a, piece_a, None), prop_piece_mismatch)

    # 4. Forbidden stages (DRAFT, APPROVED, PUBLISHED, SOLD) — never bypass or move backwards
    for bad_stage in ("DRAFT", "APPROVED", "PUBLISHED", "SOLD"):
        art_s, pc_s = _seed_artisan_and_piece(db, stage=bad_stage)
        prop_s = _seed_approved_price_proposal(
            conn, art_s["id"], pc_s["id"], _valid_payload(pc_s["id"])
        )
        with pytest.raises(PermissionError):
            await agent.execute_proposal(_ctx(conn, art_s, pc_s, None), prop_s)
        assert db.pieces[pc_s["id"]]["stage"] == bad_stage
        assert db.pieces[pc_s["id"]]["price_inr"] is None

    # 5. Recomputed floor differs from stored cost_floor_inr (even with matching hash & HAAN)
    art_f, pc_f = _seed_artisan_and_piece(db, stage="PRICED")
    tampered_floor_payload = _valid_payload(pc_f["id"], cost_floor_inr="1500")  # real floor is 1900
    prop_f = _seed_approved_price_proposal(conn, art_f["id"], pc_f["id"], tampered_floor_payload)
    with pytest.raises(PermissionError):
        await agent.execute_proposal(_ctx(conn, art_f, pc_f, None), prop_f)
    assert db.pieces[pc_f["id"]]["price_inr"] is None
    assert db.pieces[pc_f["id"]]["stage"] == "PRICED"

    # 6. Price below recomputed floor (even with matching hash & HAAN)
    art_low, pc_low = _seed_artisan_and_piece(db, stage="PRICED")
    low_price_payload = _valid_payload(pc_low["id"], price_inr="1899")
    prop_low = _seed_approved_price_proposal(conn, art_low["id"], pc_low["id"], low_price_payload)
    with pytest.raises(PermissionError):
        await agent.execute_proposal(_ctx(conn, art_low, pc_low, None), prop_low)
    assert db.pieces[pc_low["id"]]["price_inr"] is None
    assert db.pieces[pc_low["id"]]["stage"] == "PRICED"

    # 7. Missing cost_input key or inconsistent band
    art_bad, pc_bad = _seed_artisan_and_piece(db, stage="PRICED")
    bad_inputs_payload = _valid_payload(
        pc_bad["id"],
        cost_inputs={"materials_inr": "600", "finishing_inr": "150", "loom_hours": "14"},
    )
    prop_bad_inputs = _seed_approved_price_proposal(
        conn, art_bad["id"], pc_bad["id"], bad_inputs_payload
    )
    with pytest.raises(PermissionError):
        await agent.execute_proposal(_ctx(conn, art_bad, pc_bad, None), prop_bad_inputs)

    bad_band_payload = _valid_payload(
        pc_bad["id"],
        band={"min": "3000", "median": "2000", "p90": "2500", "n": 2},
    )
    prop_bad_band = _seed_approved_price_proposal(
        conn, art_bad["id"], pc_bad["id"], bad_band_payload
    )
    with pytest.raises(PermissionError):
        await agent.execute_proposal(_ctx(conn, art_bad, pc_bad, None), prop_bad_band)


async def test_end_to_end_coordinator_flow_na_below_floor_unclear_and_haan() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    artisan, piece = _seed_artisan_and_piece(
        db,
        locale="mr-IN",
        craft="Paithani",
        wage_rate_inr_hr=Decimal("75"),
        stage="STORY_OK",
    )
    db.add_comparable(craft="Paithani", material="Silk", price_inr=Decimal("2400"))
    db.add_comparable(craft="Paithani", material="Silk", price_inr=Decimal("2600"))
    db.add_comparable(craft="Paithani", material="Silk", price_inr=Decimal("3100"))

    registry = AgentRegistry()
    register(registry)

    def _deps(llm: FakeLLM) -> Deps:
        return Deps(
            conn=lambda: conn,
            llm=llm,
            stt=FakeSTT(),
            tts=FakeTTS(),
            storage=FakeStorage(),
            agents=registry,
            clock=lambda: datetime.now(UTC),
        )

    # 1. Artisan provides all 4 costs -> Mol proposes 2600 (floor 1900), moves STORY_OK -> PRICED
    r1 = await handle_turn(
        _deps(
            FakeLLM(
                json_responses=[
                    {"intent": "price"},
                    {
                        "materials_inr": "600",
                        "finishing_inr": "150",
                        "loom_hours": "14",
                        "overhead_inr": "100",
                    },
                ],
                text_responses=["Kharch maryada 1900, kimmat 2600 thevu ka?"],
            )
        ),
        artisan,
        TurnInput(piece_id=piece["id"], text="materials 600 finishing 150 14 hours overhead 100"),
    )
    assert r1.proposal is not None
    assert r1.proposal.payload["price_inr"] == "2600"
    assert r1.piece is not None and r1.piece.stage == "PRICED"

    # 2. Artisan says "nako" (NA) -> rejected, price not written
    r2 = await handle_turn(
        _deps(FakeLLM(text_responses=["Theek aahe, kiti kimmat pahije?"])),
        artisan,
        TurnInput(piece_id=piece["id"], text="nako"),
    )
    assert r2.proposal is None
    assert r2.piece is not None and r2.piece.price_inr is None

    # 3. Artisan tries 1500 (below floor 1900) -> refused, recorded in agent_events
    r3 = await handle_turn(
        _deps(
            FakeLLM(
                json_responses=[{"intent": "price"}, {"desired_price_inr": "1500"}],
                text_responses=["1500 kami aahe, kharch maryada 1900 aahe."],
            )
        ),
        artisan,
        TurnInput(piece_id=piece["id"], text="1500 theva"),
    )
    assert r3.proposal is None
    assert any(
        (ev.get("metadata") or {}).get("blocked") == "below_floor"
        for ev in db.agent_events
    )

    # 4. Artisan asks for 2800 (>= floor) -> new proposal
    r4 = await handle_turn(
        _deps(
            FakeLLM(
                json_responses=[{"intent": "price"}, {"desired_price_inr": "2800"}],
                text_responses=["Kharch maryada 1900, kimmat 2800 thevaychi ka?"],
            )
        ),
        artisan,
        TurnInput(piece_id=piece["id"], text="2800 theva"),
    )
    assert r4.proposal is not None
    assert r4.proposal.payload["price_inr"] == "2800"

    # Tamper piece.cost_inputs externally while pending -> HAAN writes payload-consistent values!
    db.pieces[piece["id"]]["cost_inputs"] = {"materials_inr": "9999"}

    # 5. Unclear -> re-reads stored spoken_summary
    r5 = await handle_turn(
        _deps(FakeLLM()),
        artisan,
        TurnInput(piece_id=piece["id"], text="ok"),
    )
    assert r5.reply.text_native == "Kharch maryada 1900, kimmat 2800 thevaychi ka?"
    assert r5.proposal is not None and r5.proposal.status == "pending"

    # 6. HAAN ("hoy" in Marathi) -> executes exact payload and moves to APPROVED
    r6 = await handle_turn(
        _deps(FakeLLM(text_responses=["2800 rupaye manjur zale."])),
        artisan,
        TurnInput(piece_id=piece["id"], text="hoy"),
    )
    assert r6.proposal is None
    assert r6.piece is not None
    assert r6.piece.stage == "APPROVED"
    assert r6.piece.price_inr == "2800"
    assert r6.piece.cost_floor_inr == "1900"
    assert r6.piece.market_band == {"min": "2400", "median": "2600", "p90": "3100", "n": 3}
    assert db.pieces[piece["id"]]["cost_inputs"] == {
        "materials_inr": "600",
        "finishing_inr": "150",
        "loom_hours": "14",
        "overhead_inr": "100",
    }


async def test_current_artisan_model_fractional_ceil_and_missing_or_foreign_piece() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    art_dict, piece = _seed_artisan_and_piece(
        db,
        locale="gu-IN",
        craft="Patola",
        wage_rate_inr_hr=Decimal("75"),
        stage="PHOTOS_OK",
        cost_inputs={
            "materials_inr": "600.01",
            "finishing_inr": "150",
            "loom_hours": "14",
            "overhead_inr": "100",
        },
    )
    artisan_model = CurrentArtisan.model_validate(art_dict)
    agent = MolAgent()

    # None piece refuses cleanly with no writes
    res_no_piece = await agent.handle(
        Ctx(
            conn=conn,
            artisan=artisan_model,
            piece=None,
            llm=FakeLLM(text_responses=["Piece chuno."]),
            locale="gu-IN",
        ),
        Intent.PRICE,
        "kimmat",
    )
    assert res_no_piece.proposal is None
    assert res_no_piece.piece_updates == {}

    # Cross-artisan piece raises PermissionError
    other_art, _ = _seed_artisan_and_piece(db, locale="gu-IN")
    with pytest.raises(PermissionError):
        await agent.handle(
            Ctx(conn=conn, artisan=other_art, piece=piece, llm=FakeLLM(), locale="gu-IN"),
            Intent.PRICE,
            "kimmat",
        )

    # Fractional materials 600.01 -> ceil floor = 1901, suggest = ceil(1901 * 1.25) = 2377
    llm = FakeLLM(
        json_responses=[{}],
        text_responses=["Padtar 1901 rupiya chhe, 2377 rupiya rakhiye?"],
    )
    res = await agent.handle(
        Ctx(conn=conn, artisan=artisan_model, piece=piece, llm=llm, locale="gu-IN"),
        Intent.PRICE,
        "bhav kaho",
    )
    assert res.proposal is not None
    assert res.proposal.payload["cost_floor_inr"] == "1901"
    assert res.proposal.payload["price_inr"] == "2377"

    # Un-ceiled floor (1900 instead of 1901) in execute_proposal must be rejected
    bad_floor_payload = {**res.proposal.payload, "cost_floor_inr": "1900"}
    bad_prop = _seed_approved_price_proposal(conn, art_dict["id"], piece["id"], bad_floor_payload)
    with pytest.raises(PermissionError):
        await agent.execute_proposal(
            Ctx(
                conn=conn,
                artisan=artisan_model,
                piece=dict(db.pieces[piece["id"]]),
                llm=None,
                locale="gu-IN",
            ),
            bad_prop,
        )
