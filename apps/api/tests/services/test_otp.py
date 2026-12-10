from __future__ import annotations

import base64
import inspect
import json
import logging
from urllib.parse import parse_qs
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException

from app import deps as app_deps
from app.config import Settings
from app.services.otp import MSG91OTP, DemoModeOTP, OTPUnavailable, TwilioOTP
from app.services.otp.codes import hash_code, new_code, verify_code


def test_new_code_is_6_digits() -> None:
    codes = {new_code() for _ in range(25)}
    for code in codes:
        assert len(code) == 6
        assert code.isdigit()
    assert len(codes) > 1


def test_hash_and_verify_code_constant_time() -> None:
    cid1 = uuid4()
    cid2 = uuid4()
    secret = "test-jwt-secret"

    digest1 = hash_code(cid1, "042198", secret=secret)
    digest2 = hash_code(cid2, "042198", secret=secret)
    assert digest1 != digest2
    assert len(digest1) == 64

    assert verify_code(cid1, "042198", digest1, secret=secret) is True
    assert verify_code(cid1, "042199", digest1, secret=secret) is False
    assert verify_code(cid2, "042198", digest1, secret=secret) is False
    assert verify_code(cid1, "042198", digest1, secret="wrong-secret") is False
    assert verify_code(cid1, "042198", "", secret=secret) is False

    src = inspect.getsource(verify_code)
    assert "compare_digest" in src


async def test_demo_mode_otp_construction_and_production_refusal(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.services")

    with pytest.raises(OTPUnavailable):
        DemoModeOTP(
            Settings(
                _env_file=None,
                app_env="production",
                demo_mode=True,
                demo_otp="123456",
            )
        )

    with pytest.raises(OTPUnavailable):
        DemoModeOTP(
            Settings(
                _env_file=None,
                app_env="development",
                demo_mode=False,
                demo_otp="123456",
            )
        )

    with pytest.raises(OTPUnavailable):
        DemoModeOTP(
            Settings(
                _env_file=None,
                app_env="development",
                demo_mode=True,
                demo_otp="",
            )
        )

    provider = DemoModeOTP(
        Settings(
            _env_file=None,
            app_env="development",
            demo_mode=True,
            demo_otp="123456",
        )
    )
    assert provider.code == "123456"
    await provider.send("+919876543210", "123456")
    assert "+919876543210" not in caplog.text
    assert "123456" not in caplog.text



async def test_twilio_otp_sends_own_code_without_logging_pii(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.services")
    captured: list[tuple[str, dict[str, str], dict[str, list[str]]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = parse_qs(request.content.decode("utf-8"))
        captured.append((str(request.url), dict(request.headers), body))
        return httpx.Response(201, json={"sid": "SM123"})

    settings = Settings(
        _env_file=None,
        app_env="production",
        jwt_secret="prod-secret",
        otp_provider="twilio",
        twilio_account_sid="AC123",
        twilio_auth_token="tok456",
        twilio_from_number="+15550001111",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = app_deps.get_otp(settings, client)
        assert isinstance(provider, TwilioOTP)
        assert provider.is_mock is False
        await provider.send("+919876543210", "482910")

    assert len(captured) == 1
    url, headers, form = captured[0]
    assert url == "https://api.twilio.com/2010-04-01/Accounts/AC123/Messages.json"
    expected_auth = base64.b64encode(b"AC123:tok456").decode("ascii")
    assert headers["authorization"] == f"Basic {expected_auth}"
    assert form["To"] == ["+919876543210"]
    assert form["From"] == ["+15550001111"]
    assert "482910" in form["Body"][0]
    assert "+919876543210" not in caplog.text
    assert "482910" not in caplog.text


async def test_msg91_otp_sends_own_code_without_logging_pii(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.services")
    captured: list[tuple[str, dict[str, str], dict[str, object]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append((str(request.url), dict(request.headers), json.loads(request.content)))
        return httpx.Response(200, json={"type": "success", "message": "ok"})

    settings = Settings(
        _env_file=None,
        app_env="production",
        jwt_secret="prod-secret",
        otp_provider="msg91",
        msg91_auth_key="auth-key-1",
        msg91_template_id="tmpl-1",
        msg91_sender_id="HSTAKR",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = app_deps.get_otp(settings, client)
        assert isinstance(provider, MSG91OTP)
        assert provider.is_mock is False
        await provider.send("+919876543210", "739104")

    assert len(captured) == 1
    url, headers, payload = captured[0]
    assert url == "https://control.msg91.com/api/v5/flow/"
    assert headers["authkey"] == "auth-key-1"
    assert payload == {
        "template_id": "tmpl-1",
        "short_url": "0",
        "sender": "HSTAKR",
        "recipients": [{"mobiles": "919876543210", "var1": "739104"}],
    }
    assert "+919876543210" not in caplog.text
    assert "739104" not in caplog.text


async def test_msg91_otp_rejects_api_error_payload() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"type": "error", "message": "Invalid template"})

    settings = Settings(
        _env_file=None,
        otp_provider="msg91",
        msg91_auth_key="auth-key-1",
        msg91_template_id="tmpl-1",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = MSG91OTP(settings, client=client)
        with pytest.raises(OTPUnavailable):
            await provider.send("+919876543210", "739104")


def test_otp_missing_config_fails_without_demo_fallback() -> None:
    with pytest.raises(OTPUnavailable):
        TwilioOTP(
            Settings(
                _env_file=None,
                demo_mode=True,
                demo_otp="123456",
                otp_provider="twilio",
            )
        )
    with pytest.raises(OTPUnavailable):
        MSG91OTP(
            Settings(
                _env_file=None,
                demo_mode=True,
                demo_otp="123456",
                otp_provider="msg91",
            )
        )

    for provider_name in ("twilio", "msg91", "unknown"):
        cfg = Settings(
            _env_file=None,
            demo_mode=True,
            demo_otp="123456",
            otp_provider=provider_name,
        )
        with pytest.raises(HTTPException) as exc_info:
            app_deps.get_otp(cfg)
        assert exc_info.value.status_code == 503
