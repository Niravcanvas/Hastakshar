"""Paid order to sold piece against real Postgres, so SQL and triggers are exercised."""

from __future__ import annotations

import hashlib
import hmac
import os
from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.config import Settings
from app.db.migrate import apply_migrations
from app.deps import (
    CurrentArtisan,
    current_artisan,
    get_conn,
    get_http_client,
    get_redis,
    get_settings,
    get_storage,
)
from app.main import create_app
from tests.fakes import FakeRedis, FakeStorage

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")

KEY_SECRET = "checkout-db-secret"


@pytest.fixture(scope="module", autouse=True)
def _apply_schema_migrations() -> None:
    assert TEST_DATABASE_URL is not None
    apply_migrations(database_url=TEST_DATABASE_URL)


@pytest.fixture
def db() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    """One connection that is rolled back, so the shared test database stays empty."""
    assert TEST_DATABASE_URL is not None
    with psycopg.connect(TEST_DATABASE_URL, row_factory=dict_row) as conn:
        yield conn
        conn.rollback()


def test_paid_order_is_sold_only_after_haan(db: psycopg.Connection[dict[str, Any]]) -> None:
    razorpay_order_id = f"order_{uuid4().hex[:14]}"
    payment_id = f"pay_{uuid4().hex[:14]}"

    artisan = db.execute(
        "INSERT INTO artisans (phone, name_en, locale) VALUES (%s, %s, 'hi-IN') RETURNING *",
        (f"+9198{uuid4().int % 10**8:08d}", "Checkout Maker"),
    ).fetchone()
    piece = db.execute(
        "INSERT INTO pieces (artisan_id, title, price_inr, cost_floor_inr, stage)"
        " VALUES (%s, 'Dupatta', 2800, 1900, 'PUBLISHED') RETURNING *",
        (artisan["id"],),
    ).fetchone()

    def override_conn() -> Iterator[psycopg.Connection[dict[str, Any]]]:
        # Already inside the outer transaction, so this is a savepoint.
        with db.transaction():
            yield db

    def razorpay_api(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"id": razorpay_order_id, "amount": 280000, "currency": "INR"}
        )

    async def override_http() -> Any:
        async with httpx.AsyncClient(transport=httpx.MockTransport(razorpay_api)) as client:
            yield client

    redis = FakeRedis()
    settings = Settings(
        _env_file=None,
        app_env="test",
        razorpay_key_id="rzp_test_checkoutdb",
        razorpay_key_secret=KEY_SECRET,
    )
    app = create_app()
    app.dependency_overrides[get_conn] = override_conn
    app.dependency_overrides[get_http_client] = override_http
    app.dependency_overrides[get_redis] = lambda: redis
    app.dependency_overrides[get_storage] = lambda: FakeStorage()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[current_artisan] = lambda: CurrentArtisan.model_validate(artisan)

    signature = hmac.new(
        KEY_SECRET.encode(), f"{razorpay_order_id}|{payment_id}".encode(), hashlib.sha256
    ).hexdigest()

    with TestClient(app) as client:
        created = client.post(
            "/api/v1/public/checkout",
            json={"piece_id": str(piece["id"]), "buyer_name": "Asha", "buyer_contact": "a@b.test"},
        )
        assert created.status_code == 201, created.text

        verify_body = {
            "razorpay_order_id": razorpay_order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature,
        }
        paid = client.post("/api/v1/public/checkout/verify", json=verify_body)
        assert paid.status_code == 200, paid.text
        order_id = paid.json()["order_id"]
        again = client.post("/api/v1/public/checkout/verify", json=verify_body)
        assert again.json()["order_id"] == order_id

        count = db.execute(
            "SELECT count(*) AS n FROM proposals WHERE artisan_id = %s", (artisan["id"],)
        ).fetchone()
        assert count["n"] == 0

        asked = client.post(f"/api/v1/orders/{order_id}/request-acceptance")
        assert asked.status_code == 200, asked.text
        decided = client.post(
            "/api/v1/turn",
            json={"channel": "button", "proposal_id": asked.json()["id"], "decision": "HAAN"},
        )
        assert decided.status_code == 200, decided.text

    order = db.execute("SELECT status FROM orders WHERE id = %s", (order_id,)).fetchone()
    stage = db.execute("SELECT stage FROM pieces WHERE id = %s", (piece["id"],)).fetchone()
    assert order["status"] == "ACCEPTED"
    assert stage["stage"] == "SOLD"
