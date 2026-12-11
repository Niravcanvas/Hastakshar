from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

import httpx
import pytest

from app.agents.base import Intent
from app.agents.registry import AgentRegistry
from app.db.repos import whatsapp as whatsapp_repo
from app.deps import (
    get_agent_registry,
    get_http_client,
    get_llm,
    get_stt,
    get_tts,
)
from app.domain.approval import payload_hash
from app.services.whatsapp import UNKNOWN_SENDER_REPLY
from tests.agents.fakes import FakeLLM, FakePriceAgent, FakeSTT, FakeTranscript, FakeTTS
from tests.api.conftest import ApiHarness
from tests.fakes import seed_artisan_with_session

VERIFY_TOKEN = "wa-verify-secret-token"
APP_SECRET = "wa-app-secret-hmac-key"
ACCESS_TOKEN = "wa-bearer-access-token"
PHONE_NUMBER_ID = "109876543210"


def _sign_meta(raw_body: bytes, secret: str = APP_SECRET) -> str:
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


AFTER_ANY_DELIVERY = datetime.max.replace(tzinfo=UTC)


def _later() -> str:
    """A reply typed after anything already delivered to the chat."""
    return str(int(time.time()) + 60)


def _text_webhook_payload(
    *,
    from_phone: str,
    message_id: str,
    text: str,
    timestamp: str | None = None,
) -> dict[str, Any]:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "waba-1",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "15550001234",
                                "phone_number_id": PHONE_NUMBER_ID,
                            },
                            "messages": [
                                {
                                    "from": from_phone.lstrip("+"),
                                    "id": message_id,
                                    "timestamp": timestamp or _later(),
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def _audio_webhook_payload(
    *,
    from_phone: str,
    message_id: str,
    media_id: str,
    mime_type: str = "audio/ogg; codecs=opus",
) -> dict[str, Any]:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "waba-1",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "messages": [
                                {
                                    "from": from_phone.lstrip("+"),
                                    "id": message_id,
                                    "timestamp": _later(),
                                    "type": "audio",
                                    "audio": {
                                        "id": media_id,
                                        "mime_type": mime_type,
                                        "voice": True,
                                    },
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def _configure_whatsapp(
    harness: ApiHarness,
    *,
    handler: Any | None = None,
    llm: FakeLLM | None = None,
    stt: FakeSTT | None = None,
    tts: FakeTTS | None = None,
    agents: AgentRegistry | None = None,
) -> list[dict[str, Any]]:
    harness.settings.whatsapp_verify_token = VERIFY_TOKEN
    harness.settings.whatsapp_app_secret = APP_SECRET
    harness.settings.whatsapp_access_token = ACCESS_TOKEN
    harness.settings.whatsapp_phone_number_id = PHONE_NUMBER_ID

    requests_log: list[dict[str, Any]] = []

    def default_handler(request: httpx.Request) -> httpx.Response:
        entry = {
            "method": request.method,
            "url": str(request.url),
            "headers": dict(request.headers),
            "body": request.content,
        }
        requests_log.append(entry)
        if request.method == "POST" and request.url.path.endswith(f"/{PHONE_NUMBER_ID}/messages"):
            msg_id = f"wamid.out.{len(requests_log)}"
            return httpx.Response(
                200,
                json={"messaging_product": "whatsapp", "messages": [{"id": msg_id}]},
            )
        return httpx.Response(404, json={"error": "unexpected"})

    active_handler = handler if handler is not None else default_handler
    transport = httpx.MockTransport(active_handler)

    async def override_http_client() -> AsyncIterator[httpx.AsyncClient]:
        async with httpx.AsyncClient(transport=transport) as client:
            yield client

    app = harness.client.app
    app.dependency_overrides[get_http_client] = override_http_client
    app.dependency_overrides[get_llm] = lambda: llm if llm is not None else FakeLLM()
    app.dependency_overrides[get_stt] = lambda: stt if stt is not None else FakeSTT()
    app.dependency_overrides[get_tts] = lambda: tts if tts is not None else FakeTTS()
    app.dependency_overrides[get_agent_registry] = lambda: (
        agents if agents is not None else AgentRegistry()
    )
    return requests_log


def _post_signed(
    harness: ApiHarness,
    payload: dict[str, Any] | bytes,
    *,
    signature: str | None = None,
) -> httpx.Response:
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    sig = signature if signature is not None else _sign_meta(raw)
    if sig != "":
        headers["X-Hub-Signature-256"] = sig
    return harness.client.post("/webhooks/whatsapp", content=raw, headers=headers)


def test_whatsapp_missing_config_returns_503_on_all_routes(api_harness: ApiHarness) -> None:
    base_cfg = {
        "whatsapp_verify_token": VERIFY_TOKEN,
        "whatsapp_app_secret": APP_SECRET,
        "whatsapp_access_token": ACCESS_TOKEN,
        "whatsapp_phone_number_id": PHONE_NUMBER_ID,
    }
    for missing_field in (None, *base_cfg.keys()):
        for field, val in base_cfg.items():
            value = "" if (missing_field is None or field == missing_field) else val
            setattr(api_harness.settings, field, value)

        get_resp = api_harness.client.get(
            "/webhooks/whatsapp",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": VERIFY_TOKEN,
                "hub.challenge": "12345",
            },
        )
        assert get_resp.status_code == 503
        assert get_resp.json()["error"]["code"] == "upstream_unavailable"

        post_resp = api_harness.client.post(
            "/webhooks/whatsapp",
            content=b"{}",
            headers={"X-Hub-Signature-256": _sign_meta(b"{}")},
        )
        assert post_resp.status_code == 503
        assert post_resp.json()["error"]["code"] == "upstream_unavailable"


def test_whatsapp_get_handshake_and_post_signature_verification(api_harness: ApiHarness) -> None:
    _configure_whatsapp(api_harness)

    ok_resp = api_harness.client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": VERIFY_TOKEN,
            "hub.challenge": "challenge-echo-987",
        },
    )
    assert ok_resp.status_code == 200
    assert ok_resp.text == "challenge-echo-987"

    bad_token = api_harness.client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong-token",
            "hub.challenge": "123",
        },
    )
    assert bad_token.status_code == 403

    bad_mode = api_harness.client.get(
        "/webhooks/whatsapp",
        params={
            "hub.mode": "unsubscribe",
            "hub.verify_token": VERIFY_TOKEN,
            "hub.challenge": "123",
        },
    )
    assert bad_mode.status_code == 403

    missing_challenge = api_harness.client.get(
        "/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": VERIFY_TOKEN},
    )
    assert missing_challenge.status_code == 400

    # Bad signature must be rejected before parsing JSON (even malformed JSON -> 403, not 400)
    bad_sig_raw = b"{not-json"
    bad_sig = _post_signed(api_harness, bad_sig_raw, signature="sha256=" + "0" * 64)
    assert bad_sig.status_code == 403
    assert api_harness.db.whatsapp_inbound_messages == {}

    missing_sig = _post_signed(api_harness, bad_sig_raw, signature="")
    assert missing_sig.status_code == 403


def test_whatsapp_unknown_and_unonboarded_senders_rate_limited_no_account_no_model(
    api_harness: ApiHarness,
) -> None:
    llm = FakeLLM(json_responses=[{"intent": "smalltalk"}], text_responses=["should not run"])
    stt = FakeSTT([FakeTranscript(text="should not run", lang="hi-IN", confidence=0.9)])
    tts = FakeTTS()
    requests_log = _configure_whatsapp(api_harness, llm=llm, stt=stt, tts=tts)

    unknown_phone = "+919800001111"
    resp1 = _post_signed(
        api_harness,
        _text_webhook_payload(from_phone=unknown_phone, message_id="wamid.unk.1", text="hello"),
    )
    assert resp1.status_code == 200
    assert resp1.json()["processed"] == 1
    assert len(requests_log) == 1
    sent_body = json.loads(requests_log[0]["body"].decode("utf-8"))
    assert sent_body["to"] == "919800001111"
    assert sent_body["text"]["body"] == UNKNOWN_SENDER_REPLY
    assert len(api_harness.db.artisans) == 0
    assert llm.json_calls == []
    assert llm.text_calls == []
    assert stt.calls == []
    assert tts.calls == []

    # Second message from same unknown sender within rate-limit window -> suppressed
    resp2 = _post_signed(
        api_harness,
        _text_webhook_payload(from_phone=unknown_phone, message_id="wamid.unk.2", text="again"),
    )
    assert resp2.status_code == 200
    assert resp2.json()["rate_limited"] == 1
    assert len(requests_log) == 1
    assert len(api_harness.db.artisans) == 0

    # Un-onboarded artisan (craft=None) is also blocked from turns/media
    unonboarded, _ = seed_artisan_with_session(
        api_harness.db,
        phone="+919800002222",
        name_en=None,
        craft=None,
    )
    unonboarded["name_native"] = None
    resp3 = _post_signed(
        api_harness,
        _audio_webhook_payload(
            from_phone="+919800002222",
            message_id="wamid.unonb.1",
            media_id="media_unonb_1",
        ),
    )
    assert resp3.status_code == 200
    assert resp3.json()["processed"] == 1
    assert len(requests_log) == 2
    sent_unonb = json.loads(requests_log[1]["body"].decode("utf-8"))
    assert sent_unonb["text"]["body"] == UNKNOWN_SENDER_REPLY
    assert stt.calls == []
    assert llm.json_calls == []


async def test_whatsapp_duplicate_and_concurrent_delivery_processed_once(
    api_harness: ApiHarness,
) -> None:
    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919811113333", locale="hi-IN")
    llm = FakeLLM(
        json_responses=[{"intent": "smalltalk"}, {"intent": "smalltalk"}],
        text_responses=["नमस्ते जी!", "दूसरा जवाब"],
    )
    requests_log = _configure_whatsapp(api_harness, llm=llm)

    payload = _text_webhook_payload(
        from_phone=artisan["phone"],
        message_id="wamid.dup.1",
        text="नमस्ते",
    )
    raw = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "X-Hub-Signature-256": _sign_meta(raw)}

    # Concurrent redelivery
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=api_harness.client.app),
        base_url="http://testserver",
    ) as async_client:
        r1, r2 = await asyncio.gather(
            async_client.post("/webhooks/whatsapp", content=raw, headers=headers),
            async_client.post("/webhooks/whatsapp", content=raw, headers=headers),
        )

    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["processed"] + r2.json()["processed"] == 1
    assert r1.json()["duplicates"] + r2.json()["duplicates"] == 1
    assert len(requests_log) == 1
    assert len(llm.json_calls) == 1

    # Sequential redelivery
    r3 = _post_signed(api_harness, payload)
    assert r3.status_code == 200
    assert r3.json()["duplicates"] == 1
    assert len(requests_log) == 1


def test_whatsapp_text_turn_proposal_and_approval_channel_and_no_sensitive_logs(
    api_harness: ApiHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919822224444", locale="hi-IN")
    piece_id = uuid4()
    api_harness.db.pieces[piece_id] = {
        "id": piece_id,
        "artisan_id": artisan["id"],
        "stage": "PHOTOS_OK",
        "title": "Ikat Dupatta",
        "attributes": {},
        "claims": [],
        "truth_lock_passed": False,
        "photos": [{"key": "p1.jpg", "sha256": "a" * 64}],
        "story_native": None,
        "story_en": None,
        "craft_terms": [],
        "cost_inputs": {},
        "cost_floor_inr": Decimal("1900"),
        "market_band": {},
        "price_inr": None,
        "is_fixture": False,
        "created_at": artisan["created_at"],
        "updated_at": artisan["updated_at"],
    }
    # Pre-seed WhatsApp session pointing to this piece
    wa_sid = uuid4()
    api_harness.db.sessions[wa_sid] = {
        "id": wa_sid,
        "artisan_id": artisan["id"],
        "active_piece_id": piece_id,
        "locale": "hi-IN",
        "channel": "whatsapp",
        "created_at": artisan["created_at"],
        "updated_at": artisan["updated_at"],
    }

    agent = FakePriceAgent(
        price_inr="2600",
        cost_floor_inr="1900",
        spoken_summary="प्रस्तावित कीमत 2600 रुपये है। हाँ?",
    )
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    llm = FakeLLM(json_responses=[{"intent": "price"}])
    requests_log = _configure_whatsapp(api_harness, llm=llm, agents=registry)

    secret_user_text = "कीमत बताओ भाई"
    with caplog.at_level(logging.DEBUG):
        resp1 = _post_signed(
            api_harness,
            _text_webhook_payload(
                from_phone=artisan["phone"],
                message_id="wamid.text.1",
                text=secret_user_text,
            ),
        )
    assert resp1.status_code == 200
    assert len(requests_log) == 1
    sent_1 = json.loads(requests_log[0]["body"].decode("utf-8"))
    assert "2600" in sent_1["text"]["body"]
    assert len(api_harness.db.proposals) == 1
    prop = next(iter(api_harness.db.proposals.values()))
    assert prop["status"] == "pending"
    assert whatsapp_repo.is_proposal_delivered(
        api_harness.conn,
        artisan["id"],
        prop["id"],
        prop["payload_hash"],
        sent_at=AFTER_ANY_DELIVERY,
    )

    # Reply Haan on WhatsApp -> approves proposal with channel="whatsapp"
    with caplog.at_level(logging.DEBUG):
        resp2 = _post_signed(
            api_harness,
            _text_webhook_payload(
                from_phone=artisan["phone"],
                message_id="wamid.text.2",
                text="हाँ",
            ),
        )
    assert resp2.status_code == 200
    assert len(requests_log) == 2
    assert prop["status"] == "approved"
    assert api_harness.db.pieces[piece_id]["stage"] == "APPROVED"
    assert len(api_harness.db.approvals) == 1
    assert api_harness.db.approvals[0]["channel"] == "whatsapp"
    assert api_harness.db.approvals[0]["decision"] == "HAAN"

    # Never log phone numbers, message text, or tokens
    all_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    for sensitive in (
        artisan["phone"],
        artisan["phone"].lstrip("+"),
        secret_user_text,
        "हाँ",
        ACCESS_TOKEN,
        APP_SECRET,
        VERIFY_TOKEN,
    ):
        assert sensitive not in all_logs


def test_whatsapp_voice_note_meta_host_size_cap_and_channel(api_harness: ApiHarness) -> None:
    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919833335555", locale="hi-IN")
    piece_id = uuid4()
    api_harness.db.pieces[piece_id] = {
        "id": piece_id,
        "artisan_id": artisan["id"],
        "stage": "PHOTOS_OK",
        "title": "Paithani",
        "attributes": {},
        "claims": [],
        "truth_lock_passed": False,
        "photos": [{"key": "p1.jpg", "sha256": "b" * 64}],
        "story_native": None,
        "story_en": None,
        "craft_terms": [],
        "cost_inputs": {},
        "cost_floor_inr": Decimal("1900"),
        "market_band": {},
        "price_inr": None,
        "is_fixture": False,
        "created_at": artisan["created_at"],
        "updated_at": artisan["updated_at"],
    }
    p_payload = {"piece_id": str(piece_id), "price_inr": "2600", "cost_floor_inr": "1900"}
    p_hash = payload_hash(p_payload)
    prop_id = uuid4()
    api_harness.db.proposals[prop_id] = {
        "id": prop_id,
        "artisan_id": artisan["id"],
        "piece_id": piece_id,
        "inquiry_id": None,
        "kind": "price",
        "payload": p_payload,
        "payload_hash": p_hash,
        "spoken_summary": "2600 रुपये ठीक है?",
        "status": "pending",
        "created_at": artisan["created_at"],
        "decided_at": None,
    }
    whatsapp_repo.record_proposal_delivery(
        api_harness.conn,
        artisan["id"],
        proposal_id=prop_id,
        payload_hash=p_hash,
        wa_message_id="wamid.prev.1",
    )

    media_urls: dict[str, tuple[str, bytes, str]] = {
        "media_ok": (
            "https://lookaside.fbsbx.com/whatsapp_business/attachments/?mid=media_ok",
            b"OggS-fake-voice-note",
            "audio/ogg; codecs=opus",
        ),
        "media_evil": (
            "https://evil.example.com/steal-token.ogg",
            b"OggS-evil",
            "audio/ogg",
        ),
        "media_big": (
            "https://mmg.whatsapp.net/v/t62.7117-24/big.ogg",
            b"x" * (api_harness.settings.max_audio_bytes + 128),
            "audio/ogg",
        ),
    }

    requests_log: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests_log.append({"method": request.method, "url": str(request.url)})
        url_str = str(request.url)
        if request.method == "GET" and url_str.startswith("https://graph.facebook.com/v21.0/"):
            mid = url_str.rsplit("/", 1)[-1]
            dl_url, data, mime = media_urls[mid]
            return httpx.Response(
                200,
                json={"id": mid, "url": dl_url, "mime_type": mime},
            )
        if request.method == "GET":
            for dl_url, data, mime in media_urls.values():
                if url_str == dl_url:
                    return httpx.Response(200, content=data, headers={"Content-Type": mime})
        if request.method == "POST" and url_str.endswith(f"/{PHONE_NUMBER_ID}/messages"):
            requests_log[-1]["body"] = json.loads(request.content.decode("utf-8"))
            return httpx.Response(200, json={"messages": [{"id": "wamid.out.voice"}]})
        return httpx.Response(404)

    agent = FakePriceAgent()
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))
    stt = FakeSTT([FakeTranscript(text="हाँ", lang="hi-IN", confidence=0.95)])
    _configure_whatsapp(api_harness, handler=handler, stt=stt, agents=registry)

    # 1. Valid voice note approves delivered proposal with channel="whatsapp" (not "voice")
    ok_resp = _post_signed(
        api_harness,
        _audio_webhook_payload(
            from_phone=artisan["phone"],
            message_id="wamid.voice.ok",
            media_id="media_ok",
        ),
    )
    assert ok_resp.status_code == 200
    assert len(stt.calls) == 1
    assert stt.calls[0]["audio"] == b"OggS-fake-voice-note"
    assert stt.calls[0]["content_type"] == "audio/ogg"
    assert api_harness.db.proposals[prop_id]["status"] == "approved"
    assert api_harness.db.approvals[0]["channel"] == "whatsapp"

    # 2. Non-Meta media host is blocked before any download request is made
    bad_host_resp = _post_signed(
        api_harness,
        _audio_webhook_payload(
            from_phone=artisan["phone"],
            message_id="wamid.voice.evil",
            media_id="media_evil",
        ),
    )
    assert bad_host_resp.status_code == 422
    assert not any("evil.example.com" in item["url"] for item in requests_log)
    assert len(stt.calls) == 1

    # 3. Oversized voice note is rejected by max_audio_bytes cap before STT
    big_resp = _post_signed(
        api_harness,
        _audio_webhook_payload(
            from_phone=artisan["phone"],
            message_id="wamid.voice.big",
            media_id="media_big",
        ),
    )
    assert big_resp.status_code == 422
    assert len(stt.calls) == 1


def test_whatsapp_unheard_proposal_rule_both_ways_and_failed_send_not_delivered(
    api_harness: ApiHarness,
) -> None:
    artisan, token = seed_artisan_with_session(
        api_harness.db, phone="+919844446666", locale="hi-IN"
    )
    piece_id = uuid4()
    api_harness.db.pieces[piece_id] = {
        "id": piece_id,
        "artisan_id": artisan["id"],
        "stage": "PHOTOS_OK",
        "title": "Jamdani Sari",
        "attributes": {},
        "claims": [],
        "truth_lock_passed": False,
        "photos": [{"key": "p1.jpg", "sha256": "c" * 64}],
        "story_native": None,
        "story_en": None,
        "craft_terms": [],
        "cost_inputs": {},
        "cost_floor_inr": Decimal("1900"),
        "market_band": {},
        "price_inr": None,
        "is_fixture": False,
        "created_at": artisan["created_at"],
        "updated_at": artisan["updated_at"],
    }

    agent = FakePriceAgent(
        price_inr="2600",
        cost_floor_inr="1900",
        spoken_summary="इस साड़ी की कीमत 2600 रुपये रखें?",
    )
    registry = AgentRegistry()
    registry.register(Intent.PRICE, agent, proposal_kinds=("price",))

    send_state = {"fail_send": True}
    sent_messages: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and str(request.url).endswith(f"/{PHONE_NUMBER_ID}/messages"):
            if send_state["fail_send"]:
                return httpx.Response(500, json={"error": "meta unavailable"})
            body = json.loads(request.content.decode("utf-8"))
            sent_messages.append(body)
            return httpx.Response(
                200,
                json={"messages": [{"id": f"wamid.sent.{len(sent_messages)}"}]},
            )
        return httpx.Response(404)

    _configure_whatsapp(
        api_harness,
        handler=handler,
        llm=FakeLLM(json_responses=[{"intent": "price"}]),
        agents=registry,
    )

    # Proposal created in the web app (PWA), never shown in WhatsApp
    pwa_turn = api_harness.client.post(
        "/api/v1/turn",
        headers={"Authorization": f"Bearer {token}"},
        json={"piece_id": str(piece_id), "text": "daam batao", "channel": "pwa"},
    )
    assert pwa_turn.status_code == 200
    prop = next(iter(api_harness.db.proposals.values()))
    assert prop["status"] == "pending"

    # 1. "Haan" on WhatsApp while unheard AND send fails -> 503, not approved, NOT marked delivered
    r_fail = _post_signed(
        api_harness,
        _text_webhook_payload(from_phone=artisan["phone"], message_id="wamid.unh.1", text="हाँ"),
    )
    assert r_fail.status_code == 503
    assert prop["status"] == "pending"
    assert api_harness.db.approvals == []
    assert api_harness.db.pieces[piece_id]["stage"] == "PHOTOS_OK"
    assert not whatsapp_repo.is_proposal_delivered(
        api_harness.conn,
        artisan["id"],
        prop["id"],
        prop["payload_hash"],
        sent_at=AFTER_ANY_DELIVERY,
    )

    # 2. Send now succeeds: "Haan" on WhatsApp still MUST NOT approve unheard proposal;
    #    instead it sends the proposal summary and records delivery.
    send_state["fail_send"] = False
    r_deliver = _post_signed(
        api_harness,
        _text_webhook_payload(from_phone=artisan["phone"], message_id="wamid.unh.2", text="हाँ"),
    )
    assert r_deliver.status_code == 200
    assert prop["status"] == "pending"
    assert api_harness.db.approvals == []
    assert api_harness.db.pieces[piece_id]["stage"] == "PHOTOS_OK"
    assert len(sent_messages) == 1
    assert "इस साड़ी की कीमत 2600 रुपये रखें?" in sent_messages[0]["text"]["body"]
    assert whatsapp_repo.is_proposal_delivered(
        api_harness.conn,
        artisan["id"],
        prop["id"],
        prop["payload_hash"],
        sent_at=AFTER_ANY_DELIVERY,
    )

    # 3. Hash mismatch check: changed payload_hash is STILL unheard
    old_hash = prop["payload_hash"]
    prop["payload_hash"] = "f" * 64
    r_hash_mismatch = _post_signed(
        api_harness,
        _text_webhook_payload(from_phone=artisan["phone"], message_id="wamid.unh.3", text="हाँ"),
    )
    assert r_hash_mismatch.status_code == 200
    assert prop["status"] == "pending"
    assert api_harness.db.approvals == []
    # Restore real hash (which was already delivered in step 2)
    prop["payload_hash"] = old_hash

    # 4. Now that the exact proposal (id + payload_hash) was delivered, "Haan" approves & executes
    r_approve = _post_signed(
        api_harness,
        _text_webhook_payload(from_phone=artisan["phone"], message_id="wamid.unh.4", text="हाँ"),
    )
    assert r_approve.status_code == 200
    assert prop["status"] == "approved"
    assert api_harness.db.pieces[piece_id]["stage"] == "APPROVED"
    assert len(api_harness.db.approvals) == 1
    assert api_harness.db.approvals[0]["channel"] == "whatsapp"
    assert api_harness.db.approvals[0]["payload_hash"] == prop["payload_hash"]

    # 5. Also verify "Na" on an unheard proposal does NOT reject until delivered, then rejects
    piece_2_id = uuid4()
    api_harness.db.pieces[piece_2_id] = {
        **api_harness.db.pieces[piece_id],
        "id": piece_2_id,
        "stage": "PHOTOS_OK",
        "price_inr": None,
    }
    p2_payload = {"piece_id": str(piece_2_id), "price_inr": "2800", "cost_floor_inr": "1900"}
    p2_hash = payload_hash(p2_payload)
    prop_2_id = uuid4()
    api_harness.db.proposals[prop_2_id] = {
        "id": prop_2_id,
        "artisan_id": artisan["id"],
        "piece_id": piece_2_id,
        "inquiry_id": None,
        "kind": "price",
        "payload": p2_payload,
        "payload_hash": p2_hash,
        "spoken_summary": "दूसरी साड़ी की कीमत 2800 रुपये रखें?",
        "status": "pending",
        "created_at": artisan["created_at"],
        "decided_at": None,
    }

    r_na_unheard = _post_signed(
        api_harness,
        _text_webhook_payload(from_phone=artisan["phone"], message_id="wamid.unh.5", text="नहीं"),
    )
    assert r_na_unheard.status_code == 200
    assert api_harness.db.proposals[prop_2_id]["status"] == "pending"
    assert len(api_harness.db.approvals) == 1
    assert whatsapp_repo.is_proposal_delivered(
        api_harness.conn, artisan["id"], prop_2_id, p2_hash, sent_at=AFTER_ANY_DELIVERY
    )

    r_na_delivered = _post_signed(
        api_harness,
        _text_webhook_payload(from_phone=artisan["phone"], message_id="wamid.unh.6", text="नहीं"),
    )
    assert r_na_delivered.status_code == 200
    assert api_harness.db.proposals[prop_2_id]["status"] == "rejected"
    assert len(api_harness.db.approvals) == 2
    assert api_harness.db.approvals[1]["decision"] == "NA"
    assert api_harness.db.approvals[1]["channel"] == "whatsapp"


def test_whatsapp_failed_turn_releases_claim_for_retry(api_harness: ApiHarness) -> None:
    artisan, _ = seed_artisan_with_session(
        api_harness.db,
        phone="+919877770019",
        name_en="Geeta",
        craft="Jamdani",
        locale="hi-IN",
    )
    send_state = {"fail": True}
    sent_messages: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and str(request.url).endswith(f"/{PHONE_NUMBER_ID}/messages"):
            if send_state["fail"]:
                return httpx.Response(503, json={"error": "meta unavailable"})
            body = json.loads(request.content.decode("utf-8"))
            sent_messages.append(body)
            return httpx.Response(
                200,
                json={"messages": [{"id": f"wamid.retry.{len(sent_messages)}"}]},
            )
        return httpx.Response(404)

    _configure_whatsapp(
        api_harness,
        handler=handler,
        llm=FakeLLM(json_responses=[{"intent": "chat"}, {"intent": "chat"}]),
        agents=AgentRegistry(),
    )

    payload = _text_webhook_payload(
        from_phone=artisan["phone"],
        message_id="wamid.retry.msg.1",
        text="नमस्ते",
    )

    first = _post_signed(api_harness, payload)
    assert first.status_code == 503
    assert "wamid.retry.msg.1" not in api_harness.db.whatsapp_inbound_messages

    send_state["fail"] = False
    retry = _post_signed(api_harness, payload)
    assert retry.status_code == 200
    assert retry.json()["processed"] == 1
    assert retry.json()["duplicates"] == 0
    assert len(sent_messages) == 1
