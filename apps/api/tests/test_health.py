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
        ("POST", "/webhooks/whatsapp"),
    ],
)
def test_placeholder_routes_return_501(method: str, path: str) -> None:
    client = TestClient(create_app())
    response = client.request(method, path)
    assert response.status_code == 501
    assert response.json() == {"error": {"code": "not_implemented", "message": "not implemented"}}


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
