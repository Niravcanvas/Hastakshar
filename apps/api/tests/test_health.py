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
        ("POST", "/api/v1/auth/login"),
        ("POST", "/api/v1/turn"),
        ("GET", "/api/v1/pieces"),
        ("GET", "/api/v1/market"),
        ("GET", "/api/v1/inquiries"),
        ("GET", "/api/v1/orders"),
        ("GET", "/api/v1/story/demo-piece"),
        ("POST", "/webhooks/whatsapp"),
        ("GET", "/api/v1/admin/overview"),
    ],
)
def test_placeholder_routes_return_501(method: str, path: str) -> None:
    client = TestClient(create_app())
    response = client.request(method, path)
    assert response.status_code == 501
    assert response.json() == {"detail": "not implemented"}
