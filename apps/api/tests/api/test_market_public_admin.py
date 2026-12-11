from __future__ import annotations

import io
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from app.domain.approval import payload_hash
from app.domain.provenance import canonical_record, key_id, sign
from app.domain.truth_lock import Claim
from scripts.dev_fixtures import require_development_env
from tests.api.conftest import ApiHarness
from tests.fakes import seed_artisan_with_session


def test_market_band_empty_state_and_computed_band(api_harness: ApiHarness) -> None:
    _, token = seed_artisan_with_session(api_harness.db, phone="+919800000010")
    headers = {"Authorization": f"Bearer {token}"}

    empty = api_harness.client.get(
        "/api/v1/market/band?craft=ikat&material=cotton",
        headers=headers,
    )
    assert empty.status_code == 200
    assert empty.json() == {"band": None, "n": 0, "sources": []}

    api_harness.db.add_comparable(
        craft="Ikat",
        material="Cotton",
        size="2.5m",
        price_inr=Decimal("2400"),
        source="ondc",
        observed_at=date(2026, 11, 1),
    )
    api_harness.db.add_comparable(
        craft="Ikat",
        material="Cotton",
        size="2.5m",
        price_inr=Decimal("2600"),
        source="indiahandmade",
        observed_at=date(2026, 11, 2),
    )
    api_harness.db.add_comparable(
        craft="Ikat",
        material="Cotton",
        size="2.5m",
        price_inr=Decimal("3100"),
        source="ondc",
        observed_at=date(2026, 11, 3),
    )
    # Fixture comparable must be ignored
    api_harness.db.add_comparable(
        craft="Ikat",
        material="Cotton",
        size="2.5m",
        price_inr=Decimal("99999"),
        source="fixture",
        is_fixture=True,
    )

    populated = api_harness.client.get(
        "/api/v1/market/band?craft=ikat&material=cotton&size=2.5m",
        headers=headers,
    )
    assert populated.status_code == 200
    body = populated.json()
    assert body["n"] == 3
    assert body["band"] == {"min": "2400", "median": "2600", "p90": "3100", "n": 3}
    assert len(body["sources"]) == 3


def test_admin_routes_forbid_non_admin_and_allow_admin(api_harness: ApiHarness) -> None:
    _, user_token = seed_artisan_with_session(api_harness.db, phone="+919800000020")
    user_headers = {"Authorization": f"Bearer {user_token}"}

    for method, path in (
        ("GET", "/api/v1/admin/overview"),
        ("GET", "/api/v1/admin/approvals"),
        ("GET", "/api/v1/admin/artisans"),
        ("GET", "/api/v1/admin/agent-trace"),
    ):
        resp = api_harness.client.request(method, path, headers=user_headers)
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "forbidden"

    csv_payload = io.BytesIO(
        b"craft,material,size,price_inr,source,source_url,observed_at\n"
        b"Ikat,Cotton,2.5m,2500,ondc,https://example.org,2026-11-01\n"
    )
    non_admin_import = api_harness.client.post(
        "/api/v1/admin/comparables/import",
        headers=user_headers,
        files={"file": ("comparables.csv", csv_payload, "text/csv")},
    )
    assert non_admin_import.status_code == 403
    assert non_admin_import.json()["error"]["code"] == "forbidden"


def test_admin_comparables_import_row_by_row_validation(api_harness: ApiHarness) -> None:
    _, admin_token = seed_artisan_with_session(
        api_harness.db,
        phone=api_harness.settings.admin_phones,
    )
    headers = {"Authorization": f"Bearer {admin_token}"}

    csv_content = (
        b"craft,material,size,price_inr,source,source_url,observed_at\n"
        b"Jamdani,Cotton,2.5m,2850,ondc,https://ondc.example/1,2026-11-01\n"
        b",Cotton,2.5m,2850,ondc,https://ondc.example/2,2026-11-01\n"
        b"Jamdani,Cotton,2.5m,not-a-number,ondc,https://ondc.example/3,2026-11-01\n"
        b"Jamdani,Cotton,2.5m,-100,ondc,https://ondc.example/4,2026-11-01\n"
        b"Jamdani,Cotton,2.5m,3000,ondc,ftp://bad-scheme,2026-11-01\n"
        b"Jamdani,Cotton,2.5m,3100,ondc,https://ondc.example/6,not-a-date\n"
        b"Ikat,Silk,,4200.50,indiahandmade,,2026-11-05\n"
    )

    resp = api_harness.client.post(
        "/api/v1/admin/comparables/import",
        headers=headers,
        files={"file": ("comparables.csv", io.BytesIO(csv_content), "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["imported"] == 2
    assert len(body["rejected"]) == 5
    assert [item["row"] for item in body["rejected"]] == [2, 3, 4, 5, 6]
    assert len(api_harness.db.comparables) == 2


def test_public_pieces_and_story_require_published_and_provenance(
    api_harness: ApiHarness,
    provenance_key_pair: tuple[object, str],
) -> None:
    priv_key, _ = provenance_key_pair
    artisan, _ = seed_artisan_with_session(
        api_harness.db,
        phone="+919800000030",
        name_en="Lakshmi Devi",
        craft="Jamdani",
        cluster="Dhaniakhali",
    )
    draft_id = uuid4()
    pub_id = uuid4()
    now = datetime.now(UTC)

    api_harness.db.pieces[draft_id] = {
        "id": draft_id,
        "artisan_id": artisan["id"],
        "stage": "DRAFT",
        "title": "Hidden Draft",
        "attributes": {},
        "claims": [],
        "truth_lock_passed": False,
        "photos": [],
        "story_native": None,
        "story_en": None,
        "craft_terms": [],
        "cost_inputs": {},
        "cost_floor_inr": None,
        "market_band": {},
        "price_inr": None,
        "is_fixture": False,
        "created_at": now,
        "updated_at": now,
    }
    api_harness.db.pieces[pub_id] = {
        "id": pub_id,
        "artisan_id": artisan["id"],
        "stage": "PUBLISHED",
        "title": "Dhaniakhali Jamdani Sari",
        "attributes": {"weave": "jamdani"},
        "claims": [{"attribute": "weave", "value": "jamdani", "evidence": ["transcript:t1"]}],
        "truth_lock_passed": True,
        "photos": [],
        "story_native": "हाथ से बुनी जामदानी साड़ी।",
        "story_en": "Handwoven Jamdani sari.",
        "craft_terms": ["jamdani"],
        "cost_inputs": {},
        "cost_floor_inr": Decimal("2000"),
        "market_band": {"min": "2400", "median": "2800", "p90": "3200", "n": 4},
        "price_inr": Decimal("2900"),
        "is_fixture": False,
        "created_at": now,
        "updated_at": now,
    }

    pub_list = api_harness.client.get("/api/v1/public/pieces?craft=jamdani")
    assert pub_list.status_code == 200
    items = pub_list.json()["items"]
    assert [item["id"] for item in items] == [str(pub_id)]
    assert items[0]["cluster"] == "Dhaniakhali"
    assert items[0]["maker"]["name_en"] == "Lakshmi Devi"
    assert "phone" not in items[0]["maker"]
    assert items[0]["cost_floor_inr"] is None
    assert items[0]["market_band"] is None

    assert api_harness.client.get(f"/api/v1/public/pieces/{draft_id}").status_code == 404
    pub_detail = api_harness.client.get(f"/api/v1/public/pieces/{pub_id}")
    assert pub_detail.status_code == 200
    assert pub_detail.json()["cost_floor_inr"] is None
    assert pub_detail.json()["market_band"] is None

    # Story returns 404 until provenance exists
    assert api_harness.client.get(f"/api/v1/public/story/{pub_id}").status_code == 404

    record = canonical_record(
        piece_id=pub_id,
        artisan_id=artisan["id"],
        title="Dhaniakhali Jamdani Sari",
        claims=[Claim(attribute="weave", value="jamdani", evidence=("transcript:t1",))],
        photo_sha256=[],
        approved_at=now,
    )
    pub_key = priv_key.public_key()  # type: ignore[attr-defined]
    sig = sign(record, priv_key)  # type: ignore[arg-type]
    kid = key_id(pub_key)
    api_harness.db.provenance.append(
        {
            "id": uuid4(),
            "piece_id": pub_id,
            "artisan_id": artisan["id"],
            "record": record,
            "signature": sig,
            "key_id": kid,
            "created_at": now,
        }
    )

    story = api_harness.client.get(f"/api/v1/public/story/{pub_id}")
    assert story.status_code == 200
    story_data = story.json()
    assert story_data["provenance"]["verified"] is True
    assert story_data["provenance"]["key_id"] == kid
    assert story_data["piece"]["cost_floor_inr"] is None
    assert story_data["piece"]["market_band"] is None

    # A sold piece keeps its story for the buyer who scans the card, but leaves the shop.
    api_harness.db.pieces[pub_id]["stage"] = "SOLD"
    sold_story = api_harness.client.get(f"/api/v1/public/story/{pub_id}")
    assert sold_story.status_code == 200
    assert sold_story.json()["piece"]["stage"] == "SOLD"
    assert api_harness.client.get(f"/api/v1/public/pieces/{pub_id}").status_code == 404
    api_harness.db.pieces[pub_id]["stage"] = "PUBLISHED"

    key_resp = api_harness.client.get("/api/v1/public/provenance/key")
    assert key_resp.status_code == 200
    assert key_resp.json()["key_id"] == kid
    assert "BEGIN PUBLIC KEY" in key_resp.json()["public_key"]


def test_admin_overview_approvals_and_artisans(api_harness: ApiHarness) -> None:
    admin_art, admin_token = seed_artisan_with_session(
        api_harness.db,
        phone=api_harness.settings.admin_phones,
        name_en="Admin Artisan",
    )
    weaver, _ = seed_artisan_with_session(api_harness.db, phone="+919800000040", name_en="Weaver")
    fixture_art, _ = seed_artisan_with_session(
        api_harness.db,
        phone="+910000000099",
        name_en="Fixture",
        is_fixture=True,
    )
    now = datetime.now(UTC)
    approved_piece_id = uuid4()
    bypassed_piece_id = uuid4()

    api_harness.db.pieces[approved_piece_id] = {
        "id": approved_piece_id,
        "artisan_id": weaver["id"],
        "stage": "APPROVED",
        "title": "Properly Approved",
        "attributes": {},
        "claims": [],
        "truth_lock_passed": False,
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
    api_harness.db.pieces[bypassed_piece_id] = {
        **api_harness.db.pieces[approved_piece_id],
        "id": bypassed_piece_id,
        "stage": "PUBLISHED",
        "title": "Bypassed Publish",
    }

    payload = {"price_inr": "1500"}
    p_hash = payload_hash(payload)
    prop_id = uuid4()
    api_harness.db.proposals[prop_id] = {
        "id": prop_id,
        "artisan_id": weaver["id"],
        "piece_id": approved_piece_id,
        "kind": "price",
        "payload": payload,
        "payload_hash": p_hash,
        "spoken_summary": "1500 rupees, haan?",
        "status": "approved",
        "created_at": now - timedelta(seconds=20),
        "decided_at": now - timedelta(seconds=5),
    }
    api_harness.db.approvals.append(
        {
            "id": uuid4(),
            "artisan_id": weaver["id"],
            "proposal_id": prop_id,
            "payload_hash": p_hash,
            "decision": "HAAN",
            "utterance_native": "haan",
            "channel": "voice",
            "created_at": now - timedelta(seconds=10),
        }
    )
    api_harness.db.agent_events.extend(
        [
            {
                "id": uuid4(),
                "artisan_id": weaver["id"],
                "session_id": None,
                "piece_id": approved_piece_id,
                "agent_name": "mol",
                "latency_ms": 100,
                "tokens": 20,
                "metadata": {"blocked": "below_floor", "turn_id": "turn-1"},
                "created_at": now,
            },
            {
                "id": uuid4(),
                "artisan_id": weaver["id"],
                "session_id": None,
                "piece_id": approved_piece_id,
                "agent_name": "kahani",
                "latency_ms": 300,
                "tokens": 30,
                "metadata": {"turn_id": "turn-1"},
                "created_at": now,
            },
            {
                "id": uuid4(),
                "artisan_id": fixture_art["id"],
                "session_id": None,
                "piece_id": None,
                "agent_name": "mol",
                "latency_ms": 9999,
                "tokens": 10,
                "metadata": {"blocked": "below_floor"},
                "created_at": now,
            },
        ]
    )

    headers = {"Authorization": f"Bearer {admin_token}"}
    overview = api_harness.client.get("/api/v1/admin/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json() == {
        "proposals_total": 1,
        "proposals_approved_before_execution": 1,
        "executions_without_matching_haan": 1,
        "below_floor_blocked": 1,
        "median_reply_ms": 200.0,
        "fixtures_hidden": True,
    }

    approvals_resp = api_harness.client.get("/api/v1/admin/approvals", headers=headers)
    assert approvals_resp.status_code == 200
    assert len(approvals_resp.json()["items"]) == 1

    artisans_hidden = api_harness.client.get("/api/v1/admin/artisans", headers=headers)
    assert artisans_hidden.status_code == 200
    assert len(artisans_hidden.json()["items"]) == 2
    assert admin_art["id"] is not None

    artisans_all = api_harness.client.get(
        "/api/v1/admin/artisans?hide_fixtures=false",
        headers=headers,
    )
    assert artisans_all.status_code == 200
    assert len(artisans_all.json()["items"]) == 3


def test_readyz_and_error_envelope(api_harness: ApiHarness) -> None:
    ok = api_harness.client.get("/readyz")
    assert ok.status_code == 200
    assert ok.json() == {
        "status": "ok",
        "checks": {
            "db": "ok",
            "redis": "ok",
            "storage": "ok",
            "gemini": "not_configured",
        },
    }

    api_harness.settings.gemini_api_key = "test-gemini-key"
    ok_with_gemini = api_harness.client.get("/readyz")
    assert ok_with_gemini.status_code == 200
    assert ok_with_gemini.json()["checks"]["gemini"] == "configured"
    api_harness.settings.gemini_api_key = ""

    api_harness.redis.ping_ok = False
    degraded = api_harness.client.get("/readyz")
    assert degraded.status_code == 503
    err = degraded.json()["error"]
    assert err["code"] == "upstream_unavailable"
    assert err["details"]["checks"]["redis"] == "error"
    assert err["details"]["checks"]["db"] == "ok"


def test_dev_fixtures_refuses_non_development_and_migration_0003_static() -> None:
    with pytest.raises(RuntimeError):
        require_development_env("")
    with pytest.raises(RuntimeError):
        require_development_env("production")
    require_development_env("development")

    mig_path = Path(__file__).resolve().parents[2] / "migrations" / "0003_real_data.sql"
    sql = mig_path.read_text(encoding="utf-8")
    for pattern in (
        r"ALTER\s+TABLE\s+artisans\s+ADD\s+COLUMN\s+is_fixture\s+BOOLEAN\s+NOT\s+NULL",
        r"ALTER\s+TABLE\s+pieces\s+ADD\s+COLUMN\s+is_fixture\s+BOOLEAN\s+NOT\s+NULL",
        r"CREATE\s+TABLE\s+otp_challenges",
        r"CREATE\s+TABLE\s+auth_sessions",
        r"CREATE\s+TABLE\s+state_wages",
    ):
        assert re.search(pattern, sql, re.IGNORECASE), f"Missing DDL pattern: {pattern}"
    assert "INSERT INTO state_wages" not in sql.upper()
