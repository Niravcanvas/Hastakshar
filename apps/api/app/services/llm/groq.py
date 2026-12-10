from __future__ import annotations

import json
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.services._http import post_with_retries
from app.services.errors import LLMInvalidOutput, LLMUnavailable

T = TypeVar("T", bound=BaseModel)

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_PROVIDER_NAME = "groq"
DEFAULT_TIMEOUT_SECONDS = 30.0


class GroqLLM:
    """Groq OpenAI-compatible chat-completions LLM client."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = settings.groq_api_key.strip()
        self._model = settings.groq_model
        self._client = client
        self._timeout = DEFAULT_TIMEOUT_SECONDS

    @property
    def is_configured(self) -> bool:
        """Return True when GROQ_API_KEY is non-empty."""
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
        """Complete a prompt as validated JSON matching `schema`, retrying once on invalid JSON."""
        if not self._api_key:
            raise LLMUnavailable("GROQ_API_KEY is not configured")

        schema_hint = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        sys_prompt = (
            f"{system}\n\n"
            f"Respond ONLY with a valid JSON object matching this schema:\n{schema_hint}"
        )

        last_error: str | None = None
        for attempt in range(2):
            user_prompt = user
            if last_error is not None:
                user_prompt = (
                    f"{user}\n\nPrevious JSON output failed validation with error: {last_error}. "
                    "Return corrected JSON matching the required schema."
                )
            text = await self._call(
                system=sys_prompt,
                user=user_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=True,
                step=f"llm.complete_json.attempt_{attempt + 1}",
            )
            try:
                return schema.model_validate_json(text)
            except ValidationError as exc:
                last_error = str(exc)
        raise LLMInvalidOutput(f"Groq returned invalid JSON after retry: {last_error}")

    async def complete_text(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.3,
        max_tokens: int = 200,
    ) -> str:
        """Complete a plain-text prompt via Groq."""
        if not self._api_key:
            raise LLMUnavailable("GROQ_API_KEY is not configured")

        return await self._call(
            system=system,
            user=user,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=False,
            step="llm.complete_text",
        )

    async def _call(
        self,
        *,
        system: str,
        user: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        step: str,
    ) -> str:
        body: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        response = await post_with_retries(
            url=GROQ_CHAT_COMPLETIONS_URL,
            provider=GROQ_PROVIDER_NAME,
            step=step,
            error_cls=LLMUnavailable,
            client=self._client,
            headers={"Authorization": f"Bearer {self._api_key}"},
            json_body=body,
            timeout=self._timeout,
        )
        try:
            payload = response.json()
            choices = payload.get("choices") or []
            content = choices[0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMUnavailable("Groq returned unexpected response shape") from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMUnavailable("Groq returned empty content")
        return content.strip()
