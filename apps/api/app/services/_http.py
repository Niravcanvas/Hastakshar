from __future__ import annotations

import asyncio
import json
import logging
import math
import random
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from app.services.errors import ServiceError

DEFAULT_TIMEOUT_SECONDS = 8.0
DEFAULT_MAX_RETRIES = 2

logger = logging.getLogger("app.services")


def parse_retry_after(value: str | None) -> float | None:
    """Parse an HTTP Retry-After header (seconds or HTTP-date) into delay seconds."""
    if not value:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    try:
        seconds = float(stripped)
    except ValueError:
        seconds = math.nan
    if math.isfinite(seconds) and seconds >= 0.0:
        return seconds
    try:
        target = parsedate_to_datetime(stripped)
    except (TypeError, ValueError):
        return None
    if target.tzinfo is None:
        target = target.replace(tzinfo=UTC)
    return max(0.0, (target - datetime.now(UTC)).total_seconds())


def compute_backoff(attempt: int, retry_after: str | None) -> float:
    """Return Retry-After delay if present, otherwise jittered exponential backoff."""
    parsed = parse_retry_after(retry_after)
    if parsed is not None:
        return parsed
    return 0.2 * (2**attempt) + random.uniform(0.0, 0.1)


def log_service_call(
    *,
    provider: str,
    step: str,
    latency_ms: int,
    ok: bool,
    status_code: int | None = None,
    attempt: int | None = None,
) -> None:
    """Emit structured JSON metadata without prompts, transcripts, or phone numbers."""
    payload: dict[str, Any] = {
        "provider": provider,
        "step": step,
        "latency_ms": latency_ms,
        "ok": ok,
    }
    if status_code is not None:
        payload["status_code"] = status_code
    if attempt is not None:
        payload["attempt"] = attempt
    level = logging.INFO if ok else logging.WARNING
    logger.log(level, json.dumps(payload, sort_keys=True))


async def _send_with_retries(
    client: httpx.AsyncClient,
    *,
    url: str,
    provider: str,
    step: str,
    error_cls: type[ServiceError],
    headers: dict[str, str] | None,
    json_body: dict[str, Any] | None,
    data: dict[str, Any] | None,
    files: dict[str, Any] | None,
    timeout: float,
    max_retries: int,
) -> httpx.Response:
    for attempt in range(max_retries + 1):
        started = time.monotonic()
        try:
            response = await client.post(
                url,
                headers=headers,
                json=json_body,
                data=data,
                files=files,
                timeout=timeout,
            )
        except httpx.HTTPError as exc:
            latency_ms = int((time.monotonic() - started) * 1000)
            log_service_call(
                provider=provider,
                step=step,
                latency_ms=latency_ms,
                ok=False,
                attempt=attempt + 1,
            )
            if attempt < max_retries:
                await asyncio.sleep(compute_backoff(attempt, None))
                continue
            raise error_cls(f"{provider} request failed after {max_retries + 1} attempts") from exc

        latency_ms = int((time.monotonic() - started) * 1000)
        if response.status_code == 429 or 500 <= response.status_code < 600:
            log_service_call(
                provider=provider,
                step=step,
                latency_ms=latency_ms,
                ok=False,
                status_code=response.status_code,
                attempt=attempt + 1,
            )
            if attempt < max_retries:
                delay = compute_backoff(attempt, response.headers.get("Retry-After"))
                await asyncio.sleep(delay)
                continue
            raise error_cls(
                f"{provider} returned HTTP {response.status_code} after {max_retries + 1} attempts"
            )

        if response.status_code >= 400:
            log_service_call(
                provider=provider,
                step=step,
                latency_ms=latency_ms,
                ok=False,
                status_code=response.status_code,
                attempt=attempt + 1,
            )
            raise error_cls(f"{provider} returned HTTP {response.status_code}")

        log_service_call(
            provider=provider,
            step=step,
            latency_ms=latency_ms,
            ok=True,
            status_code=response.status_code,
            attempt=attempt + 1,
        )
        return response

    raise error_cls(f"{provider} request exhausted retries")


async def post_with_retries(
    *,
    url: str,
    provider: str,
    step: str,
    error_cls: type[ServiceError],
    client: httpx.AsyncClient | None = None,
    headers: dict[str, str] | None = None,
    json_body: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
    files: dict[str, Any] | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> httpx.Response:
    """POST to an upstream HTTP API with bounded retries and Retry-After handling."""
    if client is not None:
        return await _send_with_retries(
            client,
            url=url,
            provider=provider,
            step=step,
            error_cls=error_cls,
            headers=headers,
            json_body=json_body,
            data=data,
            files=files,
            timeout=timeout,
            max_retries=max_retries,
        )
    async with httpx.AsyncClient(timeout=timeout) as owned_client:
        return await _send_with_retries(
            owned_client,
            url=url,
            provider=provider,
            step=step,
            error_cls=error_cls,
            headers=headers,
            json_body=json_body,
            data=data,
            files=files,
            timeout=timeout,
            max_retries=max_retries,
        )
