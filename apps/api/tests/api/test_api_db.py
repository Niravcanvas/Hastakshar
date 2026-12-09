from __future__ import annotations

import io
import os
from collections.abc import Iterator
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.db.migrate import apply_migrations
from app.deps import get_conn, get_otp, get_redis, get_settings, get_storage
from app.main import create_app
from tests.api.conftest import FakeSettings
from tests.fakes import FakeOTP, FakeRedis, FakeStorage

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL is not set",
)


@pytest.fixture(scope="module", autouse=True)
def _apply_schema_migrations() -> None:
    assert TEST_DATABASE_URL is not None
    apply_migrations(database_url=TEST_DATABASE_URL)


@pytest.fixture
def db_conn() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    assert TEST_DATABASE_URL is not None
    with psycopg.connect(TEST_DATABASE_URL, row_factory=dict_row) as conn:
        yield conn
        conn.rollback()


def test_migration_0003_recorded_and_tables_exist(
    db_conn: psycopg.Connection[dict[str, Any]],
) -> None:
    rows = db_conn.execute(
        "SELECT filename FROM schema_migrations ORDER BY filename"
    ).fetchall()
    filenames = {row["filename"] for row in rows}
    assert "0003_real_data.sql" in filenames

    for table_name in ("otp_challenges", "auth_sessions", "state_wages"):
        row = db_conn.execute(
            "SELECT to_regclass(%s) AS reg",
            (table_name,),
        ).fetchone()
        assert row is not None and row["reg"] == table_name


def test_api_end_to_end_against_postgres(
    db_conn: psycopg.Connection[dict[str, Any]],
) -> None:
    redis = FakeRedis()
    storage = FakeStorage()
    otp = FakeOTP(mock=True)
    admin_phone = "+919900001234"
    settings = FakeSettings(admin_phones=admin_phone)

    app = create_app()

    def override_conn() -> Iterator[psycopg.Connection[dict[str, Any]]]:
        yield db_conn

    async def override_redis() -> FakeRedis:
        return redis

    app.dependency_overrides[get_conn] = override_conn
    app.dependency_overrides[get_redis] = override_redis
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_otp] = lambda: otp
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as client:
        req = client.post("/api/v1/auth/otp/request", json={"phone": admin_phone})
        assert req.status_code == 202
        cid = req.json()["challenge_id"]

        ver = client.post(
            "/api/v1/auth/otp/verify",
            json={"challenge_id": cid, "code": "123456"},
        )
        assert ver.status_code == 200
        token = ver.json()["session_token"]
        headers = {"Authorization": f"Bearer {token}"}

        piece = client.post(
            "/api/v1/pieces",
            headers=headers,
            json={"title": "Postgres Tested Piece"},
        )
        assert piece.status_code == 201

        csv_bytes = (
            b"craft,material,size,price_inr,source,source_url,observed_at\n"
            b"Ikat,Cotton,2.5m,2600,ondc,https://ondc.example,2026-11-01\n"
        )
        imp = client.post(
            "/api/v1/admin/comparables/import",
            headers=headers,
            files={"file": ("c.csv", io.BytesIO(csv_bytes), "text/csv")},
        )
        assert imp.status_code == 200
        assert imp.json()["imported"] == 1

        band = client.get(
            "/api/v1/market/band?craft=Ikat&material=Cotton",
            headers=headers,
        )
        assert band.status_code == 200
        assert band.json()["n"] == 1
        assert band.json()["band"]["median"] == "2600"

        overview = client.get("/api/v1/admin/overview", headers=headers)
        assert overview.status_code == 200
        assert overview.json()["proposals_total"] == 0
