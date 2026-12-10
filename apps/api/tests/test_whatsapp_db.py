"""The WhatsApp approval gate against real Postgres, so SQL and constraints are exercised."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from collections.abc import Iterator
from decimal import Decimal
from typing import Any
from uuid import uuid4

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.config import Settings
from app.db.migrate import apply_migrations
from app.deps import get_conn, get_http_client, get_redis, get_settings, get_storage
from app.domain import pricing
from app.domain.approval import payload_hash
from app.main import create_app
from tests.fakes import FakeRedis, FakeStorage

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")

APP_SECRET = "whatsapp-db-secret"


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


def test_whatsapp_haan_counts_only_for_a_proposal_already_in_the_chat(
    db: psycopg.Connection[dict[str, Any]],
) -> None:
    phone = f"+9197{uuid4().int % 10**8:08d}"
    artisan = db.execute(
        "INSERT INTO artisans (phone, name_en, locale, craft, cluster)"
        " VALUES (%s, 'Maker', 'hi-IN', 'jamdani', 'Bengal') RETURNING *",
        (phone,),
    ).fetchone()
    piece = db.execute(
        "INSERT INTO pieces (artisan_id, title, price_inr, cost_floor_inr, stage)"
        " VALUES (%s, 'Dupatta', 2800, 1900, 'LISTING_OK') RETURNING *",
        (artisan["id"],),
    ).fetchone()
    cost_inputs = {
        "materials_inr": "500",
        "finishing_inr": "100",
        "loom_hours": "16",
        "overhead_inr": "100",
    }
    floor = pricing.cost_floor(
        pricing.CostInputs(**{key: Decimal(value) for key, value in cost_inputs.items()}),
        Decimal("75"),
    )
    payload = {
        "piece_id": str(piece["id"]),
        "cost_inputs": cost_inputs,
        "wage_rate_inr_hr": "75",
        "cost_floor_inr": str(floor),
        "price_inr": "2800",
        "band": None,
    }
    proposal = db.execute(
        "INSERT INTO proposals (artisan_id, piece_id, kind, payload, payload_hash,"
        " spoken_summary) VALUES (%s, %s, 'price', %s, %s, 'कीमत 2800 रुपये रखें?') RETURNING *",
        (artisan["id"], piece["id"], Jsonb(payload), payload_hash(payload)),
    ).fetchone()

    sent: list[str] = []

    def graph_api(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content)["text"]["body"])
        return httpx.Response(200, json={"messages": [{"id": f"wamid.out.{len(sent)}"}]})

    def override_conn() -> Iterator[psycopg.Connection[dict[str, Any]]]:
        with db.transaction():
            yield db

    async def override_http() -> Any:
        async with httpx.AsyncClient(transport=httpx.MockTransport(graph_api)) as client:
            yield client

    redis = FakeRedis()
    settings = Settings(
        _env_file=None,
        app_env="test",
        whatsapp_verify_token="verify",
        whatsapp_app_secret=APP_SECRET,
        whatsapp_access_token="access",
        whatsapp_phone_number_id="1234567890",
    )
    app = create_app()
    app.dependency_overrides[get_conn] = override_conn
    app.dependency_overrides[get_http_client] = override_http
    app.dependency_overrides[get_redis] = lambda: redis
    app.dependency_overrides[get_storage] = lambda: FakeStorage()
    app.dependency_overrides[get_settings] = lambda: settings

    def say_haan(client: TestClient, sent_at: int) -> None:
        message = {
            "from": phone.lstrip("+"),
            "id": f"wamid.{uuid4().hex}",
            "timestamp": str(sent_at),
            "type": "text",
            "text": {"body": "हाँ"},
        }
        body = json.dumps(
            {"entry": [{"changes": [{"field": "messages", "value": {"messages": [message]}}]}]}
        ).encode()
        signature = hmac.new(APP_SECRET.encode(), body, hashlib.sha256).hexdigest()
        response = client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"X-Hub-Signature-256": f"sha256={signature}"},
        )
        assert response.status_code == 200, response.text

    def approvals() -> list[dict[str, Any]]:
        return db.execute(
            "SELECT * FROM approvals WHERE artisan_id = %s", (artisan["id"],)
        ).fetchall()

    typed_before_delivery = int(time.time()) - 60
    with TestClient(app) as client:
        say_haan(client, int(time.time()))
        assert approvals() == []
        assert "कीमत 2800 रुपये रखें?" in sent[-1]

        # A second reply typed before the summary arrived must not count either.
        say_haan(client, typed_before_delivery)
        assert approvals() == []

        say_haan(client, int(time.time()) + 60)

    rows = approvals()
    assert len(rows) == 1
    assert rows[0]["channel"] == "whatsapp"
    assert rows[0]["payload_hash"] == proposal["payload_hash"]
    priced = db.execute("SELECT price_inr FROM pieces WHERE id = %s", (piece["id"],)).fetchone()
    assert priced["price_inr"] == Decimal("2800")
