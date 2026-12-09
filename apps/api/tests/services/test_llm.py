from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from app.config import Settings
from app.services.llm import GeminiLLM, LLMInvalidOutput, LLMUnavailable
from app.services.llm.gemini import GEMINI_INTERACTIONS_URL


class _IntentOut(BaseModel):
    intent: str
    confidence: float


def _settings(*, api_key: str = "test-gemini-key") -> Settings:
    return Settings(_env_file=None, gemini_api_key=api_key, gemini_model="gemini-4-hydrogen")


def _gemini_response(
    content: str,
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    return httpx.Response(
        status_code,
        headers=headers,
        json={
            "steps": [
                {
                    "type": "model_output",
                    "content": [{"type": "text", "text": content}],
                }
            ]
        },
    )


async def test_gemini_complete_json_request_shape_and_validation() -> None:
    captured: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == GEMINI_INTERACTIONS_URL
        assert request.headers["x-goog-api-key"] == "test-gemini-key"
        assert "key=" not in str(request.url)
        captured.append(json.loads(request.content.decode("utf-8")))
        return _gemini_response(
            "<think>internal chain of thought</think>\n"
            '{"intent": "price", "confidence": 0.95}'
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        llm = GeminiLLM(_settings(), client=client)
        result = await llm.complete_json(
            system="sys",
            user="usr",
            schema=_IntentOut,
            temperature=0.7,
            max_tokens=400,
        )

    assert result == _IntentOut(intent="price", confidence=0.95)
    assert len(captured) == 1
    body = captured[0]
    assert body["model"] == "gemini-4-hydrogen"
    assert body["system_instruction"] == "sys"
    assert body["input"] == "usr"
    assert body["generation_config"] == {"max_output_tokens": 2448, "thinking_level": "low"}
    assert "temperature" not in body["generation_config"]
    assert "top_p" not in body["generation_config"]
    assert "top_k" not in body["generation_config"]
    assert body["response_format"] == {
        "type": "text",
        "mime_type": "application/json",
        "schema": _IntentOut.model_json_schema(),
    }


async def test_gemini_complete_text_never_logs_prompts_or_keys(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.services")
    phone = "+919876543210"

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert "response_format" not in body
        assert body["generation_config"] == {"max_output_tokens": 2248, "thinking_level": "low"}
        return _gemini_response("Namaste! Tell me about your saree.")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        llm = GeminiLLM(_settings(), client=client)
        text = await llm.complete_text(system="sys", user=f"Caller phone is {phone}")

    assert text == "Namaste! Tell me about your saree."
    assert phone not in caplog.text
    assert "Caller phone" not in caplog.text
    assert "test-gemini-key" not in caplog.text


async def test_gemini_retries_429_and_5xx(monkeypatch: pytest.MonkeyPatch) -> None:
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
        if attempts == 2:
            return httpx.Response(503, json={"error": "unavailable"})
        return _gemini_response("Ready")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        llm = GeminiLLM(_settings(), client=client)
        result = await llm.complete_text(system="sys", user="hi")

    assert result == "Ready"
    assert attempts == 3
    assert sleeps[0] == 1.5

    def always_500(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    client2 = httpx.AsyncClient(transport=httpx.MockTransport(always_500))
    async with client2:
        llm2 = GeminiLLM(_settings(), client=client2)
        with pytest.raises(LLMUnavailable):
            await llm2.complete_text(system="sys", user="hi")


async def test_gemini_invalid_json_repaired_then_invalid_twice_raises() -> None:
    calls: list[dict[str, Any]] = []

    def repair_handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        calls.append(payload)
        if len(calls) == 1:
            return _gemini_response("{not valid json")
        return _gemini_response('{"intent": "story", "confidence": 0.8}')

    client = httpx.AsyncClient(transport=httpx.MockTransport(repair_handler))
    async with client:
        llm = GeminiLLM(_settings(), client=client)
        res = await llm.complete_json(system="sys", user="usr", schema=_IntentOut)

    assert res == _IntentOut(intent="story", confidence=0.8)
    assert len(calls) == 2
    assert isinstance(calls[1]["input"], list)
    assert len(calls[1]["input"]) == 3

    def always_bad_schema(request: httpx.Request) -> httpx.Response:
        return _gemini_response('{"wrong_field": true}')

    client2 = httpx.AsyncClient(transport=httpx.MockTransport(always_bad_schema))
    async with client2:
        llm2 = GeminiLLM(_settings(), client=client2)
        with pytest.raises(LLMInvalidOutput):
            await llm2.complete_json(system="sys", user="usr", schema=_IntentOut)


async def test_gemini_bad_payload_raises_invalid_output() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": "shape"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        llm = GeminiLLM(_settings(), client=client)
        with pytest.raises(LLMInvalidOutput):
            await llm.complete_text(system="sys", user="usr")


async def test_gemini_missing_key_raises_unavailable() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return _gemini_response("nope")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with client:
        llm = GeminiLLM(_settings(api_key=""), client=client)
        with pytest.raises(LLMUnavailable):
            await llm.complete_text(system="sys", user="usr")
        with pytest.raises(LLMUnavailable):
            await llm.complete_json(system="sys", user="usr", schema=_IntentOut)
    assert called is False
