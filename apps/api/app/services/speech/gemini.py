from __future__ import annotations

import base64
import binascii
import io
import re
import wave
from typing import Any

import httpx

from app.config import Settings
from app.services._http import post_with_retries
from app.services.errors import SpeechUnavailable
from app.services.speech.base import Audio, Transcript

# Photo and long prompts routinely take longer than the shared 8 s default.
GEMINI_TIMEOUT_SECONDS = 30.0

GEMINI_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_PROVIDER_NAME = "gemini"
TTS_MAX_CHARS = 2500
TTS_DEFAULT_CONTENT_TYPE = "audio/wav"
TAMIL_STT_PROMPT = (
    "Transcribe the speech exactly as spoken, in its own script, keeping every word including "
    "fillers and negations. Do not translate, correct or guess. "
    "Return nothing if there is no speech."
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।॥])\s+|\n+")


def normalize_audio_mime(content_type: str) -> str:
    """Strip codec parameters and map audio/mp4 to audio/m4a for Gemini."""
    mime = content_type.split(";", 1)[0].strip().lower()
    if mime in {"audio/mp4", "audio/x-m4a"}:
        return "audio/m4a"
    return mime or "audio/webm"


def _split_oversized_unit(unit: str, max_chars: int) -> list[str]:
    words = unit.split()
    if not words:
        return [unit[i : i + max_chars] for i in range(0, len(unit), max_chars)]

    chunks: list[str] = []
    current = ""
    for word in words:
        if len(word) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(word[i : i + max_chars] for i in range(0, len(word), max_chars))
            continue
        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            current = word
    if current:
        chunks.append(current)
    return chunks


def split_text_for_tts(text: str, max_chars: int = TTS_MAX_CHARS) -> list[str]:
    """Split text at sentence boundaries so every chunk is at most max_chars characters."""
    stripped = text.strip()
    if not stripped:
        raise SpeechUnavailable("TTS text must not be empty")
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if len(stripped) <= max_chars:
        return [stripped]

    sentences = [part.strip() for part in _SENTENCE_SPLIT_RE.split(stripped) if part.strip()]
    chunks: list[str] = []
    current = ""

    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_oversized_unit(sentence, max_chars))
            continue

        candidate = sentence if not current else f"{current} {sentence}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            current = sentence

    if current:
        chunks.append(current)
    return chunks


def _wav_duration_ms(data: bytes) -> int | None:
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            framerate = wav.getframerate()
            if framerate <= 0:
                return None
            return int(wav.getnframes() * 1000 / framerate)
    except (wave.Error, EOFError):
        return None


def _join_audio_chunks(chunks: list[bytes]) -> tuple[bytes, int | None]:
    if len(chunks) == 1:
        return chunks[0], _wav_duration_ms(chunks[0])

    try:
        params: tuple[int, int, int, str] | None = None
        frames_list: list[bytes] = []
        total_frames = 0
        framerate = 0

        for chunk in chunks:
            with wave.open(io.BytesIO(chunk), "rb") as wav:
                chunk_params = (
                    wav.getnchannels(),
                    wav.getsampwidth(),
                    wav.getframerate(),
                    wav.getcomptype(),
                )
                if params is None:
                    params = chunk_params
                    framerate = wav.getframerate()
                elif params != chunk_params:
                    return b"".join(chunks), None
                total_frames += wav.getnframes()
                frames_list.append(wav.readframes(wav.getnframes()))

        if params is None:
            return b"", None

        out = io.BytesIO()
        with wave.open(out, "wb") as combined:
            combined.setnchannels(params[0])
            combined.setsampwidth(params[1])
            combined.setframerate(params[2])
            combined.writeframes(b"".join(frames_list))
        duration_ms = int(total_frames * 1000 / framerate) if framerate > 0 else None
        return out.getvalue(), duration_ms
    except (wave.Error, EOFError):
        return b"".join(chunks), None


def _extract_stt_text(payload: Any) -> str:
    if not isinstance(payload, dict):
        raise SpeechUnavailable("Malformed Gemini STT response payload")

    steps = payload.get("steps")
    if isinstance(steps, list):
        for step in reversed(steps):
            if isinstance(step, dict) and step.get("type") == "model_output":
                content = step.get("content")
                if isinstance(content, list):
                    parts = [
                        item["text"]
                        for item in content
                        if isinstance(item, dict)
                        and item.get("type") == "text"
                        and isinstance(item.get("text"), str)
                    ]
                    return "".join(parts).strip()
                if isinstance(content, str):
                    return content.strip()
        return ""

    outputs = payload.get("outputs")
    if isinstance(outputs, list):
        for output in reversed(outputs):
            if isinstance(output, dict) and isinstance(output.get("text"), str):
                return output["text"].strip()
        return ""

    raise SpeechUnavailable("Malformed Gemini STT response payload")


def _extract_tts_audio(payload: Any) -> bytes:
    if not isinstance(payload, dict):
        raise SpeechUnavailable("Malformed Gemini TTS response payload")

    raw_b64: str | None = None
    steps = payload.get("steps")
    if isinstance(steps, list):
        for step in reversed(steps):
            if isinstance(step, dict) and step.get("type") == "model_output":
                content = step.get("content")
                if isinstance(content, list):
                    for item in content:
                        if isinstance(item, dict) and item.get("type") == "audio":
                            data = item.get("data")
                            if isinstance(data, str) and data.strip():
                                raw_b64 = data
                                break
            if raw_b64 is not None:
                break

    if raw_b64 is None:
        outputs = payload.get("outputs")
        if isinstance(outputs, list):
            for output in reversed(outputs):
                if isinstance(output, dict) and output.get("type") == "audio":
                    data = output.get("data")
                    if isinstance(data, str) and data.strip():
                        raw_b64 = data
                        break

    if not raw_b64:
        raise SpeechUnavailable("Gemini TTS response missing audio data")

    try:
        return base64.b64decode(raw_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise SpeechUnavailable("Gemini TTS audio data contains invalid base64") from exc


class GeminiSTT:
    """Google Gemini Interactions API speech-to-text client."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = settings.gemini_api_key.strip()
        self._stt_model = settings.gemini_stt_model
        self._llm_model = settings.gemini_model
        self._client = client
        self._timeout = GEMINI_TIMEOUT_SECONDS

    @property
    def is_configured(self) -> bool:
        """Return True when GEMINI_API_KEY is non-empty."""
        return bool(self._api_key)

    async def transcribe(
        self,
        audio: bytes,
        *,
        content_type: str,
        lang_hint: str | None = None,
    ) -> Transcript:
        """Transcribe audio verbatim using Gemini Interactions API."""
        if not self._api_key:
            raise SpeechUnavailable("GEMINI_API_KEY is not configured")

        mime_type = normalize_audio_mime(content_type)
        audio_b64 = base64.b64encode(audio).decode("ascii")
        hint = (lang_hint or "").strip()

        if hint.lower().startswith("ta"):
            body: dict[str, Any] = {
                "model": self._llm_model,
                "input": [
                    {"type": "audio", "data": audio_b64, "mime_type": mime_type},
                    {"type": "text", "text": TAMIL_STT_PROMPT},
                ],
                "generation_config": {"thinking_level": "low"},
            }
        else:
            transcription_config: dict[str, Any] = {"mode": {"type": "verbatim"}}
            if hint and hint.lower() != "unknown":
                transcription_config["language_codes"] = [hint]
            body = {
                "model": self._stt_model,
                "input": [{"type": "audio", "data": audio_b64, "mime_type": mime_type}],
                "generation_config": {"transcription_config": transcription_config},
            }

        response = await post_with_retries(
            url=GEMINI_INTERACTIONS_URL,
            provider=GEMINI_PROVIDER_NAME,
            step="speech.stt.gemini",
            error_cls=SpeechUnavailable,
            client=self._client,
            headers={"x-goog-api-key": self._api_key},
            json_body=body,
            timeout=self._timeout,
        )
        try:
            payload = response.json()
        except ValueError as exc:
            raise SpeechUnavailable("Gemini STT returned invalid JSON") from exc

        text = _extract_stt_text(payload)
        return Transcript(
            text=text,
            lang=hint or "unknown",
            confidence=None,
            provider=GEMINI_PROVIDER_NAME,
        )


class GeminiTTS:
    """Google Gemini Interactions API text-to-speech client."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = settings.gemini_api_key.strip()
        self._tts_model = settings.gemini_tts_model
        self._voice = settings.gemini_tts_voice
        self._client = client
        self._timeout = GEMINI_TIMEOUT_SECONDS

    @property
    def is_configured(self) -> bool:
        """Return True when GEMINI_API_KEY is non-empty."""
        return bool(self._api_key)

    async def synthesize(self, text: str, *, lang: str) -> Audio:
        """Synthesize speech audio (WAV 24 kHz mono) from text via Gemini TTS."""
        del lang  # Gemini TTS auto-detects language from the input text.
        if not self._api_key:
            raise SpeechUnavailable("GEMINI_API_KEY is not configured")

        chunks = split_text_for_tts(text, max_chars=TTS_MAX_CHARS)
        audio_parts: list[bytes] = []

        for chunk in chunks:
            body: dict[str, Any] = {
                "model": self._tts_model,
                "input": [{"type": "user_input", "content": [{"type": "text", "text": chunk}]}],
                "response_format": {"type": "audio"},
                "generation_config": {"speech_config": [{"voice": self._voice}]},
            }
            response = await post_with_retries(
                url=GEMINI_INTERACTIONS_URL,
                provider=GEMINI_PROVIDER_NAME,
                step="speech.tts.gemini",
                error_cls=SpeechUnavailable,
                client=self._client,
                headers={"x-goog-api-key": self._api_key},
                json_body=body,
                timeout=self._timeout,
            )
            try:
                payload = response.json()
            except ValueError as exc:
                raise SpeechUnavailable("Gemini TTS returned invalid JSON") from exc
            audio_parts.append(_extract_tts_audio(payload))

        audio_bytes, duration_ms = _join_audio_chunks(audio_parts)
        return Audio(
            data=audio_bytes,
            content_type=TTS_DEFAULT_CONTENT_TYPE,
            duration_ms=duration_ms,
        )
