from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest

from app.agents.base import Ctx
from app.agents.order_accept import OrderAcceptExecutor, build_order_accept_spoken_summary
from app.config import Settings, validate_settings
from app.deps import get_http_client, get_llm, get_stt, get_tts
from app.domain.approval import payload_hash
from tests.agents.fakes import FakeLLM, FakeSTT, FakeTTS
from tests.api.conftest import ApiHarness
from tests.fakes import seed_artisan_with_session


def _sign_checkout(order_id: str, payment_id: str, secret: str) -> str:
    return hmac.new(
        secret.encode("utf-8"),
        f"{order_id}|{payment_id}".encode(),
        hashlib.sha256,
    ).hexdigest()


def _sign_webhook(raw_body: bytes, secret: str) -> str:
    return hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()


def _seed_published_piece(
    harness: ApiHarness,
    artisan_id: UUID,
    *,
    stage: str = "PUBLISHED",
    title: str = "Paithani Silk Sari",
    cost_floor_inr: Decimal = Decimal("2000.00"),
    price_inr: Decimal = Decimal("3200.00"),
) -> dict[str, Any]:
    now = datetime.now(UTC)
    piece_id = uuid4()
    row = {
        "id": piece_id,
        "artisan_id": artisan_id,
        "stage": stage,
        "title": title,
        "attributes": {"craft": "Paithani"},
        "claims": [{"attribute": "material", "value": "silk", "evidence": ["photo:p1"]}],
        "truth_lock_passed": stage in {"APPROVED", "PUBLISHED", "SOLD"},
        "photos": [{"key": f"artisans/{artisan_id}/pieces/{piece_id}/1.jpg", "sha256": "a" * 64}],
        "story_native": "Handwoven Paithani",
        "story_en": "Handwoven Paithani",
        "craft_terms": ["paithani"],
        "cost_inputs": {},
        "cost_floor_inr": cost_floor_inr,
        "market_band": {},
        "price_inr": price_inr,
        "is_fixture": False,
        "created_at": now,
        "updated_at": now,
    }
    harness.db.pieces[piece_id] = row
    return row


def _configure_razorpay(
    harness: ApiHarness,
    *,
    key_id: str = "rzp_test_1234567890",
    key_secret: str = "test_key_secret_abc",
    webhook_secret: str = "test_webhook_secret_xyz",
    captured_requests: list[dict[str, Any]] | None = None,
    razorpay_order_id: str = "order_RzpTest001",
) -> None:
    harness.settings.razorpay_key_id = key_id
    harness.settings.razorpay_key_secret = key_secret
    harness.settings.razorpay_webhook_secret = webhook_secret

    counter = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        counter["n"] += 1
        oid = razorpay_order_id if counter["n"] == 1 else f"{razorpay_order_id}_{counter['n']}"
        if captured_requests is not None:
            captured_requests.append(
                {
                    "url": str(request.url),
                    "auth": request.headers.get("authorization"),
                    "body": body,
                }
            )
        if str(request.url).endswith("/refund"):
            return httpx.Response(
                200,
                json={
                    "id": f"rfnd_RzpTest{counter['n']:03d}",
                    "entity": "refund",
                    "amount": body["amount"],
                    "currency": "INR",
                    "status": "processed",
                },
            )
        return httpx.Response(
            200,
            json={
                "id": oid,
                "entity": "order",
                "amount": body["amount"],
                "currency": body["currency"],
                "receipt": body.get("receipt"),
                "status": "created",
            },
        )

    transport = httpx.MockTransport(handler)

    async def override_http_client() -> AsyncIterator[httpx.AsyncClient]:
        async with httpx.AsyncClient(transport=transport) as client:
            yield client

    app = harness.client.app
    app.dependency_overrides[get_http_client] = override_http_client
    app.dependency_overrides[get_llm] = lambda: FakeLLM()
    app.dependency_overrides[get_stt] = lambda: FakeSTT()
    app.dependency_overrides[get_tts] = lambda: FakeTTS()


def test_settings_and_routes_refuse_missing_or_live_razorpay_keys(
    api_harness: ApiHarness,
) -> None:
    # 1. Startup settings validator refuses live keys, accepts empty or rzp_test_
    with pytest.raises(ValueError, match="rzp_test_"):
        validate_settings(Settings(_env_file=None, razorpay_key_id="rzp_live_abc123"))

    validate_settings(Settings(_env_file=None, razorpay_key_id=""))
    validate_settings(Settings(_env_file=None, razorpay_key_id="rzp_test_abc123"))

    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919800003001")
    piece = _seed_published_piece(api_harness, artisan["id"])

    # 2. Missing keys -> 503 with clear "Payments are not set up"
    res_missing = api_harness.client.post(
        "/api/v1/public/checkout",
        json={
            "piece_id": str(piece["id"]),
            "buyer_name": "Meera",
            "buyer_contact": "+919811110000",
        },
    )
    assert res_missing.status_code == 503
    assert res_missing.json()["error"]["code"] == "upstream_unavailable"
    assert "payments are not set up" in res_missing.json()["error"]["message"].lower()

    res_verify_missing = api_harness.client.post(
        "/api/v1/public/checkout/verify",
        json={
            "razorpay_order_id": "order_1",
            "razorpay_payment_id": "pay_1",
            "razorpay_signature": "sig_1",
        },
    )
    assert res_verify_missing.status_code == 503

    res_webhook_missing = api_harness.client.post(
        "/webhooks/razorpay",
        content=b"{}",
        headers={"X-Razorpay-Signature": "abc"},
    )
    assert res_webhook_missing.status_code == 503

    # 3. Live key configured -> refused with 503 on checkout, verify, and webhook
    _configure_razorpay(api_harness, key_id="rzp_live_forbidden")
    res_live = api_harness.client.post(
        "/api/v1/public/checkout",
        json={
            "piece_id": str(piece["id"]),
            "buyer_name": "Meera",
            "buyer_contact": "+919811110000",
        },
    )
    assert res_live.status_code == 503
    assert "rzp_test_" in res_live.json()["error"]["message"]
    assert api_harness.client.post(
        "/api/v1/public/checkout/verify",
        json={
            "razorpay_order_id": "order_1",
            "razorpay_payment_id": "pay_1",
            "razorpay_signature": "sig_1",
        },
    ).status_code == 503
    assert api_harness.client.post(
        "/webhooks/razorpay",
        content=b"{}",
        headers={"X-Razorpay-Signature": "abc"},
    ).status_code == 503


def test_public_checkout_validation_db_amount_idempotency_and_rate_limit(
    api_harness: ApiHarness,
) -> None:
    captured: list[dict[str, Any]] = []
    _configure_razorpay(api_harness, captured_requests=captured)

    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919800003002")
    draft_piece = _seed_published_piece(api_harness, artisan["id"], stage="DRAFT")
    pub_piece = _seed_published_piece(
        api_harness, artisan["id"], stage="PUBLISHED", price_inr=Decimal("3200.00")
    )

    # Draft/missing pieces return 404
    assert (
        api_harness.client.post(
            "/api/v1/public/checkout",
            json={
                "piece_id": str(draft_piece["id"]),
                "buyer_name": "Ananya",
                "buyer_contact": "ananya@example.com",
            },
        ).status_code
        == 404
    )
    assert (
        api_harness.client.post(
            "/api/v1/public/checkout",
            json={
                "piece_id": str(uuid4()),
                "buyer_name": "Ananya",
                "buyer_contact": "ananya@example.com",
            },
        ).status_code
        == 404
    )

    # Extra client fields (e.g. amount_inr) rejected with 422
    bad_body = api_harness.client.post(
        "/api/v1/public/checkout",
        json={
            "piece_id": str(pub_piece["id"]),
            "buyer_name": "Ananya",
            "buyer_contact": "ananya@example.com",
            "amount_inr": "1",
        },
    )
    assert bad_body.status_code == 422

    # Valid checkout uses DB price (320000 paise) and returns key_id
    valid_body = {
        "piece_id": str(pub_piece["id"]),
        "buyer_name": "Ananya",
        "buyer_contact": "ananya@example.com",
    }
    created = api_harness.client.post(
        "/api/v1/public/checkout",
        headers={"Idempotency-Key": "chk-idem-1"},
        json=valid_body,
    )
    assert created.status_code == 201
    data = created.json()
    assert data["razorpay_order_id"] == "order_RzpTest001"
    assert data["key_id"] == "rzp_test_1234567890"
    assert data["amount_inr"] == "3200"
    assert data["amount_paise"] == 320000
    assert data["currency"] == "INR"
    assert data["mock"] is False
    assert data["test_mode"] is True
    assert len(captured) == 1
    assert captured[0]["body"]["amount"] == 320000
    assert len(api_harness.db.checkout_orders) == 1
    assert len(api_harness.db.orders) == 0

    # Idempotency replay does not call Razorpay again
    replay = api_harness.client.post(
        "/api/v1/public/checkout",
        headers={"Idempotency-Key": "chk-idem-1"},
        json=valid_body,
    )
    assert replay.status_code == 201
    assert replay.json() == data
    assert len(captured) == 1

    # Different payload with same Idempotency-Key -> 409
    assert (
        api_harness.client.post(
            "/api/v1/public/checkout",
            headers={"Idempotency-Key": "chk-idem-1"},
            json={**valid_body, "buyer_name": "Other"},
        ).status_code
        == 409
    )


def test_public_checkout_rate_limit_by_ip(api_harness: ApiHarness) -> None:
    _configure_razorpay(api_harness, razorpay_order_id="order_RateTest")
    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919800003099")
    pub_piece = _seed_published_piece(
        api_harness, artisan["id"], stage="PUBLISHED", price_inr=Decimal("2500.00")
    )
    valid_body = {
        "piece_id": str(pub_piece["id"]),
        "buyer_name": "Ananya",
        "buyer_contact": "ananya@example.com",
    }
    for _ in range(5):
        r = api_harness.client.post("/api/v1/public/checkout", json=valid_body)
        assert r.status_code == 201
    limited = api_harness.client.post("/api/v1/public/checkout", json=valid_body)
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
    assert "Retry-After" in limited.headers


def test_verify_and_webhook_signatures_tampering_replay_and_double_confirm(
    api_harness: ApiHarness,
) -> None:
    _configure_razorpay(api_harness, razorpay_order_id="order_VerifyFirst")
    artisan, token_a = seed_artisan_with_session(
        api_harness.db,
        phone="+919800003003",
        locale="mr-IN",
    )
    _, token_b = seed_artisan_with_session(api_harness.db, phone="+919800003004")
    piece = _seed_published_piece(
        api_harness,
        artisan["id"],
        title="Paithani Dupatta",
        price_inr=Decimal("2800.00"),
    )

    chk = api_harness.client.post(
        "/api/v1/public/checkout",
        json={
            "piece_id": str(piece["id"]),
            "buyer_name": "Rhea",
            "buyer_contact": "+919811112233",
        },
    )
    assert chk.status_code == 201

    # 1. Invalid checkout verify signature -> 400, no order created
    bad_verify = api_harness.client.post(
        "/api/v1/public/checkout/verify",
        json={
            "razorpay_order_id": "order_VerifyFirst",
            "razorpay_payment_id": "pay_Bad1",
            "razorpay_signature": "0" * 64,
        },
    )
    assert bad_verify.status_code == 400
    assert len(api_harness.db.orders) == 0

    # 2. Invalid webhook signature -> 400, no order created
    webhook_body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_Rzp1",
                        "order_id": "order_VerifyFirst",
                        "amount": 280000,
                        "currency": "INR",
                        "status": "captured",
                    }
                }
            },
        }
    ).encode("utf-8")
    bad_wh = api_harness.client.post(
        "/webhooks/razorpay",
        content=webhook_body,
        headers={"X-Razorpay-Signature": "bad_sig"},
    )
    assert bad_wh.status_code == 400
    assert len(api_harness.db.orders) == 0

    # 3. Tampered amount in signed webhook -> 409, no order created
    tampered_amount_body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_Rzp1",
                        "order_id": "order_VerifyFirst",
                        "amount": 100,
                        "currency": "INR",
                        "status": "captured",
                    }
                }
            },
        }
    ).encode("utf-8")
    tampered_wh = api_harness.client.post(
        "/webhooks/razorpay",
        content=tampered_amount_body,
        headers={
            "X-Razorpay-Signature": _sign_webhook(
                tampered_amount_body, api_harness.settings.razorpay_webhook_secret
            )
        },
    )
    assert tampered_wh.status_code == 409
    assert len(api_harness.db.orders) == 0

    # 4. Tampered currency in signed webhook -> 409, no order created
    tampered_curr_body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_Rzp1",
                        "order_id": "order_VerifyFirst",
                        "amount": 280000,
                        "currency": "USD",
                        "status": "captured",
                    }
                }
            },
        }
    ).encode("utf-8")
    assert (
        api_harness.client.post(
            "/webhooks/razorpay",
            content=tampered_curr_body,
            headers={
                "X-Razorpay-Signature": _sign_webhook(
                    tampered_curr_body, api_harness.settings.razorpay_webhook_secret
                )
            },
        ).status_code
        == 409
    )
    assert len(api_harness.db.orders) == 0

    # 5. Unrelated webhook event -> ignored, no order created
    ignored_body = json.dumps(
        {
            "event": "payment.authorized",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_Rzp1",
                        "order_id": "order_VerifyFirst",
                        "amount": 280000,
                        "currency": "INR",
                        "status": "authorized",
                    }
                }
            },
        }
    ).encode("utf-8")
    ignored_wh = api_harness.client.post(
        "/webhooks/razorpay",
        content=ignored_body,
        headers={
            "X-Razorpay-Signature": _sign_webhook(
                ignored_body, api_harness.settings.razorpay_webhook_secret
            )
        },
    )
    assert ignored_wh.status_code == 200
    assert ignored_wh.json()["ignored"] is True
    assert len(api_harness.db.orders) == 0

    # 6. Valid /verify creates exactly 1 PENDING order and no proposal the maker has not heard
    sig = _sign_checkout(
        "order_VerifyFirst", "pay_Rzp1", api_harness.settings.razorpay_key_secret
    )
    verified = api_harness.client.post(
        "/api/v1/public/checkout/verify",
        json={
            "razorpay_order_id": "order_VerifyFirst",
            "razorpay_payment_id": "pay_Rzp1",
            "razorpay_signature": sig,
        },
    )
    assert verified.status_code == 200
    v_data = verified.json()
    assert v_data["verified"] is True
    assert v_data["status"] == "PENDING"
    assert v_data["amount_inr"] == "2800"
    order_id = UUID(v_data["order_id"])
    assert len(api_harness.db.orders) == 1
    assert len(api_harness.db.proposals) == 0

    asked = api_harness.client.post(
        f"/api/v1/orders/{order_id}/request-acceptance",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert asked.status_code == 200
    prop_id = UUID(asked.json()["id"])
    assert len(api_harness.db.proposals) == 1

    prop = api_harness.db.proposals[prop_id]
    assert prop["kind"] == "order_accept"
    assert prop["payload"] == {
        "order_id": str(order_id),
        "piece_id": str(piece["id"]),
        "amount_inr": "2800",
    }
    assert prop["payload_hash"] == payload_hash(prop["payload"])
    assert prop["spoken_summary"] == build_order_accept_spoken_summary(
        "mr-IN", amount_inr="2800", piece_title="Paithani Dupatta"
    )
    assert "2800" in prop["spoken_summary"]

    # 7. Double confirm (/verify again) + webhook replay -> idempotent, still 1 order & 1 proposal
    verified_again = api_harness.client.post(
        "/api/v1/public/checkout/verify",
        json={
            "razorpay_order_id": "order_VerifyFirst",
            "razorpay_payment_id": "pay_Rzp1",
            "razorpay_signature": sig,
        },
    )
    assert verified_again.status_code == 200
    assert verified_again.json()["order_id"] == str(order_id)

    wh_ok = api_harness.client.post(
        "/webhooks/razorpay",
        content=webhook_body,
        headers={
            "X-Razorpay-Signature": _sign_webhook(
                webhook_body, api_harness.settings.razorpay_webhook_secret
            )
        },
    )
    assert wh_ok.status_code == 200
    assert wh_ok.json()["order_id"] == str(order_id)
    assert len(api_harness.db.orders) == 1
    assert len(api_harness.db.proposals) == 1

    # 8. Subsequent checkout on a piece that already has a paid order -> 409
    second_checkout = api_harness.client.post(
        "/api/v1/public/checkout",
        json={
            "piece_id": str(piece["id"]),
            "buyer_name": "Late Buyer",
            "buyer_contact": "+919800000001",
        },
    )
    assert second_checkout.status_code == 409

    # 9. Cross-artisan isolation on request-acceptance and advance
    headers_b = {"Authorization": f"Bearer {token_b}"}
    assert (
        api_harness.client.post(
            f"/api/v1/orders/{order_id}/request-acceptance", headers=headers_b
        ).status_code
        == 404
    )

    # 10. Advance without HAAN -> 409, order stays PENDING
    headers_a = {"Authorization": f"Bearer {token_a}"}
    assert (
        api_harness.client.post(
            f"/api/v1/orders/{order_id}/advance",
            headers=headers_a,
            json={"to": "ACCEPTED"},
        ).status_code
        == 409
    )
    assert api_harness.db.orders[order_id]["status"] == "PENDING"
    assert api_harness.db.pieces[piece["id"]]["stage"] == "PUBLISHED"


def test_webhook_first_then_verify_and_pending_proposal_conflict_recovery(
    api_harness: ApiHarness,
) -> None:
    _configure_razorpay(api_harness, razorpay_order_id="order_WebhookFirst")
    artisan, token = seed_artisan_with_session(
        api_harness.db, phone="+919800003005", locale="ta-IN"
    )
    headers = {"Authorization": f"Bearer {token}"}
    piece = _seed_published_piece(
        api_harness, artisan["id"], title="Kanchipuram Stole", price_inr=Decimal("4500.00")
    )

    # Seed an existing pending price proposal that must survive the payment untouched
    existing_prop_id = uuid4()
    other_payload = {"piece_id": str(piece["id"]), "price_inr": "4500"}
    api_harness.db.proposals[existing_prop_id] = {
        "id": existing_prop_id,
        "artisan_id": artisan["id"],
        "piece_id": piece["id"],
        "inquiry_id": None,
        "kind": "price",
        "payload": other_payload,
        "payload_hash": payload_hash(other_payload),
        "spoken_summary": "Price 4500",
        "status": "pending",
        "created_at": datetime.now(UTC),
        "decided_at": None,
    }

    chk = api_harness.client.post(
        "/api/v1/public/checkout",
        json={
            "piece_id": str(piece["id"]),
            "buyer_name": "Kavya",
            "buyer_contact": "kavya@example.com",
        },
    )
    assert chk.status_code == 201

    wh_body = json.dumps(
        {
            "event": "order.paid",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_WhFirst1",
                        "order_id": "order_WebhookFirst",
                        "amount": 450000,
                        "currency": "INR",
                        "status": "captured",
                    }
                },
                "order": {
                    "entity": {
                        "id": "order_WebhookFirst",
                        "amount": 450000,
                        "currency": "INR",
                        "status": "paid",
                    }
                },
            },
        }
    ).encode("utf-8")
    wh_res = api_harness.client.post(
        "/webhooks/razorpay",
        content=wh_body,
        headers={
            "X-Razorpay-Signature": _sign_webhook(
                wh_body, api_harness.settings.razorpay_webhook_secret
            )
        },
    )
    assert wh_res.status_code == 200
    order_id = UUID(wh_res.json()["order_id"])
    assert len(api_harness.db.proposals) == 1
    assert api_harness.db.orders[order_id]["status"] == "PENDING"
    # Existing pending proposal remained intact
    assert api_harness.db.proposals[existing_prop_id]["status"] == "pending"

    # Calling /verify after webhook is idempotent and returns same order_id
    sig = _sign_checkout(
        "order_WebhookFirst", "pay_WhFirst1", api_harness.settings.razorpay_key_secret
    )
    ver_res = api_harness.client.post(
        "/api/v1/public/checkout/verify",
        json={
            "razorpay_order_id": "order_WebhookFirst",
            "razorpay_payment_id": "pay_WhFirst1",
            "razorpay_signature": sig,
        },
    )
    assert ver_res.status_code == 200
    assert ver_res.json()["order_id"] == str(order_id)
    assert len(api_harness.db.orders) == 1

    # Requesting acceptance while another proposal is pending -> 409 proposal_pending
    req_conflict = api_harness.client.post(
        f"/api/v1/orders/{order_id}/request-acceptance",
        headers=headers,
    )
    assert req_conflict.status_code == 409
    assert req_conflict.json()["error"]["code"] == "proposal_pending"

    # Reject the old proposal via /turn NA so artisan is free to accept the order
    na_old = api_harness.client.post(
        "/api/v1/turn",
        headers=headers,
        json={"channel": "button", "proposal_id": str(existing_prop_id), "decision": "NA"},
    )
    assert na_old.status_code == 200

    # Now request-acceptance creates the pending order_accept proposal
    req_ok = api_harness.client.post(
        f"/api/v1/orders/{order_id}/request-acceptance",
        headers=headers,
    )
    assert req_ok.status_code == 200
    prop_data = req_ok.json()
    assert prop_data["kind"] == "order_accept"
    assert prop_data["payload"]["order_id"] == str(order_id)
    assert "4500" in prop_data["spoken_summary"]

    # Calling request-acceptance again returns the same pending proposal
    req_again = api_harness.client.post(
        f"/api/v1/orders/{order_id}/request-acceptance",
        headers=headers,
    )
    assert req_again.status_code == 200
    assert req_again.json()["id"] == prop_data["id"]

    # 1. Saying NA leaves order PENDING and piece PUBLISHED
    na_turn = api_harness.client.post(
        "/api/v1/turn",
        headers=headers,
        json={"text": "vendam"},
    )
    assert na_turn.status_code == 200
    assert api_harness.db.orders[order_id]["status"] == "PENDING"
    assert api_harness.db.pieces[piece["id"]]["stage"] == "PUBLISHED"

    # 2. Request acceptance again, tamper payload hash -> HAAN is refused
    req_tamper = api_harness.client.post(
        f"/api/v1/orders/{order_id}/request-acceptance",
        headers=headers,
    )
    assert req_tamper.status_code == 200
    tampered_id = UUID(req_tamper.json()["id"])
    api_harness.db.proposals[tampered_id]["payload"]["amount_inr"] = "1"
    tamper_turn = api_harness.client.post(
        "/api/v1/turn",
        headers=headers,
        json={"channel": "button", "proposal_id": str(tampered_id), "decision": "HAAN"},
    )
    assert tamper_turn.status_code == 200
    assert api_harness.db.proposals[tampered_id]["status"] == "rejected"
    assert api_harness.db.orders[order_id]["status"] == "PENDING"
    assert api_harness.db.pieces[piece["id"]]["stage"] == "PUBLISHED"

    # 3. Request acceptance again, approve with HAAN -> order ACCEPTED and piece SOLD
    req_final = api_harness.client.post(
        f"/api/v1/orders/{order_id}/request-acceptance",
        headers=headers,
    )
    assert req_final.status_code == 200
    final_prop_id = UUID(req_final.json()["id"])

    haan_turn = api_harness.client.post(
        "/api/v1/turn",
        headers=headers,
        json={"channel": "button", "proposal_id": str(final_prop_id), "decision": "HAAN"},
    )
    assert haan_turn.status_code == 200
    turn_json = haan_turn.json()
    assert turn_json["proposal"] is None
    assert turn_json["piece"]["stage"] == "SOLD"
    assert api_harness.db.proposals[final_prop_id]["status"] == "approved"
    assert api_harness.db.orders[order_id]["status"] == "ACCEPTED"
    assert api_harness.db.pieces[piece["id"]]["stage"] == "SOLD"


@pytest.mark.asyncio
async def test_order_accept_executor_refuses_missing_haan_or_hash_mismatch(
    api_harness: ApiHarness,
) -> None:
    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919800003006")
    piece = _seed_published_piece(api_harness, artisan["id"], price_inr=Decimal("1800.00"))
    order_id = uuid4()
    api_harness.db.orders[order_id] = {
        "id": order_id,
        "piece_id": piece["id"],
        "artisan_id": artisan["id"],
        "buyer": "Buyer",
        "amount_inr": Decimal("1800.00"),
        "channel": "storefront",
        "status": "PENDING",
        "created_at": datetime.now(UTC),
        "updated_at": datetime.now(UTC),
    }

    payload = {
        "order_id": str(order_id),
        "piece_id": str(piece["id"]),
        "amount_inr": "1800",
    }
    prop_id = uuid4()
    prop = {
        "id": prop_id,
        "artisan_id": artisan["id"],
        "piece_id": piece["id"],
        "kind": "order_accept",
        "payload": payload,
        "payload_hash": payload_hash(payload),
        "status": "approved",
    }
    api_harness.db.proposals[prop_id] = prop
    ctx = Ctx(conn=api_harness.conn, artisan=artisan, piece=piece, llm=None, locale="en-IN")
    executor = OrderAcceptExecutor()

    # No approval row -> refused
    with pytest.raises(PermissionError):
        await executor.execute_proposal(ctx, prop)

    # Approval with wrong hash -> refused
    api_harness.db.approvals.append(
        {
            "id": uuid4(),
            "artisan_id": artisan["id"],
            "proposal_id": prop_id,
            "payload_hash": "0" * 64,
            "decision": "HAAN",
            "channel": "button",
            "created_at": datetime.now(UTC),
        }
    )
    with pytest.raises(PermissionError):
        await executor.execute_proposal(ctx, prop)
    assert api_harness.db.orders[order_id]["status"] == "PENDING"
    assert api_harness.db.pieces[piece["id"]]["stage"] == "PUBLISHED"


def test_decline_paid_order_triggers_razorpay_refund_and_marks_refunded(
    api_harness: ApiHarness,
) -> None:
    artisan, token = seed_artisan_with_session(api_harness.db, phone="+919800003007")
    piece = _seed_published_piece(api_harness, artisan["id"], price_inr=Decimal("2500.00"))
    captured: list[dict[str, Any]] = []
    _configure_razorpay(api_harness, captured_requests=captured)

    checkout_resp = api_harness.client.post(
        "/api/v1/public/checkout",
        json={
            "piece_id": str(piece["id"]),
            "buyer_name": "Ananya",
            "buyer_contact": "+919811112222",
        },
    )
    assert checkout_resp.status_code == 201
    rzp_order_id = checkout_resp.json()["razorpay_order_id"]
    rzp_payment_id = "pay_DeclineTest001"
    sig = _sign_checkout(rzp_order_id, rzp_payment_id, api_harness.settings.razorpay_key_secret)

    verify_resp = api_harness.client.post(
        "/api/v1/public/checkout/verify",
        json={
            "razorpay_order_id": rzp_order_id,
            "razorpay_payment_id": rzp_payment_id,
            "razorpay_signature": sig,
        },
    )
    assert verify_resp.status_code == 200
    order_id = verify_resp.json()["order_id"]

    decline_resp = api_harness.client.post(
        f"/api/v1/orders/{order_id}/decline",
        headers={"Authorization": f"Bearer {token}", "Idempotency-Key": "decline-1"},
        json={"reason": "Loom yarn out of stock"},
    )
    assert decline_resp.status_code == 200
    body = decline_resp.json()
    assert body["status"] == "DECLINED"
    assert body["razorpay_refund_id"] is not None
    assert body["decline_reason"] == "Loom yarn out of stock"

    # Refund was called on Razorpay with exact paise amount
    refund_suffix = f"/v1/payments/{rzp_payment_id}/refund"
    refund_calls = [req for req in captured if req["url"].endswith(refund_suffix)]
    assert len(refund_calls) == 1
    assert refund_calls[0]["body"]["amount"] == 250000

    # Linked checkout_orders row is marked REFUNDED
    checkout_row = next(iter(api_harness.db.checkout_orders.values()))
    assert checkout_row["status"] == "REFUNDED"

    # Idempotent replay returns same response without issuing a second refund
    replay_resp = api_harness.client.post(
        f"/api/v1/orders/{order_id}/decline",
        headers={"Authorization": f"Bearer {token}", "Idempotency-Key": "decline-1"},
        json={"reason": "Loom yarn out of stock"},
    )
    assert replay_resp.status_code == 200
    assert replay_resp.json() == body
    assert len([req for req in captured if "/refund" in req["url"]]) == 1

    # Cannot decline again once DECLINED
    second_decline = api_harness.client.post(
        f"/api/v1/orders/{order_id}/decline",
        headers={"Authorization": f"Bearer {token}"},
        json={"reason": "Duplicate"},
    )
    assert second_decline.status_code == 409
