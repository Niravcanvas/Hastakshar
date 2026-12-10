from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from app.deps import get_conn, get_otp, get_redis, get_settings, get_storage
from app.main import create_app
from tests.fakes import FakeConn, FakeOTP, FakeRedis, FakeStorage, InMemoryDB


@dataclass
class FakeSettings:
    """Test settings object matching fields read by app.deps."""

    app_env: str = "development"
    demo_mode: bool = True
    demo_otp: str = "123456"
    jwt_secret: str = "test-jwt-secret"
    admin_phones: str = "+919999999999"
    session_ttl_seconds: int = 3600
    otp_ttl_seconds: int = 600
    max_audio_bytes: int = 2 * 1024 * 1024
    max_photo_bytes: int = 8 * 1024 * 1024
    stt_min_confidence: float = 0.5
    redis_url: str = "redis://localhost:6379/0"
    provenance_key_path: str = ""
    gemini_api_key: str = ""
    trusted_proxies: tuple[str, ...] = ()
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    ondc_sandbox_enabled: bool = False


@dataclass
class ApiHarness:
    """Bundled FastAPI TestClient and in-memory fakes for API tests."""

    client: TestClient
    db: InMemoryDB
    conn: FakeConn
    redis: FakeRedis
    storage: FakeStorage
    otp: FakeOTP
    settings: FakeSettings


@pytest.fixture
def provenance_key_pair(tmp_path: Any) -> tuple[Ed25519PrivateKey, str]:
    """Generate a temporary Ed25519 key pair PEM file for provenance verification tests."""
    priv = Ed25519PrivateKey.generate()
    pem_bytes = priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    key_file = tmp_path / "provenance_ed25519.pem"
    key_file.write_bytes(pem_bytes)
    return priv, str(key_file)


@pytest.fixture
def api_harness(provenance_key_pair: tuple[Ed25519PrivateKey, str]) -> Iterator[ApiHarness]:
    """Create a TestClient wired to in-memory fakes via dependency_overrides."""
    _, key_path = provenance_key_pair
    db = InMemoryDB()
    conn = FakeConn(db)
    redis = FakeRedis()
    storage = FakeStorage()
    otp = FakeOTP(mock=True)
    settings = FakeSettings(provenance_key_path=key_path)

    app = create_app()

    def override_conn() -> Iterator[FakeConn]:
        yield conn

    async def override_redis() -> FakeRedis:
        return redis

    app.dependency_overrides[get_conn] = override_conn
    app.dependency_overrides[get_redis] = override_redis
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_otp] = lambda: otp
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as client:
        yield ApiHarness(
            client=client,
            db=db,
            conn=conn,
            redis=redis,
            storage=storage,
            otp=otp,
            settings=settings,
        )
