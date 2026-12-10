from __future__ import annotations

from typing import Any

import httpx

from app.config import Settings
from app.services._http import DEFAULT_TIMEOUT_SECONDS, post_with_retries
from app.services.errors import OTPUnavailable

MSG91_FLOW_URL = "https://control.msg91.com/api/v5/flow/"


class MSG91OTP:
    """OTP delivery via MSG91 Flow v5 SMS API."""

    is_mock: bool = False

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._auth_key = settings.msg91_auth_key.strip()
        self._template_id = settings.msg91_template_id.strip()
        self._sender_id = settings.msg91_sender_id.strip()
        if not self._auth_key or not self._template_id:
            raise OTPUnavailable("MSG91 OTP requires MSG91_AUTH_KEY and MSG91_TEMPLATE_ID")
        self._client = client
        self._timeout = timeout

    async def send(self, phone: str, code: str) -> None:
        """Send an OTP code via MSG91 Flow API without logging phone numbers or codes."""
        clean_phone = phone.strip()
        clean_code = code.strip()
        if not clean_phone or not clean_code:
            raise OTPUnavailable("Phone and OTP code must not be empty")

        mobiles = clean_phone.lstrip("+")
        if not mobiles:
            raise OTPUnavailable("Phone number must not be empty")

        payload: dict[str, Any] = {
            "template_id": self._template_id,
            "short_url": "0",
            "recipients": [
                {
                    "mobiles": mobiles,
                    "var1": clean_code,
                }
            ],
        }
        if self._sender_id:
            payload["sender"] = self._sender_id

        response = await post_with_retries(
            url=MSG91_FLOW_URL,
            provider="msg91_otp",
            step="otp.send",
            error_cls=OTPUnavailable,
            client=self._client,
            headers={
                "authkey": self._auth_key,
                "accept": "application/json",
            },
            json_body=payload,
            timeout=self._timeout,
        )
        try:
            body = response.json()
        except ValueError:
            return
        if isinstance(body, dict) and str(body.get("type", "")).strip().lower() == "error":
            raise OTPUnavailable("MSG91 OTP delivery rejected")
