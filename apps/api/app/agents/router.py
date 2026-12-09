from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, field_validator

from app.agents.base import Intent
from app.agents.prompts.router import ROUTER_SYSTEM_PROMPT, ROUTER_USER_TEMPLATE

if TYPE_CHECKING:
    from app.services.llm import LLM


class IntentResult(BaseModel):
    """Structured JSON schema returned by the router LLM call."""

    intent: Intent

    @field_validator("intent", mode="before")
    @classmethod
    def _normalize_intent(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value


async def route_intent(
    llm: LLM | None,
    utterance: str,
    stage: str | None,
    locale: str,
) -> Intent:
    """Classify an artisan utterance into Intent at temperature 0, returning UNKNOWN on failure."""
    cleaned = utterance.strip()
    if llm is None or not cleaned:
        return Intent.UNKNOWN

    user_prompt = ROUTER_USER_TEMPLATE.format(
        locale=locale,
        stage=stage or "NONE",
        utterance=cleaned,
    )
    try:
        result = await llm.complete_json(
            system=ROUTER_SYSTEM_PROMPT,
            user=user_prompt,
            schema=IntentResult,
            temperature=0.0,
            max_tokens=100,
        )
        parsed = (
            result
            if isinstance(result, IntentResult)
            else IntentResult.model_validate(result)
        )
        return parsed.intent
    except Exception:
        return Intent.UNKNOWN
