from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest

from app.agents.base import Agent, Ctx, Intent, TurnInput
from app.agents.coordinator import Deps, handle_turn
from app.agents.kahani import KahaniAgent, KahaniDraft, register
from app.agents.registry import AgentRegistry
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


def _evidenced_cotton_claims() -> list[dict[str, Any]]:
    return [{"attribute": "material", "value": "cotton", "evidence": ["photo:p1"]}]


def _build_deps(
    conn: RecordingConn,
    *,
    llm: FakeLLM | None,
    registry: AgentRegistry | None = None,
) -> Deps:
    reg = registry if registry is not None else AgentRegistry()
    if Intent.STORY not in reg.registered_intents():
        register(reg)
    return Deps(
        conn=lambda: conn,
        llm=llm,
        stt=FakeSTT(),
        tts=FakeTTS(),
        storage=FakeStorage(),
        agents=reg,
        clock=lambda: conn.now,
    )


def _draft_dict(
    *,
    story_native: str = "हा सूती कापड आहे.",
    story_en: str = "This piece is made of cotton.",
    craft_terms: list[str] | None = None,
    used_attributes: list[dict[str, str]] | None = None,
    reply_native: str = "तुमची गोष्ट तयार आहे.",
    reply_en: str = "Your piece story is ready.",
) -> dict[str, Any]:
    return {
        "story_native": story_native,
        "story_en": story_en,
        "craft_terms": [] if craft_terms is None else craft_terms,
        "used_attributes": (
            [{"attribute": "material", "value": "cotton"}]
            if used_attributes is None
            else used_attributes
        ),
        "reply_native": reply_native,
        "reply_en": reply_en,
    }


def test_register_binds_story_intent_without_proposals_and_accepts_kwargs() -> None:
    reg1 = AgentRegistry()
    register(reg1)
    reg2 = AgentRegistry()
    register(reg2, storage=FakeStorage(), settings=None)

    for reg in (reg1, reg2):
        assert reg.registered_intents() == frozenset({Intent.STORY})
        assert reg.registered_proposal_kinds() == frozenset()
        agent = reg.get_for_intent(Intent.STORY)
        assert isinstance(agent, KahaniAgent)
        assert isinstance(agent, Agent)
        assert agent.name == "kahani"


async def test_kahani_happy_path_via_coordinator_moves_photos_ok_to_story_ok() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="bn-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK", title="Cotton Jamdani")
    conn.pieces[piece["id"]]["claims"] = [
        {"attribute": "material", "value": "cotton", "evidence": ["photo:p1"]},
        {"attribute": "technique", "value": "jamdani", "evidence": ["photo:p1"]},
        {"attribute": "detail", "value": "zari", "evidence": ["transcript:t1"]},
    ]

    llm = FakeLLM(
        json_responses=[
            {"intent": "story"},
            _draft_dict(
                story_native="ফুলিয়ায় ৬ দিনে তৈরি সুতির জামদানি ও জরির কাজ।",
                story_en="Cotton jamdani with zari work crafted in Phulia in 6 days.",
                craft_terms=["Jamdani", "zari", "jamdani"],
                used_attributes=[
                    {"attribute": "material", "value": "cotton"},
                    {"attribute": "technique", "value": "jamdani"},
                    {"attribute": "detail", "value": "zari"},
                    {"attribute": "place", "value": "Phulia"},
                    {"attribute": "time", "value": "6 days"},
                ],
                reply_native="আপনার জামদানির গল্প তৈরি হয়েছে। এটি তালিকায় যোগ করা হয়েছে।",
                reply_en="Your jamdani story is ready. It has been saved to your piece.",
            ),
        ]
    )
    deps = _build_deps(conn, llm=llm)

    result = await handle_turn(
        deps,
        artisan,
        TurnInput(piece_id=piece["id"], text="আমি ফুলিয়ায় ৬ দিনে এটি তৈরি করেছি"),
    )

    assert result.proposal is None
    assert result.needs is None
    assert result.piece is not None
    assert result.piece.stage == "STORY_OK"
    assert result.piece.story_native == "ফুলিয়ায় ৬ দিনে তৈরি সুতির জামদানি ও জরির কাজ।"
    assert result.piece.story_en == "Cotton jamdani with zari work crafted in Phulia in 6 days."
    assert result.piece.craft_terms == ["jamdani", "zari"]
    assert result.piece.price_inr is None
    assert result.piece.cost_floor_inr is None
    assert "bn-IN" in llm.json_calls[1]["user"]
    assert llm.json_calls[1]["temperature"] == 0.0
    assert llm.json_calls[1]["schema"] is KahaniDraft
    assert conn.proposals == {}
    for sql, params in conn.calls:
        assert "artisan_id" in sql.lower()
        assert params is not None and artisan["id"] in params


async def test_kahani_cross_lingual_hindi_utterance_and_unicode_digits_accepted() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK")
    piece["claims"] = _evidenced_cotton_claims()
    conn.pieces[piece["id"]]["claims"] = piece["claims"]

    agent = KahaniAgent()
    llm = FakeLLM(
        json_responses=[
            _draft_dict(
                story_native="फुलिया में ५ दिनों में बनी सूती जामदानी।",
                story_en="Cotton jamdani crafted in Phulia in 5 days.",
                craft_terms=["jamdani"],
                used_attributes=[
                    {"attribute": "material", "value": "cotton"},
                    {"attribute": "technique", "value": "jamdani"},
                    {"attribute": "place", "value": "Phulia"},
                    {"attribute": "time", "value": "5 days"},
                ],
                reply_native="आपकी कहानी तैयार है।",
                reply_en="Your story is ready.",
            )
        ]
    )
    ctx = Ctx(conn=conn, artisan=artisan, piece=piece, llm=llm, locale="hi-IN")

    res = await agent.handle(
        ctx,
        Intent.STORY,
        "यह जामदानी सूती दुपट्टा मैंने फुलिया में ५ दिन में बनाया",
    )

    assert "stage" not in res.piece_updates
    assert "price_inr" not in res.piece_updates
    assert "cost_floor_inr" not in res.piece_updates
    assert res.piece_updates["craft_terms"] == ["jamdani"]
    assert conn.pieces[piece["id"]]["stage"] == "STORY_OK"


async def test_kahani_revisit_in_listing_ok_or_draft_never_moves_stage_improperly() -> None:
    agent = KahaniAgent()
    for start_stage in ("DRAFT", "STORY_OK", "LISTING_OK"):
        conn = RecordingConn()
        artisan = make_artisan(locale="mr-IN")
        piece = conn.seed_piece(artisan["id"], stage=start_stage)
        piece["claims"] = _evidenced_cotton_claims()
        conn.pieces[piece["id"]]["claims"] = piece["claims"]

        llm = FakeLLM(json_responses=[_draft_dict()])
        ctx = Ctx(conn=conn, artisan=artisan, piece=piece, llm=llm, locale="mr-IN")
        res = await agent.handle(ctx, Intent.STORY, "cotton story")

        assert res.piece_updates["story_en"] == "This piece is made of cotton."
        assert conn.pieces[piece["id"]]["stage"] == start_stage


@pytest.mark.parametrize(
    "claims",
    [
        [],
        [{"attribute": "material", "value": "cotton", "evidence": []}],
        [{"attribute": "material", "value": "cotton", "evidence": ["guess:eye"]}],
        [{"attribute": "material", "value": "cotton", "evidence": "photo:p1"}],
        [{"attribute": "material", "value": "cotton", "evidence": ["photo:   "]}],
    ],
)
async def test_kahani_no_evidenced_claims_asks_for_photo_or_details_and_writes_nothing(
    claims: list[dict[str, Any]],
) -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="ta-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK")
    piece["claims"] = claims
    conn.pieces[piece["id"]]["claims"] = claims

    llm = FakeLLM(text_responses=["தயவுசெய்து புகைப்படம் அல்லது விவரங்களைப் பகிரவும்."])
    ctx = Ctx(conn=conn, artisan=artisan, piece=piece, llm=llm, locale="ta-IN")
    res = await KahaniAgent().handle(ctx, Intent.STORY, "write a story")

    assert res.piece_updates == {}
    assert res.proposal is None
    assert res.reply_native == "தயவுசெய்து புகைப்படம் அல்லது விவரங்களைப் பகிரவும்."
    assert "photo or details" in res.reply_en.lower()
    assert res.metadata["reason"] == "no_evidenced_claims"
    assert llm.json_calls == []
    assert len(llm.text_calls) == 1
    assert "ta-IN" in llm.text_calls[0]["user"]
    assert conn.pieces[piece["id"]]["stage"] == "PHOTOS_OK"


async def test_kahani_mixed_claims_drops_unverified_claim_from_prompt_and_rejects_it() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK")
    piece["claims"] = [
        {"attribute": "material", "value": "cotton", "evidence": ["photo:p1"]},
        {"attribute": "dye", "value": "natural indigo", "evidence": []},
    ]
    conn.pieces[piece["id"]]["claims"] = piece["claims"]

    bad_draft = _draft_dict(
        story_native="यह प्राकृतिक नील से रंगा सूती कपड़ा है।",
        story_en="Cotton dyed with natural indigo.",
        used_attributes=[
            {"attribute": "material", "value": "cotton"},
            {"attribute": "dye", "value": "natural indigo"},
        ],
    )
    llm = FakeLLM(
        json_responses=[bad_draft, bad_draft],
        text_responses=["सत्यापन पूरा नहीं हो सका, कुछ भी सहेजा नहीं गया।"],
    )
    ctx = Ctx(conn=conn, artisan=artisan, piece=piece, llm=llm, locale="hi-IN")
    res = await KahaniAgent().handle(ctx, Intent.STORY, "story banao")

    assert res.piece_updates == {}
    assert res.metadata["reason"] == "grounding_refused"
    assert "natural indigo" not in llm.json_calls[0]["user"].lower()
    assert conn.pieces[piece["id"]]["stage"] == "PHOTOS_OK"


@pytest.mark.parametrize(
    ("category", "invented_attr", "invented_story_en"),
    [
        (
            "material",
            {"attribute": "material", "value": "mulberry silk"},
            "Crafted from pure mulberry silk.",
        ),
        (
            "technique",
            {"attribute": "technique", "value": "bandhani"},
            "Cotton textile using bandhani tie-dye.",
        ),
        (
            "time",
            {"attribute": "time", "value": "15 days"},
            "Cotton textile crafted over 15 days.",
        ),
        (
            "place",
            {"attribute": "place", "value": "Varanasi"},
            "Cotton textile woven in Varanasi.",
        ),
    ],
)
async def test_kahani_rejects_invented_material_technique_time_place_retries_then_refuses(
    category: str,
    invented_attr: dict[str, str],
    invented_story_en: str,
) -> None:
    # 1. Retry succeeds when attempt 2 removes the invented attribute.
    conn_retry = RecordingConn()
    artisan = make_artisan(locale="mr-IN")
    piece_retry = conn_retry.seed_piece(artisan["id"], stage="PHOTOS_OK")
    piece_retry["claims"] = _evidenced_cotton_claims()
    conn_retry.pieces[piece_retry["id"]]["claims"] = piece_retry["claims"]

    bad_draft = _draft_dict(
        story_en=invented_story_en,
        used_attributes=[
            {"attribute": "material", "value": "cotton"},
            invented_attr,
        ],
    )
    good_draft = _draft_dict()
    llm_retry = FakeLLM(json_responses=[bad_draft, good_draft])
    ctx_retry = Ctx(
        conn=conn_retry, artisan=artisan, piece=piece_retry, llm=llm_retry, locale="mr-IN"
    )
    res_retry = await KahaniAgent().handle(ctx_retry, Intent.STORY, "he cotton aahe")

    assert len(llm_retry.json_calls) == 2
    assert "Truth-Lock" in llm_retry.json_calls[1]["user"]
    assert res_retry.piece_updates["story_en"] == "This piece is made of cotton."
    assert res_retry.metadata["attempts"] == 2
    assert conn_retry.pieces[piece_retry["id"]]["stage"] == "STORY_OK"

    # 2. Refuses after second failed attempt and writes nothing.
    conn_refuse = RecordingConn()
    piece_refuse = conn_refuse.seed_piece(artisan["id"], stage="PHOTOS_OK")
    piece_refuse["claims"] = _evidenced_cotton_claims()
    conn_refuse.pieces[piece_refuse["id"]]["claims"] = piece_refuse["claims"]

    llm_refuse = FakeLLM(
        json_responses=[bad_draft, bad_draft],
        text_responses=["माहितीची खात्री पटली नाही, काहीही जतन केले नाही."],
    )
    ctx_refuse = Ctx(
        conn=conn_refuse, artisan=artisan, piece=piece_refuse, llm=llm_refuse, locale="mr-IN"
    )
    res_refuse = await KahaniAgent().handle(ctx_refuse, Intent.STORY, "he cotton aahe")

    assert len(llm_refuse.json_calls) == 2
    assert res_refuse.piece_updates == {}
    assert res_refuse.proposal is None
    assert res_refuse.metadata["reason"] == "grounding_refused"
    assert res_refuse.metadata["attempts"] == 2
    assert res_refuse.reply_native == "माहितीची खात्री पटली नाही, काहीही जतन केले नाही."
    assert conn_refuse.pieces[piece_refuse["id"]]["stage"] == "PHOTOS_OK", category


@pytest.mark.parametrize(
    "sneaky_draft",
    [
        # Ungrounded digit in prose while omitted from used_attributes
        _draft_dict(story_en="This cotton piece took 12 days to make."),
        # Ungrounded Indic digit in native story
        _draft_dict(story_native="यह १२ दिनों में बना सूती कपड़ा है।"),
        # Ungrounded number word in prose
        _draft_dict(story_en="This cotton textile was woven over three weeks."),
        # Ungrounded material hidden in prose only
        _draft_dict(story_en="A blend of cotton and pure mulberry silk."),
        # Ungrounded technique hidden in prose only
        _draft_dict(story_en="Cotton fabric finished with fine jamdani motifs."),
        # Ungrounded place hidden in prose only
        _draft_dict(story_en="Authentic cotton craft from Pochampally."),
        # Ungrounded craft_terms entry
        _draft_dict(craft_terms=["kantha"]),
        # Empty used_attributes list
        _draft_dict(used_attributes=[]),
        # Price / currency leak in story or reply
        _draft_dict(story_en="Cotton piece priced at ₹2600."),
        _draft_dict(reply_native="Cotton story ready for INR 2500."),
    ],
)
async def test_kahani_blocks_undeclared_numbers_prose_inventions_and_prices(
    sneaky_draft: dict[str, Any],
) -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="hi-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK")
    piece["claims"] = _evidenced_cotton_claims()
    conn.pieces[piece["id"]]["claims"] = piece["claims"]

    llm = FakeLLM(
        json_responses=[sneaky_draft, sneaky_draft],
        text_responses=["कुछ विवरण सत्यापित नहीं हो सके, इसलिए बदलाव नहीं किया गया।"],
    )
    ctx = Ctx(conn=conn, artisan=artisan, piece=piece, llm=llm, locale="hi-IN")
    res = await KahaniAgent().handle(ctx, Intent.STORY, "story likho")

    assert res.piece_updates == {}
    assert res.proposal is None
    assert res.metadata["reason"] == "grounding_refused"
    assert conn.pieces[piece["id"]]["stage"] == "PHOTOS_OK"


async def test_kahani_refuses_when_llm_none_or_unavailable_or_invalid_output() -> None:
    artisan_mr = make_artisan(locale="mr-IN")
    artisan_en = make_artisan(locale="en-IN")

    # 1. llm is None (non-English): honest fallback without Hindi assumption, writes nothing.
    conn1 = RecordingConn()
    piece1 = conn1.seed_piece(artisan_mr["id"], stage="PHOTOS_OK")
    piece1["claims"] = _evidenced_cotton_claims()
    conn1.pieces[piece1["id"]]["claims"] = piece1["claims"]

    res1 = await KahaniAgent().handle(
        Ctx(conn=conn1, artisan=artisan_mr, piece=piece1, llm=None, locale="mr-IN"),
        Intent.STORY,
        "story sanga",
    )
    assert res1.piece_updates == {}
    assert res1.reply_native is None
    assert "unavailable" in res1.reply_en.lower()
    assert res1.metadata["reason"] == "llm_unavailable"
    assert conn1.pieces[piece1["id"]]["stage"] == "PHOTOS_OK"

    # 2. llm is None (English locale): reply_native equals reply_en.
    res2 = await KahaniAgent().handle(
        Ctx(conn=conn1, artisan=artisan_en, piece=piece1, llm=None, locale="en-IN"),
        Intent.STORY,
        "write story",
    )
    assert res2.piece_updates == {}
    assert res2.reply_native == res2.reply_en

    # 3. FakeLLMUnavailable: does not waste a second call on complete_text, writes nothing.
    llm_down = FakeLLM(json_responses=[FakeLLMUnavailable("Groq down")])
    res3 = await KahaniAgent().handle(
        Ctx(conn=conn1, artisan=artisan_mr, piece=piece1, llm=llm_down, locale="mr-IN"),
        Intent.STORY,
        "story sanga",
    )
    assert res3.piece_updates == {}
    assert res3.reply_native is None
    assert res3.metadata["reason"] == "llm_unavailable"
    assert llm_down.text_calls == []
    assert conn1.pieces[piece1["id"]]["stage"] == "PHOTOS_OK"

    # 4. FakeLLMInvalidOutput: catches cleanly, writes nothing.
    llm_bad = FakeLLM(
        json_responses=[FakeLLMInvalidOutput("bad json")],
        text_responses=["सध्या कथा तयार करता आली नाही."],
    )
    res4 = await KahaniAgent().handle(
        Ctx(conn=conn1, artisan=artisan_mr, piece=piece1, llm=llm_bad, locale="mr-IN"),
        Intent.STORY,
        "story sanga",
    )
    assert res4.piece_updates == {}
    assert res4.reply_native == "सध्या कथा तयार करता आली नाही."
    assert res4.metadata["reason"] == "llm_invalid_output"
    assert conn1.pieces[piece1["id"]]["stage"] == "PHOTOS_OK"


async def test_kahani_refuses_missing_piece_foreign_piece_and_disallowed_stages() -> None:
    agent = KahaniAgent()
    artisan = make_artisan(locale="gu-IN")
    other_artisan = make_artisan(artisan_id=uuid4(), locale="gu-IN")

    # Missing piece
    llm_missing = FakeLLM(text_responses=["કૃપા કરીને પહેલા એક પીસ પસંદ કરો."])
    res_missing = await agent.handle(
        Ctx(conn=RecordingConn(), artisan=artisan, piece=None, llm=llm_missing, locale="gu-IN"),
        Intent.STORY,
        "story lakho",
    )
    assert res_missing.piece_updates == {}
    assert res_missing.metadata["reason"] == "missing_piece"
    assert res_missing.reply_native == "કૃપા કરીને પહેલા એક પીસ પસંદ કરો."

    # Cross-artisan piece
    conn_foreign = RecordingConn()
    foreign_piece = conn_foreign.seed_piece(other_artisan["id"], stage="PHOTOS_OK")
    foreign_piece["claims"] = _evidenced_cotton_claims()
    res_foreign = await agent.handle(
        Ctx(
            conn=conn_foreign,
            artisan=artisan,
            piece=foreign_piece,
            llm=FakeLLM(text_responses=["આ પીસ ઉપલબ્ધ નથી."]),
            locale="gu-IN",
        ),
        Intent.STORY,
        "story lakho",
    )
    assert res_foreign.piece_updates == {}
    assert res_foreign.metadata["reason"] == "forbidden_piece"
    assert conn_foreign.pieces[foreign_piece["id"]]["stage"] == "PHOTOS_OK"

    # Disallowed post-story/post-approval stages
    for bad_stage in ("PRICED", "APPROVED", "PUBLISHED", "SOLD"):
        conn_stage = RecordingConn()
        piece = conn_stage.seed_piece(artisan["id"], stage=bad_stage)
        piece["claims"] = _evidenced_cotton_claims()
        res_stage = await agent.handle(
            Ctx(
                conn=conn_stage,
                artisan=artisan,
                piece=piece,
                llm=FakeLLM(text_responses=["આ તબક્કે વાર્તા બદલી શકાતી નથી."]),
                locale="gu-IN",
            ),
            Intent.STORY,
            "story lakho",
        )
        assert res_stage.piece_updates == {}
        assert res_stage.metadata["reason"] == "disallowed_stage"
        assert conn_stage.pieces[piece["id"]]["stage"] == bad_stage


async def test_kahani_caps_spoken_reply_at_three_sentences() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="en-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK")
    piece["claims"] = _evidenced_cotton_claims()
    conn.pieces[piece["id"]]["claims"] = piece["claims"]

    llm = FakeLLM(
        json_responses=[
            _draft_dict(
                reply_native=(
                    "Your cotton story is ready. We saved it now. "
                    "Buyers can read it. Thank you very much."
                ),
                reply_en=(
                    "Your cotton story is ready. We saved it now. "
                    "Buyers can read it. Thank you very much."
                ),
            )
        ]
    )
    res = await KahaniAgent().handle(
        Ctx(conn=conn, artisan=artisan, piece=piece, llm=llm, locale="en-IN"),
        Intent.STORY,
        "write story",
    )
    expected = "Your cotton story is ready. We saved it now. Buyers can read it."
    assert res.reply_native == expected
    assert res.reply_en == expected


async def test_kahani_hyphenated_compound_grounding_and_missing_db_piece_refusal() -> None:
    conn = RecordingConn()
    artisan = make_artisan(locale="en-IN")
    piece = conn.seed_piece(artisan["id"], stage="PHOTOS_OK")
    piece["claims"] = [
        {"attribute": "technique", "value": "hand-woven", "evidence": ["photo:p1"]},
        {"attribute": "material", "value": "cotton", "evidence": ["photo:p1"]},
    ]
    conn.pieces[piece["id"]]["claims"] = piece["claims"]

    llm = FakeLLM(
        json_responses=[
            _draft_dict(
                story_native="Handwoven cotton piece.",
                story_en="Handwoven cotton piece.",
                craft_terms=["handwoven"],
                used_attributes=[
                    {"attribute": "technique", "value": "handwoven"},
                    {"attribute": "material", "value": "cotton"},
                ],
                reply_native="Your handwoven cotton story is ready.",
                reply_en="Your handwoven cotton story is ready.",
            )
        ]
    )
    res = await KahaniAgent().handle(
        Ctx(conn=conn, artisan=artisan, piece=piece, llm=llm, locale="en-IN"),
        Intent.STORY,
        "write story",
    )
    assert res.piece_updates["craft_terms"] == ["handwoven"]
    assert conn.pieces[piece["id"]]["stage"] == "STORY_OK"

    # If piece disappeared from DB before set_stage_unapproved, refuse and return no updates.
    conn_missing = RecordingConn()
    ghost_piece = {
        "id": uuid4(),
        "artisan_id": artisan["id"],
        "stage": "PHOTOS_OK",
        "claims": _evidenced_cotton_claims(),
    }
    res_ghost = await KahaniAgent().handle(
        Ctx(conn=conn_missing, artisan=artisan, piece=ghost_piece, llm=FakeLLM(
            json_responses=[_draft_dict()],
            text_responses=["Piece could not be found."],
        ), locale="en-IN"),
        Intent.STORY,
        "write story",
    )
    assert res_ghost.piece_updates == {}
    assert res_ghost.metadata["reason"] == "piece_not_found"
