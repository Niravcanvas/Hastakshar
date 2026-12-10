from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.config import Settings
from app.deps import get_conn, get_redis, get_settings
from app.main import create_app
from app.services.otp.codes import hash_code, verify_code
from tests.api.conftest import ApiHarness
from tests.fakes import FakeConn, FakeRedis, InMemoryDB, seed_artisan_with_session


def test_protected_routes_return_401_without_token(api_harness: ApiHarness) -> None:
    for method, path in (
        ("GET", "/api/v1/me"),
        ("PATCH", "/api/v1/me"),
        ("GET", "/api/v1/pieces"),
        ("POST", "/api/v1/pieces"),
        ("GET", f"/api/v1/pieces/{uuid4()}"),
        ("GET", "/api/v1/market/band"),
        ("POST", "/api/v1/auth/logout"),
        ("GET", "/api/v1/admin/overview"),
    ):
        resp = api_harness.client.request(method, path)
        assert resp.status_code == 401
        body = resp.json()
        assert body["error"]["code"] == "unauthenticated"
        assert isinstance(body["error"]["message"], str)


def test_otp_request_verify_create_artisan_and_logout(api_harness: ApiHarness) -> None:
    phone = "+919876543210"
    req_resp = api_harness.client.post("/api/v1/auth/otp/request", json={"phone": phone})
    assert req_resp.status_code == 202
    req_data = req_resp.json()
    assert req_data["mock"] is True
    assert req_data["expires_in"] == 600
    challenge_id = req_data["challenge_id"]
    assert api_harness.otp.sent == [(phone, "123456")]

    verify_resp = api_harness.client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge_id, "code": "123456"},
    )
    assert verify_resp.status_code == 200
    verify_data = verify_resp.json()
    assert verify_data["is_new"] is True
    assert verify_data["artisan"]["phone_masked"] == "+91******3210"
    assert verify_data["artisan"]["onboarded"] is False
    token = verify_data["session_token"]

    # Second OTP login for same phone returns is_new=False
    req2 = api_harness.client.post("/api/v1/auth/otp/request", json={"phone": phone}).json()
    verify2 = api_harness.client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": req2["challenge_id"], "code": "123456"},
    )
    assert verify2.status_code == 200
    assert verify2.json()["is_new"] is False

    # Logout revokes the first token
    logout_resp = api_harness.client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert logout_resp.status_code == 204
    me_after = api_harness.client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_after.status_code == 401
    assert me_after.json()["error"]["code"] == "unauthenticated"


def test_otp_request_rate_limits_after_3_requests(api_harness: ApiHarness) -> None:
    phone = "+919811111111"
    for _ in range(3):
        resp = api_harness.client.post("/api/v1/auth/otp/request", json={"phone": phone})
        assert resp.status_code == 202

    blocked = api_harness.client.post("/api/v1/auth/otp/request", json={"phone": phone})
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
    assert blocked.json()["error"]["code"] == "rate_limited"


def test_otp_verify_rate_limits_after_5_attempts(api_harness: ApiHarness) -> None:
    req = api_harness.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "+919822222222"},
    )
    challenge_id = req.json()["challenge_id"]

    for _ in range(5):
        bad = api_harness.client.post(
            "/api/v1/auth/otp/verify",
            json={"challenge_id": challenge_id, "code": "000000"},
        )
        assert bad.status_code == 401
        assert bad.json()["error"]["code"] == "unauthenticated"

    limited = api_harness.client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": challenge_id, "code": "123456"},
    )
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
    assert limited.json()["error"]["code"] == "rate_limited"


def test_otp_verify_rejects_expired_challenge(api_harness: ApiHarness) -> None:
    req = api_harness.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "+919833333333"},
    )
    cid = req.json()["challenge_id"]
    for row in api_harness.db.otp_challenges.values():
        if str(row["id"]) == cid:
            row["expires_at"] = datetime.now(UTC) - timedelta(seconds=10)

    resp = api_harness.client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": cid, "code": "123456"},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthenticated"


def test_me_get_and_patch_computes_onboarded(api_harness: ApiHarness) -> None:
    artisan, token = seed_artisan_with_session(
        api_harness.db,
        phone="+919844444444",
        name_en=None,
        craft=None,
    )
    artisan["name_native"] = None
    headers = {"Authorization": f"Bearer {token}"}

    initial = api_harness.client.get("/api/v1/me", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["onboarded"] is False
    assert initial.json()["wage_rate_inr_hr"] == "90"

    patched = api_harness.client.patch(
        "/api/v1/me",
        headers=headers,
        json={
            "name_native": "आशा ताई",
            "name_en": "Asha Tai",
            "locale": "mr-IN",
            "craft": "Paithani",
            "looms": 2,
            "wage_rate_inr_hr": "120.50",
        },
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["onboarded"] is True
    assert body["locale"] == "mr-IN"
    assert body["craft"] == "Paithani"
    assert body["looms"] == 2
    assert body["wage_rate_inr_hr"] == "120.5"

    bad_patch = api_harness.client.patch(
        "/api/v1/me",
        headers=headers,
        json={"phone": "+910000000000"},
    )
    assert bad_patch.status_code == 422
    assert bad_patch.json()["error"]["code"] == "validation_error"


def test_i4_otp_hmac_hash_session_ttl_and_no_default_demo_otp() -> None:
    db = InMemoryDB()
    conn = FakeConn(db)
    redis = FakeRedis()
    settings = Settings(
        _env_file=None,
        app_env="test",
        demo_mode=True,
        demo_otp="654321",
        jwt_secret="otp-hmac-secret",
        session_ttl_seconds=1200,
    )
    app = create_app()

    def override_conn() -> FakeConn:
        return conn

    async def override_redis() -> FakeRedis:
        return redis

    app.dependency_overrides[get_conn] = override_conn
    app.dependency_overrides[get_redis] = override_redis
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as client:
        phone = "+919855555555"
        req = client.post("/api/v1/auth/otp/request", json={"phone": phone})
        assert req.status_code == 202
        cid = UUID(req.json()["challenge_id"])

        stored = db.otp_challenges[cid]
        unsalted = hashlib.sha256(f"{phone}:654321".encode()).hexdigest()
        assert stored["code_hash"] != unsalted
        assert stored["code_hash"] == hash_code(cid, "654321", secret="otp-hmac-secret")
        assert verify_code(cid, "654321", stored["code_hash"], secret="otp-hmac-secret")

        before_verify = datetime.now(UTC)
        ver = client.post(
            "/api/v1/auth/otp/verify",
            json={"challenge_id": str(cid), "code": "654321"},
        )
        assert ver.status_code == 200
        expires_at = datetime.fromisoformat(ver.json()["expires_at"])
        delta = (expires_at - before_verify).total_seconds()
        assert 1190 <= delta <= 1210

        # Empty DEMO_OTP must fail with 503 rather than falling back to "123456".
        settings_empty = Settings(
            _env_file=None,
            app_env="test",
            demo_mode=True,
            demo_otp="",
            jwt_secret="otp-hmac-secret",
        )
        app.dependency_overrides[get_settings] = lambda: settings_empty
        bad_req = client.post("/api/v1/auth/otp/request", json={"phone": "+919866666666"})
        assert bad_req.status_code == 503
        assert bad_req.json()["error"]["code"] == "upstream_unavailable"


def test_i5_otp_verify_401_commits_increment_attempts_in_own_tx(
    api_harness: ApiHarness,
) -> None:
    req = api_harness.client.post(
        "/api/v1/auth/otp/request",
        json={"phone": "+919877777777"},
    )
    assert req.status_code == 202
    cid = UUID(req.json()["challenge_id"])
    tx_before = api_harness.conn.committed_tx_count

    bad = api_harness.client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": str(cid), "code": "000000"},
    )
    assert bad.status_code == 401
    assert api_harness.db.otp_challenges[cid]["attempts"] == 1
    assert api_harness.conn.committed_tx_count > tx_before
    assert api_harness.conn.rolled_back_tx_count == 0



def test_me_patch_days_and_wage_never_reverts_to_default(api_harness: ApiHarness) -> None:
    artisan, token = seed_artisan_with_session(
        api_harness.db,
        phone="+919855555555",
        name_en="Meera",
        craft="Jamdani",
    )
    artisan["wage_rate_inr_hr"] = "75"
    artisan["days_per_piece_default"] = 5
    headers = {"Authorization": f"Bearer {token}"}

    # Patching days_per_piece_default and wage_rate_inr_hr stores exact values.
    resp1 = api_harness.client.patch(
        "/api/v1/me",
        headers=headers,
        json={"days_per_piece_default": 4, "wage_rate_inr_hr": "120"},
    )
    assert resp1.status_code == 200
    assert resp1.json()["days_per_piece_default"] == 4
    assert resp1.json()["wage_rate_inr_hr"] == "120"

    # Patching days_per_piece_default alone does not reset wage_rate_inr_hr to 75.
    resp2 = api_harness.client.patch(
        "/api/v1/me",
        headers=headers,
        json={"days_per_piece_default": 6},
    )
    assert resp2.status_code == 200
    assert resp2.json()["days_per_piece_default"] == 6
    assert resp2.json()["wage_rate_inr_hr"] == "120"
