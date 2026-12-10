from __future__ import annotations

import hashlib
import hmac
import ipaddress
import re
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

from app.services._http import DEFAULT_TIMEOUT_SECONDS, log_service_call, post_with_retries
from app.services.errors import WhatsAppMediaError, WhatsAppUnavailable

_META_GRAPH_BASE = "https://graph.facebook.com/v21.0"
_META_MEDIA_DOMAINS = frozenset(
    {
        "fbsbx.com",
        "fbcdn.net",
        "facebook.com",
        "whatsapp.net",
        "whatsapp.com",
    }
)
_MEDIA_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,256}$")
_E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")
_MAX_MEDIA_REDIRECTS = 2
_MAX_WHATSAPP_TEXT_CHARS = 4096

UNKNOWN_SENDER_REPLY = (
    "Please sign up and complete your profile on the Hastakshar web app before messaging here."
)


@dataclass(frozen=True, slots=True)
class WhatsAppConfig:
    """Validated WhatsApp Cloud API configuration."""

    verify_token: str
    app_secret: str
    access_token: str
    phone_number_id: str


def validate_whatsapp_config(settings: Any) -> WhatsAppConfig:
    """Validate all four WhatsApp Cloud API settings or raise WhatsAppUnavailable."""
    verify_token = str(getattr(settings, "whatsapp_verify_token", "") or "").strip()
    app_secret = str(getattr(settings, "whatsapp_app_secret", "") or "").strip()
    access_token = str(getattr(settings, "whatsapp_access_token", "") or "").strip()
    phone_number_id = str(getattr(settings, "whatsapp_phone_number_id", "") or "").strip()
    if not verify_token or not app_secret or not access_token or not phone_number_id:
        raise WhatsAppUnavailable("WhatsApp Cloud API is not configured")
    return WhatsAppConfig(
        verify_token=verify_token,
        app_secret=app_secret,
        access_token=access_token,
        phone_number_id=phone_number_id,
    )


def verify_verify_token(
    *,
    mode: str | None,
    token: str | None,
    expected_token: str,
) -> bool:
    """Verify Meta GET handshake hub.mode and hub.verify_token in constant time."""
    clean_mode = (mode or "").strip()
    clean_token = (token or "").strip()
    clean_expected = expected_token.strip()
    if clean_mode != "subscribe" or not clean_token or not clean_expected:
        return False
    return hmac.compare_digest(
        clean_token.encode("utf-8"),
        clean_expected.encode("utf-8"),
    )


def verify_webhook_signature(
    *,
    raw_body: bytes,
    signature_header: str | None,
    app_secret: str,
) -> bool:
    """Verify Meta X-Hub-Signature-256 (HMAC-SHA256 over raw_body) in constant time."""
    clean_sig = (signature_header or "").strip()
    clean_secret = app_secret.strip()
    if not raw_body or not clean_sig or not clean_secret:
        return False
    if not clean_sig.startswith("sha256="):
        return False
    provided_hex = clean_sig[7:].strip().lower()
    expected_hex = hmac.new(
        clean_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(
        expected_hex.encode("utf-8"),
        provided_hex.encode("utf-8"),
    )


def normalize_whatsapp_phone(raw_from: str | None) -> str | None:
    """Normalize a WhatsApp sender number (digits or +digits) into E.164 or None."""
    if not raw_from:
        return None
    digits = "".join(ch for ch in raw_from.strip() if ch.isdigit())
    if not digits:
        return None
    candidate = f"+{digits}"
    if not _E164_RE.fullmatch(candidate):
        return None
    return candidate


def is_meta_media_url(url: str) -> bool:
    """Return True only for HTTPS URLs hosted on Meta/WhatsApp domains."""
    try:
        parsed = urlparse(url.strip())
    except Exception:
        return False
    if parsed.scheme.lower() != "https":
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    if parsed.port not in (None, 443):
        return False
    host = (parsed.hostname or "").rstrip(".").lower()
    if not host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return any(host == domain or host.endswith(f".{domain}") for domain in _META_MEDIA_DOMAINS)


def _normalize_media_mime(raw_mime: str | None) -> str:
    if not raw_mime:
        return "audio/ogg"
    base = raw_mime.split(";", 1)[0].strip().lower()
    return base or "audio/ogg"


class WhatsAppClient:
    """Async Meta WhatsApp Cloud API client over httpx."""

    def __init__(
        self,
        settings: Any,
        *,
        client: httpx.AsyncClient | None = None,
        base_url: str = _META_GRAPH_BASE,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._config = validate_whatsapp_config(settings)
        self._client = client
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    @property
    def phone_number_id(self) -> str:
        """Configured Meta WhatsApp phone number ID."""
        return self._config.phone_number_id

    def verify_challenge(self, *, mode: str | None, token: str | None) -> bool:
        """Verify GET webhook subscription challenge in constant time."""
        return verify_verify_token(
            mode=mode,
            token=token,
            expected_token=self._config.verify_token,
        )

    def verify_signature(self, *, raw_body: bytes, signature_header: str | None) -> bool:
        """Verify POST X-Hub-Signature-256 against raw request bytes in constant time."""
        return verify_webhook_signature(
            raw_body=raw_body,
            signature_header=signature_header,
            app_secret=self._config.app_secret,
        )

    async def send_text(self, *, to_phone: str, body: str) -> str | None:
        """Send a WhatsApp text reply via Graph API and return the sent message id."""
        clean_body = body.strip()
        if not clean_body:
            raise ValueError("WhatsApp message body must not be empty")
        digits_to = to_phone.strip().lstrip("+")
        if not digits_to or not digits_to.isdigit():
            raise ValueError("Recipient phone must contain digits")

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": digits_to,
            "type": "text",
            "text": {
                "preview_url": False,
                "body": clean_body[:_MAX_WHATSAPP_TEXT_CHARS],
            },
        }
        response = await post_with_retries(
            url=f"{self._base_url}/{self._config.phone_number_id}/messages",
            provider="whatsapp",
            step="whatsapp.send_message",
            error_cls=WhatsAppUnavailable,
            client=self._client,
            headers={
                "Authorization": f"Bearer {self._config.access_token}",
                "Content-Type": "application/json",
            },
            json_body=payload,
            timeout=self._timeout,
        )
        try:
            data = response.json()
        except Exception as exc:
            raise WhatsAppUnavailable("WhatsApp send response was not valid JSON") from exc
        if not isinstance(data, dict):
            raise WhatsAppUnavailable("WhatsApp send response was not a JSON object")
        messages = data.get("messages")
        if isinstance(messages, list) and messages and isinstance(messages[0], dict):
            msg_id = str(messages[0].get("id") or "").strip()
            return msg_id or None
        return None

    async def _get_with_client(
        self,
        client: httpx.AsyncClient,
        *,
        media_id: str,
        max_bytes: int,
    ) -> tuple[bytes, str]:
        headers = {"Authorization": f"Bearer {self._config.access_token}"}
        meta_url = f"{self._base_url}/{media_id}"
        started = time.monotonic()
        try:
            meta_resp = await client.get(
                meta_url,
                headers=headers,
                follow_redirects=False,
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            log_service_call(
                provider="whatsapp",
                step="whatsapp.media_meta",
                latency_ms=int((time.monotonic() - started) * 1000),
                ok=False,
            )
            raise WhatsAppMediaError("Failed to fetch WhatsApp media metadata") from exc

        latency_ms = int((time.monotonic() - started) * 1000)
        if meta_resp.status_code != 200:
            log_service_call(
                provider="whatsapp",
                step="whatsapp.media_meta",
                latency_ms=latency_ms,
                ok=False,
                status_code=meta_resp.status_code,
            )
            raise WhatsAppMediaError(
                f"WhatsApp media metadata returned HTTP {meta_resp.status_code}"
            )
        log_service_call(
            provider="whatsapp",
            step="whatsapp.media_meta",
            latency_ms=latency_ms,
            ok=True,
            status_code=meta_resp.status_code,
        )

        try:
            meta = meta_resp.json()
        except Exception as exc:
            raise WhatsAppMediaError("WhatsApp media metadata was not valid JSON") from exc
        if not isinstance(meta, dict):
            raise WhatsAppMediaError("WhatsApp media metadata must be a JSON object")

        raw_file_size = meta.get("file_size")
        if (
            isinstance(raw_file_size, int)
            and not isinstance(raw_file_size, bool)
            and raw_file_size > max_bytes
        ):
            raise WhatsAppMediaError("WhatsApp media exceeds maximum allowed size")

        media_url = str(meta.get("url") or "").strip()
        if not media_url or not is_meta_media_url(media_url):
            raise WhatsAppMediaError("WhatsApp media URL host is not an allowed Meta host")

        meta_mime = meta.get("mime_type") if isinstance(meta.get("mime_type"), str) else None

        current_url = media_url
        for _ in range(_MAX_MEDIA_REDIRECTS + 1):
            if not is_meta_media_url(current_url):
                raise WhatsAppMediaError("WhatsApp media URL host is not an allowed Meta host")
            dl_started = time.monotonic()
            try:
                async with client.stream(
                    "GET",
                    current_url,
                    headers=headers,
                    follow_redirects=False,
                    timeout=self._timeout,
                ) as dl_resp:
                    dl_latency = int((time.monotonic() - dl_started) * 1000)
                    if dl_resp.status_code in {301, 302, 303, 307, 308}:
                        location = dl_resp.headers.get("location") or ""
                        next_url = urljoin(current_url, location)
                        log_service_call(
                            provider="whatsapp",
                            step="whatsapp.media_download",
                            latency_ms=dl_latency,
                            ok=False,
                            status_code=dl_resp.status_code,
                        )
                        if not location or not is_meta_media_url(next_url):
                            raise WhatsAppMediaError(
                                "WhatsApp media redirect target is not an allowed Meta host"
                            )
                        current_url = next_url
                        continue

                    if dl_resp.status_code != 200:
                        log_service_call(
                            provider="whatsapp",
                            step="whatsapp.media_download",
                            latency_ms=dl_latency,
                            ok=False,
                            status_code=dl_resp.status_code,
                        )
                        raise WhatsAppMediaError(
                            f"WhatsApp media download returned HTTP {dl_resp.status_code}"
                        )

                    content_length_raw = dl_resp.headers.get("content-length")
                    if content_length_raw is not None:
                        try:
                            content_length = int(content_length_raw)
                        except ValueError:
                            content_length = -1
                        if content_length > max_bytes:
                            log_service_call(
                                provider="whatsapp",
                                step="whatsapp.media_download",
                                latency_ms=dl_latency,
                                ok=False,
                                status_code=dl_resp.status_code,
                            )
                            raise WhatsAppMediaError("WhatsApp media exceeds maximum allowed size")

                    buf = bytearray()
                    async for chunk in dl_resp.aiter_bytes():
                        buf.extend(chunk)
                        if len(buf) > max_bytes:
                            log_service_call(
                                provider="whatsapp",
                                step="whatsapp.media_download",
                                latency_ms=int((time.monotonic() - dl_started) * 1000),
                                ok=False,
                                status_code=dl_resp.status_code,
                            )
                            raise WhatsAppMediaError("WhatsApp media exceeds maximum allowed size")

                    if not buf:
                        raise WhatsAppMediaError("WhatsApp media body is empty")

                    log_service_call(
                        provider="whatsapp",
                        step="whatsapp.media_download",
                        latency_ms=int((time.monotonic() - dl_started) * 1000),
                        ok=True,
                        status_code=dl_resp.status_code,
                    )
                    header_mime = dl_resp.headers.get("content-type")
                    resolved_mime = _normalize_media_mime(meta_mime or header_mime)
                    if not resolved_mime.startswith("audio/"):
                        raise WhatsAppMediaError("WhatsApp media is not an audio content type")
                    return bytes(buf), resolved_mime
            except httpx.HTTPError as exc:
                log_service_call(
                    provider="whatsapp",
                    step="whatsapp.media_download",
                    latency_ms=int((time.monotonic() - dl_started) * 1000),
                    ok=False,
                )
                raise WhatsAppMediaError("WhatsApp media download failed") from exc

        raise WhatsAppMediaError("Too many redirects downloading WhatsApp media")

    async def download_media(self, media_id: str, *, max_bytes: int) -> tuple[bytes, str]:
        """Download voice media from Meta Graph API with host and byte-size enforcement."""
        clean_id = media_id.strip()
        if not _MEDIA_ID_RE.fullmatch(clean_id):
            raise WhatsAppMediaError("Invalid WhatsApp media identifier")
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")

        if self._client is not None:
            return await self._get_with_client(
                self._client,
                media_id=clean_id,
                max_bytes=max_bytes,
            )
        async with httpx.AsyncClient(timeout=self._timeout) as owned_client:
            return await self._get_with_client(
                owned_client,
                media_id=clean_id,
                max_bytes=max_bytes,
            )
