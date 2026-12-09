from __future__ import annotations

import pytest

from app.agents.base import Intent
from app.agents.router import IntentResult, route_intent
from tests.agents.fakes import FakeLLM, FakeLLMInvalidOutput, FakeLLMUnavailable


@pytest.mark.parametrize("expected", list(Intent))
async def test_route_intent_returns_valid_intent_at_temperature_zero(expected: Intent) -> None:
    llm = FakeLLM(json_responses=[{"intent": expected.value}])
    result = await route_intent(llm, "Tell me about pricing", "PHOTOS_OK", "mr-IN")
    assert result is expected
    assert len(llm.json_calls) == 1
    call = llm.json_calls[0]
    assert call["temperature"] == 0.0
    assert call["schema"] is IntentResult
    assert "mr-IN" in call["user"]
    assert "PHOTOS_OK" in call["user"]


async def test_route_intent_normalizes_case_and_whitespace() -> None:
    llm = FakeLLM(json_responses=[{"intent": "  PRICE  "}])
    result = await route_intent(llm, "How much?", "PRICED", "hi-IN")
    assert result is Intent.PRICE


async def test_route_intent_returns_unknown_on_llm_failures_and_bad_output() -> None:
    for bad in (
        FakeLLMUnavailable("timeout"),
        FakeLLMInvalidOutput("bad json"),
        {"intent": "not_a_real_intent"},
        {"wrong_key": "price"},
    ):
        llm = FakeLLM(json_responses=[bad])
        assert await route_intent(llm, "hello", "DRAFT", "hi-IN") is Intent.UNKNOWN


async def test_route_intent_returns_unknown_when_llm_missing_or_empty_utterance() -> None:
    assert await route_intent(None, "hello", "DRAFT", "hi-IN") is Intent.UNKNOWN
    llm = FakeLLM(json_responses=[{"intent": "price"}])
    assert await route_intent(llm, "   ", "DRAFT", "hi-IN") is Intent.UNKNOWN
    assert llm.json_calls == []
