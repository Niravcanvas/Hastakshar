from __future__ import annotations

import base64

import httpx

from app.config import Settings
from app.services._http import DEFAULT_TIMEOUT_SECONDS, post_with_retries
from app.services.errors import OTPUnavailable

TWILIO_MESSAGES_URL_TEMPLATE = "https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"


class TwilioOTP:
    """OTP delivery via Twilio Programmable SMS Messages API."""

    is_mock: bool = False

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._account_sid = settings.twilio_account_sid.strip()
        self._auth_token = settings.twilio_auth_token.strip()
        self._from_number = settings.twilio_from_number.strip()
        if not self._account_sid or not self._auth_token or not self._from_number:
            raise OTPUnavailable(
                "Twilio OTP requires TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_FROM_NUMBER"
            )
        self._client = client
        self._timeout = timeout

    async def send(self, phone: str, code: str) -> None:
        """Send an OTP code via Twilio SMS without logging phone numbers or codes."""
        clean_phone = phone.strip()
        clean_code = code.strip()
        if not clean_phone or not clean_code:
            raise OTPUnavailable("Phone and OTP code must not be empty")

        credentials = f"{self._account_sid}:{self._auth_token}".encode()
        auth_header = base64.b64encode(credentials).decode("ascii")
        url = TWILIO_MESSAGES_URL_TEMPLATE.format(account_sid=self._account_sid)
        body_text = (
            f"Hastakshar Login OTP: {clean_code}\n"
            "Valid for 10 minutes. Do not share this code with anyone."
        )
        await post_with_retries(
            url=url,
            provider="twilio_otp",
            step="otp.send",
            error_cls=OTPUnavailable,
            client=self._client,
            headers={"Authorization": f"Basic {auth_header}"},
            data={
                "To": clean_phone,
                "From": self._from_number,
                "Body": body_text,
            },
            timeout=self._timeout,
        )
