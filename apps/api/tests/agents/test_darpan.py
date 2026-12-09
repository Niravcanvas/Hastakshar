from __future__ import annotations

import hashlib
import io
from typing import Any
from uuid import UUID, uuid4

import pytest
from PIL import Image, ImageDraw, ImageFilter

from app.agents.base import Ctx, Intent, TurnInput
from app.agents.coordinator import Deps, handle_turn
from app.agents.darpan import (
    MIN_PHOTO_LONG_EDGE_PX,
    MIN_PHOTO_SHORT_EDGE_PX,
    DarpanAgent,
    ExtractedAttributes,
    assess_photo_quality,
    register,
)
from app.agents.registry import AgentRegistry
from app.config import Settings
from app.db.repos import pieces
from tests.agents.fakes import (
    FakeLLM,
    FakeLLMInvalidOutput,
    FakeLLMUnavailable,
    FakeStorage,
    FakeSTT,
    FakeTTS,
    RecordingConn,
    make_artisan,
)


class _SpyStorage(FakeStorage):
    """Test double inside test file recording get_bytes calls with artisan_id first."""

    def __init__(self, *, fail_get: bool = False) -> None:
        super().__init__()
        self.fail_get = fail_get
        self.get_calls: list[tuple[UUID | str, str]] = []

    async def get_bytes(self, artisan_id: UUID | str, key: str) -> bytes:
        self.get_calls.append((artisan_id, key))
        if self.fail_get:
            raise OSError("Simulated S3 read failure")
        return await super().get_bytes(artisan_id, key)


def _encode_image(img: Image.Image, fmt: str = "JPEG") -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_good_photo_bytes(
    width: int = 800,
    height: int = 600,
    fmt: str = "JPEG",
) -> bytes:
    img = Image.new("RGB", (width, height), (218, 210, 198))
    draw = ImageDraw.Draw(img)
    draw.rectangle(
        [100, 80, width - 100, height - 80],
        fill=(130, 35, 45),
        outline=(215, 175, 90),
        width=6,
    )
    for x in range(130, width - 130, 40):
        draw.polygon(
            [(x, 110), (x + 14, 132), (x, 154), (x - 14, 132)],
            fill=(230, 195, 105),
        )
        draw.polygon(
            [(x, height - 154), (x + 14, height - 132), (x, height - 110), (x - 14, height - 132)],
            fill=(230, 195, 105),
        )
    return _encode_image(img, fmt=fmt)


def _make_blurry_photo_bytes() -> bytes:
    with Image.open(io.BytesIO(_make_good_photo_bytes())) as img:
        blurred = img.filter(ImageFilter.GaussianBlur(radius=4))
        return _encode_image(blurred)


def _make_small_photo_bytes() -> bytes:
    return _make_good_photo_bytes(
        width=MIN_PHOTO_LONG_EDGE_PX - 160,
        height=MIN_PHOTO_SHORT_EDGE_PX - 160,
    )


def _make_dark_photo_bytes() -> bytes:
    with Image.open(io.BytesIO(_make_good_photo_bytes())) as img:
        dark = Image.eval(img, lambda px: int(px * 0.12))
        return _encode_image(dark)


def _make_washed_out_photo_bytes() -> bytes:
    with Image.open(io.BytesIO(_make_good_photo_bytes())) as img:
        washed = Image.eval(img, lambda px: min(255, int(218 + px * 0.14)))
        return _encode_image(washed)


def _make_washed_flat_photo_bytes() -> bytes:
    with Image.open(io.BytesIO(_make_good_photo_bytes())) as img:
        flat = Image.eval(img, lambda px: int(202 + (px - 128) * 0.12))
        return _encode_image(flat)


def _seed_photo(
    conn: RecordingConn,
    storage: FakeStorage,
    artisan_id: UUID,
    piece_id: UUID,
    raw_bytes: bytes,
    *,
    ext: str = "jpg",
    stored_sha256: str | None = None,
    key_override: str | None = None,
) -> tuple[str, str]:
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    key = key_override or f"artisans/{artisan_id}/pieces/{piece_id}/{uuid4()}.{ext}"
    if key_override is None:
        storage.objects[key] = (raw_bytes, f"image/{'jpeg' if ext == 'jpg' else ext}")
    piece = conn.pieces[piece_id]
    piece["photos"].append(
        {
            "key": key,
            "sha256": stored_sha256 if stored_sha256 is not None else actual_sha,
            "bytes": len(raw_bytes),
        }
    )
    return key, actual_sha


def _make_ctx(
    conn: RecordingConn,
    artisan: dict[str, Any],
    piece: dict[str, Any] | None,
    *,
    llm: FakeLLM | None,
    locale: str = "mr-IN",
    turn_id: UUID | None = None,
) -> Ctx:
    return Ctx(
        conn=conn,
        artisan=artisan,
        piece=piece,
        llm=llm,
        locale=locale,
        turn_id=turn_id,
        session_id=uuid4(),
        clock=lambda: conn.now,
    )


def test_register_binds_photos_intent_without_proposals() -> None:
    registry = AgentRegistry()
    storage = _SpyStorage()
    settings = Settings(max_photo_bytes=4_000_000)

    register(registry, storage=storage, settings=settings)

    agent = registry.get_for_intent(Intent.PHOTOS)
    assert isinstance(agent, DarpanAgent)
    assert agent._storage is storage
    assert agent._max_photo_bytes == 4_000_000
    assert registry.registered_proposal_kinds() == frozenset()


def test_assess_photo_quality_deterministic_thresholds() -> None:
    for fmt in ("JPEG", "PNG", "WEBP"):
        ok_verdict = assess_photo_quality(_make_good_photo_bytes(fmt=fmt))
        assert ok_verdict.ok is True
        assert ok_verdict.issues == ()
        assert (ok_verdict.width, ok_verdict.height) == (800, 600)

    assert "blur" in assess_photo_quality(_make_blurry_photo_bytes()).issues
    assert "resolution" in assess_photo_quality(_make_small_photo_bytes()).issues
    assert "too_dark" in assess_photo_quality(_make_dark_photo_bytes()).issues
    assert "washed_out" in assess_photo_quality(_make_washed_out_photo_bytes()).issues
    assert "washed_out" in assess_photo_quality(_make_washed_flat_photo_bytes()).issues

    corrupt_verdict = assess_photo_quality(b"not-an-image")
    assert corrupt_verdict.ok is False
    assert corrupt_verdict.issues == ("unreadable_image",)


@pytest.mark.parametrize(
    ("bad_bytes_fn", "expected_issue"),
    [
        (_make_blurry_photo_bytes, "blur"),
        (_make_small_photo_bytes, "resolution"),
        (_make_dark_photo_bytes, "too_dark"),
        (_make_washed_out_photo_bytes, "washed_out"),
        (lambda: b"corrupt-image-bytes", "unreadable_image"),
    ],
)
async def test_failed_photo_sets_photo_retake_and_keeps_draft(
    bad_bytes_fn: Any,
    expected_issue: str,
) -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    raw = bad_bytes_fn()
    key, _ = _seed_photo(conn, storage, artisan["id"], piece["id"], raw)

    llm = FakeLLM(
        json_responses=[{"attributes": []}],
        text_responses=["Krupaya spashta photo punha ghya."],
    )
    agent = DarpanAgent(storage)
    ctx = _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm, turn_id=uuid4())

    result = await agent.handle(ctx, Intent.PHOTOS, "photo check kara")

    assert result.needs == "photo_retake"
    assert result.proposal is None
    assert result.reply_native == "Krupaya spashta photo punha ghya."
    assert "retake" in result.reply_en.lower()
    assert "stage" not in result.piece_updates
    assert "price_inr" not in result.piece_updates
    assert "cost_floor_inr" not in result.piece_updates

    saved = pieces.get(conn, artisan["id"], piece["id"])
    assert saved is not None
    assert saved["stage"] == "DRAFT"
    assert saved["truth_lock_passed"] is False
    assert saved["photos"][0]["quality"]["ok"] is False
    assert expected_issue in saved["photos"][0]["quality"]["issues"]
    assert storage.objects[key][0] == raw
    assert storage.put_calls == []
    assert storage.get_calls == [(artisan["id"], key)]


async def test_passing_photo_and_spoken_attributes_advance_draft_to_photos_ok() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="ta-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    raw = _make_good_photo_bytes(800, 600)
    key, sha = _seed_photo(conn, storage, artisan["id"], piece["id"], raw)
    turn_id = uuid4()

    llm = FakeLLM(
        json_responses=[
            {
                "attributes": [
                    {"attribute": "material", "value": "cotton", "source_quote": "cotton"},
                    {"attribute": "weave", "value": "jamdani", "source_quote": "jamdani"},
                ]
            }
        ],
        text_responses=["Padam thelivaga ullathu, adutha padikku pogalam."],
    )
    agent = DarpanAgent(storage)
    ctx = _make_ctx(
        conn,
        artisan,
        conn.pieces[piece["id"]],
        llm=llm,
        locale="ta-IN",
        turn_id=turn_id,
    )

    result = await agent.handle(ctx, Intent.PHOTOS, "Idhu handwoven cotton jamdani dupatta.")

    assert result.needs is None
    assert result.proposal is None
    assert result.reply_native == "Padam thelivaga ullathu, adutha padikku pogalam."
    assert len(llm.json_calls) == 1
    assert llm.json_calls[0]["schema"] is ExtractedAttributes
    assert llm.json_calls[0]["temperature"] == 0.0
    assert "ta-IN" in llm.text_calls[0]["user"]
    assert "stage" not in result.piece_updates
    assert "price_inr" not in result.piece_updates
    assert "cost_floor_inr" not in result.piece_updates

    saved = pieces.get(conn, artisan["id"], piece["id"])
    assert saved is not None
    assert saved["stage"] == "PHOTOS_OK"
    assert saved["truth_lock_passed"] is True
    assert saved["attributes"] == {"material": "cotton", "weave": "jamdani"}
    assert saved["claims"] == [
        {"attribute": "material", "value": "cotton", "evidence": [f"transcript:{turn_id}"]},
        {"attribute": "weave", "value": "jamdani", "evidence": [f"transcript:{turn_id}"]},
    ]
    assert storage.objects[key][0] == raw
    assert storage.put_calls == []


async def test_no_vision_guessing_when_utterance_states_no_attributes() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="bn-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    raw = _make_good_photo_bytes(800, 600)
    _seed_photo(conn, storage, artisan["id"], piece["id"], raw)

    llm = FakeLLM(
        json_responses=[{"attributes": [{"attribute": "material", "value": "silk"}]}],
        text_responses=["Chobi bhalo ache."],
    )
    agent = DarpanAgent(storage)
    ctx = _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm, locale="bn-IN")

    await agent.handle(ctx, Intent.PHOTOS, "chobi ta dekho")

    saved = pieces.get(conn, artisan["id"], piece["id"])
    assert saved is not None
    # "silk" was never said, so the model's answer is dropped.
    assert not saved.get("attributes")
    assert not saved.get("claims")
    assert saved["truth_lock_passed"] is False
    assert saved["stage"] == "DRAFT"


async def test_unverified_claim_or_attribute_blocks_truth_lock_and_keeps_draft() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    conn.pieces[piece["id"]]["attributes"] = {"dye": "natural indigo"}
    conn.pieces[piece["id"]]["claims"] = [
        {"attribute": "dye", "value": "natural indigo", "evidence": []}
    ]
    raw = _make_good_photo_bytes(800, 600)
    _seed_photo(conn, storage, artisan["id"], piece["id"], raw)

    llm = FakeLLM(
        json_responses=[{"attributes": []}],
        text_responses=["Photo changla aahe, pan dye chi mahiti confirm kara."],
    )
    agent = DarpanAgent(storage)
    ctx = _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm, turn_id=uuid4())

    result = await agent.handle(ctx, Intent.PHOTOS, "photo check")

    saved = pieces.get(conn, artisan["id"], piece["id"])
    assert saved is not None
    assert saved["truth_lock_passed"] is False
    assert saved["stage"] == "DRAFT"
    assert "dye" not in saved["attributes"]
    assert "dye" in result.reply_en


async def test_transcript_claim_without_turn_id_is_blocked_by_truth_lock() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    raw = _make_good_photo_bytes(800, 600)
    _seed_photo(conn, storage, artisan["id"], piece["id"], raw)

    llm = FakeLLM(
        json_responses=[{"attributes": [{"attribute": "material", "value": "silk"}]}],
        text_responses=["Krupaya confirm kara."],
    )
    agent = DarpanAgent(storage)
    ctx = _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm, turn_id=None)

    await agent.handle(ctx, Intent.PHOTOS, "this is silk")

    saved = pieces.get(conn, artisan["id"], piece["id"])
    assert saved is not None
    assert saved["truth_lock_passed"] is False
    assert saved["stage"] == "DRAFT"
    assert "material" not in saved["attributes"]


async def test_retake_turn_checks_only_new_photo_and_advances_once_one_passes() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    blurry = _make_blurry_photo_bytes()
    bad_key, _ = _seed_photo(conn, storage, artisan["id"], piece["id"], blurry)

    agent = DarpanAgent(storage)
    llm1 = FakeLLM(json_responses=[{"attributes": []}], text_responses=["Photo dhundla aahe."])
    res1 = await agent.handle(
        _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm1, turn_id=uuid4()),
        Intent.PHOTOS,
        "photo paha",
    )
    assert res1.needs == "photo_retake"
    assert conn.pieces[piece["id"]]["stage"] == "DRAFT"
    assert [k for _, k in storage.get_calls] == [bad_key]

    storage.get_calls.clear()
    sharp = _make_good_photo_bytes(800, 600)
    good_key, _ = _seed_photo(conn, storage, artisan["id"], piece["id"], sharp)
    llm2 = FakeLLM(
        json_responses=[{"attributes": [{"attribute": "material", "value": "cotton"}]}],
        text_responses=["Photo uttam aahe."],
    )
    res2 = await agent.handle(
        _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm2, turn_id=uuid4()),
        Intent.PHOTOS,
        "navin cotton photo paha",
    )
    assert res2.needs is None
    assert conn.pieces[piece["id"]]["stage"] == "PHOTOS_OK"
    assert conn.pieces[piece["id"]]["truth_lock_passed"] is True
    assert [k for _, k in storage.get_calls] == [good_key]


async def test_photos_ok_never_regresses_when_new_photo_fails() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK")
    sharp = _make_good_photo_bytes(800, 600)
    _, sha1 = _seed_photo(conn, storage, artisan["id"], piece["id"], sharp)
    conn.pieces[piece["id"]]["photos"][0]["quality"] = {
        "ok": True,
        "issues": [],
        "width": 800,
        "height": 600,
        "sha256": sha1,
    }
    _seed_photo(conn, storage, artisan["id"], piece["id"], _make_dark_photo_bytes())

    llm = FakeLLM(json_responses=[{"attributes": []}], text_responses=["Ujed kami aahe."])
    res = await DarpanAgent(storage).handle(
        _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm, turn_id=uuid4()),
        Intent.PHOTOS,
        "dusra photo paha",
    )
    assert res.needs == "photo_retake"
    assert conn.pieces[piece["id"]]["stage"] == "PHOTOS_OK"


async def test_refuses_sha256_mismatch_and_writes_nothing() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    raw = _make_good_photo_bytes(800, 600)
    _seed_photo(conn, storage, artisan["id"], piece["id"], raw, stored_sha256="0" * 64)

    llm = FakeLLM(text_responses=["Checksum match zhala nahi."])
    result = await DarpanAgent(storage).handle(
        _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm, turn_id=uuid4()),
        Intent.PHOTOS,
        "photo check",
    )

    assert result.piece_updates == {}
    assert result.proposal is None
    assert "checksum" in result.reply_en.lower()
    saved = conn.pieces[piece["id"]]
    assert saved["stage"] == "DRAFT"
    assert saved["truth_lock_passed"] is False
    assert saved["claims"] == []
    assert "quality" not in saved["photos"][0]
    assert llm.json_calls == []


async def test_refuses_storage_errors_bad_keys_and_oversize_and_writes_nothing() -> None:
    artisan = make_artisan(locale="mr-IN")
    other_artisan_id = uuid4()

    # 1. Storage is None
    conn1 = RecordingConn()
    p1 = conn1.seed_piece(artisan["id"], stage="DRAFT")
    _seed_photo(conn1, FakeStorage(), artisan["id"], p1["id"], _make_good_photo_bytes())
    res1 = await DarpanAgent(None).handle(
        _make_ctx(conn1, artisan, conn1.pieces[p1["id"]], llm=FakeLLM(text_responses=["x"])),
        Intent.PHOTOS,
        "photo",
    )
    assert res1.piece_updates == {}
    assert conn1.pieces[p1["id"]]["stage"] == "DRAFT"

    # 2. Missing object in storage
    conn2 = RecordingConn()
    storage2 = _SpyStorage()
    p2 = conn2.seed_piece(artisan["id"], stage="DRAFT")
    raw = _make_good_photo_bytes()
    missing_key = f"artisans/{artisan['id']}/pieces/{p2['id']}/missing.jpg"
    _seed_photo(conn2, storage2, artisan["id"], p2["id"], raw, key_override=missing_key)
    res2 = await DarpanAgent(storage2).handle(
        _make_ctx(conn2, artisan, conn2.pieces[p2["id"]], llm=FakeLLM(text_responses=["x"])),
        Intent.PHOTOS,
        "photo",
    )
    assert res2.piece_updates == {}
    assert conn2.pieces[p2["id"]]["stage"] == "DRAFT"

    # 3. Cross-artisan key prefix
    conn3 = RecordingConn()
    storage3 = _SpyStorage()
    p3 = conn3.seed_piece(artisan["id"], stage="DRAFT")
    foreign_key = f"artisans/{other_artisan_id}/pieces/{p3['id']}/stolen.jpg"
    _seed_photo(conn3, storage3, artisan["id"], p3["id"], raw, key_override=foreign_key)
    res3 = await DarpanAgent(storage3).handle(
        _make_ctx(conn3, artisan, conn3.pieces[p3["id"]], llm=FakeLLM(text_responses=["x"])),
        Intent.PHOTOS,
        "photo",
    )
    assert res3.piece_updates == {}
    assert storage3.get_calls == []

    # 4. Malformed sha256 metadata
    conn4 = RecordingConn()
    storage4 = _SpyStorage()
    p4 = conn4.seed_piece(artisan["id"], stage="DRAFT")
    _seed_photo(conn4, storage4, artisan["id"], p4["id"], raw, stored_sha256="not-a-sha256")
    res4 = await DarpanAgent(storage4).handle(
        _make_ctx(conn4, artisan, conn4.pieces[p4["id"]], llm=FakeLLM(text_responses=["x"])),
        Intent.PHOTOS,
        "photo",
    )
    assert res4.piece_updates == {}
    assert storage4.get_calls == []

    # 5. Oversize photo
    conn5 = RecordingConn()
    storage5 = _SpyStorage()
    p5 = conn5.seed_piece(artisan["id"], stage="DRAFT")
    _seed_photo(conn5, storage5, artisan["id"], p5["id"], raw)
    res5 = await DarpanAgent(storage5, max_photo_bytes=100).handle(
        _make_ctx(conn5, artisan, conn5.pieces[p5["id"]], llm=FakeLLM(text_responses=["x"])),
        Intent.PHOTOS,
        "photo",
    )
    assert res5.piece_updates == {}
    assert conn5.pieces[p5["id"]]["stage"] == "DRAFT"

    # 6. Storage read exception
    conn6 = RecordingConn()
    storage6 = _SpyStorage(fail_get=True)
    p6 = conn6.seed_piece(artisan["id"], stage="DRAFT")
    _seed_photo(conn6, storage6, artisan["id"], p6["id"], raw)
    res6 = await DarpanAgent(storage6).handle(
        _make_ctx(conn6, artisan, conn6.pieces[p6["id"]], llm=FakeLLM(text_responses=["x"])),
        Intent.PHOTOS,
        "photo",
    )
    assert res6.piece_updates == {}
    assert conn6.pieces[p6["id"]]["stage"] == "DRAFT"


async def test_failed_photo_with_spoken_attributes_records_claims_but_stays_draft() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    _seed_photo(conn, storage, artisan["id"], piece["id"], _make_blurry_photo_bytes())
    turn_id = uuid4()

    llm = FakeLLM(
        json_responses=[{"attributes": [{"attribute": "color", "value": "indigo"}]}],
        text_responses=["Photo dhundla aahe, punha ghya."],
    )
    result = await DarpanAgent(storage).handle(
        _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm, turn_id=turn_id),
        Intent.PHOTOS,
        "Ha indigo dupatta aahe",
    )

    assert result.needs == "photo_retake"
    saved = conn.pieces[piece["id"]]
    assert saved["stage"] == "DRAFT"
    assert saved["truth_lock_passed"] is True
    assert saved["attributes"] == {"color": "indigo"}
    assert saved["claims"] == [
        {"attribute": "color", "value": "indigo", "evidence": [f"transcript:{turn_id}"]}
    ]


async def test_unverified_attribute_without_claim_blocks_truth_lock() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    conn.pieces[piece["id"]]["attributes"] = {"loom": "pit loom"}
    conn.pieces[piece["id"]]["claims"] = []
    _seed_photo(conn, storage, artisan["id"], piece["id"], _make_good_photo_bytes())

    llm = FakeLLM(
        json_responses=[{"attributes": []}],
        text_responses=["Loom baddal mahiti confirm kara."],
    )
    await DarpanAgent(storage).handle(
        _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm, turn_id=uuid4()),
        Intent.PHOTOS,
        "photo bagha",
    )

    saved = conn.pieces[piece["id"]]
    assert saved["truth_lock_passed"] is False
    assert saved["stage"] == "DRAFT"
    assert "loom" not in saved["attributes"]


async def test_refuses_missing_piece_wrong_stage_and_wrong_intent() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    agent = DarpanAgent(storage)

    res_no_piece = await agent.handle(
        _make_ctx(conn, artisan, None, llm=FakeLLM(text_responses=["Piece nivda."])),
        Intent.PHOTOS,
        "photo",
    )
    assert res_no_piece.piece_updates == {}

    for stage in ("STORY_OK", "PRICED", "APPROVED", "PUBLISHED", "SOLD"):
        piece = conn.seed_piece(artisan["id"], stage=stage)
        _seed_photo(conn, storage, artisan["id"], piece["id"], _make_good_photo_bytes())
        res_stage = await agent.handle(
            _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=FakeLLM(text_responses=["x"])),
            Intent.PHOTOS,
            "photo",
        )
        assert res_stage.piece_updates == {}
        assert conn.pieces[piece["id"]]["stage"] == stage

    draft_piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    res_intent = await agent.handle(
        _make_ctx(conn, artisan, conn.pieces[draft_piece["id"]], llm=FakeLLM()),
        Intent.PRICE,
        "price",
    )
    assert res_intent.piece_updates == {}


async def test_llm_none_or_failure_replies_honestly_and_writes_nothing() -> None:
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    raw = _make_good_photo_bytes()

    # 1. llm is None
    conn1 = RecordingConn()
    p1 = conn1.seed_piece(artisan["id"], stage="DRAFT")
    _seed_photo(conn1, storage, artisan["id"], p1["id"], raw)
    res_none = await DarpanAgent(storage).handle(
        _make_ctx(conn1, artisan, conn1.pieces[p1["id"]], llm=None, turn_id=uuid4()),
        Intent.PHOTOS,
        "cotton dupatta",
    )
    assert res_none.piece_updates == {}
    assert res_none.reply_native is None
    assert "unavailable" in res_none.reply_en.lower()
    assert conn1.pieces[p1["id"]]["stage"] == "DRAFT"
    assert conn1.pieces[p1["id"]]["claims"] == []
    assert "quality" not in conn1.pieces[p1["id"]]["photos"][0]

    # 2. complete_json fails
    for exc in (FakeLLMUnavailable("timeout"), FakeLLMInvalidOutput("bad json")):
        conn2 = RecordingConn()
        p2 = conn2.seed_piece(artisan["id"], stage="DRAFT")
        _seed_photo(conn2, storage, artisan["id"], p2["id"], raw)
        res_extract_fail = await DarpanAgent(storage).handle(
            _make_ctx(
                conn2,
                artisan,
                conn2.pieces[p2["id"]],
                llm=FakeLLM(json_responses=[exc]),
                turn_id=uuid4(),
            ),
            Intent.PHOTOS,
            "cotton dupatta",
        )
        assert res_extract_fail.piece_updates == {}
        assert res_extract_fail.reply_native is None
        assert "no changes were saved" in res_extract_fail.reply_en.lower()
        assert conn2.pieces[p2["id"]]["stage"] == "DRAFT"
        assert conn2.pieces[p2["id"]]["claims"] == []
        assert "quality" not in conn2.pieces[p2["id"]]["photos"][0]

    # 3. complete_text fails after extraction
    conn3 = RecordingConn()
    p3 = conn3.seed_piece(artisan["id"], stage="DRAFT")
    _seed_photo(conn3, storage, artisan["id"], p3["id"], raw)
    res_reply_fail = await DarpanAgent(storage).handle(
        _make_ctx(
            conn3,
            artisan,
            conn3.pieces[p3["id"]],
            llm=FakeLLM(
                json_responses=[{"attributes": [{"attribute": "material", "value": "cotton"}]}],
                text_responses=[FakeLLMUnavailable("down")],
            ),
            turn_id=uuid4(),
        ),
        Intent.PHOTOS,
        "cotton dupatta",
    )
    assert res_reply_fail.piece_updates == {}
    assert res_reply_fail.reply_native is None
    assert "no changes were saved" in res_reply_fail.reply_en.lower()
    assert conn3.pieces[p3["id"]]["stage"] == "DRAFT"
    assert conn3.pieces[p3["id"]]["claims"] == []
    assert "quality" not in conn3.pieces[p3["id"]]["photos"][0]


async def test_no_photos_stays_draft_and_prompts_for_photo() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")

    llm = FakeLLM(
        json_responses=[{"attributes": []}],
        text_responses=["Krupaya piece cha spashta photo pathva."],
    )
    result = await DarpanAgent(storage).handle(
        _make_ctx(conn, artisan, conn.pieces[piece["id"]], llm=llm, turn_id=uuid4()),
        Intent.PHOTOS,
        "photo check kara",
    )
    assert result.piece_updates == {}
    assert result.needs is None
    assert conn.pieces[piece["id"]]["stage"] == "DRAFT"
    assert conn.pieces[piece["id"]]["truth_lock_passed"] is False


async def test_coordinator_end_to_end_with_darpan_registered() -> None:
    conn = RecordingConn()
    storage = _SpyStorage()
    artisan = make_artisan(locale="mr-IN")
    piece = conn.seed_piece(artisan["id"], stage="DRAFT")
    raw = _make_good_photo_bytes(800, 600)
    _seed_photo(conn, storage, artisan["id"], piece["id"], raw)

    registry = AgentRegistry()
    register(registry, storage=storage, settings=Settings())

    llm = FakeLLM(
        json_responses=[
            {"intent": "photos"},
            {"attributes": [{"attribute": "fabric", "value": "mulberry silk"}]},
        ],
        text_responses=["Photo chhan aahe ani resham mahiti jatan keli aahe."],
    )
    deps = Deps(
        conn=lambda: conn,
        llm=llm,
        stt=FakeSTT(),
        tts=FakeTTS(),
        storage=storage,
        agents=registry,
        clock=lambda: conn.now,
    )

    turn_res = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="Ha mulberry silk cha photo bagha"),
    )

    assert turn_res.proposal is None
    assert turn_res.needs is None
    assert turn_res.piece is not None
    assert turn_res.piece.stage == "PHOTOS_OK"
    assert turn_res.piece.truth_lock_passed is True
    assert turn_res.piece.attributes == {"fabric": "mulberry silk"}
    assert any(
        c["attribute"] == "fabric" and c["evidence"] == [f"transcript:{turn_res.turn_id}"]
        for c in turn_res.piece.claims
    )
    for sql, params in conn.calls:
        assert "artisan_id" in sql.lower()
        assert params is not None and artisan["id"] in params
