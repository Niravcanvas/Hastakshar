from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from tests.api.conftest import ApiHarness
from tests.fakes import seed_artisan_with_session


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
