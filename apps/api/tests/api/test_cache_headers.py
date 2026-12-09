from __future__ import annotations

from tests.api.conftest import ApiHarness
from tests.fakes import seed_artisan_with_session

PUBLIC_CACHE = "public, max-age=60, s-maxage=300, stale-while-revalidate=600"
PRIVATE_NO_STORE = "private, no-store"


def test_public_anonymous_get_is_publicly_cacheable(api_harness: ApiHarness) -> None:
    pieces_resp = api_harness.client.get("/api/v1/public/pieces")
    assert pieces_resp.status_code == 200
    assert pieces_resp.headers["cache-control"] == PUBLIC_CACHE

    key_resp = api_harness.client.get("/api/v1/public/provenance/key")
    assert key_resp.status_code == 200
    assert key_resp.headers["cache-control"] == PUBLIC_CACHE


def test_public_get_with_auth_or_cookie_is_no_store(api_harness: ApiHarness) -> None:
    _, token = seed_artisan_with_session(api_harness.db, phone="+919800000091")

    auth_resp = api_harness.client.get(
        "/api/v1/public/pieces",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert auth_resp.status_code == 200
    assert auth_resp.headers["cache-control"] == PRIVATE_NO_STORE

    cookie_resp = api_harness.client.get(
        "/api/v1/public/pieces",
        headers={"Cookie": "session=abc"},
    )
    assert cookie_resp.status_code == 200
    assert cookie_resp.headers["cache-control"] == PRIVATE_NO_STORE


def test_error_responses_are_never_cached(api_harness: ApiHarness) -> None:
    not_found = api_harness.client.get(
        "/api/v1/public/pieces/00000000-0000-0000-0000-000000000000"
    )
    assert not_found.status_code == 404
    assert not_found.headers["cache-control"] == PRIVATE_NO_STORE

    unauth = api_harness.client.get("/api/v1/me")
    assert unauth.status_code == 401
    assert unauth.headers["cache-control"] == PRIVATE_NO_STORE


def test_authenticated_admin_post_and_health_are_no_store(api_harness: ApiHarness) -> None:
    _, artisan_token = seed_artisan_with_session(api_harness.db, phone="+919800000092")
    me_resp = api_harness.client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {artisan_token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.headers["cache-control"] == PRIVATE_NO_STORE

    post_resp = api_harness.client.post(
        "/api/v1/pieces",
        json={"title": "Handwoven Scarf"},
        headers={"Authorization": f"Bearer {artisan_token}"},
    )
    assert post_resp.status_code == 201
    assert post_resp.headers["cache-control"] == PRIVATE_NO_STORE

    _, admin_token = seed_artisan_with_session(api_harness.db, phone="+919999999999")
    admin_resp = api_harness.client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_resp.status_code == 200
    assert admin_resp.headers["cache-control"] == PRIVATE_NO_STORE

    health_resp = api_harness.client.get("/healthz")
    assert health_resp.status_code == 200
    assert health_resp.headers["cache-control"] == PRIVATE_NO_STORE
