from __future__ import annotations

import re
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.services._http import DEFAULT_TIMEOUT_SECONDS, post_with_retries
from app.services.errors import LLMInvalidOutput, LLMUnavailable

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"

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


def _extract_message_content(response: httpx.Response) -> str:
    try:
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise LLMInvalidOutput("Malformed Groq chat completion payload") from exc
    if not isinstance(content, str):
        raise LLMInvalidOutput("Groq completion message content must be a string")
    return content


class GroqLLM:
    """Groq OpenAI-compatible chat completion client with JSON repair and retries."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = settings.groq_api_key.strip()
        self._model = settings.groq_model
        self._client = client
        self._timeout = DEFAULT_TIMEOUT_SECONDS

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
        messages: list[dict[str, str]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        for attempt in range(2):
            raw = await self._chat(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=True,
                step="llm.complete_json",
            )
            cleaned = _unwrap_json_text(raw)
            try:
                return schema.model_validate_json(cleaned)
            except ValidationError as exc:
                if attempt == 0:
                    messages = [
                        *messages,
                        {"role": "assistant", "content": cleaned},
                        {
                            "role": "user",
                            "content": (
                                "Previous output failed JSON/schema validation: "
                                f"{exc}. Return only valid JSON matching the schema."
                            ),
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
        """Complete a prompt as plain text with reasoning blocks stripped."""
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        raw = await self._chat(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=False,
            step="llm.complete_text",
        )
        return strip_reasoning(raw)

    async def _chat(
        self,
        *,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        step: str,
    ) -> str:
        if not self._api_key:
            raise LLMUnavailable("GROQ_API_KEY is not configured")

        body: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        response = await post_with_retries(
            url=GROQ_CHAT_URL,
            provider="groq",
            step=step,
            error_cls=LLMUnavailable,
            client=self._client,
            headers={"Authorization": f"Bearer {self._api_key}"},
            json_body=body,
            timeout=self._timeout,
        )
        return _extract_message_content(response)
