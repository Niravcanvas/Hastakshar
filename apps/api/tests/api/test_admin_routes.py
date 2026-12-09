from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from app.domain.approval import payload_hash
from app.domain.provenance import canonical_record, key_id, sign
from app.domain.truth_lock import Claim
from app.routes.admin import _mask_buyer
from tests.api.conftest import ApiHarness
from tests.fakes import seed_artisan_with_session


def _admin_headers(api_harness: ApiHarness) -> tuple[dict[str, object], dict[str, str]]:
    admin_art, token = seed_artisan_with_session(
        api_harness.db,
        phone=api_harness.settings.admin_phones,
        name_en="Admin User",
    )
    return admin_art, {"Authorization": f"Bearer {token}"}


def test_all_new_admin_routes_require_auth_and_admin_role(api_harness: ApiHarness) -> None:
    _, user_token = seed_artisan_with_session(api_harness.db, phone="+919800000101")
    user_headers = {"Authorization": f"Bearer {user_token}"}
    some_id = uuid4()

    endpoints: list[tuple[str, str, dict[str, object] | None]] = [
        ("GET", f"/api/v1/admin/artisans/{some_id}", None),
        ("GET", "/api/v1/admin/pieces", None),
        ("GET", f"/api/v1/admin/pieces/{some_id}", None),
        ("GET", "/api/v1/admin/claims", None),
        ("GET", "/api/v1/admin/provenance", None),
        ("GET", "/api/v1/admin/orders", None),
        ("GET", "/api/v1/admin/inquiries", None),
        ("GET", "/api/v1/admin/comparables", None),
        ("GET", "/api/v1/admin/wages", None),
        (
            "PUT",
            "/api/v1/admin/wages",
            {
                "state": "Odisha",
                "rate_inr_hr": "85",
                "source": "odisha-gazette",
                "observed_on": "2026-11-01",
            },
        ),
        ("GET", "/api/v1/admin/settings", None),
    ]

    for method, path, body in endpoints:
        anon_resp = api_harness.client.request(method, path, json=body)
        assert anon_resp.status_code == 401, f"Expected 401 for anon {method} {path}"
        assert anon_resp.json()["error"]["code"] == "unauthenticated"

        user_resp = api_harness.client.request(method, path, headers=user_headers, json=body)
        assert user_resp.status_code == 403, f"Expected 403 for non-admin {method} {path}"
        assert user_resp.json()["error"]["code"] == "forbidden"


def test_admin_artisan_detail_and_404(api_harness: ApiHarness) -> None:
    _, headers = _admin_headers(api_harness)
    artisan, _ = seed_artisan_with_session(
        api_harness.db,
        phone="+919800000102",
        name_en="Sita Devi",
        craft="Jamdani",
    )
    now = datetime.now(UTC)
    pid = uuid4()
    api_harness.db.pieces[pid] = {
        "id": pid,
        "artisan_id": artisan["id"],
        "stage": "PUBLISHED",
        "title": "Jamdani Stole",
        "attributes": {},
        "claims": [],
        "truth_lock_passed": True,
        "photos": [],
        "story_native": None,
        "story_en": None,
        "craft_terms": [],
        "cost_inputs": {},
        "cost_floor_inr": Decimal("1000"),
        "market_band": {},
        "price_inr": Decimal("1800"),
        "is_fixture": False,
        "created_at": now,
        "updated_at": now,
    }
    api_harness.db.agent_events.append(
        {
            "id": uuid4(),
            "artisan_id": artisan["id"],
            "session_id": None,
            "piece_id": pid,
            "agent_name": "mol",
            "latency_ms": 120,
            "tokens": 40,
            "output_text": "Suggested ₹1800",
            "metadata": {},
            "created_at": now,
        }
    )
    api_harness.db.qr_scans.append(
        {"id": uuid4(), "piece_id": pid, "artisan_id": artisan["id"], "scanned_at": now}
    )

    resp = api_harness.client.get(f"/api/v1/admin/artisans/{artisan['id']}", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["phone_masked"] == "+91******0102"
    assert "9800000102" not in resp.text
    assert body["pieces_count"] == 1
    assert body["published_count"] == 1
    assert body["card_scans_count"] == 1
    assert len(body["pieces"]) == 1
    assert body["pieces"][0]["price_inr"] == "1800"
    assert len(body["recent_activity"]) == 1
    assert body["recent_activity"][0]["summary"] == "Suggested ₹1800"

    missing = api_harness.client.get(f"/api/v1/admin/artisans/{uuid4()}", headers=headers)
    assert missing.status_code == 404


def test_admin_pieces_list_detail_and_claims(
    api_harness: ApiHarness,
    provenance_key_pair: tuple[object, str],
) -> None:
    priv_key, _ = provenance_key_pair
    _, headers = _admin_headers(api_harness)
    artisan, _ = seed_artisan_with_session(
        api_harness.db,
        phone="+919800000103",
        name_en="Raju Weaver",
    )
    fixture_art, _ = seed_artisan_with_session(
        api_harness.db,
        phone="+919800000104",
        name_en="Fixture Maker",
        is_fixture=True,
    )
    now = datetime.now(UTC)

    held_id = uuid4()
    pub_id = uuid4()
    fix_id = uuid4()

    api_harness.db.pieces[held_id] = {
        "id": held_id,
        "artisan_id": artisan["id"],
        "stage": "LISTING_OK",
        "title": "Ikat Dupatta",
        "attributes": {},
        "claims": [
            {"attribute": "dye", "value": "natural indigo", "evidence": []},
            {"attribute": "weave", "value": "double ikat", "evidence": ["photo:p1"]},
        ],
        "truth_lock_passed": False,
        "photos": [{"key": "artisans/a/pieces/p/photo.jpg", "sha256": "a" * 64}],
        "story_native": "कहानी",
        "story_en": "Handwoven ikat story.",
        "craft_terms": ["ikat"],
        "cost_inputs": {
            "materials_inr": "500",
            "finishing_inr": "100",
            "loom_hours": "10",
            "overhead_inr": "150",
        },
        "cost_floor_inr": Decimal("1650"),
        "market_band": {"min": "2000", "median": "2500", "p90": "3200", "n": 5},
        "price_inr": Decimal("2400"),
        "is_fixture": False,
        "created_at": now - timedelta(minutes=2),
        "updated_at": now - timedelta(minutes=2),
    }
    api_harness.db.pieces[pub_id] = {
        "id": pub_id,
        "artisan_id": artisan["id"],
        "stage": "PUBLISHED",
        "title": "Sambalpuri Sari",
        "attributes": {},
        "claims": [{"attribute": "weave", "value": "ikat", "evidence": ["transcript:t1"]}],
        "truth_lock_passed": True,
        "photos": [],
        "story_native": None,
        "story_en": None,
        "craft_terms": ["ikat"],
        "cost_inputs": {},
        "cost_floor_inr": Decimal("2000"),
        "market_band": {},
        "price_inr": Decimal("2800"),
        "is_fixture": False,
        "created_at": now - timedelta(minutes=1),
        "updated_at": now - timedelta(minutes=1),
    }
    api_harness.db.pieces[fix_id] = {
        **api_harness.db.pieces[pub_id],
        "id": fix_id,
        "artisan_id": fixture_art["id"],
        "title": "Fixture Sari",
        "is_fixture": True,
    }

    prop_id = uuid4()
    p_hash = payload_hash({"price_inr": "2400"})
    api_harness.db.proposals[prop_id] = {
        "id": prop_id,
        "artisan_id": artisan["id"],
        "piece_id": held_id,
        "kind": "price",
        "payload": {"price_inr": "2400"},
        "payload_hash": p_hash,
        "spoken_summary": "Price 2400, haan?",
        "status": "approved",
        "created_at": now,
        "decided_at": now,
    }
    api_harness.db.approvals.append(
        {
            "id": uuid4(),
            "artisan_id": artisan["id"],
            "proposal_id": prop_id,
            "payload_hash": p_hash,
            "decision": "HAAN",
            "utterance_native": "haan",
            "channel": "voice",
            "created_at": now,
        }
    )

    pub_key = priv_key.public_key()  # type: ignore[attr-defined]
    record = canonical_record(
        piece_id=pub_id,
        artisan_id=artisan["id"],
        title="Sambalpuri Sari",
        claims=[Claim(attribute="weave", value="ikat", evidence=("transcript:t1",))],
        photo_sha256=[],
        approved_at=now,
    )
    api_harness.db.provenance.append(
        {
            "id": uuid4(),
            "piece_id": pub_id,
            "artisan_id": artisan["id"],
            "record": record,
            "signature": sign(record, priv_key),  # type: ignore[arg-type]
            "key_id": key_id(pub_key),
            "created_at": now,
        }
    )
    api_harness.db.qr_scans.append(
        {"id": uuid4(), "piece_id": pub_id, "artisan_id": artisan["id"], "scanned_at": now}
    )

    # Pieces list + pagination + filters
    list_page1 = api_harness.client.get("/api/v1/admin/pieces?limit=1", headers=headers)
    assert list_page1.status_code == 200
    p1_data = list_page1.json()
    assert len(p1_data["items"]) == 1
    assert p1_data["items"][0]["id"] == str(pub_id)
    assert p1_data["items"][0]["truth_lock_status"] == "passed"
    assert p1_data["next_cursor"] is not None

    list_page2 = api_harness.client.get(
        f"/api/v1/admin/pieces?limit=1&cursor={p1_data['next_cursor']}",
        headers=headers,
    )
    assert list_page2.status_code == 200
    assert list_page2.json()["items"][0]["id"] == str(held_id)
    assert list_page2.json()["items"][0]["truth_lock_status"] == "held"

    filtered = api_harness.client.get(
        "/api/v1/admin/pieces?stage=PUBLISHED&q=Sambalpuri", headers=headers
    )
    assert filtered.status_code == 200
    assert [it["id"] for it in filtered.json()["items"]] == [str(pub_id)]

    # Piece detail
    detail = api_harness.client.get(f"/api/v1/admin/pieces/{held_id}", headers=headers)
    assert detail.status_code == 200
    d = detail.json()
    assert d["material_inr"] == "600"
    assert d["labour_inr"] == "900"
    assert d["overheads_inr"] == "150"
    assert d["claims"][0]["listed"] is False
    assert d["claims"][1]["listed"] is True
    assert d["proposal_history"][0]["answer"] == "HAAN"

    assert (
        api_harness.client.get(f"/api/v1/admin/pieces/{uuid4()}", headers=headers).status_code
        == 404
    )

    # Held claims
    claims_resp = api_harness.client.get("/api/v1/admin/claims?evidence=none", headers=headers)
    assert claims_resp.status_code == 200
    c_data = claims_resp.json()
    assert c_data["pieces_held"] == 1
    assert c_data["claims_without_evidence"] == 1
    assert c_data["published_with_unsupported"] == 0
    assert len(c_data["items"]) == 1
    assert c_data["items"][0]["attribute"] == "dye"

    # Provenance
    prov_resp = api_harness.client.get("/api/v1/admin/provenance", headers=headers)
    assert prov_resp.status_code == 200
    pv = prov_resp.json()
    assert len(pv["items"]) == 1
    assert pv["items"][0]["check_status"] == "verified"
    assert pv["items"][0]["scans"] == 1
    assert pv["signing_key"]["active_key_id"] == key_id(pub_key)
    assert len(pv["scans_last_4_days"]) == 1


def test_admin_orders_inquiries_comparables_wages_settings(api_harness: ApiHarness) -> None:
    _, headers = _admin_headers(api_harness)
    artisan, _ = seed_artisan_with_session(
        api_harness.db,
        phone="+919800000105",
        name_en="Meera",
    )
    now = datetime.now(UTC)
    pid = uuid4()
    api_harness.db.pieces[pid] = {
        "id": pid,
        "artisan_id": artisan["id"],
        "stage": "PUBLISHED",
        "title": "Kutch Shawl",
        "attributes": {},
        "claims": [],
        "truth_lock_passed": True,
        "photos": [],
        "story_native": None,
        "story_en": None,
        "craft_terms": [],
        "cost_inputs": {},
        "cost_floor_inr": Decimal("1000"),
        "market_band": {},
        "price_inr": Decimal("1500"),
        "is_fixture": False,
        "created_at": now,
        "updated_at": now,
    }
    order_row = {
        "id": uuid4(),
        "piece_id": pid,
        "artisan_id": artisan["id"],
        "buyer": "+919811112222",
        "amount_inr": Decimal("1500"),
        "channel": "storefront",
        "status": "PENDING",
        "created_at": now,
        "updated_at": now,
    }
    api_harness.db.orders[order_row["id"]] = order_row
    inquiry_row = {
        "id": uuid4(),
        "piece_id": pid,
        "artisan_id": artisan["id"],
        "buyer": "+919833334444",
        "qty": 10,
        "offered_price_inr": Decimal("1100"),
        "requested_days": 20,
        "capacity_audit": {"can_make_qty": 40, "needed_days": 40},
        "counter_offer": {"qty": 10, "unit_price_inr": "1150", "days": 40},
        "status": "COUNTER_PROPOSED",
        "created_at": now,
        "updated_at": now,
    }
    api_harness.db.inquiries[inquiry_row["id"]] = inquiry_row
    api_harness.db.add_comparable(
        craft="Kutch",
        material="Wool",
        size="2m",
        price_inr=Decimal("1600"),
        source="ondc",
        observed_at=date(2026, 11, 1),
    )

    orders_resp = api_harness.client.get("/api/v1/admin/orders?status=PENDING", headers=headers)
    assert orders_resp.status_code == 200
    assert len(orders_resp.json()["items"]) == 1
    assert orders_resp.json()["items"][0]["buyer_masked"] == "+91******2222"
    assert "9811112222" not in orders_resp.text

    inq_resp = api_harness.client.get("/api/v1/admin/inquiries", headers=headers)
    assert inq_resp.status_code == 200
    inq_item = inq_resp.json()["items"][0]
    assert inq_item["bulk_minimum_inr"] == "1150"
    assert inq_item["counter_unit_price_inr"] == "1150"
    assert "9833334444" not in inq_resp.text

    comp_resp = api_harness.client.get("/api/v1/admin/comparables?craft=kutch", headers=headers)
    assert comp_resp.status_code == 200
    assert len(comp_resp.json()["items"]) == 1
    assert comp_resp.json()["coverage"] == [{"craft": "Kutch", "count": 1}]

    # Wages GET/PUT + validation
    assert api_harness.client.get("/api/v1/admin/wages", headers=headers).json()["items"] == []
    bad_wage = api_harness.client.put(
        "/api/v1/admin/wages",
        headers=headers,
        json={
            "state": "Gujarat",
            "rate_inr_hr": "0",
            "source": "gazette",
            "observed_on": "2026-11-01",
        },
    )
    assert bad_wage.status_code == 422

    put_wage = api_harness.client.put(
        "/api/v1/admin/wages",
        headers=headers,
        json={
            "state": "Gujarat",
            "rate_inr_hr": "92.50",
            "source": "gazette",
            "observed_on": "2026-11-01",
        },
    )
    assert put_wage.status_code == 200
    assert put_wage.json() == {
        "state": "Gujarat",
        "rate_inr_hr": "92.5",
        "source": "gazette",
        "observed_on": "2026-11-01",
    }
    wages_list = api_harness.client.get("/api/v1/admin/wages", headers=headers)
    assert wages_list.status_code == 200
    assert len(wages_list.json()["items"]) == 1

    # Settings
    settings_resp = api_harness.client.get("/api/v1/admin/settings", headers=headers)
    assert settings_resp.status_code == 200
    s_data = settings_resp.json()
    assert s_data["bulk_minimum_multiplier"] == "1.15"
    assert s_data["proposal_ttl_hours"] == 24
    assert s_data["max_recording_seconds"] == 25
    assert "jwt_secret" not in s_data
    assert "gemini_api_key" not in s_data
    assert isinstance(s_data["configured"]["gemini_api_key"], bool)
    assert all("*" in p for p in s_data["admin_phones_masked"])


@pytest.mark.parametrize(
    ("stored", "shown"),
    [
        ("Asha Devi (+919812345678)", "As**** (+91******5678)"),
        ("Asha Devi (asha@example.com)", "As**** (a***@example.com)"),
        ("+919812345678", "+91******5678"),
        ("  ", None),
    ],
)
def test_buyer_masking_hides_name_and_contact_separately(stored: str, shown: str | None) -> None:
    assert _mask_buyer(stored) == shown
