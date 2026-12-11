from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from app.domain.approval import payload_hash
from tests.api.conftest import ApiHarness
from tests.fakes import seed_artisan_with_session


def _seed_piece(
    harness: ApiHarness,
    artisan_id: UUID,
    *,
    stage: str = "PUBLISHED",
    title: str = "Sambalpuri Ikat Sari",
    cost_floor_inr: Decimal | None = Decimal("2000.00"),
    price_inr: Decimal | None = Decimal("2800.00"),
    created_at: datetime | None = None,
) -> dict[str, Any]:
    now = created_at or datetime.now(UTC)
    piece_id = uuid4()
    row = {
        "id": piece_id,
        "artisan_id": artisan_id,
        "stage": stage,
        "title": title,
        "attributes": {},
        "claims": [],
        "truth_lock_passed": stage in {"APPROVED", "PUBLISHED", "SOLD"},
        "photos": [],
        "story_native": None,
        "story_en": None,
        "craft_terms": [],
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


def _seed_order(
    harness: ApiHarness,
    artisan_id: UUID,
    piece_id: UUID,
    *,
    buyer: str = "Asha Textiles",
    amount_inr: Decimal = Decimal("2800.00"),
    channel: str = "storefront",
    status: str = "PENDING",
    created_at: datetime | None = None,
) -> dict[str, Any]:
    now = created_at or datetime.now(UTC)
    order_id = uuid4()
    row = {
        "id": order_id,
        "piece_id": piece_id,
        "artisan_id": artisan_id,
        "buyer": buyer,
        "amount_inr": amount_inr,
        "channel": channel,
        "status": status,
        "created_at": now,
        "updated_at": now,
    }
    harness.db.orders[order_id] = row
    return row


def _seed_order_accept_proposal(
    harness: ApiHarness,
    artisan_id: UUID,
    piece_id: UUID,
    order_id: UUID,
    *,
    status: str = "approved",
    add_haan: bool = True,
    approval_hash: str | None = None,
    payload_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    now = datetime.now(UTC)
    prop_id = uuid4()
    payload = payload_override if payload_override is not None else {"order_id": str(order_id)}
    p_hash = payload_hash(payload)
    prop = {
        "id": prop_id,
        "artisan_id": artisan_id,
        "piece_id": piece_id,
        "inquiry_id": None,
        "kind": "order_accept",
        "payload": payload,
        "payload_hash": p_hash,
        "spoken_summary": "Accept order for 2800 rupees, haan?",
        "status": status,
        "created_at": now - timedelta(seconds=10),
        "decided_at": now if status != "pending" else None,
    }
    harness.db.proposals[prop_id] = prop
    if add_haan:
        harness.db.approvals.append(
            {
                "id": uuid4(),
                "artisan_id": artisan_id,
                "proposal_id": prop_id,
                "payload_hash": approval_hash if approval_hash is not None else p_hash,
                "decision": "HAAN",
                "utterance_native": "haan",
                "audio_key": None,
                "channel": "button",
                "created_at": now - timedelta(seconds=5),
            }
        )
    return prop


def test_public_inquiry_validation_published_only_scoping_and_rate_limit(
    api_harness: ApiHarness,
) -> None:
    artisan_a, token_a = seed_artisan_with_session(api_harness.db, phone="+919800001001")
    artisan_b, token_b = seed_artisan_with_session(api_harness.db, phone="+919800001002")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    draft_piece = _seed_piece(api_harness, artisan_a["id"], stage="DRAFT", title="Draft Piece")
    pub_piece = _seed_piece(api_harness, artisan_a["id"], stage="PUBLISHED", title="Live Ikat")

    # Nonexistent and unpublished pieces return 404
    assert (
        api_harness.client.post(
            "/api/v1/public/inquiries",
            json={
                "piece_id": str(uuid4()),
                "buyer_name": "Kavita",
                "buyer_contact": "+919811112222",
                "qty": 5,
                "offered_unit_price_inr": "2400",
                "requested_days": 20,
            },
        ).status_code
        == 404
    )
    assert (
        api_harness.client.post(
            "/api/v1/public/inquiries",
            json={
                "piece_id": str(draft_piece["id"]),
                "buyer_name": "Kavita",
                "buyer_contact": "+919811112222",
                "qty": 5,
                "offered_unit_price_inr": "2400",
                "requested_days": 20,
            },
        ).status_code
        == 404
    )

    # Rejects artisan_id in body, float price, bool qty, or blank strings
    for bad_payload in (
        {
            "piece_id": str(pub_piece["id"]),
            "artisan_id": str(artisan_b["id"]),
            "buyer_name": "Kavita",
            "buyer_contact": "+919811112222",
            "qty": 5,
            "offered_unit_price_inr": "2400",
            "requested_days": 20,
        },
        {
            "piece_id": str(pub_piece["id"]),
            "buyer_name": "Kavita",
            "buyer_contact": "+919811112222",
            "qty": 5,
            "offered_unit_price_inr": 2400.5,
            "requested_days": 20,
        },
        {
            "piece_id": str(pub_piece["id"]),
            "buyer_name": "Kavita",
            "buyer_contact": "+919811112222",
            "qty": True,
            "offered_unit_price_inr": "2400",
            "requested_days": 20,
        },
        {
            "piece_id": str(pub_piece["id"]),
            "buyer_name": "   ",
            "buyer_contact": "+919811112222",
            "qty": 5,
            "offered_unit_price_inr": "2400",
            "requested_days": 20,
        },
    ):
        bad = api_harness.client.post("/api/v1/public/inquiries", json=bad_payload)
        assert bad.status_code == 422
        assert bad.json()["error"]["code"] == "validation_error"

    # Valid public inquiry succeeds with 201 and derives artisan_id from the piece
    valid_body = {
        "piece_id": str(pub_piece["id"]),
        "buyer_name": "Kavita Boutique",
        "buyer_contact": "+919811112222",
        "qty": 6,
        "offered_unit_price_inr": "2350",
        "requested_days": 20,
    }
    created = api_harness.client.post(
        "/api/v1/public/inquiries",
        headers={"Idempotency-Key": "inq-idem-1"},
        json=valid_body,
    )
    assert created.status_code == 201
    created_json = created.json()
    inquiry_id = created_json["id"]
    assert created_json["piece_id"] == str(pub_piece["id"])
    assert created_json["status"] == "PENDING"
    assert api_harness.db.inquiries[UUID(inquiry_id)]["artisan_id"] == artisan_a["id"]
    assert api_harness.db.inquiries[UUID(inquiry_id)]["counter_offer"] is None

    # Same Idempotency-Key returns the same response without duplicating row
    replay = api_harness.client.post(
        "/api/v1/public/inquiries",
        headers={"Idempotency-Key": "inq-idem-1"},
        json=valid_body,
    )
    assert replay.status_code == 201
    assert replay.json() == created_json
    assert len(api_harness.db.inquiries) == 1

    # Reusing Idempotency-Key with different payload -> 409 conflict
    conflict = api_harness.client.post(
        "/api/v1/public/inquiries",
        headers={"Idempotency-Key": "inq-idem-1"},
        json={**valid_body, "qty": 7},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "conflict"

    # Artisan A sees the inquiry and computed capacity_audit; Artisan B gets 404 and empty list
    list_a = api_harness.client.get("/api/v1/inquiries", headers=headers_a)
    assert list_a.status_code == 200
    items_a = list_a.json()["items"]
    assert len(items_a) == 1
    assert items_a[0]["id"] == inquiry_id
    assert items_a[0]["offered_price_inr"] == "2350"
    assert items_a[0]["capacity_audit"]["bulk_floor_inr"] == "2300"
    assert items_a[0]["counter_offer"] is None

    detail_a = api_harness.client.get(f"/api/v1/inquiries/{inquiry_id}", headers=headers_a)
    assert detail_a.status_code == 200
    assert detail_a.json()["buyer"] == "Kavita Boutique (+919811112222)"

    assert (
        api_harness.client.get(
            f"/api/v1/inquiries/{inquiry_id}", headers=headers_b
        ).status_code
        == 404
    )
    assert api_harness.client.get("/api/v1/inquiries", headers=headers_b).json()["items"] == []


def test_public_inquiry_rate_limit_by_ip(api_harness: ApiHarness) -> None:
    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919800001009")
    pub_piece = _seed_piece(api_harness, artisan["id"], stage="PUBLISHED", title="Rate Test Piece")
    valid_body = {
        "piece_id": str(pub_piece["id"]),
        "buyer_name": "Kavita Boutique",
        "buyer_contact": "+919811112222",
        "qty": 6,
        "offered_unit_price_inr": "2350",
        "requested_days": 20,
    }

    for _ in range(5):
        resp = api_harness.client.post("/api/v1/public/inquiries", json=valid_body)
        assert resp.status_code == 201

    blocked = api_harness.client.post("/api/v1/public/inquiries", json=valid_body)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert "Retry-After" in blocked.headers


def test_inquiries_pagination_and_auth(api_harness: ApiHarness) -> None:
    assert api_harness.client.get("/api/v1/inquiries").status_code == 401
    assert api_harness.client.get(f"/api/v1/inquiries/{uuid4()}").status_code == 401

    artisan, token = seed_artisan_with_session(api_harness.db, phone="+919800001010")
    headers = {"Authorization": f"Bearer {token}"}
    piece = _seed_piece(api_harness, artisan["id"], stage="PUBLISHED")
    base_ts = datetime.now(UTC)

    for idx in range(3):
        iid = uuid4()
        api_harness.db.inquiries[iid] = {
            "id": iid,
            "piece_id": piece["id"],
            "artisan_id": artisan["id"],
            "buyer": f"Buyer {idx}",
            "qty": 5 + idx,
            "offered_price_inr": Decimal("2500"),
            "requested_days": 15,
            "capacity_audit": {},
            "counter_offer": None,
            "status": "PENDING",
            "created_at": base_ts + timedelta(seconds=idx),
            "updated_at": base_ts + timedelta(seconds=idx),
        }

    page1 = api_harness.client.get("/api/v1/inquiries?limit=2", headers=headers)
    assert page1.status_code == 200
    body1 = page1.json()
    assert [item["buyer"] for item in body1["items"]] == ["Buyer 2", "Buyer 1"]
    assert body1["next_cursor"] is not None

    page2 = api_harness.client.get(
        f"/api/v1/inquiries?limit=2&cursor={body1['next_cursor']}",
        headers=headers,
    )
    assert page2.status_code == 200
    assert [item["buyer"] for item in page2.json()["items"]] == ["Buyer 0"]
    assert page2.json()["next_cursor"] is None


def test_orders_list_isolation_acceptance_gate_and_forward_only(api_harness: ApiHarness) -> None:
    assert api_harness.client.get("/api/v1/orders").status_code == 401
    assert (
        api_harness.client.post(
            f"/api/v1/orders/{uuid4()}/advance",
            json={"to": "ACCEPTED"},
        ).status_code
        == 401
    )

    artisan_a, token_a = seed_artisan_with_session(api_harness.db, phone="+919800002001")
    _, token_b = seed_artisan_with_session(api_harness.db, phone="+919800002002")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    piece_a = _seed_piece(
        api_harness,
        artisan_a["id"],
        stage="PUBLISHED",
        title="Paithani Silk Stole",
    )
    now = datetime.now(UTC)
    order_a = _seed_order(
        api_harness,
        artisan_a["id"],
        piece_a["id"],
        buyer="Meenakshi",
        amount_inr=Decimal("3200.00"),
        created_at=now,
    )
    order_other = _seed_order(
        api_harness,
        artisan_a["id"],
        piece_a["id"],
        buyer="Earlier Buyer",
        amount_inr=Decimal("3100.00"),
        created_at=now - timedelta(seconds=10),
    )

    # Artisan A sees both orders with piece_title and pagination; Artisan B sees empty and 404
    page1 = api_harness.client.get("/api/v1/orders?limit=1", headers=headers_a)
    assert page1.status_code == 200
    assert page1.json()["items"][0]["id"] == str(order_a["id"])
    assert page1.json()["items"][0]["piece_title"] == "Paithani Silk Stole"
    assert page1.json()["items"][0]["amount_inr"] == "3200"
    assert page1.json()["next_cursor"] is not None

    page2 = api_harness.client.get(
        f"/api/v1/orders?limit=1&cursor={page1.json()['next_cursor']}",
        headers=headers_a,
    )
    assert page2.status_code == 200
    assert page2.json()["items"][0]["id"] == str(order_other["id"])
    assert page2.json()["next_cursor"] is None

    assert api_harness.client.get("/api/v1/orders", headers=headers_b).json()["items"] == []
    cross_adv = api_harness.client.post(
        f"/api/v1/orders/{order_a['id']}/advance",
        headers=headers_b,
        json={"to": "ACCEPTED"},
    )
    assert cross_adv.status_code == 404
    assert cross_adv.json()["error"]["code"] == "not_found"

    # 1. Acceptance without any proposal -> 409, order remains PENDING
    no_prop = api_harness.client.post(
        f"/api/v1/orders/{order_a['id']}/advance",
        headers=headers_a,
        json={"to": "ACCEPTED"},
    )
    assert no_prop.status_code == 409
    assert no_prop.json()["error"]["code"] == "conflict"
    assert api_harness.db.orders[order_a["id"]]["status"] == "PENDING"

    # 2. Skipping PENDING -> DISPATCHED -> 409
    skip_step = api_harness.client.post(
        f"/api/v1/orders/{order_a['id']}/advance",
        headers=headers_a,
        json={"to": "DISPATCHED"},
    )
    assert skip_step.status_code == 409

    # 3. Pending (not yet approved) order_accept proposal -> 409
    pending_prop = _seed_order_accept_proposal(
        api_harness,
        artisan_a["id"],
        piece_a["id"],
        order_a["id"],
        status="pending",
        add_haan=False,
    )
    assert (
        api_harness.client.post(
            f"/api/v1/orders/{order_a['id']}/advance",
            headers=headers_a,
            json={"to": "ACCEPTED"},
        ).status_code
        == 409
    )
    api_harness.db.proposals.pop(pending_prop["id"])

    # 4. Approved order_accept proposal naming a DIFFERENT order -> 409
    wrong_order_prop = _seed_order_accept_proposal(
        api_harness,
        artisan_a["id"],
        piece_a["id"],
        order_other["id"],
        status="approved",
        add_haan=True,
    )
    assert (
        api_harness.client.post(
            f"/api/v1/orders/{order_a['id']}/advance",
            headers=headers_a,
            json={"to": "ACCEPTED"},
        ).status_code
        == 409
    )
    api_harness.db.proposals.pop(wrong_order_prop["id"])
    api_harness.db.approvals.clear()

    # 5. Approved order_accept proposal with mismatched HAAN approval hash -> 409
    bad_hash_prop = _seed_order_accept_proposal(
        api_harness,
        artisan_a["id"],
        piece_a["id"],
        order_a["id"],
        status="approved",
        add_haan=True,
        approval_hash="0" * 64,
    )
    assert (
        api_harness.client.post(
            f"/api/v1/orders/{order_a['id']}/advance",
            headers=headers_a,
            json={"to": "ACCEPTED"},
        ).status_code
        == 409
    )
    api_harness.db.proposals.pop(bad_hash_prop["id"])
    api_harness.db.approvals.clear()

    # 6. Approved order_accept proposal WITH matching HAAN approval naming order_a -> 200 ACCEPTED
    _seed_order_accept_proposal(
        api_harness,
        artisan_a["id"],
        piece_a["id"],
        order_a["id"],
        status="approved",
        add_haan=True,
    )
    accepted = api_harness.client.post(
        f"/api/v1/orders/{order_a['id']}/advance",
        headers={**headers_a, "Idempotency-Key": "adv-accept-1"},
        json={"to": "ACCEPTED"},
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "ACCEPTED"

    # Idempotency replay returns 200 ACCEPTED; reusing key with different target -> 409
    accepted_replay = api_harness.client.post(
        f"/api/v1/orders/{order_a['id']}/advance",
        headers={**headers_a, "Idempotency-Key": "adv-accept-1"},
        json={"to": "ACCEPTED"},
    )
    assert accepted_replay.status_code == 200
    assert accepted_replay.json() == accepted.json()

    mismatch_idem = api_harness.client.post(
        f"/api/v1/orders/{order_a['id']}/advance",
        headers={**headers_a, "Idempotency-Key": "adv-accept-1"},
        json={"to": "DISPATCHED"},
    )
    assert mismatch_idem.status_code == 409

    # Backwards & skipped moves from ACCEPTED -> 409
    for bad_to in ("PENDING", "ACCEPTED", "DELIVERED"):
        bad = api_harness.client.post(
            f"/api/v1/orders/{order_a['id']}/advance",
            headers=headers_a,
            json={"to": bad_to},
        )
        assert bad.status_code == 409
        assert bad.json()["error"]["code"] == "conflict"

    # Forward ACCEPTED -> DISPATCHED -> DELIVERED
    dispatched = api_harness.client.post(
        f"/api/v1/orders/{order_a['id']}/advance",
        headers=headers_a,
        json={"to": "DISPATCHED"},
    )
    assert dispatched.status_code == 200
    assert dispatched.json()["status"] == "DISPATCHED"

    # Backwards from DISPATCHED -> ACCEPTED -> 409
    assert (
        api_harness.client.post(
            f"/api/v1/orders/{order_a['id']}/advance",
            headers=headers_a,
            json={"to": "ACCEPTED"},
        ).status_code
        == 409
    )

    delivered = api_harness.client.post(
        f"/api/v1/orders/{order_a['id']}/advance",
        headers=headers_a,
        json={"to": "DELIVERED"},
    )
    assert delivered.status_code == 200
    assert delivered.json()["status"] == "DELIVERED"

    # Backwards/repeat from DELIVERED -> 409
    for terminal_to in ("PENDING", "ACCEPTED", "DISPATCHED", "DELIVERED"):
        assert (
            api_harness.client.post(
                f"/api/v1/orders/{order_a['id']}/advance",
                headers=headers_a,
                json={"to": terminal_to},
            ).status_code
            == 409
        )



def test_public_inquiry_rate_limit_ignores_spoofed_headers_from_untrusted_peer(
    api_harness: ApiHarness,
) -> None:
    artisan, _ = seed_artisan_with_session(api_harness.db, phone="+919800001099")
    pub_piece = _seed_piece(api_harness, artisan["id"], stage="PUBLISHED", title="Spoof Test Piece")
    valid_body = {
        "piece_id": str(pub_piece["id"]),
        "buyer_name": "Kavita Boutique",
        "buyer_contact": "+919811112222",
        "qty": 6,
        "offered_unit_price_inr": "2350",
        "requested_days": 20,
    }

    for idx in range(5):
        resp = api_harness.client.post(
            "/api/v1/public/inquiries",
            json=valid_body,
            headers={
                "CF-Connecting-IP": f"203.0.113.{idx + 1}",
                "X-Forwarded-For": f"198.51.100.{idx + 1}",
            },
        )
        assert resp.status_code == 201

    blocked = api_harness.client.post(
        "/api/v1/public/inquiries",
        json=valid_body,
        headers={
            "CF-Connecting-IP": "203.0.113.200",
            "X-Forwarded-For": "198.51.100.200",
        },
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"


def test_resolve_client_ip_trusted_proxies_and_spoofing() -> None:
    from starlette.requests import Request

    from app.deps import resolve_client_ip

    def make_req(peer_host: str, headers: dict[str, str] | None = None) -> Request:
        raw_headers = [
            (k.lower().encode("latin-1"), v.encode("latin-1"))
            for k, v in (headers or {}).items()
        ]
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/public/inquiries",
            "headers": raw_headers,
            "client": (peer_host, 12345),
        }
        return Request(scope)

    # Untrusted peer (default empty TRUSTED_PROXIES): ignores all proxy headers.
    assert (
        resolve_client_ip(
            make_req(
                "198.51.100.5",
                {"CF-Connecting-IP": "203.0.113.10", "X-Forwarded-For": "203.0.113.11"},
            ),
            [],
        )
        == "198.51.100.5"
    )

    # Untrusted peer even when TRUSTED_PROXIES is non-empty: still ignores headers.
    assert (
        resolve_client_ip(
            make_req(
                "198.51.100.5",
                {"CF-Connecting-IP": "203.0.113.10", "X-Forwarded-For": "203.0.113.11"},
            ),
            ["10.0.0.0/8", "172.16.0.0/12"],
        )
        == "198.51.100.5"
    )

    # Trusted peer with CF-Connecting-IP uses CF-Connecting-IP.
    assert (
        resolve_client_ip(
            make_req(
                "10.0.0.5",
                {
                    "CF-Connecting-IP": "203.0.113.99",
                    "X-Forwarded-For": "198.51.100.1, 203.0.113.99",
                },
            ),
            ["10.0.0.0/8"],
        )
        == "203.0.113.99"
    )

    # Trusted peer with X-Forwarded-For takes right-most untrusted entry, ignoring left-most.
    assert (
        resolve_client_ip(
            make_req(
                "10.0.0.5",
                {"X-Forwarded-For": "1.2.3.4, 203.0.113.77, 10.0.0.9"},
            ),
            ["10.0.0.0/8"],
        )
        == "203.0.113.77"
    )

    # Malformed spoofed header falls back to peer IP.
    assert (
        resolve_client_ip(
            make_req("10.0.0.5", {"X-Forwarded-For": "not-an-ip"}),
            ["10.0.0.0/8"],
        )
        == "10.0.0.5"
    )


def test_inquiry_counter_offer_requires_haan_and_enforces_bulk_floor(
    api_harness: ApiHarness,
) -> None:
    artisan, token = seed_artisan_with_session(api_harness.db, phone="+919800004001")
    headers = {"Authorization": f"Bearer {token}"}
    pub_piece = _seed_piece(
        api_harness,
        artisan["id"],
        stage="PUBLISHED",
        title="Bulk Jamdani",
        cost_floor_inr=Decimal("2000.00"),
    )

    create_resp = api_harness.client.post(
        "/api/v1/public/inquiries",
        json={
            "piece_id": str(pub_piece["id"]),
            "buyer_name": "Meera Emporium",
            "buyer_contact": "+919822223333",
            "qty": 10,
            "offered_unit_price_inr": "1200",
            "requested_days": 10,
        },
    )
    assert create_resp.status_code == 201
    inquiry_id = create_resp.json()["id"]

    # Cannot send counter-offer before HAAN approval
    premature = api_harness.client.post(
        f"/api/v1/inquiries/{inquiry_id}/send-counter-offer",
        headers=headers,
    )
    assert premature.status_code == 409

    # Propose counter-offer -> raises price to bulk floor and creates pending proposal
    prop_resp = api_harness.client.post(
        f"/api/v1/inquiries/{inquiry_id}/counter-offer",
        headers=headers,
    )
    assert prop_resp.status_code == 200
    prop = prop_resp.json()
    assert prop["kind"] == "counter_offer"
    assert prop["status"] == "pending"
    assert Decimal(prop["payload"]["unit_price_inr"]) >= Decimal("1700")
    assert "price_raised_to_bulk_floor" in prop["payload"]["reasons"]

    # Record HAAN approval on the proposal
    prop_uuid = UUID(prop["id"])
    api_harness.db.proposals[prop_uuid]["status"] = "approved"
    api_harness.db.approvals.append(
        {
            "id": uuid4(),
            "artisan_id": artisan["id"],
            "proposal_id": prop_uuid,
            "payload_hash": prop["payload_hash"],
            "decision": "HAAN",
            "utterance_native": "haan",
            "channel": "button",
            "created_at": datetime.now(UTC),
        }
    )

    # Now send-counter-offer succeeds and marks inquiry COUNTER_PROPOSED
    send_resp = api_harness.client.post(
        f"/api/v1/inquiries/{inquiry_id}/send-counter-offer",
        headers=headers,
    )
    assert send_resp.status_code == 200
    sent = send_resp.json()
    assert sent["status"] == "COUNTER_PROPOSED"
    assert sent["counter_offer"]["unit_price_inr"] == prop["payload"]["unit_price_inr"]
