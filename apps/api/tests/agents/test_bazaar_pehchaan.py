from __future__ import annotations

import copy
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from app.agents import bazaar, pehchaan
from app.agents.base import Ctx, Intent, ProposalExecutor, TurnInput
from app.agents.bazaar import BazaarAgent, build_ondc_catalog_item
from app.agents.coordinator import Deps, handle_turn
from app.agents.pehchaan import PehchaanAgent, ProvenanceKeyError, build_qr_payload
from app.agents.registry import AgentRegistry
from app.db.repos import approvals, pieces, proposals
from app.db.repos import provenance as provenance_repo
from app.deps import get_conn, get_settings
from app.domain import provenance as provenance_domain
from app.domain.approval import payload_hash
from app.domain.truth_lock import Claim
from app.main import create_app
from tests.agents.fakes import (
    FakeLLM,
    FakeLLMUnavailable,
    FakeStorage,
    FakeSTT,
    FakeTTS,
    RecordingConn,
    _RecordingCursor,
    _unwrap_jsonb,
    make_artisan,
)
from tests.fakes import FakeConn, FakeCursor, InMemoryDB, _unwrap_param


@dataclass
class _Settings:
    provenance_key_path: str = ""
    app_env: str = "development"


class BazaarRecordingConn(RecordingConn):
    """RecordingConn extended locally with provenance table support and savepoint rollback."""

    def __init__(self, *, now: datetime | None = None) -> None:
        super().__init__(now=now)
        self.provenance: list[dict[str, Any]] = []

    @contextmanager
    def transaction(self) -> Any:
        prov_snapshot = copy.deepcopy(self.provenance)
        try:
            with super().transaction():
                yield self
        except Exception:
            self.provenance = prov_snapshot
            raise

    def seed_publishable_piece(
        self,
        artisan_id: UUID,
        *,
        stage: str = "APPROVED",
        title: str | None = "Paithani Silk Dupatta",
        story_native: str | None = "हाताने विणलेला पैठणी दुपट्टा.",
        story_en: str | None = "Handwoven mulberry silk Paithani dupatta.",
        claims: list[dict[str, Any]] | None = None,
        photos: list[dict[str, Any]] | None = None,
        price_inr: Decimal | None = Decimal("2600"),
        cost_floor_inr: Decimal | None = Decimal("1900"),
        truth_lock_passed: bool = True,
        craft_terms: list[str] | None = None,
    ) -> dict[str, Any]:
        row = self.seed_piece(
            artisan_id,
            stage=stage,
            title=title,
            price_inr=price_inr,
            cost_floor_inr=cost_floor_inr,
        )
        pid = row["id"]
        target = self.pieces[pid]
        target["story_native"] = story_native
        target["story_en"] = story_en
        target["claims"] = (
            claims
            if claims is not None
            else [
                {"attribute": "weave", "value": "paithani", "evidence": ["photo:p1"]},
                {"attribute": "fiber", "value": "mulberry silk", "evidence": ["transcript:t1"]},
            ]
        )
        target["photos"] = (
            photos
            if photos is not None
            else [
                {
                    "key": f"artisans/{artisan_id}/pieces/{pid}/p1.jpg",
                    "sha256": "a" * 64,
                    "bytes": 1234,
                }
            ]
        )
        target["truth_lock_passed"] = truth_lock_passed
        target["craft_terms"] = craft_terms if craft_terms is not None else ["paithani", "zari"]
        return copy.deepcopy(target)

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> _RecordingCursor:
        normalized = " ".join(sql.split()).upper()
        args = params or ()
        if normalized.startswith("INSERT INTO PROVENANCE"):
            self.calls.append((sql, params))
            artisan_id, piece_id, record, signature, key_id = args
            row = {
                "id": uuid4(),
                "artisan_id": artisan_id,
                "piece_id": piece_id,
                "record": _unwrap_jsonb(record),
                "signature": signature,
                "key_id": key_id,
                "created_at": self.now,
            }
            self.provenance.append(row)
            return _RecordingCursor(row, [row])

        if "FROM PROVENANCE WHERE ARTISAN_ID = %S AND PIECE_ID = %S" in normalized:
            self.calls.append((sql, params))
            artisan_id, piece_id = args
            matches = [
                p
                for p in self.provenance
                if p["artisan_id"] == artisan_id and p["piece_id"] == piece_id
            ]
            matches.sort(key=lambda r: r["created_at"], reverse=True)
            return _RecordingCursor(matches[0] if matches else None, matches[:1])

        return super().execute(sql, params)


class StoryCapableFakeConn(FakeConn):
    """FakeConn extended locally to support INSERT INTO provenance for route verification."""

    @contextmanager
    def transaction(self) -> Iterator[StoryCapableFakeConn]:
        with super().transaction():
            yield self

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> FakeCursor:
        normalized = " ".join(sql.split())
        if normalized.startswith("INSERT INTO provenance"):
            self.calls.append((sql, params))
            args = tuple(_unwrap_param(p) for p in (params or ()))
            artisan_id, piece_id, record, signature, key_id = args
            row = {
                "id": uuid4(),
                "artisan_id": artisan_id,
                "piece_id": piece_id,
                "record": copy.deepcopy(record),
                "signature": signature,
                "key_id": key_id,
                "created_at": datetime.now(UTC),
            }
            self.db.provenance.append(row)
            return FakeCursor([row])
        return super().execute(sql, params)


def _write_ed25519_key(path: Path) -> tuple[Ed25519PrivateKey, str]:
    priv = Ed25519PrivateKey.generate()
    pem = priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    path.write_bytes(pem)
    return priv, str(path)


def _assert_all_sql_scoped(conn: RecordingConn, artisan_id: UUID) -> None:
    assert conn.calls
    for sql, params in conn.calls:
        assert "artisan_id" in sql.lower(), f"Missing artisan_id filter in SQL: {sql}"
        assert params is not None and artisan_id in params, (
            f"Expected {artisan_id} in SQL params for {sql}"
        )


def _build_deps(
    conn: RecordingConn,
    *,
    settings: _Settings,
    llm: FakeLLM | None = None,
) -> Deps:
    registry = AgentRegistry()
    storage = FakeStorage()
    bazaar.register(registry, storage=storage, settings=settings)
    pehchaan.register(registry, storage=storage, settings=settings)
    return Deps(
        conn=lambda: conn,
        llm=llm if llm is not None else FakeLLM(),
        stt=FakeSTT(),
        tts=FakeTTS(),
        storage=storage,
        agents=registry,
        clock=lambda: conn.now,
    )


def _seed_approved_publish_proposal(
    conn: BazaarRecordingConn,
    artisan_id: UUID,
    piece: dict[str, Any],
    *,
    payload_override: dict[str, Any] | None = None,
    status: str = "approved",
    approval_decision: str | None = "HAAN",
    approval_hash_override: str | None = None,
    proposal_hash_override: str | None = None,
    kind: str = "publish",
) -> dict[str, Any]:
    payload = payload_override or {
        "piece_id": str(piece["id"]),
        "title": str(piece["title"]),
        "price_inr": "2600",
        "claims": piece["claims"],
        "photo_sha256": sorted(str(p["sha256"]) for p in piece["photos"]),
    }
    digest = payload_hash(payload)
    prop = conn.seed_pending_proposal(
        artisan_id,
        piece_id=piece["id"],
        kind=kind,
        payload=payload,
        payload_hash=proposal_hash_override or digest,
        spoken_summary="2600 rupayanna publish karayche ka?",
    )
    if approval_decision is not None:
        approvals.append(
            conn,
            artisan_id,
            proposal_id=prop["id"],
            payload_hash=approval_hash_override or digest,
            decision=approval_decision,
            utterance_native="hoy",
            channel="voice",
        )
    conn.proposals[prop["id"]]["status"] = status
    if status == "approved":
        conn.proposals[prop["id"]]["decided_at"] = conn.now
    return copy.deepcopy(conn.proposals[prop["id"]])


def test_register_wires_listing_and_publish_executor(tmp_path: Path) -> None:
    _, key_path = _write_ed25519_key(tmp_path / "key.pem")
    registry = AgentRegistry()
    storage = FakeStorage()
    settings = _Settings(provenance_key_path=key_path)

    bazaar.register(registry, storage=storage, settings=settings)
    pehchaan.register(registry, storage=storage, settings=settings)

    agent = registry.get_for_intent(Intent.LISTING)
    executor = registry.get_for_proposal("publish")
    assert agent is not None
    assert executor is agent
    assert isinstance(agent, ProposalExecutor)
    assert registry.registered_intents() == frozenset({Intent.LISTING})
    assert registry.registered_proposal_kinds() == frozenset({"publish"})


async def test_pre_approval_listing_moves_story_ok_to_listing_ok_without_price(
    tmp_path: Path,
) -> None:
    _, key_path = _write_ed25519_key(tmp_path / "key.pem")
    conn = BazaarRecordingConn()
    artisan = make_artisan(locale="mr-IN", craft="Paithani")
    piece = conn.seed_publishable_piece(
        artisan["id"],
        stage="STORY_OK",
        price_inr=Decimal("2600"),
        cost_floor_inr=Decimal("1900"),
        claims=[{"attribute": "weave", "value": "paithani", "evidence": ["photo:p1"]}],
        truth_lock_passed=False,
    )
    llm = FakeLLM(
        json_responses=[{"intent": "listing"}],
        text_responses=["तुमची यादी तयार आहे. किंमत अजून जोडलेली नाही."],
    )
    deps = _build_deps(conn, settings=_Settings(provenance_key_path=key_path), llm=llm)

    res = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="यादी तयार करा"),
    )

    assert res.proposal is None
    assert res.piece is not None
    assert res.piece.stage == "LISTING_OK"
    assert res.piece.truth_lock_passed is True
    # No generated product prose is stored, and no price reaches the reply prompt.
    assert "listing_en" not in res.piece.attributes
    assert len(llm.json_calls) == 1
    assert "2600" not in llm.text_calls[0]["user"]
    assert "1900" not in llm.text_calls[0]["user"]
    assert res.reply.text_native == "तुमची यादी तयार आहे. किंमत अजून जोडलेली नाही."
    _assert_all_sql_scoped(conn, artisan["id"])


async def test_pre_approval_listing_never_moves_backwards_from_priced(tmp_path: Path) -> None:
    _, key_path = _write_ed25519_key(tmp_path / "key.pem")
    conn = BazaarRecordingConn()
    artisan = make_artisan(locale="ta-IN", craft="Jamdani")
    piece = conn.seed_publishable_piece(
        artisan["id"],
        stage="PRICED",
        price_inr=None,
        cost_floor_inr=Decimal("1800"),
        claims=[{"attribute": "weave", "value": "jamdani", "evidence": ["photo:p1"]}],
        truth_lock_passed=False,
    )
    llm = FakeLLM(
        json_responses=[{"intent": "listing"}],
        text_responses=["பட்டியல் தயாராக உள்ளது. விலை ஒப்புதல் தேவை."],
    )
    deps = _build_deps(conn, settings=_Settings(provenance_key_path=key_path), llm=llm)

    res = await handle_turn(deps, artisan, TurnInput(piece_id=piece["id"], text="show listing"))

    assert res.piece is not None
    assert res.piece.stage == "PRICED"
    assert res.piece.truth_lock_passed is True
    assert "1800" not in llm.text_calls[0]["user"]
    assert res.proposal is None

    # Empty claims are refused even if the DB row was tampered to True.
    conn_empty = BazaarRecordingConn()
    p_empty = conn_empty.seed_publishable_piece(
        artisan["id"],
        stage="STORY_OK",
        claims=[],
        truth_lock_passed=True,
    )
    llm_empty = FakeLLM(
        json_responses=[{"intent": "listing"}],
        text_responses=["ஆதாரம் தேவை."],
    )
    res_empty = await handle_turn(
        _build_deps(conn_empty, settings=_Settings(provenance_key_path=key_path), llm=llm_empty),
        artisan,
        TurnInput(piece_id=p_empty["id"], text="list"),
    )
    assert res_empty.piece is not None
    assert res_empty.piece.stage == "STORY_OK"


async def test_listing_without_a_title_takes_it_from_verified_claims(tmp_path: Path) -> None:
    conn = BazaarRecordingConn()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_publishable_piece(
        artisan["id"],
        stage="STORY_OK",
        claims=[{"attribute": "weave", "value": "paithani", "evidence": ["photo:p1"]}],
    )
    conn.pieces[piece["id"]]["title"] = None
    result = await BazaarAgent().handle(
        Ctx(
            conn=conn,
            artisan=artisan,
            piece=conn.pieces[piece["id"]],
            llm=FakeLLM(text_responses=["तयार."]),
            locale="mr-IN",
        ),
        Intent.LISTING,
        "list",
    )
    assert result.piece_updates["title"] == "paithani"


@pytest.mark.parametrize(
    ("floor", "spoken"),
    [(None, "Publish at 2600 rupees?"), (Decimal("1900"), "Publish at 6200 rupees?")],
)
async def test_no_publish_proposal_without_a_floor_or_with_a_wrong_spoken_price(
    floor: Decimal | None, spoken: str
) -> None:
    conn = BazaarRecordingConn()
    artisan = make_artisan(locale="en-IN")
    piece = conn.seed_publishable_piece(
        artisan["id"], stage="APPROVED", price_inr=Decimal("2600"), cost_floor_inr=floor
    )
    if floor is None:
        conn.pieces[piece["id"]]["cost_floor_inr"] = None
    result = await BazaarAgent().handle(
        Ctx(
            conn=conn,
            artisan=artisan,
            piece=conn.pieces[piece["id"]],
            llm=FakeLLM(text_responses=[spoken, spoken]),
            locale="en-IN",
        ),
        Intent.LISTING,
        "publish",
    )
    assert result.proposal is None


async def test_pre_approval_listing_refusals_write_nothing(tmp_path: Path) -> None:
    _, key_path = _write_ed25519_key(tmp_path / "key.pem")
    settings = _Settings(provenance_key_path=key_path)
    agent = BazaarAgent(settings=settings)
    artisan = make_artisan(locale="mr-IN")

    # 1. LLM is None -> honest reply, stage stays STORY_OK, nothing written.
    conn1 = BazaarRecordingConn()
    p1 = conn1.seed_publishable_piece(artisan["id"], stage="STORY_OK")
    r1 = await agent.handle(
        Ctx(conn=conn1, artisan=artisan, piece=p1, llm=None, locale="mr-IN"),
        Intent.LISTING,
        "list",
    )
    assert r1.needs == "type_instead"
    assert r1.piece_updates == {}
    assert r1.proposal is None
    assert conn1.pieces[p1["id"]]["stage"] == "STORY_OK"

    # 2. LLM fails -> honest reply, nothing written.
    conn2 = BazaarRecordingConn()
    p2 = conn2.seed_publishable_piece(artisan["id"], stage="STORY_OK")
    r2 = await agent.handle(
        Ctx(
            conn=conn2,
            artisan=artisan,
            piece=p2,
            llm=FakeLLM(text_responses=[FakeLLMUnavailable("Groq down")]),
            locale="mr-IN",
        ),
        Intent.LISTING,
        "list",
    )
    assert r2.needs == "type_instead"
    assert r2.piece_updates == {}
    assert conn2.pieces[p2["id"]]["stage"] == "STORY_OK"

    # 3. Missing story or title -> asks for missing, writes nothing.
    conn3 = BazaarRecordingConn()
    p3 = conn3.seed_publishable_piece(
        artisan["id"], stage="STORY_OK", story_native=None, story_en=None
    )
    r3 = await agent.handle(
        Ctx(
            conn=conn3,
            artisan=artisan,
            piece=p3,
            llm=FakeLLM(text_responses=["कथा जोडा."]),
            locale="mr-IN",
        ),
        Intent.LISTING,
        "list",
    )
    assert "story" in r3.reply_en.lower()
    assert r3.piece_updates == {}
    assert conn3.pieces[p3["id"]]["stage"] == "STORY_OK"

    # 4. Only unverified claims -> refused by Truth-Lock, writes nothing.
    conn4 = BazaarRecordingConn()
    p4 = conn4.seed_publishable_piece(
        artisan["id"],
        stage="STORY_OK",
        claims=[{"attribute": "fiber", "value": "silk", "evidence": []}],
    )
    r4 = await agent.handle(
        Ctx(
            conn=conn4,
            artisan=artisan,
            piece=p4,
            llm=FakeLLM(text_responses=["पुरावा आवश्यक आहे."]),
            locale="mr-IN",
        ),
        Intent.LISTING,
        "list",
    )
    assert "evidence" in r4.reply_en.lower()
    assert r4.piece_updates == {}
    assert conn4.pieces[p4["id"]]["stage"] == "STORY_OK"

    # 5. Disallowed stages (DRAFT / PUBLISHED) -> honest refusal, writes nothing.
    for blocked_stage in ("DRAFT", "PHOTOS_OK", "PUBLISHED", "SOLD"):
        conn_s = BazaarRecordingConn()
        ps = conn_s.seed_publishable_piece(artisan["id"], stage=blocked_stage)
        rs = await agent.handle(
            Ctx(conn=conn_s, artisan=artisan, piece=ps, llm=FakeLLM(), locale="mr-IN"),
            Intent.LISTING,
            "list",
        )
        assert rs.piece_updates == {}
        assert rs.proposal is None
        assert conn_s.pieces[ps["id"]]["stage"] == blocked_stage


@pytest.mark.parametrize(
    ("overrides", "expected_missing_token"),
    [
        ({"claims": []}, "truth_lock"),
        (
            {
                "claims": [{"attribute": "weave", "value": "ikat", "evidence": []}],
                "truth_lock_passed": True,
            },
            "truth_lock",
        ),
        ({"photos": []}, "photo"),
        ({"story_native": None, "story_en": None}, "story"),
        ({"title": ""}, "title"),
        ({"price_inr": None}, "approved_price"),
        (
            {"price_inr": Decimal("1800"), "cost_floor_inr": Decimal("1900")},
            "approved_price_above_floor",
        ),
    ],
)
async def test_approved_stage_refuses_when_any_publish_precondition_missing(
    tmp_path: Path,
    overrides: dict[str, Any],
    expected_missing_token: str,
) -> None:
    _, key_path = _write_ed25519_key(tmp_path / "key.pem")
    conn = BazaarRecordingConn()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_publishable_piece(artisan["id"], stage="APPROVED", **overrides)
    agent = BazaarAgent(settings=_Settings(provenance_key_path=key_path))
    llm = FakeLLM(text_responses=["माहिती अपूर्ण आहे."])

    res = await agent.handle(
        Ctx(conn=conn, artisan=artisan, piece=piece, llm=llm, locale="mr-IN"),
        Intent.LISTING,
        "publish karo",
    )

    assert res.proposal is None
    assert res.piece_updates == {}
    assert conn.pieces[piece["id"]]["stage"] == "APPROVED"
    assert expected_missing_token in res.metadata.get("missing", [])
    assert "cannot publish yet" in res.reply_en.lower()
    assert conn.proposals == {}


async def test_approved_stage_llm_missing_or_fails_writes_nothing(tmp_path: Path) -> None:
    _, key_path = _write_ed25519_key(tmp_path / "key.pem")
    conn = BazaarRecordingConn()
    artisan = make_artisan(locale="ta-IN")
    piece = conn.seed_publishable_piece(artisan["id"], stage="APPROVED")
    agent = BazaarAgent(settings=_Settings(provenance_key_path=key_path))

    r_none = await agent.handle(
        Ctx(conn=conn, artisan=artisan, piece=piece, llm=None, locale="ta-IN"),
        Intent.LISTING,
        "publish",
    )
    assert r_none.proposal is None
    assert r_none.needs == "type_instead"

    r_err = await agent.handle(
        Ctx(
            conn=conn,
            artisan=artisan,
            piece=piece,
            llm=FakeLLM(text_responses=[FakeLLMUnavailable("offline")]),
            locale="ta-IN",
        ),
        Intent.LISTING,
        "publish",
    )
    assert r_err.proposal is None
    assert r_err.needs == "type_instead"
    assert conn.pieces[piece["id"]]["stage"] == "APPROVED"


async def test_full_publish_flow_nahi_unclear_haan_signs_provenance(tmp_path: Path) -> None:
    priv_key, key_path = _write_ed25519_key(tmp_path / "prov.pem")
    conn = BazaarRecordingConn()
    artisan = make_artisan(locale="mr-IN", craft="Paithani")
    piece = conn.seed_publishable_piece(
        artisan["id"],
        stage="APPROVED",
        truth_lock_passed=False,  # stale DB flag must be bypassed by real truth_lock.check
    )
    llm = FakeLLM(
        json_responses=[
            {"intent": "listing"},
            {"intent": "listing"},
        ],
        text_responses=[
            "2600 रुपयांना पब्लिश करायचे का? होय किंवा नाही सांगा.",
            "ठीक आहे, पब्लिश रद्द केले.",
            "2600 रुपयांना पब्लिश करायचे का? होय किंवा नाही सांगा.",
            "अभिनंदन! तुमचे उत्पादन प्रसिद्ध झाले आहे.",
        ],
    )
    deps = _build_deps(conn, settings=_Settings(provenance_key_path=key_path), llm=llm)

    # 1. Propose publish
    res1 = await handle_turn(deps, artisan, TurnInput(piece_id=piece["id"], text="publish kara"))
    assert res1.proposal is not None
    assert res1.proposal.kind == "publish"
    assert res1.proposal.payload == {
        "piece_id": str(piece["id"]),
        "title": "Paithani Silk Dupatta",
        "price_inr": "2600",
        "claims": piece["claims"],
        "photo_sha256": ["a" * 64],
    }
    assert res1.piece is not None and res1.piece.stage == "APPROVED"

    # 2. Artisan says "nahi" -> rejected, nothing published, no provenance
    res2 = await handle_turn(deps, artisan, TurnInput(piece_id=piece["id"], text="nahi"))
    assert res2.proposal is None
    assert conn.pieces[piece["id"]]["stage"] == "APPROVED"
    assert conn.provenance == []

    # 3. Propose publish again
    res3 = await handle_turn(deps, artisan, TurnInput(piece_id=piece["id"], text="publish kara"))
    assert res3.proposal is not None

    # 4. Artisan says "ok" -> UNCLEAR, re-reads spoken_summary, still pending
    res4 = await handle_turn(deps, artisan, TurnInput(piece_id=piece["id"], text="ok"))
    assert res4.proposal is not None
    assert res4.proposal.status == "pending"
    assert res4.reply.text_native == res3.proposal.spoken_summary
    assert conn.pieces[piece["id"]]["stage"] == "APPROVED"
    assert conn.provenance == []

    # 5. Artisan says "hoy" (Marathi HAAN) -> PUBLISHED + provenance stored and verifiable
    res5 = await handle_turn(deps, artisan, TurnInput(piece_id=piece["id"], text="hoy"))
    assert res5.proposal is None
    assert res5.piece is not None
    assert res5.piece.stage == "PUBLISHED"
    assert len(conn.provenance) == 1

    stored_prov = conn.provenance[0]
    pub_key = priv_key.public_key()
    assert stored_prov["key_id"] == provenance_domain.key_id(pub_key)
    assert provenance_domain.verify(stored_prov["record"], stored_prov["signature"], pub_key)
    assert stored_prov["record"]["piece_id"] == str(piece["id"])
    assert stored_prov["record"]["artisan_id"] == str(artisan["id"])
    assert stored_prov["record"]["photos"] == ["a" * 64]
    _assert_all_sql_scoped(conn, artisan["id"])


async def test_published_piece_verifies_via_public_story_route(tmp_path: Path) -> None:
    priv_key, key_path = _write_ed25519_key(tmp_path / "story_key.pem")
    settings = _Settings(provenance_key_path=key_path)
    db = InMemoryDB()
    conn = StoryCapableFakeConn(db)

    artisan_id = uuid4()
    now = datetime.now(UTC)
    db.artisans[artisan_id] = {
        "id": artisan_id,
        "phone": "+919876543210",
        "name_native": "रेखा देवी",
        "name_en": "Rekha Devi",
        "locale": "mr-IN",
        "village": "Paithan",
        "cluster": "Paithani",
        "cluster_native": "पैठणी",
        "craft": "Paithani Silk",
        "looms": 1,
        "days_per_piece_default": 5,
        "wage_rate_inr_hr": Decimal("75"),
        "is_fixture": False,
        "created_at": now,
        "updated_at": now,
    }
    piece = pieces.create(conn, artisan_id, title="Paithani Lotus Stole")
    pid = piece["id"]
    claims = [{"attribute": "motif", "value": "lotus", "evidence": ["photo:p1"]}]
    photos = [{"key": f"artisans/{artisan_id}/pieces/{pid}/p1.jpg", "sha256": "b" * 64}]
    pieces.update_fields(
        conn,
        artisan_id,
        pid,
        claims=claims,
        photos=photos,
        story_native="कमळ नक्षीचा पैठणी शेला.",
        story_en="Handwoven Paithani stole with lotus motif.",
        truth_lock_passed=True,
        price_inr=Decimal("3200"),
        cost_floor_inr=Decimal("2200"),
    )
    pieces.set_stage_unapproved(conn, artisan_id, pid, "PRICED")

    # Approve price first so stage is APPROVED.
    price_payload = {"piece_id": str(pid), "price_inr": "3200", "cost_floor_inr": "2200"}
    price_hash = payload_hash(price_payload)
    price_prop = proposals.create_pending(
        conn,
        artisan_id,
        piece_id=pid,
        kind="price",
        payload=price_payload,
        payload_hash=price_hash,
        spoken_summary="3200?",
    )
    approvals.append(
        conn,
        artisan_id,
        proposal_id=price_prop["id"],
        payload_hash=price_hash,
        decision="HAAN",
        channel="button",
    )
    proposals.mark_decided(conn, artisan_id, price_prop["id"], "approved")
    pieces.set_stage_from_approved_proposal(conn, artisan_id, pid, price_prop["id"], "APPROVED")

    # Publish via Bazaar + Pehchaan.
    agent = BazaarAgent(settings=settings)
    artisan = db.artisans[artisan_id]
    draft_res = await agent.handle(
        Ctx(
            conn=conn,
            artisan=artisan,
            piece=pieces.get(conn, artisan_id, pid),
            llm=FakeLLM(text_responses=["3200 रुपयांना प्रसिद्ध करायचे का?"]),
            locale="mr-IN",
        ),
        Intent.LISTING,
        "publish",
    )
    assert draft_res.proposal is not None
    p_hash = payload_hash(draft_res.proposal.payload)
    pub_prop = proposals.create_pending(
        conn,
        artisan_id,
        piece_id=pid,
        kind="publish",
        payload=draft_res.proposal.payload,
        payload_hash=p_hash,
        spoken_summary=draft_res.proposal.spoken_summary,
    )
    approvals.append(
        conn,
        artisan_id,
        proposal_id=pub_prop["id"],
        payload_hash=p_hash,
        decision="HAAN",
        channel="button",
    )
    approved_pub = proposals.mark_decided(conn, artisan_id, pub_prop["id"], "approved")
    exec_res = await agent.execute_proposal(
        Ctx(
            conn=conn,
            artisan=artisan,
            piece=pieces.get(conn, artisan_id, pid),
            llm=None,
            locale="mr-IN",
            clock=lambda: now,
        ),
        approved_pub,
    )
    assert exec_res.metadata["ondc_catalog_item"]["mock"] is True

    app = create_app()
    app.dependency_overrides[get_conn] = lambda: conn
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as client:
        story_resp = client.get(f"/api/v1/public/story/{pid}")
        assert story_resp.status_code == 200
        body = story_resp.json()
        assert body["provenance"]["verified"] is True
        assert body["provenance"]["key_id"] == provenance_domain.key_id(priv_key.public_key())
        assert body["piece"]["stage"] == "PUBLISHED"

        key_resp = client.get("/api/v1/public/provenance/key")
        assert key_resp.status_code == 200
        assert key_resp.json()["key_id"] == body["provenance"]["key_id"]


@pytest.mark.parametrize(
    "case_name",
    [
        "status_pending",
        "status_rejected",
        "no_approval",
        "na_approval",
        "hash_mismatch",
        "wrong_kind",
        "piece_stage_not_approved",
        "piece_title_changed",
        "piece_price_changed",
        "piece_claims_changed",
        "piece_claims_unverified",
        "piece_photos_changed",
        "piece_story_removed",
        "piece_below_floor",
        "other_artisan_piece",
    ],
)
async def test_execute_proposal_refuses_tampered_or_mismatched_state(
    tmp_path: Path,
    case_name: str,
) -> None:
    _, key_path = _write_ed25519_key(tmp_path / "key.pem")
    conn = BazaarRecordingConn()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_publishable_piece(artisan["id"], stage="APPROVED")
    agent = BazaarAgent(settings=_Settings(provenance_key_path=key_path))

    if case_name == "status_pending":
        prop = _seed_approved_publish_proposal(conn, artisan["id"], piece, status="pending")
    elif case_name == "status_rejected":
        prop = _seed_approved_publish_proposal(conn, artisan["id"], piece, status="rejected")
    elif case_name == "no_approval":
        prop = _seed_approved_publish_proposal(
            conn, artisan["id"], piece, approval_decision=None
        )
    elif case_name == "na_approval":
        prop = _seed_approved_publish_proposal(
            conn, artisan["id"], piece, approval_decision="NA"
        )
    elif case_name == "hash_mismatch":
        prop = _seed_approved_publish_proposal(
            conn, artisan["id"], piece, proposal_hash_override="0" * 64
        )
    elif case_name == "wrong_kind":
        prop = _seed_approved_publish_proposal(conn, artisan["id"], piece, kind="price")
    else:
        prop = _seed_approved_publish_proposal(conn, artisan["id"], piece)

    if case_name == "piece_stage_not_approved":
        conn.pieces[piece["id"]]["stage"] = "PRICED"
    elif case_name == "piece_title_changed":
        conn.pieces[piece["id"]]["title"] = "Edited Title"
    elif case_name == "piece_price_changed":
        conn.pieces[piece["id"]]["price_inr"] = Decimal("2700")
    elif case_name == "piece_claims_changed":
        conn.pieces[piece["id"]]["claims"] = [
            {"attribute": "weave", "value": "jamdani", "evidence": ["photo:p1"]}
        ]
    elif case_name == "piece_claims_unverified":
        conn.pieces[piece["id"]]["claims"] = [
            {"attribute": "weave", "value": "paithani", "evidence": []},
        ]
        prop["payload"]["claims"] = conn.pieces[piece["id"]]["claims"]
        new_hash = payload_hash(prop["payload"])
        prop["payload_hash"] = new_hash
        conn.proposals[prop["id"]]["payload_hash"] = new_hash
        conn.approvals[-1]["payload_hash"] = new_hash
    elif case_name == "piece_photos_changed":
        conn.pieces[piece["id"]]["photos"].append({"key": "extra.jpg", "sha256": "c" * 64})
    elif case_name == "piece_story_removed":
        conn.pieces[piece["id"]]["story_native"] = None
        conn.pieces[piece["id"]]["story_en"] = None
    elif case_name == "piece_below_floor":
        conn.pieces[piece["id"]]["cost_floor_inr"] = Decimal("3000")
    elif case_name == "other_artisan_piece":
        artisan = make_artisan(artisan_id=uuid4(), locale="mr-IN")

    expected_stage = conn.pieces[piece["id"]]["stage"]
    with pytest.raises(PermissionError):
        await agent.execute_proposal(
            Ctx(conn=conn, artisan=artisan, piece=piece, llm=None, locale="mr-IN"),
            prop,
        )

    assert conn.pieces[piece["id"]]["stage"] == expected_stage
    assert conn.provenance == []


async def test_missing_or_unreadable_provenance_key_refuses_whole_publish(tmp_path: Path) -> None:
    bad_dir = tmp_path / "a_directory"
    bad_dir.mkdir()
    corrupt_file = tmp_path / "corrupt.pem"
    corrupt_file.write_bytes(b"not a pem key")

    priv_ed = Ed25519PrivateKey.generate()
    pub_only_file = tmp_path / "public_only.pem"
    pub_only_file.write_bytes(
        priv_ed.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )

    rsa_priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    rsa_file = tmp_path / "rsa.pem"
    rsa_file.write_bytes(
        rsa_priv.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )

    bad_paths = [
        "",
        str(tmp_path / "does_not_exist.pem"),
        str(bad_dir),
        str(corrupt_file),
        str(pub_only_file),
        str(rsa_file),
    ]

    if os.geteuid() != 0:
        unreadable_file = tmp_path / "unreadable.pem"
        _write_ed25519_key(unreadable_file)
        unreadable_file.chmod(0)
        bad_paths.append(str(unreadable_file))

    try:
        for bad_path in bad_paths:
            conn = BazaarRecordingConn()
            artisan = make_artisan(locale="mr-IN")
            piece = conn.seed_publishable_piece(artisan["id"], stage="APPROVED")
            payload = {
                "piece_id": str(piece["id"]),
                "title": str(piece["title"]),
                "price_inr": "2600",
                "claims": piece["claims"],
                "photo_sha256": ["a" * 64],
            }
            prop = conn.seed_pending_proposal(
                artisan["id"],
                piece_id=piece["id"],
                kind="publish",
                payload=payload,
                payload_hash=payload_hash(payload),
                spoken_summary="2600?",
            )
            deps = _build_deps(
                conn,
                settings=_Settings(provenance_key_path=bad_path),
                llm=FakeLLM(text_responses=["Satyaapan key uplabdh nahi, publish radd."]),
            )

            res = await handle_turn(deps, artisan, TurnInput(piece_id=piece["id"], text="hoy"))
            assert res.piece is not None
            assert res.piece.stage == "APPROVED"
            assert conn.pieces[piece["id"]]["stage"] == "APPROVED"
            assert conn.provenance == []
            assert conn.approvals == []
            assert conn.proposals[prop["id"]]["status"] == "rejected"

            # Direct execute_proposal also refuses before touching DB and raises ProvenanceKeyError.
            direct_agent = BazaarAgent(settings=_Settings(provenance_key_path=bad_path))
            direct_prop = _seed_approved_publish_proposal(conn, artisan["id"], piece)
            with pytest.raises(ProvenanceKeyError):
                await direct_agent.execute_proposal(
                    Ctx(conn=conn, artisan=artisan, piece=piece, llm=None, locale="mr-IN"),
                    direct_prop,
                )
            assert conn.pieces[piece["id"]]["stage"] == "APPROVED"
            assert conn.provenance == []
    finally:
        unreadable = tmp_path / "unreadable.pem"
        if unreadable.exists():
            unreadable.chmod(stat.S_IRUSR | stat.S_IWUSR)


async def test_provenance_append_failure_rolls_back_published_stage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, key_path = _write_ed25519_key(tmp_path / "key.pem")
    conn = BazaarRecordingConn()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_publishable_piece(artisan["id"], stage="APPROVED")
    prop = _seed_approved_publish_proposal(conn, artisan["id"], piece)
    agent = BazaarAgent(settings=_Settings(provenance_key_path=key_path))

    def _boom(*args: Any, **kwargs: Any) -> dict[str, Any]:
        raise RuntimeError("provenance insert failed")

    monkeypatch.setattr(provenance_repo, "append", _boom)

    with pytest.raises(RuntimeError, match="provenance insert failed"):
        await agent.execute_proposal(
            Ctx(conn=conn, artisan=artisan, piece=piece, llm=None, locale="mr-IN"),
            prop,
        )

    assert conn.pieces[piece["id"]]["stage"] == "APPROVED"
    assert conn.provenance == []


def test_ondc_catalog_item_is_pure_and_marked_sandbox_mock() -> None:
    artisan = make_artisan(locale="mr-IN", craft="Paithani")
    artisan["phone"] = "+919999998888"
    pid = uuid4()
    piece = {
        "id": pid,
        "stage": "PUBLISHED",
        "title": "Paithani Silk Dupatta",
        "attributes": {"listing_en": "Handwoven silk dupatta."},
        "claims": [{"attribute": "weave", "value": "paithani", "evidence": ["photo:p1"]}],
        "photos": [{"key": f"artisans/{artisan['id']}/pieces/{pid}/p1.jpg", "sha256": "a" * 64}],
        "story_native": "हाताने विणलेला दुपट्टा.",
        "story_en": "Handwoven silk dupatta.",
        "craft_terms": ["paithani", "zari"],
        "cost_floor_inr": Decimal("1900"),
        "price_inr": Decimal("2600.00"),
    }

    payload = build_ondc_catalog_item(piece, artisan, provenance_key_id="0123456789abcdef")

    assert payload["mock"] is True
    assert payload["sandbox"] is True
    assert payload["network"] == "ondc-sandbox"
    assert payload["context"]["sandbox"] is True
    assert payload["context"]["action"] == "on_search"
    assert payload["item"]["id"] == str(pid)
    assert payload["item"]["price"] == {"currency": "INR", "value": "2600"}
    assert isinstance(payload["item"]["price"]["value"], str)
    assert "+919999998888" not in str(payload)

    with pytest.raises(ValueError):
        build_ondc_catalog_item({**piece, "stage": "PRICED"}, artisan)
    with pytest.raises(ValueError):
        build_ondc_catalog_item(
            {**piece, "claims": [{"attribute": "weave", "value": "paithani", "evidence": []}]},
            artisan,
        )
    with pytest.raises(ValueError):
        build_ondc_catalog_item({**piece, "price_inr": Decimal("1500")}, artisan)


async def test_pehchaan_handle_reports_provenance_without_writes(tmp_path: Path) -> None:
    priv_key, key_path = _write_ed25519_key(tmp_path / "key.pem")
    conn = BazaarRecordingConn()
    artisan = make_artisan(locale="bn-IN")
    piece = conn.seed_publishable_piece(artisan["id"], stage="PUBLISHED")
    agent = PehchaanAgent(settings=_Settings(provenance_key_path=key_path))

    r_missing = await agent.handle(
        Ctx(
            conn=conn,
            artisan=artisan,
            piece=piece,
            llm=FakeLLM(text_responses=["Ekhono provenance record nei."]),
            locale="bn-IN",
        ),
        Intent.LISTING,
        "provenance check",
    )
    assert "does not have a signed provenance record" in r_missing.reply_en

    bundle = agent.issue_provenance(
        conn,
        artisan_id=artisan["id"],
        piece_id=piece["id"],
        title=piece["title"],
        claims=[Claim("weave", "paithani", ("photo:p1",))],
        photo_sha256=["a" * 64],
        approved_at=datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC),
    )
    assert bundle.qr_payload == build_qr_payload(
        piece["id"], signature=bundle.signature, key_id=bundle.key_id
    )
    assert bundle.key_id == provenance_domain.key_id(priv_key.public_key())

    r_present = await agent.handle(
        Ctx(
            conn=conn,
            artisan=artisan,
            piece=piece,
            llm=FakeLLM(text_responses=["Provenance record pawa geche."]),
            locale="bn-IN",
        ),
        Intent.LISTING,
        "provenance check",
    )
    assert bundle.key_id in r_present.reply_en
