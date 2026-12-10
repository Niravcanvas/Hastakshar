import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def test_healthz_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/webhooks/whatsapp"),
        ("POST", "/webhooks/whatsapp"),
    ],
)
def test_unconfigured_whatsapp_webhook_returns_503(
    method: str,
    path: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.config import get_settings

    for var in (
        "WHATSAPP_VERIFY_TOKEN",
        "WHATSAPP_APP_SECRET",
        "WHATSAPP_ACCESS_TOKEN",
        "WHATSAPP_PHONE_NUMBER_ID",
    ):
        monkeypatch.setenv(var, "")
    get_settings.cache_clear()
    try:
        client = TestClient(create_app())
        response = client.request(method, path)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "upstream_unavailable"
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/inquiries"),
        ("GET", "/api/v1/orders"),
        ("POST", "/api/v1/turn"),
    ],
)
def test_protected_routes_require_auth_without_token(method: str, path: str) -> None:
    client = TestClient(create_app())
    kwargs = {"json": {"text": "namaste"}} if path.endswith("/turn") else {}
    response = client.request(method, path, **kwargs)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"
