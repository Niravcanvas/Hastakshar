from __future__ import annotations

from app.services._http import log_service_call
from app.services.errors import SpeechUnavailable
from app.services.speech.base import STT, Transcript


class FallbackSTT:
    """STT wrapper that falls back to secondary only when primary raises SpeechUnavailable."""

    def __init__(self, primary: STT, secondary: STT) -> None:
        self._primary = primary
        self._secondary = secondary

    async def transcribe(
        self,
        audio: bytes,
        *,
        content_type: str,
        lang_hint: str | None = None,
    ) -> Transcript:
        """Transcribe with primary; fall back to secondary only on SpeechUnavailable."""
        try:
            return await self._primary.transcribe(
                audio,
                content_type=content_type,
                lang_hint=lang_hint,
            )
        except SpeechUnavailable:
            log_service_call(
                provider="speech_fallback",
                step="speech.stt.fallback",
                latency_ms=0,
                ok=False,
            )
            return await self._secondary.transcribe(
                audio,
                content_type=content_type,
                lang_hint=lang_hint,
            )
