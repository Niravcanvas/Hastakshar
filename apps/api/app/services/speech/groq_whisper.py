from __future__ import annotations

import math
from typing import Any

import httpx

from app.config import Settings
from app.services._http import DEFAULT_TIMEOUT_SECONDS, post_with_retries
from app.services.errors import SpeechUnavailable
from app.services.speech.base import Transcript, audio_filename

GROQ_TRANSCRIPTIONS_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_STT_PROVIDER_NAME = "groq_whisper"


def _extract_whisper_confidence(payload: dict[str, Any]) -> float | None:
    raw_conf = payload.get("confidence")
    if raw_conf is not None:
        try:
            return float(raw_conf)
        except (TypeError, ValueError) as exc:
            raise SpeechUnavailable("Groq Whisper confidence must be numeric") from exc

    segments = payload.get("segments")
    if not isinstance(segments, list) or not segments:
        return None

    probs: list[float] = []
    for seg in segments:
        if isinstance(seg, dict) and isinstance(seg.get("avg_logprob"), (int, float)):
            probs.append(min(1.0, max(0.0, math.exp(float(seg["avg_logprob"])))))
    if not probs:
        return None
    return sum(probs) / len(probs)


class GroqWhisperSTT:
    """Groq Whisper fallback speech-to-text client."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = settings.groq_api_key.strip()
        self._model = settings.groq_stt_model
        self._client = client
        self._timeout = DEFAULT_TIMEOUT_SECONDS

    async def transcribe(
        self,
        audio: bytes,
        *,
        content_type: str,
        lang_hint: str | None = None,
    ) -> Transcript:
        """Transcribe audio using Groq Whisper verbose_json endpoint."""
        if not self._api_key:
            raise SpeechUnavailable("GROQ_API_KEY is not configured")

        data: dict[str, str] = {
            "model": self._model,
            "response_format": "verbose_json",
        }
        if lang_hint:
            data["language"] = lang_hint.split("-", 1)[0].strip().lower()

        files = {
            "file": (audio_filename(content_type), audio, content_type),
        }
        response = await post_with_retries(
            url=GROQ_TRANSCRIPTIONS_URL,
            provider=GROQ_STT_PROVIDER_NAME,
            step="speech.stt.groq_whisper",
            error_cls=SpeechUnavailable,
            client=self._client,
            headers={"Authorization": f"Bearer {self._api_key}"},
            data=data,
            files=files,
            timeout=self._timeout,
        )
        try:
            payload = response.json()
        except ValueError as exc:
            raise SpeechUnavailable("Groq Whisper returned invalid JSON") from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
            raise SpeechUnavailable("Groq Whisper response missing text")

        lang = payload.get("language") or lang_hint or "unknown"
        if not isinstance(lang, str):
            raise SpeechUnavailable("Groq Whisper language must be a string")

        return Transcript(
            text=payload["text"].strip(),
            lang=lang,
            confidence=_extract_whisper_confidence(payload),
            provider=GROQ_STT_PROVIDER_NAME,
        )
