import pytest
from fastapi.testclient import TestClient

from app.config import Settings, validate_settings
from app.main import app


def _preflight(origin: str):
    return TestClient(app).options(
        "/api/v1/auth/otp/request",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )


def test_web_origin_may_call_the_api() -> None:
    response = _preflight("http://localhost:3000")
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_other_origins_are_refused() -> None:
    response = _preflight("https://example.invalid")
    assert "access-control-allow-origin" not in response.headers


def test_wildcard_origin_is_rejected_at_startup() -> None:
    with pytest.raises(ValueError):
        validate_settings(Settings(web_origin="*"))
