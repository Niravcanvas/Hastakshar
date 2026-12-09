from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel

_AUDIO_EXTENSIONS: dict[str, str] = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/mp4": "mp4",
    "audio/m4a": "mp4",
    "audio/x-m4a": "mp4",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/flac": "flac",
}


class Transcript(BaseModel):
    """Speech-to-text transcription result."""

    text: str
    lang: str
    confidence: float | None = None
    provider: str


class Audio(BaseModel):
    """Synthesized speech audio payload."""

    data: bytes
    content_type: str
    duration_ms: int | None = None


class STT(Protocol):
    """Protocol for speech-to-text transcription providers."""

    async def transcribe(
        self,
        audio: bytes,
        *,
        content_type: str,
        lang_hint: str | None = None,
    ) -> Transcript: ...


class TTS(Protocol):
    """Protocol for text-to-speech synthesis providers."""

    async def synthesize(self, text: str, *, lang: str) -> Audio: ...


def audio_filename(content_type: str) -> str:
    """Return a multipart filename matching the base MIME type."""
    mime = content_type.split(";", 1)[0].strip().lower()
    ext = _AUDIO_EXTENSIONS.get(mime, "bin")
    return f"audio.{ext}"
