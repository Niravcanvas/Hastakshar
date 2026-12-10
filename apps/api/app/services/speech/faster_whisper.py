from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from typing import Any

from app.config import Settings
from app.services.errors import SpeechUnavailable
from app.services.speech.base import Transcript, audio_filename

FASTER_WHISPER_PROVIDER_NAME = "faster_whisper"


def _normalize_whisper_lang(lang_hint: str | None) -> str | None:
    if not lang_hint:
        return None
    hint = lang_hint.strip().lower()
    if not hint or hint == "unknown":
        return None
    return hint.split("-", 1)[0].split("_", 1)[0]


class FasterWhisperSTT:
    """Local CPU speech-to-text provider using faster-whisper."""

    def __init__(self, settings: Settings) -> None:
        self._model_size = settings.whisper_model
        self._compute_type = settings.whisper_compute_type
        self._model: Any = None

    @property
    def is_configured(self) -> bool:
        """Local faster-whisper is always available when installed."""
        return True

    def _ensure_loaded(self) -> Any:
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise SpeechUnavailable("faster-whisper is not installed") from exc
            self._model = WhisperModel(
                self._model_size,
                device="cpu",
                compute_type=self._compute_type,
            )
        return self._model

    def _transcribe_sync(
        self,
        audio: bytes,
        *,
        content_type: str,
        lang_hint: str | None,
    ) -> Transcript:
        model = self._ensure_loaded()
        suffix = Path(audio_filename(content_type)).suffix or ".webm"
        language = _normalize_whisper_lang(lang_hint)

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
            tmp.write(audio)
            tmp.flush()
            try:
                segments, info = model.transcribe(
                    tmp.name,
                    language=language,
                    beam_size=1,
                )
                text = " ".join(seg.text.strip() for seg in segments if seg.text.strip())
            except Exception as exc:
                raise SpeechUnavailable(f"faster-whisper transcription failed: {exc}") from exc

        detected_lang = getattr(info, "language", None) or language or "unknown"
        prob = getattr(info, "language_probability", None)
        return Transcript(
            text=text,
            lang=detected_lang,
            confidence=round(float(prob), 4) if prob is not None else None,
            provider=FASTER_WHISPER_PROVIDER_NAME,
        )

    async def transcribe(
        self,
        audio: bytes,
        *,
        content_type: str,
        lang_hint: str | None = None,
    ) -> Transcript:
        """Transcribe audio bytes locally via faster-whisper on a worker thread."""
        if not audio:
            return Transcript(
                text="",
                lang=_normalize_whisper_lang(lang_hint) or "unknown",
                confidence=None,
                provider=FASTER_WHISPER_PROVIDER_NAME,
            )
        return await asyncio.to_thread(
            self._transcribe_sync,
            audio,
            content_type=content_type,
            lang_hint=lang_hint,
        )
