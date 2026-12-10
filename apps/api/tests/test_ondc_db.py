"""ONDC sandbox queries against real Postgres. Rolled back, so nothing is left behind."""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.config import Settings
from app.db.migrate import apply_migrations
from app.deps import get_conn, get_redis, get_settings
from app.main import create_app
from tests.fakes import FakeRedis

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture(scope="module", autouse=True)
def _apply_schema_migrations() -> None:
    assert TEST_DATABASE_URL is not None
    apply_migrations(database_url=TEST_DATABASE_URL)


@pytest.fixture
def db() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    assert TEST_DATABASE_URL is not None
    with psycopg.connect(TEST_DATABASE_URL, row_factory=dict_row) as conn:
        yield conn
        conn.rollback()


def test_search_and_confirm_run_on_postgres(db: psycopg.Connection[dict[str, Any]]) -> None:
    craft = f"craft-{uuid4().hex[:8]}"
    artisan = db.execute(
        "INSERT INTO artisans (phone, name_en, craft) VALUES (%s, 'Sandbox Maker', %s)"
        " RETURNING *",
        (f"+9197{uuid4().int % 10**8:08d}", craft),
    ).fetchone()
    piece = db.execute(
        "INSERT INTO pieces (artisan_id, title, price_inr, cost_floor_inr, stage,"
        " truth_lock_passed, claims, photos, story_en)"
        " VALUES (%s, %s, 2800, 1900, 'PUBLISHED', TRUE, %s, %s, %s) RETURNING *",
        (
            artisan["id"],
            "100% Dupatta",
            Jsonb([{"attribute": "weave", "value": "paithani", "evidence": ["photo:p1"]}]),
            Jsonb([{"key": "p1.jpg", "sha256": "a" * 64}]),
            "Handwoven silk dupatta.",
        ),
    ).fetchone()

    def override_conn() -> Iterator[psycopg.Connection[dict[str, Any]]]:
        with db.transaction():
            yield db

    settings = Settings(_env_file=None, app_env="test", ondc_sandbox_enabled=True)
    app = create_app()
    app.dependency_overrides[get_conn] = override_conn
    app.dependency_overrides[get_redis] = lambda: FakeRedis()
    app.dependency_overrides[get_settings] = lambda: settings
    counts = "SELECT (SELECT count(*) FROM orders) AS o, (SELECT count(*) FROM proposals) AS p"
    before = db.execute(counts).fetchone()

    with TestClient(app) as client:
        found = client.post(
            "/api/v1/ondc/search",
            json={
                "message": {
                    "intent": {
                        "category": {"id": craft},
                        "item": {"descriptor": {"name": "100%"}},
                    }
                }
            },
        )
        assert found.status_code == 200, found.text
        items = found.json()["message"]["catalog"]["bpp/providers"][0]["items"]
        assert [item["id"] for item in items] == [str(piece["id"])]
        assert artisan["phone"] not in found.text

        confirmed = client.post(
            "/api/v1/ondc/confirm",
            json={
                "context": {"action": "confirm"},
                "message": {"order": {"items": [{"id": str(piece["id"])}]}},
            },
        )
        assert confirmed.status_code == 200, confirmed.text

    assert db.execute(counts).fetchone() == before
