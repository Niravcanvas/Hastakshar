from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from app.agents.base import AgentResult, Ctx, Intent, ProposalDraft
from app.agents.registry import AgentRegistry
from app.db.repos import proposals
from app.deps import (
    current_artisan,
    get_agent_registry,
    get_clock,
    get_conn,
    get_llm,
    get_redis,
    get_storage,
    get_stt,
    get_tts,
)
from app.domain.approval import payload_hash
from app.main import create_app
from tests.agents.fakes import (
    FakeLLM,
    FakePriceAgent,
    FakeRedis,
    FakeSpeechUnavailable,
    FakeStorage,
    FakeSTT,
    FakeTranscript,
    FakeTTS,
    RecordingConn,
    make_artisan,
)


def _make_client(
    conn: RecordingConn,
    artisan: dict[str, object],
    *,
    llm: FakeLLM | None = None,
    stt: FakeSTT | None = None,
    tts: FakeTTS | None = None,
    storage: FakeStorage | None = None,
    agents: AgentRegistry | None = None,
    redis: FakeRedis | None = None,
    now: datetime | None = None,
) -> TestClient:
    app = create_app()
    app.dependency_overrides[current_artisan] = lambda: artisan
    app.dependency_overrides[get_conn] = lambda: conn
    app.dependency_overrides[get_llm] = lambda: llm if llm is not None else FakeLLM()
    app.dependency_overrides[get_stt] = lambda: stt if stt is not None else FakeSTT()
    app.dependency_overrides[get_tts] = lambda: tts if tts is not None else FakeTTS()
    app.dependency_overrides[get_storage] = (
        lambda: storage if storage is not None else FakeStorage()
    )
    app.dependency_overrides[get_agent_registry] = (
        lambda: agents if agents is not None else AgentRegistry()
    )
    app.dependency_overrides[get_clock] = lambda: (lambda: now or conn.now)
    app.dependency_overrides[get_redis] = lambda: redis
    return TestClient(app)


def test_post_turn_json_text_and_signed_audio_url() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK")
    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))

    client = _make_client(
        conn,
        artisan,
        llm=FakeLLM(json_responses=[{"intent": "price"}]),
        agents=registry,
    )
    resp = client.post(
        "/api/v1/turn",
        json={"piece_id": str(piece["id"]), "text": "daam batao", "channel": "pwa"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["transcript"] is None
    assert data["reply"]["text_native"] == "Suggested price is 2600 rupees. Haan?"
    assert data["reply"]["audio_url"].startswith(
        f"https://storage.fake/artisans/{artisan['id']}/audio/{data['turn_id']}.wav"
    )
    assert data["proposal"]["status"] == "pending"
    assert data["proposal"]["payload"]["price_inr"] == "2600"
    assert data["piece"]["market_band"] is None
    assert data["needs"] is None
    assert data["degraded"] == []


def test_post_turn_multipart_audio_and_tts_degraded() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    stt = FakeSTT([FakeTranscript(text="namaste", lang="mr-IN", confidence=0.95)])
    llm = FakeLLM(
        json_responses=[{"intent": "smalltalk"}],
        text_responses=["Namaskar!"],
    )
    tts = FakeTTS([FakeSpeechUnavailable("Sarvam error")])

    client = _make_client(conn, artisan, llm=llm, stt=stt, tts=tts)
    resp = client.post(
        "/api/v1/turn",
        data={"piece_id": str(piece["id"]), "lang": "mr-IN", "channel": "pwa"},
        files={"audio": ("voice.webm", b"OggS-fake-webm", "audio/webm;codecs=opus")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["transcript"] == {"text_native": "namaste", "lang": "mr-IN", "confidence": 0.95}
    assert data["reply"]["audio_url"] is None
    assert data["degraded"] == ["tts_fallback"]


def test_post_turn_audio_validation_size_and_content_type() -> None:
    conn = RecordingConn()
    artisan = make_artisan()
    client = _make_client(conn, artisan)

    bad_type = client.post(
        "/api/v1/turn",
        files={"audio": ("pic.png", b"PNG", "image/png")},
    )
    assert bad_type.status_code == 422
    assert bad_type.json()["error"]["code"] == "validation_error"

    too_big = client.post(
        "/api/v1/turn",
        files={"audio": ("big.webm", b"x" * (2 * 1024 * 1024 + 1), "audio/webm")},
    )
    assert too_big.status_code == 422
    assert too_big.json()["error"]["code"] == "validation_error"

    empty_audio = client.post(
        "/api/v1/turn",
        files={"audio": ("empty.wav", b"", "audio/wav")},
    )
    assert empty_audio.status_code == 422
    assert empty_audio.json()["error"]["code"] == "validation_error"


def test_post_turn_idempotency_key_with_redis_and_without_redis() -> None:
    conn = RecordingConn()
    artisan = make_artisan()
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    llm = FakeLLM(
        json_responses=[{"intent": "smalltalk"}],
        text_responses=["Namaste!"],
    )
    redis = FakeRedis()
    client = _make_client(conn, artisan, llm=llm, redis=redis)

    first = client.post(
        "/api/v1/turn",
        headers={"Idempotency-Key": "req-123"},
        json={"piece_id": str(piece["id"]), "text": "namaste"},
    )
    second = client.post(
        "/api/v1/turn",
        headers={"Idempotency-Key": "req-123"},
        json={"piece_id": str(piece["id"]), "text": "namaste"},
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    assert len(llm.json_calls) == 1

    # Without Redis, Idempotency-Key is ignored and each turn runs normally.
    llm_no_redis = FakeLLM(
        json_responses=[{"intent": "smalltalk"}, {"intent": "smalltalk"}],
        text_responses=["One", "Two"],
    )
    client_no_redis = _make_client(conn, artisan, llm=llm_no_redis, redis=None)
    r1 = client_no_redis.post(
        "/api/v1/turn",
        headers={"Idempotency-Key": "req-999"},
        json={"piece_id": str(piece["id"]), "text": "hi"},
    )
    r2 = client_no_redis.post(
        "/api/v1/turn",
        headers={"Idempotency-Key": "req-999"},
        json={"piece_id": str(piece["id"]), "text": "hi"},
    )
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["turn_id"] != r2.json()["turn_id"]


def test_proposals_routes_scoped_to_artisan_and_button_approval_detail() -> None:
    now = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)
    conn = RecordingConn(now=now)
    artisan_a = make_artisan(artisan_id=uuid4(), locale="hi-IN")
    artisan_b = make_artisan(artisan_id=uuid4(), locale="hi-IN")

    piece_a = conn.seed_piece(artisan_a["id"], stage="PRICED")
    payload_a = {"piece_id": str(piece_a["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    prop_a = conn.seed_pending_proposal(
        artisan_a["id"],
        piece_id=piece_a["id"],
        kind="price",
        payload=payload_a,
        payload_hash=payload_hash(payload_a),
        spoken_summary="2600 rupaye?",
    )

    piece_b = conn.seed_piece(artisan_b["id"], stage="PRICED")
    payload_b = {"piece_id": str(piece_b["id"]), "price_inr": "3000", "cost_floor_inr": "2100"}
    prop_b = conn.seed_pending_proposal(
        artisan_b["id"],
        piece_id=piece_b["id"],
        kind="price",
        payload=payload_b,
        payload_hash=payload_hash(payload_b),
        spoken_summary="3000 rupaye?",
    )

    registry = AgentRegistry()
    registry.register(Intent.PRICE, FakePriceAgent(), proposal_kinds=("price",))
    client = _make_client(conn, artisan_a, agents=registry, now=now)

    pending_resp = client.get("/api/v1/proposals/pending")
    assert pending_resp.status_code == 200
    assert pending_resp.json()["id"] == str(prop_a["id"])
    assert pending_resp.json()["status"] == "pending"

    cross_artisan_get = client.get(f"/api/v1/proposals/{prop_b['id']}")
    assert cross_artisan_get.status_code == 404

    button_resp = client.post(
        "/api/v1/turn",
        json={"channel": "button", "proposal_id": str(prop_a["id"]), "decision": "HAAN"},
    )
    assert button_resp.status_code == 200
    assert button_resp.json()["proposal"] is None
    assert button_resp.json()["piece"]["price_inr"] == "2600"
    assert button_resp.json()["piece"]["stage"] == "APPROVED"

    assert client.get("/api/v1/proposals/pending").status_code == 404

    detail_resp = client.get(f"/api/v1/proposals/{prop_a['id']}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["status"] == "approved"
    assert len(detail["approvals"]) == 1
    assert detail["approvals"][0]["decision"] == "HAAN"


def test_get_pending_proposal_expires_old_proposal_and_returns_404() -> None:
    now = datetime(2026, 12, 10, 12, 0, 0, tzinfo=UTC)
    conn = RecordingConn(now=now)
    artisan = make_artisan()
    piece = conn.seed_piece(artisan["id"], stage="PRICED")
    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}
    prop = conn.seed_pending_proposal(
        artisan["id"],
        piece_id=piece["id"],
        kind="price",
        payload=payload,
        payload_hash=payload_hash(payload),
        spoken_summary="2600?",
        created_at=now - timedelta(hours=25),
    )

    client = _make_client(conn, artisan, now=now)
    resp = client.get("/api/v1/proposals/pending")
    assert resp.status_code == 404
    assert conn.proposals[prop["id"]]["status"] == "expired"


def test_post_turn_returns_409_proposal_pending_on_duplicate_create() -> None:
    conn = RecordingConn()
    artisan = make_artisan()
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK")
    payload = {"piece_id": str(piece["id"]), "price_inr": "2600", "cost_floor_inr": "1900"}

    class _DoubleCreateAgent:
        name = "double"

        async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
            _ = (intent, utterance)
            proposals.create_pending(
                ctx.conn,
                artisan["id"],
                piece_id=piece["id"],
                kind="price",
                payload=payload,
                payload_hash=payload_hash(payload),
                spoken_summary="First",
            )
            return AgentResult(
                reply_native="Second",
                reply_en="Second",
                proposal=ProposalDraft(
                    kind="price",
                    piece_id=piece["id"],
                    payload=payload,
                    spoken_summary="Second",
                ),
            )

    registry = AgentRegistry()
    registry.register(Intent.PRICE, _DoubleCreateAgent(), proposal_kinds=())
    client = _make_client(
        conn,
        artisan,
        llm=FakeLLM(json_responses=[{"intent": "price"}]),
        agents=registry,
    )
    resp = client.post(
        "/api/v1/turn",
        json={"piece_id": str(piece["id"]), "text": "price"},
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "proposal_pending"
