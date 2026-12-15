from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient

from app.config import Settings
from app.deps import CurrentArtisan, current_artisan, get_conn, get_settings
from app.main import create_app


class _FakeResult:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._rows)

    def fetchone(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None


class _FakeConn:
    def __init__(self, piece_row: dict[str, Any], provenance_row: dict[str, Any]) -> None:
        self._piece_row = piece_row
        self._provenance_row = provenance_row

    def execute(self, stmt: str, params: tuple[Any, ...] = ()) -> _FakeResult:
        normalized = " ".join(stmt.split()).upper()
        if "FROM PROVENANCE" in normalized:
            return _FakeResult([self._provenance_row])
        if "FROM PIECES" in normalized:
            return _FakeResult([self._piece_row])
        return _FakeResult([])


def _build_client(
    piece_row: dict[str, Any],
    provenance_row: dict[str, Any],
    artisan: CurrentArtisan,
) -> TestClient:
    app = create_app()
    fake_conn = _FakeConn(piece_row, provenance_row)
    app.dependency_overrides[get_conn] = lambda: fake_conn
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="test", provenance_key_path=""
    )
    app.dependency_overrides[current_artisan] = lambda: artisan
    return TestClient(app)


def test_public_piece_endpoints_omit_private_pricing_while_artisan_route_keeps_it() -> None:
    artisan_id = uuid4()
    piece_id = uuid4()
    now = datetime(2026, 1, 15, 12, 0, tzinfo=UTC)

    artisan = CurrentArtisan(
        id=artisan_id,
        phone="+919876543210",
        name_en="Amina Khatun",
        locale="hi-IN",
        cluster="Varanasi",
        craft="Banarasi Brocade",
    )
    piece_row: dict[str, Any] = {
        "id": piece_id,
        "artisan_id": artisan_id,
        "stage": "PUBLISHED",
        "title": "Handwoven Jamdani Stole",
        "attributes": {"material": "mulberry silk"},
        "claims": [{"attribute": "material", "value": "mulberry silk", "evidence": ["photo"]}],
        "truth_lock_passed": True,
        "photos": [
            {
                "key": f"artisans/{artisan_id}/pieces/{piece_id}/main.jpg",
                "sha256": "a" * 64,
                "bytes": 1024,
            }
        ],
        "story_native": "हाथ से बुना हुआ",
        "story_en": "Handwoven on a pit loom.",
        "craft_terms": ["jamdani"],
        "cost_floor_inr": Decimal("1200.00"),
        "market_band": {"min": "1800", "median": "2400", "p90": "3200", "n": 8},
        "price_inr": Decimal("2500.00"),
        "created_at": now,
        "updated_at": now,
        "maker_name_native": "अमीना खातून",
        "maker_name_en": "Amina Khatun",
        "maker_locale": "hi-IN",
        "maker_village": "Madanpura",
        "maker_cluster": "Varanasi",
        "maker_cluster_native": "वाराणसी",
        "maker_craft": "Banarasi Brocade",
    }
    provenance_row: dict[str, Any] = {
        "id": uuid4(),
        "piece_id": piece_id,
        "artisan_id": artisan_id,
        "record": {"piece_id": str(piece_id), "approved_at": now.isoformat()},
        "signature": "sig",
        "key_id": "key-1",
        "created_at": now,
    }

    client = _build_client(piece_row, provenance_row, artisan)

    public_list_resp = client.get("/api/v1/public/pieces")
    assert public_list_resp.status_code == 200
    public_list_item = public_list_resp.json()["items"][0]
    assert "cost_floor_inr" not in public_list_item
    assert "market_band" not in public_list_item
    assert public_list_item["price_inr"] == "2500"

    public_detail_resp = client.get(f"/api/v1/public/pieces/{piece_id}")
    assert public_detail_resp.status_code == 200
    public_detail = public_detail_resp.json()
    assert "cost_floor_inr" not in public_detail
    assert "market_band" not in public_detail
    assert public_detail["price_inr"] == "2500"

    public_story_resp = client.get(f"/api/v1/public/story/{piece_id}")
    assert public_story_resp.status_code == 200
    public_story_piece = public_story_resp.json()["piece"]
    assert "cost_floor_inr" not in public_story_piece
    assert "market_band" not in public_story_piece
    assert public_story_piece["price_inr"] == "2500"

    artisan_detail_resp = client.get(f"/api/v1/pieces/{piece_id}")
    assert artisan_detail_resp.status_code == 200
    artisan_detail = artisan_detail_resp.json()
    assert artisan_detail["cost_floor_inr"] == "1200"
    assert artisan_detail["market_band"] == {
        "min": "1800",
        "median": "2400",
        "p90": "3200",
        "n": 8,
    }
