from __future__ import annotations

from app.config import Settings
from app.services._http import log_service_call
from app.services.errors import OTPUnavailable


class DemoModeOTP:
    """Development/test OTP provider using a fixed DEMO_OTP without network calls."""

    is_mock: bool = True

    def __init__(self, settings: Settings) -> None:
        if settings.app_env == "production":
            raise OTPUnavailable("DemoModeOTP is forbidden when APP_ENV=production")
        if not settings.demo_mode:
            raise OTPUnavailable("DemoModeOTP requires DEMO_MODE=true")
        if not settings.demo_otp.strip():
            raise OTPUnavailable("DEMO_OTP must be configured when DEMO_MODE=true")
        self._demo_otp = settings.demo_otp.strip()

    @property
    def code(self) -> str:
        """Return the configured fixed demo OTP code."""
        return self._demo_otp

    async def send(self, phone: str, code: str) -> None:
        """Accept a demo OTP delivery request without sending or logging PII/secrets."""
        if not phone.strip() or not code.strip():
            raise OTPUnavailable("Phone and OTP code must not be empty")
        log_service_call(
            provider="demo_otp",
            step="otp.send",
            latency_ms=0,
            ok=True,
        )
