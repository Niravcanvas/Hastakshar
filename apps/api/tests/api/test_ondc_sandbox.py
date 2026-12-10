from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from tests.api.conftest import ApiHarness
from tests.fakes import seed_artisan_with_session


def _seed_ondc_piece(
    harness: ApiHarness,
    *,
    artisan_id: UUID,
    stage: str = "PUBLISHED",
    title: str = "Paithani Silk Dupatta",
    price_inr: Decimal = Decimal("2600"),
    cost_floor_inr: Decimal = Decimal("1900"),
    claims: list[dict[str, object]] | None = None,
    photos: list[dict[str, object]] | None = None,
    is_fixture: bool = False,
) -> UUID:
    pid = uuid4()
    now = datetime.now(UTC)
    harness.db.pieces[pid] = {
        "id": pid,
        "artisan_id": artisan_id,
        "stage": stage,
        "title": title,
        "attributes": {"listing_en": "Handwoven silk dupatta."},
        "claims": (
            claims
            if claims is not None
            else [{"attribute": "weave", "value": "paithani", "evidence": ["photo:p1"]}]
        ),
        "truth_lock_passed": True,
        "photos": (
            photos
            if photos is not None
            else [{"key": f"artisans/{artisan_id}/pieces/{pid}/p1.jpg", "sha256": "a" * 64}]
        ),
        "story_native": "हाताने विणलेला दुपट्टा.",
        "story_en": "Handwoven silk dupatta.",
        "craft_terms": ["paithani", "zari"],
        "cost_inputs": {},
        "cost_floor_inr": cost_floor_inr,
        "market_band": None,
        "price_inr": price_inr,
        "is_fixture": is_fixture,
        "created_at": now,
        "updated_at": now,
    }
    return pid


def _ctx(action: str, *, domain: str = "ONDC:RET16") -> dict[str, object]:
    return {
        "domain": domain,
        "action": action,
        "version": "1.2.0",
        "bap_id": "test-bap.local",
        "bap_uri": "https://test-bap.local/beckn",
        "transaction_id": "txn-test-1",
        "message_id": f"msg-{action}-1",
    }


def test_ondc_sandbox_disabled_by_default_returns_404(api_harness: ApiHarness) -> None:
    assert api_harness.settings.ondc_sandbox_enabled is False
    pid = uuid4()

    for path, payload in (
        ("/api/v1/ondc/search", {"context": _ctx("search"), "message": {"intent": {}}}),
        (
            "/api/v1/ondc/select",
            {"context": _ctx("select"), "message": {"order": {"items": [{"id": str(pid)}]}}},
        ),
        (
            "/api/v1/ondc/init",
            {"context": _ctx("init"), "message": {"order": {"items": [{"id": str(pid)}]}}},
        ),
        (
            "/api/v1/ondc/confirm",
            {"context": _ctx("confirm"), "message": {"order": {"items": [{"id": str(pid)}]}}},
        ),
    ):
        resp = api_harness.client.post(path, json=payload)
        assert resp.status_code == 404
        assert resp.json()["error"]["code"] == "not_found"


def test_ondc_search_filters_published_guardrails_fixtures_and_no_phone(
    api_harness: ApiHarness,
) -> None:
    api_harness.settings.ondc_sandbox_enabled = True
    artisan, _ = seed_artisan_with_session(
        api_harness.db,
        phone="+919811112222",
        craft="Paithani",
        cluster="Yeola",
    )
    aid = artisan["id"]
    pub_id = _seed_ondc_piece(
        api_harness, artisan_id=aid, stage="PUBLISHED", title="Yeola Paithani"
    )
    _seed_ondc_piece(api_harness, artisan_id=aid, stage="DRAFT", title="Draft Piece")
    _seed_ondc_piece(api_harness, artisan_id=aid, stage="SOLD", title="Sold Piece")
    # Published piece with unsupported claim must be excluded by build_ondc_catalog_item
    _seed_ondc_piece(
        api_harness,
        artisan_id=aid,
        stage="PUBLISHED",
        title="Unsupported Claim Piece",
        claims=[{"attribute": "weave", "value": "paithani", "evidence": []}],
    )
    fixture_id = _seed_ondc_piece(
        api_harness,
        artisan_id=aid,
        stage="PUBLISHED",
        title="Fixture Paithani",
        is_fixture=True,
    )

    resp = api_harness.client.post(
        "/api/v1/ondc/search",
        json={
            "context": _ctx("search"),
            "message": {"intent": {"category": {"id": "Paithani"}}},
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["mock"] is True
    assert body["sandbox"] is True
    assert body["network"] == "ondc-sandbox"
    assert body["context"]["domain"] == "ONDC:RET16"
    assert body["context"]["action"] == "on_search"
    assert "+919811112222" not in resp.text

    items = body["message"]["catalog"]["bpp/providers"][0]["items"]
    ids = {item["id"] for item in items}
    assert str(pub_id) in ids
    assert str(fixture_id) in ids
    assert len(ids) == 2

    # In production, fixture pieces must be hidden
    api_harness.settings.app_env = "production"
    prod_resp = api_harness.client.post(
        "/api/v1/ondc/search",
        json={"context": _ctx("search"), "message": {"intent": {}}},
    )
    assert prod_resp.status_code == 200
    prod_items = prod_resp.json()["message"]["catalog"]["bpp/providers"][0]["items"]
    assert [item["id"] for item in prod_items] == [str(pub_id)]


def test_ondc_select_and_init_quote_db_price_and_reject_bad_inputs(
    api_harness: ApiHarness,
) -> None:
    api_harness.settings.ondc_sandbox_enabled = True
    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919811113333", craft="Ikat")
    aid = artisan["id"]
    pub_id = _seed_ondc_piece(
        api_harness,
        artisan_id=aid,
        stage="PUBLISHED",
        price_inr=Decimal("3200"),
        cost_floor_inr=Decimal("2000"),
    )
    sold_id = _seed_ondc_piece(api_harness, artisan_id=aid, stage="SOLD")
    below_floor_id = _seed_ondc_piece(
        api_harness,
        artisan_id=aid,
        stage="PUBLISHED",
        price_inr=Decimal("1500"),
        cost_floor_inr=Decimal("2000"),
    )

    for action, endpoint in (("select", "/api/v1/ondc/select"), ("init", "/api/v1/ondc/init")):
        ok = api_harness.client.post(
            endpoint,
            json={
                "context": _ctx(action),
                "message": {"order": {"items": [{"id": str(pub_id), "quantity": {"count": 1}}]}},
            },
        )
        assert ok.status_code == 200
        data = ok.json()
        assert data["mock"] is True
        assert data["sandbox"] is True
        assert data["network"] == "ondc-sandbox"
        assert data["context"]["action"] == f"on_{action}"
        assert data["message"]["order"]["quote"]["price"] == {"currency": "INR", "value": "3200"}
        assert "+919811113333" not in ok.text

        # Caller-supplied price must be rejected (422)
        with_price = api_harness.client.post(
            endpoint,
            json={
                "context": _ctx(action),
                "message": {
                    "order": {
                        "items": [
                            {"id": str(pub_id), "price": {"currency": "INR", "value": "10"}}
                        ]
                    }
                },
            },
        )
        assert with_price.status_code == 422
        assert with_price.json()["error"]["code"] == "validation_error"

        # Quantity != 1 must be rejected (422)
        bad_qty = api_harness.client.post(
            endpoint,
            json={
                "context": _ctx(action),
                "message": {"order": {"items": [{"id": str(pub_id), "quantity": {"count": 2}}]}},
            },
        )
        assert bad_qty.status_code == 422

        # Unknown and SOLD pieces return 404
        for missing_id in (uuid4(), sold_id):
            missing = api_harness.client.post(
                endpoint,
                json={
                    "context": _ctx(action),
                    "message": {"order": {"items": [{"id": str(missing_id)}]}},
                },
            )
            assert missing.status_code == 404
            assert missing.json()["error"]["code"] == "not_found"

        # Below-floor piece returns 409 conflict
        low = api_harness.client.post(
            endpoint,
            json={
                "context": _ctx(action),
                "message": {"order": {"items": [{"id": str(below_floor_id)}]}},
            },
        )
        assert low.status_code == 409
        assert low.json()["error"]["code"] == "conflict"


def test_ondc_confirm_returns_sandbox_confirmation_and_writes_nothing(
    api_harness: ApiHarness,
) -> None:
    api_harness.settings.ondc_sandbox_enabled = True
    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919811114444", craft="Jamdani")
    aid = artisan["id"]
    pub_id = _seed_ondc_piece(
        api_harness,
        artisan_id=aid,
        stage="PUBLISHED",
        price_inr=Decimal("4500"),
        cost_floor_inr=Decimal("3000"),
    )
    before_updated_at = api_harness.db.pieces[pub_id]["updated_at"]

    resp = api_harness.client.post(
        "/api/v1/ondc/confirm",
        json={
            "context": _ctx("confirm"),
            "message": {
                "order": {
                    "items": [{"id": str(pub_id), "quantity": {"count": 1}}],
                    "billing": {"name": "Sandbox Buyer"},
                }
            },
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["mock"] is True
    assert body["sandbox"] is True
    assert body["network"] == "ondc-sandbox"
    assert body["context"]["action"] == "on_confirm"
    assert "no order, proposal, or approval" in body["sandbox_notice"].lower()
    order = body["message"]["order"]
    assert order["state"] == "SANDBOX_CONFIRMED_NO_WRITE"
    assert order["quote"]["price"] == {"currency": "INR", "value": "4500"}

    # Confirm MUST NOT write any orders, proposals, approvals, or modify the piece
    assert len(api_harness.db.orders) == 0
    assert len(api_harness.db.proposals) == 0
    assert len(api_harness.db.approvals) == 0
    assert api_harness.db.pieces[pub_id]["stage"] == "PUBLISHED"
    assert api_harness.db.pieces[pub_id]["updated_at"] == before_updated_at


def test_ondc_sandbox_rate_limiting(api_harness: ApiHarness) -> None:
    api_harness.settings.ondc_sandbox_enabled = True
    payload = {"context": _ctx("search"), "message": {"intent": {}}}

    for _ in range(30):
        ok = api_harness.client.post("/api/v1/ondc/search", json=payload)
        assert ok.status_code == 200

    limited = api_harness.client.post("/api/v1/ondc/search", json=payload)
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
    assert "Retry-After" in limited.headers
