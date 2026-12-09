from __future__ import annotations

import inspect
import logging
from uuid import uuid4

import pytest

from app.config import Settings
from app.services.otp import DemoModeOTP, OTPUnavailable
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
