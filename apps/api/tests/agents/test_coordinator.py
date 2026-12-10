from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import psycopg.errors
import pytest

from app.agents.base import AgentResult, Ctx, Intent, ProposalPendingError, TurnInput
from app.agents.coordinator import Deps, handle_turn
from app.agents.registry import AgentRegistry, default_registry
from app.db.repos import pieces, proposals, sessions
from app.domain.approval import Approval as DomainApproval
from app.domain.approval import Decision, can_execute, payload_hash
from app.domain.approval import Proposal as DomainProposal
from tests.agents.fakes import (
    FakeLLM,
    FakeLLMUnavailable,
    FakePriceAgent,
    FakeSpeechUnavailable,
    FakeStorage,
    FakeSTT,
    FakeTranscript,
    FakeTTS,
    RecordingConn,
    make_artisan,
)


def _assert_all_sql_scoped(
    conn: RecordingConn,
    expected_artisan_id: UUID,
    forbidden_artisan_id: UUID | None = None,
) -> None:
    assert conn.calls, "Expected SQL queries to be recorded"
    for sql, params in conn.calls:
        assert "artisan_id" in sql.lower(), f"Missing artisan_id filter in SQL: {sql}"
        assert params is not None and expected_artisan_id in params, (
            f"Expected {expected_artisan_id} in SQL params {params!r} for {sql}"
        )
        if forbidden_artisan_id is not None:
            assert forbidden_artisan_id not in params, (
                f"Forbidden artisan_id {forbidden_artisan_id} leaked into SQL params {params!r}"
            )


def _build_deps(
    conn: RecordingConn,
    *,
    llm: FakeLLM | None = None,
    stt: FakeSTT | None = None,
    tts: FakeTTS | None = None,
    storage: FakeStorage | None = None,
    agents: AgentRegistry | None = None,
    now: datetime | None = None,
) -> Deps:
    clock_dt = now or conn.now
    return Deps(
        conn=lambda: conn,
        llm=llm if llm is not None else FakeLLM(),
        stt=stt if stt is not None else FakeSTT(),
        tts=tts if tts is not None else FakeTTS(),
        storage=storage if storage is not None else FakeStorage(),
        agents=agents if agents is not None else default_registry(),
        clock=lambda: clock_dt,
    )


async def test_pending_proposal_nahi_records_na_and_leaves_price_unchanged() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    artisan_id = artisan["id"]
    piece = conn.seed_piece(artisan_id, stage="PRICED", price_inr=None)
    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    prop = conn.seed_pending_proposal(
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="2600 rupaye theek hai?",
    )

    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    llm = FakeLLM(text_responses=["Theek hai, kya badalna hai?"])
    deps = _build_deps(conn, llm=llm, agents=registry)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="nahi"),
    )

    assert result.proposal is None
    assert result.reply.text_native == "Theek hai, kya badalna hai?"
    assert result.piece is not None
    assert result.piece.price_inr is None
    assert result.piece.stage == "PRICED"
    assert conn.proposals[prop["id"]]["status"] == "rejected"
    assert len(conn.approvals) == 1
    assert conn.approvals[0]["decision"] == "NA"
    assert agent.executed_proposals == []
    assert llm.json_calls == []
    _assert_all_sql_scoped(conn, artisan_id)


async def test_pending_proposal_haan_executes_exact_payload_and_tampered_fails() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    artisan_id = artisan["id"]
    piece = conn.seed_piece(artisan_id, stage="PRICED", price_inr=None)
    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    digest = payload_hash(payload)
    prop = conn.seed_pending_proposal(
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=digest,
        spoken_summary="2600 rupaye, haan?",
    )

    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    deps = _build_deps(conn, agents=registry)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="haan"),
    )

    assert result.proposal is None
    assert result.piece is not None
    assert result.piece.price_inr == "2600"
    assert result.piece.cost_floor_inr == "1900"
    assert result.piece.stage == "APPROVED"
    assert conn.proposals[prop["id"]]["status"] == "approved"
    assert len(conn.approvals) == 1
    assert conn.approvals[0]["decision"] == "HAAN"
    assert conn.approvals[0]["payload_hash"] == digest
    assert len(agent.executed_proposals) == 1
    assert agent.executed_proposals[0]["payload"] == payload

    different_payload = {
        "piece_id": str(piece["id"]),
        "price_inr": "2599",
        "cost_floor_inr": "1900",
    }
    assert (
        can_execute(
            DomainProposal(status="approved", payload_hash=digest),
            DomainApproval(decision=Decision.HAAN, payload_hash=digest),
            different_payload,
        )
        is False
    )
    with pytest.raises(PermissionError):
        await agent.execute_proposal(
            Ctx(conn=conn, artisan=artisan, piece=piece, llm=None, locale="hi-IN"),
            {**agent.executed_proposals[0], "payload": different_payload},
        )
    _assert_all_sql_scoped(conn, artisan_id)


async def test_pending_proposal_ok_records_unclear_rereads_and_does_not_decide() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="mr-IN")
    artisan_id = artisan["id"]
    piece = conn.seed_piece(artisan_id, stage="PRICED")
    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    spoken = "2600 rupaye theek aahet ka?"
    prop = conn.seed_pending_proposal(
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary=spoken,
    )

    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    deps = _build_deps(conn, agents=registry)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="ok"),
    )

    assert result.reply.text_native == spoken
    assert result.proposal is not None
    assert result.proposal.id == prop["id"]
    assert result.proposal.status == "pending"
    assert conn.proposals[prop["id"]]["status"] == "pending"
    assert len(conn.approvals) == 1
    assert conn.approvals[0]["decision"] == "UNCLEAR"
    assert agent.executed_proposals == []
    _assert_all_sql_scoped(conn, artisan_id)


async def test_button_haan_on_tampered_hash_refuses_and_bypasses_classify() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    artisan_id = artisan["id"]
    piece = conn.seed_piece(artisan_id, stage="PRICED", price_inr=None)
    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    prop = conn.seed_pending_proposal(
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash="0" * 64,
        spoken_summary="2600 rupaye?",
    )

    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    llm = FakeLLM(text_responses=["Hash match nahi hua, koi badlav nahi kiya."])
    deps = _build_deps(conn, llm=llm, agents=registry)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(
            piece_id=piece["id"],
            channel="button",
            proposal_id=prop["id"],
            decision="HAAN",
        ),
    )

    assert result.piece is not None
    assert result.piece.price_inr is None
    assert result.piece.stage == "PRICED"
    assert conn.proposals[prop["id"]]["status"] == "rejected"
    assert agent.executed_proposals == []
    assert llm.json_calls == []
    assert any(
        ev["metadata"].get("reason") == "hash_mismatch" and ev["metadata"].get("ok") is False
        for ev in conn.agent_events
    )
    _assert_all_sql_scoped(conn, artisan_id)


async def test_button_haan_executes_without_classify_when_valid() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    artisan_id = artisan["id"]
    piece = conn.seed_piece(artisan_id, stage="PRICED", price_inr=None)
    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    prop = conn.seed_pending_proposal(
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="2600 rupaye?",
    )

    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    deps = _build_deps(conn, agents=registry)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(
            piece_id=piece["id"],
            channel="button",
            proposal_id=prop["id"],
            decision="HAAN",
        ),
    )

    assert result.piece is not None
    assert result.piece.price_inr == "2600"
    assert result.piece.stage == "APPROVED"
    assert conn.approvals[0]["channel"] == "button"
    assert conn.approvals[0]["decision"] == "HAAN"
    assert len(agent.executed_proposals) == 1


async def test_second_pending_proposal_creation_is_refused() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    artisan_id = artisan["id"]
    piece = conn.seed_piece(artisan_id, stage="PHOTOS_OK")
    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}

    proposals.create_pending(
        conn,
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="First proposal",
    )
    with pytest.raises(psycopg.errors.UniqueViolation):
        proposals.create_pending(
            conn,
            artisan_id,
            piece_id=piece["id"],
            kind="price",
            payload=payload,
            payload_hash=payload_hash(payload),
            spoken_summary="Second proposal",
        )

    from app.agents.base import ProposalDraft

    class _DoubleProposalAgent:
        name = "double_mol"

        async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
            _ = (intent, utterance)
            proposals.create_pending(
                ctx.conn,
                artisan_id,
                piece_id=piece2["id"],
                kind="price",
                payload=payload,
                payload_hash=payload_hash(payload),
                spoken_summary="Created directly",
            )
            return AgentResult(
                reply_native="Second",
                reply_en="Second",
                proposal=ProposalDraft(
                    kind="price",
                    piece_id=piece2["id"],
                    payload=payload,
                    spoken_summary="Second draft",
                ),
            )

    conn2 = RecordingConn()
    piece2 = conn2.seed_piece(artisan_id, stage="PHOTOS_OK")
    registry = AgentRegistry()
    registry.register(Intent.PRICE, _DoubleProposalAgent(), proposal_kinds=())
    deps = _build_deps(
        conn2,
        llm=FakeLLM(json_responses=[{"intent": "price"}]),
        agents=registry,
    )
    with pytest.raises(ProposalPendingError):
        await handle_turn(deps, artisan, TurnInput(piece_id=piece2["id"], text="price batao"))


async def test_disallowed_intent_for_stage_replies_and_writes_nothing() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN", onboarded=True)
    artisan_id = artisan["id"]
    piece = conn.seed_piece(artisan_id, stage="DRAFT")

    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    llm = FakeLLM(
        json_responses=[{"intent": "price"}],
        text_responses=["Pehle photo aur kahani poori karein."],
    )
    deps = _build_deps(conn, llm=llm, agents=registry)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="daam tay karo"),
    )

    assert result.reply.text_native == "Pehle photo aur kahani poori karein."
    assert result.proposal is None
    assert result.piece is not None
    assert result.piece.stage == "DRAFT"
    assert result.piece.price_inr is None
    assert agent.handle_calls == []
    assert conn.proposals == {}
    assert conn.approvals == []
    assert not any("UPDATE PIECES" in sql.upper() for sql, _ in conn.calls)
    _assert_all_sql_scoped(conn, artisan_id)


async def test_onboard_disallowed_when_already_onboarded() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN", onboarded=True)
    llm = FakeLLM(
        json_responses=[{"intent": "onboard"}],
        text_responses=["Aapka profile pehle se bana hai."],
    )
    deps = _build_deps(conn, llm=llm)
    result = await handle_turn(deps, artisan, TurnInput(text="mera naam set karo"))
    assert result.reply.text_native == "Aapka profile pehle se bana hai."
    assert any(
        ev["metadata"].get("step") == "route" and ev["metadata"].get("allowed") is False
        for ev in conn.agent_events
    )


async def test_expired_proposal_marks_expired_and_does_not_route_utterance() -> None:
    now = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)
    conn = RecordingConn(now=now)
    artisan = make_artisan(locale="hi-IN")
    artisan_id = artisan["id"]
    piece = conn.seed_piece(artisan_id, stage="PRICED")
    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    prop = conn.seed_pending_proposal(
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="2600 rupaye?",
        created_at=now - timedelta(hours=25),
    )

    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    llm = FakeLLM(text_responses=["Pichla prastav 24 ghante baad samapt ho gaya."])
    deps = _build_deps(conn, llm=llm, agents=registry, now=now)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="haan"),
    )

    assert result.proposal is None
    assert conn.proposals[prop["id"]]["status"] == "expired"
    assert conn.approvals == []
    assert agent.executed_proposals == []
    assert llm.json_calls == []
    assert "24" in (result.reply.text_native or "")
    _assert_all_sql_scoped(conn, artisan_id)


async def test_low_confidence_stt_asks_to_repeat_and_skips_routing() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="ta-IN")
    stt = FakeSTT([FakeTranscript(text="mumble", lang="ta-IN", confidence=0.25, provider="sarvam")])
    llm = FakeLLM(text_responses=["Dayavu seidhu meendum sollungal."])
    deps = _build_deps(conn, llm=llm, stt=stt)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(audio=b"webm-bytes", audio_content_type="audio/webm"),
    )

    assert result.needs == "repeat"
    assert result.transcript is not None
    assert result.transcript.confidence == 0.25
    assert result.reply.text_native == "Dayavu seidhu meendum sollungal."
    assert llm.json_calls == []
    steps = [ev["metadata"]["step"] for ev in conn.agent_events]
    assert steps == ["input", "reply", "persist"]
    _assert_all_sql_scoped(conn, artisan["id"])


async def test_tts_failure_yields_text_only_with_degraded_flag() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    llm = FakeLLM(
        json_responses=[{"intent": "photos"}],
        text_responses=["Ha bhag ajun upalabdh nahi."],
    )
    tts = FakeTTS([FakeSpeechUnavailable("Sarvam down")])
    deps = _build_deps(conn, llm=llm, tts=tts)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="photo bagha"),
    )

    assert result.reply.text_native == "Ha bhag ajun upalabdh nahi."
    assert result.reply.audio_url is None
    assert result.degraded == ["tts_fallback"]
    _assert_all_sql_scoped(conn, artisan["id"])


async def test_empty_registry_replies_via_llm_and_degrades_when_unavailable() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="bn-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")

    llm_ok = FakeLLM(
        json_responses=[{"intent": "photos"}],
        text_responses=["Ei dhap ekhono chalu hoyni."],
    )
    res_ok = await handle_turn(
        _build_deps(conn, llm=llm_ok),
        artisan,
        TurnInput(piece_id=piece["id"], text="chobi dekho"),
    )
    assert res_ok.reply.text_native == "Ei dhap ekhono chalu hoyni."
    assert res_ok.needs is None

    conn_down = RecordingConn()
    piece2 = conn_down.seed_piece(artisan["id"], stage="DRAFT")
    llm_down = FakeLLM(
        json_responses=[{"intent": "photos"}],
        text_responses=[FakeLLMUnavailable("Groq down")],
    )
    res_down = await handle_turn(
        _build_deps(conn_down, llm=llm_down),
        artisan,
        TurnInput(piece_id=piece2["id"], text="chobi dekho"),
    )
    assert res_down.needs == "type_instead"
    assert res_down.reply.text_native is None
    assert res_down.reply.text_en == "This step is not available yet."
    assert res_down.reply.audio_url is None


async def test_every_step_writes_agent_events_and_storage_signed_url() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK")
    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    stt = FakeSTT(
        [FakeTranscript(text="price batao", lang="hi-IN", confidence=0.92, provider="groq-whisper")]
    )
    llm = FakeLLM(json_responses=[{"intent": "price"}])
    storage = FakeStorage()
    deps = _build_deps(conn, llm=llm, stt=stt, storage=storage, agents=registry)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], audio=b"audio-bytes", audio_content_type="audio/webm"),
    )

    assert result.degraded == ["stt_fallback"]
    assert result.reply.audio_url is not None
    assert f"artisans/{artisan['id']}/audio/{result.turn_id}.wav" in result.reply.audio_url
    assert result.proposal is not None
    assert result.proposal.status == "pending"

    steps = [ev["metadata"]["step"] for ev in conn.agent_events]
    assert steps == ["input", "pending_proposal", "route", "agent", "reply", "persist"]
    assert len(conn.messages) == 2
    assert conn.messages[0]["role"] == "user"
    assert conn.messages[1]["role"] == "assistant"
    _assert_all_sql_scoped(conn, artisan["id"])


async def test_agent_cannot_write_stage_price_or_floor_outside_execute_proposal() -> None:
    class _SneakyAgent:
        name = "sneaky"

        async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
            _ = (ctx, intent, utterance)
            return AgentResult(
                reply_native="Updated",
                reply_en="Updated",
                piece_updates={"price_inr": Decimal("999")},
            )

    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK", price_inr=None)
    registry = AgentRegistry()
    registry.register(Intent.PRICE, _SneakyAgent(), proposal_kinds=())
    deps = _build_deps(
        conn,
        llm=FakeLLM(json_responses=[{"intent": "price"}]),
        agents=registry,
    )

    with pytest.raises(PermissionError, match="outside execute_proposal"):
        await handle_turn(deps, artisan, TurnInput(piece_id=piece["id"], text="price set karo"))
    assert conn.pieces[piece["id"]]["price_inr"] is None


async def test_cross_artisan_piece_and_proposal_never_leak_or_call_other_artisan_id() -> None:
    conn = RecordingConn()
    artisan_a = make_artisan(artisan_id=uuid4(), locale="hi-IN")
    artisan_b = make_artisan(artisan_id=uuid4(), locale="hi-IN")
    piece_b = conn.seed_piece(artisan_b["id"], stage="PRICED")
    payload = {"piece_id": str(piece_b["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    prop_b = conn.seed_pending_proposal(
        artisan_b["id"],
        piece_id=piece_b["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="2600?",
    )

    deps = _build_deps(conn, llm=FakeLLM(json_responses=[{"intent": "smalltalk"}]))
    from app.agents.base import PieceNotFoundError, ProposalNotFoundError

    with pytest.raises(PieceNotFoundError):
        await handle_turn(deps, artisan_a, TurnInput(piece_id=piece_b["id"], text="hello"))

    with pytest.raises(ProposalNotFoundError):
        await handle_turn(
            deps,
            artisan_a,
            TurnInput(channel="button", proposal_id=prop_b["id"], decision="HAAN"),
        )

    _assert_all_sql_scoped(conn, artisan_a["id"], forbidden_artisan_id=artisan_b["id"])


async def test_g1_haan_permission_error_rolls_back_savepoint_and_marks_rejected() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    artisan_id = artisan["id"]
    piece = conn.seed_piece(artisan_id, stage="PRICED", price_inr=None, cost_floor_inr=None)
    payload = {"piece_id": str(piece["id"]), "price_inr": "1200", "cost_floor_inr": "1900"}
    prop = conn.seed_pending_proposal(
        artisan_id,
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="1200 rupaye, haan?",
    )

    class _PartialWriteFailingExecutor:
        name = "mol"

        async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
            raise AssertionError("handle should not be called")

        async def execute_proposal(self, ctx: Ctx, proposal: Mapping[str, Any]) -> AgentResult:
            _ = proposal
            pieces.update_fields(
                ctx.conn,
                artisan_id,
                piece["id"],
                price_inr=Decimal("1200"),
                cost_floor_inr=Decimal("1900"),
            )
            raise PermissionError("Below cost floor")

    registry = AgentRegistry()
    registry.register(Intent.PRICE, _PartialWriteFailingExecutor(), proposal_kinds=("price",))
    llm = FakeLLM(text_responses=["Satyaapan fail hua, koi badlav nahi hua."])
    deps = _build_deps(conn, llm=llm, agents=registry)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="haan"),
    )

    assert conn.pieces[piece["id"]]["price_inr"] is None
    assert conn.pieces[piece["id"]]["cost_floor_inr"] is None
    assert conn.pieces[piece["id"]]["stage"] == "PRICED"
    assert conn.approvals == []
    assert conn.proposals[prop["id"]]["status"] == "rejected"
    assert result.proposal is None
    assert "no changes" in result.reply.text_en.lower()
    assert any(
        ev["metadata"].get("reason") == "executor_refused" and ev["metadata"].get("ok") is False
        for ev in conn.agent_events
    )


async def test_g2_haan_loads_proposal_piece_and_never_falls_back_to_session_piece() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    artisan_id = artisan["id"]
    session_piece = conn.seed_piece(artisan_id, stage="DRAFT", title="Session Piece")
    proposal_piece = conn.seed_piece(artisan_id, stage="PRICED", title="Proposal Piece")

    payload = {
        "piece_id": str(proposal_piece["id"]),
        "price_inr": "2600",
        "cost_floor_inr": "1900",
    }
    conn.seed_pending_proposal(
        artisan_id,
        piece_id=proposal_piece["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="2600 rupaye?",
    )

    seen_pieces: list[dict[str, Any] | None] = []

    class _SpyPriceAgent(FakePriceAgent):
        async def execute_proposal(self, ctx: Ctx, proposal: Mapping[str, Any]) -> AgentResult:
            seen_pieces.append(ctx.piece)
            return await super().execute_proposal(ctx, proposal)

    registry = AgentRegistry()
    registry.register(Intent.PRICE, _SpyPriceAgent(), proposal_kinds=("price",))
    deps = _build_deps(conn, agents=registry)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=session_piece["id"], text="haan"),
    )

    assert len(seen_pieces) == 1
    assert seen_pieces[0] is not None
    assert seen_pieces[0]["id"] == proposal_piece["id"]
    assert conn.pieces[proposal_piece["id"]]["stage"] == "APPROVED"
    assert conn.pieces[proposal_piece["id"]]["price_inr"] == Decimal("2600")
    assert conn.pieces[session_piece["id"]]["stage"] == "DRAFT"
    assert conn.pieces[session_piece["id"]]["price_inr"] is None
    assert result.piece is not None and result.piece.id == proposal_piece["id"]

    # Missing proposal piece_id must be refused even when session piece exists.
    conn2 = RecordingConn()
    session_piece2 = conn2.seed_piece(artisan_id, stage="PRICED", title="Session Piece 2")
    missing_piece_id = uuid4()
    payload2 = {
        "piece_id": str(missing_piece_id),
        "price_inr": "2600",
        "cost_floor_inr": "1900",
    }
    prop2 = conn2.seed_pending_proposal(
        artisan_id,
        piece_id=missing_piece_id,
        kind="price",
        payload=payload2,
        payload_hash=payload_hash(payload2),
        spoken_summary="2600?",
    )
    spy2 = _SpyPriceAgent()
    reg2 = AgentRegistry()
    reg2.register(Intent.PRICE, spy2, proposal_kinds=("price",))
    res2 = await handle_turn(
        _build_deps(
            conn2,
            llm=FakeLLM(text_responses=["Piece nahi mila, koi badlav nahi."]),
            agents=reg2,
        ),
        artisan,
        TurnInput(piece_id=session_piece2["id"], text="haan"),
    )
    assert spy2.executed_proposals == []
    assert conn2.pieces[session_piece2["id"]]["stage"] == "PRICED"
    assert conn2.pieces[session_piece2["id"]]["price_inr"] is None
    assert conn2.proposals[prop2["id"]]["status"] == "rejected"
    assert res2.piece is None
    assert any(
        ev["metadata"].get("reason") == "piece_not_found" for ev in conn2.agent_events
    )


async def test_g3_no_tx_across_network_and_approval_commits_before_tts_and_persist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    tx_depths: list[tuple[str, int]] = []

    class _TxCheckingSTT(FakeSTT):
        async def transcribe(
            self, audio: bytes, *, content_type: str, lang_hint: str | None
        ) -> FakeTranscript:
            tx_depths.append(("stt", conn.in_transaction))
            return await super().transcribe(audio, content_type=content_type, lang_hint=lang_hint)

    class _TxCheckingLLM(FakeLLM):
        async def complete_json(self, **kwargs: Any) -> Any:
            tx_depths.append(("llm_json", conn.in_transaction))
            return await super().complete_json(**kwargs)

        async def complete_text(self, **kwargs: Any) -> str:
            tx_depths.append(("llm_text", conn.in_transaction))
            return await super().complete_text(**kwargs)

    class _TxCheckingTTS(FakeTTS):
        async def synthesize(self, text: str, *, lang: str) -> Any:
            tx_depths.append(("tts", conn.in_transaction))
            return await super().synthesize(text, lang=lang)

    deps = _build_deps(
        conn,
        stt=_TxCheckingSTT([FakeTranscript(text="photo dekho", lang="hi-IN", confidence=0.95)]),
        llm=_TxCheckingLLM(
            json_responses=[{"intent": "photos"}],
            text_responses=["Yeh kadam abhi uplabdh nahi hai."],
        ),
        tts=_TxCheckingTTS(),
    )
    await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], audio=b"webm-bytes", audio_content_type="audio/webm"),
    )
    assert tx_depths == [("stt", 0), ("llm_json", 0), ("llm_text", 0), ("tts", 0)]

    # Approval + execution commits before TTS and survives a persist failure.
    conn2 = RecordingConn()
    piece2 = conn2.seed_piece(artisan["id"], stage="PRICED")
    payload = {"piece_id": str(piece2["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    prop = conn2.seed_pending_proposal(
        artisan["id"],
        piece_id=piece2["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="2600 rupaye?",
    )
    observed_before_tts: list[tuple[int, int, str, str]] = []

    class _PreTTSObserver(FakeTTS):
        async def synthesize(self, text: str, *, lang: str) -> Any:
            observed_before_tts.append(
                (
                    conn2.in_transaction,
                    conn2.committed_count,
                    conn2.proposals[prop["id"]]["status"],
                    conn2.pieces[piece2["id"]]["stage"],
                )
            )
            return await super().synthesize(text, lang=lang)

    def _boom_add_message(*args: Any, **kwargs: Any) -> dict[str, Any]:
        raise RuntimeError("DB persist boom")

    monkeypatch.setattr(sessions, "add_message", _boom_add_message)
    reg2 = AgentRegistry()
    reg2.register(Intent.PRICE, FakePriceAgent(), proposal_kinds=("price",))
    deps2 = _build_deps(conn2, tts=_PreTTSObserver(), agents=reg2)

    with pytest.raises(RuntimeError, match="DB persist boom"):
        await handle_turn(deps2, artisan, TurnInput(piece_id=piece2["id"], text="haan"))

    assert observed_before_tts
    tx_depth, committed, prop_status, piece_stage = observed_before_tts[0]
    assert tx_depth == 0
    assert committed >= 1
    assert prop_status == "approved"
    assert piece_stage == "APPROVED"

    # Persist failure must not roll back the committed approval or piece update.
    assert conn2.proposals[prop["id"]]["status"] == "approved"
    assert len(conn2.approvals) == 1
    assert conn2.approvals[0]["decision"] == "HAAN"
    assert conn2.pieces[piece2["id"]]["stage"] == "APPROVED"
    assert conn2.pieces[piece2["id"]]["price_inr"] == Decimal("2600")



@pytest.mark.parametrize(
    ("locale", "expected_native"),
    [
        ("en-IN", "The assistant is not connected yet."),
        ("hi-IN", "सहायक अभी जुड़ा नहीं है।"),
        ("mr-IN", "सहाय्यक अजून जोडलेला नाही."),
        ("ta-IN", None),
    ],
)
async def test_unconfigured_gemini_replies_assistant_not_connected_without_model(
    locale: str,
    expected_native: str | None,
) -> None:
    from app.config import Settings
    from app.services.llm import GeminiLLM
    from app.services.speech import GeminiSTT

    conn = RecordingConn()
    artisan = make_artisan(locale=locale)
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    cfg = Settings(_env_file=None, app_env="test", gemini_api_key="")
    deps = Deps(
        conn=conn,
        llm=GeminiLLM(cfg),
        stt=GeminiSTT(cfg),
        tts=None,
        storage=FakeStorage(),
        agents=AgentRegistry(),
    )

    text_res = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="price batao"),
    )
    assert text_res.reply.text_en == "The assistant is not connected yet."
    assert text_res.reply.text_native == expected_native
    assert text_res.needs is None
    assert "did not understand" not in text_res.reply.text_en.lower()

    audio_res = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], audio=b"audio-bytes", audio_content_type="audio/webm"),
    )
    assert audio_res.reply.text_en == "The assistant is not connected yet."
    assert audio_res.reply.text_native == expected_native
    assert audio_res.needs is None


async def test_haan_na_approval_works_without_gemini_api_key() -> None:
    from app.config import Settings
    from app.domain.approval import payload_hash
    from app.services.llm import GeminiLLM

    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    piece = conn.seed_piece(artisan["id"], stage="STORY_OK")
    payload = {"piece_id": str(piece["id"]), "price_inr": "2800", "cost_floor_inr": "1900"}
    prop = conn.seed_pending_proposal(
        artisan["id"],
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="2800 rupaye?",
    )
    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    cfg = Settings(_env_file=None, app_env="test", gemini_api_key="")
    deps = _build_deps(
        conn,
        llm=GeminiLLM(cfg),
        agents=registry,
    )

    res = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="Haan theek hai"),
    )
    assert res.proposal is None
    assert conn.proposals[prop["id"]]["status"] == "approved"
    assert len(agent.executed_proposals) == 1
    assert agent.executed_proposals[0]["id"] == prop["id"]
