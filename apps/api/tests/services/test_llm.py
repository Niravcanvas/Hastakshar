from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from app.config import Settings
from app.services.llm import GroqLLM, LLMInvalidOutput, LLMUnavailable


class _IntentOut(BaseModel):
    intent: str
    confidence: float


def _settings(*, api_key: str = "test-groq-key") -> Settings:
    return Settings(_env_file=None, groq_api_key=api_key, groq_model="qwen/qwen3.8-27b")


def _groq_response(
    content: str,
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    return httpx.Response(
        status_code,
        headers=headers,
        json={"choices": [{"message": {"content": content}}]},
    )


async def test_groq_complete_json_success_and_think_stripping() -> None:
    captured: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-groq-key"
        captured.append(json.loads(request.content.decode("utf-8")))
        return _groq_response(
            "<think>internal chain of thought\nline 2</think>\n"
            '{"intent": "price", "confidence": 0.95}'
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        llm = GroqLLM(_settings(), client=client)
        result = await llm.complete_json(system="sys", user="usr", schema=_IntentOut)

    assert result == _IntentOut(intent="price", confidence=0.95)
    assert len(captured) == 1
    assert captured[0]["model"] == "qwen/qwen3.8-27b"
    assert captured[0]["response_format"] == {"type": "json_object"}


async def test_groq_complete_text_strips_think_blocks_and_never_logs_prompts(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.services")
    phone = "+919876543210"

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert "response_format" not in body
        return _groq_response("<think>reasoning</think>\nNamaste! Tell me about your saree.")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        llm = GroqLLM(_settings(), client=client)
        text = await llm.complete_text(system="sys", user=f"Caller phone is {phone}")

    assert text == "Namaste! Tell me about your saree."
    assert phone not in caplog.text
    assert "Caller phone" not in caplog.text


async def test_groq_retries_429_honouring_retry_after(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "1.5"}, json={"error": "rate_limit"})
        return _groq_response("Ready")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        llm = GroqLLM(_settings(), client=client)
        result = await llm.complete_text(system="sys", user="hi")

    assert result == "Ready"
    assert attempts == 2
    assert sleeps == [1.5]


async def test_groq_retries_5xx_then_succeeds_and_raises_after_exhaustion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_sleep(delay: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    attempts = 0

    def succeed_after_5xx(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts <= 2:
            return httpx.Response(503, json={"error": "unavailable"})
        return _groq_response("Recovered")

    client = httpx.AsyncClient(transport=httpx.MockTransport(succeed_after_5xx))
    async with client:
        llm = GroqLLM(_settings(), client=client)
        assert await llm.complete_text(system="sys", user="hi") == "Recovered"
    assert attempts == 3

    exhaust_attempts = 0

    def always_500(request: httpx.Request) -> httpx.Response:
        nonlocal exhaust_attempts
        exhaust_attempts += 1
        return httpx.Response(500, json={"error": "boom"})

    client2 = httpx.AsyncClient(transport=httpx.MockTransport(always_500))
    async with client2:
        llm2 = GroqLLM(_settings(), client=client2)
        with pytest.raises(LLMUnavailable):
            await llm2.complete_text(system="sys", user="hi")
    assert exhaust_attempts == 3


async def test_groq_invalid_json_repaired_then_invalid_twice_raises() -> None:
    calls: list[dict[str, Any]] = []

    def repair_handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        calls.append(payload)
        if len(calls) == 1:
            return _groq_response("{not valid json")
        return _groq_response('{"intent": "story", "confidence": 0.8}')

    client = httpx.AsyncClient(transport=httpx.MockTransport(repair_handler))
    async with client:
        llm = GroqLLM(_settings(), client=client)
        res = await llm.complete_json(system="sys", user="usr", schema=_IntentOut)

    assert res == _IntentOut(intent="story", confidence=0.8)
    assert len(calls) == 2
    assert len(calls[1]["messages"]) == 4
    assert "validation" in calls[1]["messages"][3]["content"].lower()

    twice_calls = 0

    def always_bad_schema(request: httpx.Request) -> httpx.Response:
        nonlocal twice_calls
        twice_calls += 1
        return _groq_response('{"wrong_field": true}')

    client2 = httpx.AsyncClient(transport=httpx.MockTransport(always_bad_schema))
    async with client2:
        llm2 = GroqLLM(_settings(), client=client2)
        with pytest.raises(LLMInvalidOutput):
            await llm2.complete_json(system="sys", user="usr", schema=_IntentOut)
    assert twice_calls == 2


async def test_groq_missing_key_raises_unavailable() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return _groq_response("nope")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        llm = GroqLLM(_settings(api_key=""), client=client)
        with pytest.raises(LLMUnavailable):
            await llm.complete_text(system="sys", user="usr")
        with pytest.raises(LLMUnavailable):
            await llm.complete_json(system="sys", user="usr", schema=_IntentOut)
    assert called is False
