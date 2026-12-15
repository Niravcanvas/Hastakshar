from __future__ import annotations

import re
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.services._http import post_with_retries
from app.services.errors import LLMInvalidOutput, LLMUnavailable

# Photo and long prompts routinely take longer than the shared 8 s default.
GEMINI_TIMEOUT_SECONDS = 30.0

GEMINI_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
# Thinking tokens count against max_output_tokens, so callers' reply budgets need headroom.
THINKING_HEADROOM_TOKENS = 2048

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL | re.IGNORECASE)
_CODE_FENCE_RE = re.compile(
    r"^```(?:json)?\s*\n?(.*?)\n?```$",
    flags=re.DOTALL | re.IGNORECASE,
)

T = TypeVar("T", bound=BaseModel)


def strip_reasoning(text: str) -> str:
    """Remove <think>...</think> reasoning blocks and surrounding whitespace."""
    return _THINK_BLOCK_RE.sub("", text).strip()


def _unwrap_json_text(text: str) -> str:
    cleaned = strip_reasoning(text)
    match = _CODE_FENCE_RE.match(cleaned)
    if match:
        return match.group(1).strip()
    return cleaned


def _extract_text_from_content(content: Any) -> str | None:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return None
    parts: list[str] = []
    for item in content:
        if isinstance(item, dict) and item.get("type") == "text":
            text = item.get("text")
            if isinstance(text, str):
                parts.append(text)
    if parts:
        return "".join(parts)
    return None


def _extract_interaction_text(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError as exc:
        raise LLMInvalidOutput("Malformed Gemini interaction payload") from exc
    if not isinstance(payload, dict):
        raise LLMInvalidOutput("Malformed Gemini interaction payload")

    steps = payload.get("steps")
    if isinstance(steps, list):
        for step in reversed(steps):
            if isinstance(step, dict) and step.get("type") == "model_output":
                extracted = _extract_text_from_content(step.get("content"))
                if extracted is not None:
                    return extracted

    outputs = payload.get("outputs")
    if isinstance(outputs, list):
        for output in reversed(outputs):
            if isinstance(output, dict):
                if isinstance(output.get("text"), str):
                    return output["text"]
                extracted = _extract_text_from_content(output.get("content"))
                if extracted is not None:
                    return extracted

    raise LLMInvalidOutput("Gemini interaction response missing model_output text")


class GeminiLLM:
    """Google Gemini Interactions API client with structured JSON output and retries."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = settings.gemini_api_key.strip()
        self._model = settings.gemini_model
        self._client = client
        self._timeout = GEMINI_TIMEOUT_SECONDS

    @property
    def is_configured(self) -> bool:
        """Return True when GEMINI_API_KEY is non-empty."""
        return bool(self._api_key)

    async def complete_json(
        self,
        *,
        system: str,
        user: str,
        schema: type[T],
        temperature: float = 0.0,
        max_tokens: int = 600,
    ) -> T:
        """Complete a prompt in JSON mode, validate against schema, and repair once if invalid."""
        del temperature  # Gemini 4 ignores sampling parameters.
        prompt_input: str | list[dict[str, Any]] = user
        response_format: dict[str, Any] = {
            "type": "text",
            "mime_type": "application/json",
            "schema": schema.model_json_schema(),
        }

        for attempt in range(2):
            raw = await self._interact(
                system=system,
                input_payload=prompt_input,
                max_tokens=max_tokens,
                response_format=response_format,
                step="llm.complete_json",
            )
            cleaned = _unwrap_json_text(raw)
            try:
                return schema.model_validate_json(cleaned)
            except ValidationError as exc:
                if attempt == 0:
                    prompt_input = [
                        {"type": "user_input", "content": [{"type": "text", "text": user}]},
                        {"type": "model_output", "content": [{"type": "text", "text": cleaned}]},
                        {
                            "type": "user_input",
                            "content": [
                                {
                                    "type": "text",
                                    "text": (
                                        "Previous output failed JSON/schema validation: "
                                        f"{exc}. Return only valid JSON matching the schema."
                                    ),
                                }
                            ],
                        },
                    ]
                    continue
                raise LLMInvalidOutput(
                    f"LLM output failed {schema.__name__} validation after repair retry"
                ) from exc

        raise LLMInvalidOutput("LLM JSON completion failed")

    async def complete_text(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.3,
        max_tokens: int = 200,
    ) -> str:
        """Complete a prompt as plain text."""
        del temperature  # Gemini 4 ignores sampling parameters.
        raw = await self._interact(
            system=system,
            input_payload=user,
            max_tokens=max_tokens,
            response_format=None,
            step="llm.complete_text",
        )
        return strip_reasoning(raw)

    async def _interact(
        self,
        *,
        system: str,
        input_payload: str | list[dict[str, Any]],
        max_tokens: int,
        response_format: dict[str, Any] | None,
        step: str,
    ) -> str:
        if not self._api_key:
            raise LLMUnavailable("GEMINI_API_KEY is not configured")

        body: dict[str, Any] = {
            "model": self._model,
            "system_instruction": system,
            "input": input_payload,
            "generation_config": {
                "max_output_tokens": max_tokens + THINKING_HEADROOM_TOKENS,
                "thinking_level": "low",
            },
        }
        if response_format is not None:
            body["response_format"] = response_format

        response = await post_with_retries(
            url=GEMINI_INTERACTIONS_URL,
            provider="gemini",
            step=step,
            error_cls=LLMUnavailable,
            client=self._client,
            headers={"x-goog-api-key": self._api_key},
            json_body=body,
            timeout=self._timeout,
        )
        return _extract_interaction_text(response)
